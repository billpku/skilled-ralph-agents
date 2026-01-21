"""Generic tools for RALPH skill-driven agent.

RALPH Pattern: Skills define what to do, tools just execute.
- execute(): Run shell commands specified in SKILL.md
- read_file/write_file: File operations
- clean_transcript: VTT to text conversion
- get_query_history: Track searches to avoid duplicates

NOTE: Evaluation tools REMOVED - LLM self-evaluates via skill criteria.
The agent writes workspace/evaluation.json as part of its normal flow.
"""

import json
import os
import re
import subprocess
import time
from datetime import datetime
from pathlib import Path

from langchain_core.tools import tool

from .workspace import get_active_workspace, get_workspace_root

PROJECT_ROOT = Path(__file__).parent.parent


# =============================================================================
# File Cache (reduces redundant file reads within iteration)
# =============================================================================

_FILE_CACHE: dict[str, tuple[str, float]] = {}
_CACHE_TTL = 60  # seconds - cache valid for 1 minute


def clear_file_cache():
    """Clear the file cache between iterations.

    Call this at the start of each RALPH iteration to ensure
    fresh file reads while still caching within an iteration.
    """
    global _FILE_CACHE
    _FILE_CACHE = {}


def _get_cached_file(full_path: Path) -> str | None:
    """Get file content from cache if valid.

    Args:
        full_path: Absolute path to the file

    Returns:
        Cached content if valid, None otherwise
    """
    cache_key = str(full_path)
    if cache_key in _FILE_CACHE:
        content, cached_at = _FILE_CACHE[cache_key]
        if time.time() - cached_at < _CACHE_TTL:
            return content
    return None


def _cache_file(full_path: Path, content: str):
    """Store file content in cache.

    Args:
        full_path: Absolute path to the file
        content: File content to cache
    """
    cache_key = str(full_path)
    _FILE_CACHE[cache_key] = (content, time.time())


def _resolve_workspace_path(path: str) -> Path:
    """Resolve paths to active topic folder.

    Path resolution rules:
    1. "workspace" or "workspace/..." → active topic folder
    2. Simple filenames (game.html, README.md) → active workspace if exists
    3. Paths starting with "skills/" → project root (read-only skills)
    4. Everything else → project root

    Args:
        path: Relative path (e.g., 'workspace/report.md', 'game.html', 'skills/...')

    Returns:
        Absolute Path to the file
    """
    active_ws = get_active_workspace()

    # Handle "workspace" and "workspace/..." paths explicitly
    if path == "workspace" or path.startswith("workspace/"):
        if active_ws:
            if path == "workspace":
                return active_ws
            # workspace/report.md → active_topic_folder/report.md
            relative = path.replace("workspace/", "", 1)
            return active_ws / relative
        else:
            # Fallback to workspace root if no active workspace
            if path == "workspace":
                return get_workspace_root()
            return get_workspace_root() / path.replace("workspace/", "", 1)

    # Keep skills/ and src/ paths at project root
    if path.startswith("skills/") or path.startswith("src/"):
        return PROJECT_ROOT / path

    # Simple filenames (game.html, README.md, etc.) → active workspace
    # This allows skills to write "game.html" without "workspace/" prefix
    if active_ws and "/" not in path:
        return active_ws / path

    # Paths with subdirs but no workspace prefix → active workspace
    # e.g., "transcripts/video.txt" → active_ws/transcripts/video.txt
    if active_ws and not path.startswith("/"):
        return active_ws / path

    return PROJECT_ROOT / path


def _normalize_workspace_paths(command: str) -> str:
    """Normalize workspace paths in shell commands.

    Since execute() runs FROM the workspace directory, paths like
    "workspace/game.html" should become just "game.html".

    This handles common patterns:
    - workspace/file.txt → file.txt
    - "workspace/file.txt" → "file.txt"
    - 'workspace/file.txt' → 'file.txt'

    Args:
        command: Shell command that may contain workspace/ paths

    Returns:
        Command with normalized paths
    """
    # Pattern matches workspace/ at word boundary or after quotes/spaces
    # Handles: workspace/file, "workspace/file", 'workspace/file'
    normalized = re.sub(r'(?<=["\'\s])workspace/', '', command)
    normalized = re.sub(r'^workspace/', '', normalized)
    return normalized


@tool
def execute(command: str, timeout: int = 120) -> str:
    """Execute a shell command in the workspace.

    Use this for task-specific commands defined in SKILL.md.
    The skill documentation contains the exact shell commands to use.

    NOTE: Commands run FROM the workspace/ directory, so use relative paths.
    Paths like "workspace/file.txt" are auto-normalized to "file.txt".

    Examples from skills:
    - YouTube: yt-dlp "ytsearch10:{query}" --print "%(id)s|%(title)s" --no-download
    - HTML Game: open game.html (not workspace/game.html)
    - File check: ls -la game.html

    Args:
        command: Shell command to execute
        timeout: Timeout in seconds (default 120)

    Returns:
        Command output (stdout + stderr) or error message
    """
    try:
        # Normalize workspace paths (workspace/x → x since we run from workspace/)
        command = _normalize_workspace_paths(command)

        # Track yt-dlp search queries in history
        _track_search_query(command)

        # Resolve workspace directory
        active_ws = get_active_workspace()
        cwd = str(active_ws) if active_ws else str(get_workspace_root())

        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=cwd,
            env={
                **os.environ,
                "PATH": f"/opt/homebrew/bin:/usr/local/bin:{os.environ.get('PATH', '')}",
                "HOME": os.environ.get("HOME", "/tmp"),
            },
        )

        output = result.stdout
        if result.stderr:
            output += f"\n[stderr]: {result.stderr}"

        # Truncate if too long
        if len(output) > 50000:
            output = output[:50000] + "\n... (truncated)"

        return output.strip() if output.strip() else "(no output)"

    except subprocess.TimeoutExpired:
        return f"Command timed out after {timeout} seconds"
    except Exception as e:
        return f"Error executing command: {e}"


def _track_search_query(command: str) -> None:
    """Track search queries from execute() commands.

    Detects yt-dlp search patterns and records them in query history.
    Pattern: yt-dlp "ytsearch{N}:{query}"
    """
    # Detect yt-dlp YouTube search pattern
    match = re.search(r'yt-dlp\s+["\']ytsearch\d*:([^"\']+)["\']', command)
    if match:
        query = match.group(1).strip()
        if query:
            _add_to_query_history(query)


@tool
def read_file(path: str) -> str:
    """Read contents of a file with caching.

    Uses a 60-second cache to avoid redundant file reads within
    a single iteration. Cache is cleared between iterations.

    Args:
        path: Relative path from project root (e.g., 'workspace/report.md')
              Note: 'workspace/*' paths auto-redirect to active topic folder.

    Returns:
        File contents or error message
    """
    try:
        full_path = _resolve_workspace_path(path)

        # Check cache FIRST - handles race conditions when clean_transcript
        # and read_file are called in parallel for the same file
        cached = _get_cached_file(full_path)
        if cached is not None:
            return cached

        # Then check file existence
        if not full_path.exists():
            return f"File not found: {path}"

        # Read and cache
        content = full_path.read_text()
        content = content[:50000] if len(content) > 50000 else content
        _cache_file(full_path, content)
        return content
    except Exception as e:
        return f"Error reading {path}: {e}"


@tool
def write_file(path: str, content: str) -> str:
    """Write content to a file. Creates directories if needed.

    Invalidates file cache for this path on write.

    Args:
        path: Relative path from project root (e.g., 'workspace/report.md')
              Note: 'workspace/*' paths auto-redirect to active topic folder.
        content: Content to write

    Returns:
        Success message with file size
    """
    try:
        full_path = _resolve_workspace_path(path)
        full_path.parent.mkdir(parents=True, exist_ok=True)
        full_path.write_text(content)

        # Invalidate cache for this file
        cache_key = str(full_path)
        if cache_key in _FILE_CACHE:
            del _FILE_CACHE[cache_key]

        return f"Wrote {len(content)} bytes to {path}"
    except Exception as e:
        return f"Error writing {path}: {e}"


@tool
def list_files(path: str = ".") -> str:
    """List files in a directory.

    Args:
        path: Relative path from project root (default: root)
              Note: 'workspace/*' paths auto-redirect to active topic folder.

    Returns:
        List of files and directories
    """
    try:
        full_path = _resolve_workspace_path(path)
        if not full_path.exists():
            return f"Directory not found: {path}"

        items = []
        for item in sorted(full_path.iterdir()):
            prefix = "[DIR]" if item.is_dir() else "[FILE]"
            size = "" if item.is_dir() else f" ({item.stat().st_size} bytes)"
            items.append(f"{prefix} {item.name}{size}")

        return f"Contents of {path}:\n" + "\n".join(items) if items else f"{path} is empty"
    except Exception as e:
        return f"Error listing {path}: {e}"


@tool
def clean_transcript(video_id: str) -> str:
    """Clean a VTT transcript file to plain text.

    Call this after downloading a transcript with execute() to convert
    the VTT format to clean readable text.

    Args:
        video_id: YouTube video ID (matches the file name)

    Returns:
        Success message with character count, or error
    """
    active_ws = get_active_workspace()
    if active_ws:
        transcripts_dir = active_ws / "transcripts"
    else:
        transcripts_dir = get_workspace_root() / "transcripts"

    # Find VTT file
    vtt_files = list(transcripts_dir.glob(f"{video_id}*.vtt"))
    if not vtt_files:
        return f"No VTT file found for {video_id} in {transcripts_dir}"

    vtt_path = vtt_files[0]
    content = vtt_path.read_text()
    cleaned = clean_vtt_content(content)

    txt_path = transcripts_dir / f"{video_id}.txt"
    txt_path.write_text(cleaned)

    # Add to file cache so parallel read_file calls can find it immediately
    # This prevents race conditions when agent calls clean_transcript and read_file in parallel
    _cache_file(txt_path, cleaned)

    return f"Cleaned transcript saved: workspace/transcripts/{video_id}.txt ({len(cleaned)} chars)"


@tool
def get_query_history() -> str:
    """Get list of YouTube queries already used.

    Use this to avoid duplicate searches and generate new queries.

    Returns:
        List of previous queries or message if none
    """
    history = _load_query_history()
    if not history:
        return "No queries in history yet. You can search for any topic."

    lines = ["Previous YouTube queries (avoid duplicates):"]
    for i, entry in enumerate(history[-10:], 1):  # Last 10
        # Handle both formats: dict {"query": ..., "timestamp": ...} or plain string
        if isinstance(entry, dict):
            query = entry.get('query', str(entry))
            timestamp = entry.get('timestamp', '')[:10]
            lines.append(f"  {i}. \"{query}\" ({timestamp})")
        else:
            # Legacy format: just a string
            lines.append(f"  {i}. \"{entry}\"")

    return "\n".join(lines)


def clean_vtt_content(vtt_content: str) -> str:
    """Clean VTT subtitle content to plain text.

    Removes timestamps, formatting tags, and duplicate lines.
    """
    lines = []
    seen = set()

    for line in vtt_content.split("\n"):
        # Skip VTT header and timestamps
        if line.startswith("WEBVTT") or "-->" in line or line.strip().isdigit():
            continue
        # Skip metadata lines
        if line.startswith("Kind:") or line.startswith("Language:"):
            continue

        # Remove HTML-like tags
        clean_line = re.sub(r"<[^>]+>", "", line).strip()

        # Skip empty lines and duplicates
        if clean_line and clean_line not in seen:
            lines.append(clean_line)
            seen.add(clean_line)

    return "\n".join(lines)


def _get_query_history_path() -> Path:
    """Get path to query history file in active workspace."""
    active_ws = get_active_workspace()
    if active_ws:
        return active_ws / "query_history.json"
    return get_workspace_root() / "query_history.json"


def _load_query_history() -> list:
    """Load query history from JSON file."""
    history_path = _get_query_history_path()
    if not history_path.exists():
        return []
    try:
        return json.loads(history_path.read_text())
    except json.JSONDecodeError:
        return []


def _add_to_query_history(query: str) -> None:
    """Add a query to the history file."""
    history = _load_query_history()

    # Check if query already exists (handle both dict and string formats)
    existing_queries = []
    for h in history:
        if isinstance(h, dict):
            existing_queries.append(h.get("query", "").lower())
        else:
            existing_queries.append(str(h).lower())

    if query.lower() in existing_queries:
        return  # Already tracked

    history.append({
        "query": query,
        "timestamp": datetime.now().isoformat(),
    })

    # Keep last 50 queries
    history = history[-50:]

    history_path = _get_query_history_path()
    history_path.parent.mkdir(parents=True, exist_ok=True)
    history_path.write_text(json.dumps(history, indent=2))


# List of all custom tools for easy import
# NOTE: Skill-driven architecture - execute() runs commands from SKILL.md
# NOTE: Evaluation tools REMOVED - LLM self-evaluates via skill criteria
CUSTOM_TOOLS = [
    execute,              # Generic command execution (skill-driven)
    read_file,            # Read files from workspace
    write_file,           # Write files to workspace (including evaluation.json)
    list_files,           # List directory contents
    clean_transcript,     # Helper for VTT → TXT conversion
    get_query_history,    # Track searches to avoid duplicates
]
