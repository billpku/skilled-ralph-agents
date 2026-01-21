"""Agent factory for RALPH with DeepAgents + Skills integration.

New Architecture:
- Skills = Documentation (read on-demand via read_file)
- Subagents = Workers (called via task())
- Progressive Disclosure: Only skill metadata in system prompt

Configure via environment variables:
- OPENAI_API_KEY: API key (required for OpenAI-compatible endpoint)
- OPENAI_API_BASE: API base URL (e.g., http://localhost:8091/v1)
- LLM_MODEL: Model name (default: claude-sonnet-4-5-20250929)
- ANTHROPIC_API_KEY: For direct Anthropic API (optional, takes precedence)
"""

import os
import subprocess
import uuid
from pathlib import Path

from .modes import get_system_prompt
from .skills import SkillsManager
from .tools import CUSTOM_TOOLS
from .workspace import get_active_workspace, get_workspace_root

PROJECT_ROOT = Path(__file__).parent.parent
OUTPUT_DIR = PROJECT_ROOT / "output"


# =============================================================================
# Subagent Configurations (DISABLED for token optimization)
# =============================================================================

def get_subagent_configs():
    """Get subagent configurations.

    NOTE: Subagents are DISABLED to reduce token overhead.
    The main agent now handles all tasks directly.
    Each task() call creates a new context window (~150-200K tokens).
    By removing subagents, we eliminate 7 extra context windows per topic.

    Returns empty list - main agent does everything.
    """
    return []  # DISABLED: Main agent does all work directly


# Legacy dict for backward compatibility
SUBAGENTS = {}


def get_subagent_descriptions() -> str:
    """Get formatted subagent descriptions for system prompt.

    Returns empty string since subagents are disabled.
    """
    return ""  # DISABLED: No subagents


# =============================================================================
# Base System Prompt (Progressive Disclosure)
# =============================================================================

BASE_SYSTEM_PROMPT = """You are RALPH, an autonomous skill-driven agent.

## Skill-Driven Architecture
This agent uses SKILLS to define everything:
- What task to accomplish
- What shell commands to use (via execute())
- What files to create in workspace/
- How to evaluate your work
- When to stop (threshold score)

**CRITICAL**: Read the skill file mentioned in the iteration message FIRST!
The skill is your complete instruction manual.

## Tools Available
- execute(command): Run shell commands defined in your skill
- read_file(path): Read files
- write_file(path, content): Write files
- list_files(path): List directory contents
- clean_transcript(video_id): Convert VTT to text (if needed by skill)
- get_query_history(): Check previous searches (if needed by skill)

## Your Task (Each Iteration)
1. Read SKILL.md for commands, workflow, and evaluation criteria
2. Check workspace/ for existing state
3. Execute skill-defined commands
4. Create/update skill-defined output files
5. **SELF-EVALUATE** using skill criteria
6. Write workspace/evaluation.json with your scores
7. Output "DONE" or "CONTINUE" based on threshold

## Workspace
Your workspace is at workspace/. What files to create is SKILL-DEFINED.
Read your skill's "Workspace Structure" section to know what to create.

Common file (all skills):
- workspace/evaluation.json: Your self-evaluation scores (REQUIRED)

## Self-Evaluation (CRITICAL!)
You MUST evaluate your own work at the end of each iteration:
1. Read evaluation dimensions from SKILL.md (each skill has its own!)
2. Score each dimension (0-100) using skill criteria
3. Calculate weighted total
4. Write workspace/evaluation.json
5. If score >= threshold: output "DONE: [summary]. Score: X/100"
6. If score < threshold: output "CONTINUE: Need [what]. Score: X/100"
"""


# =============================================================================
# SandboxFilesystemBackend - Extends FilesystemBackend with execute()
# =============================================================================

def _create_sandbox_backend(root_dir: str, timeout: int = 120):
    """Create SandboxFilesystemBackend with execute() support."""
    from deepagents.backends import FilesystemBackend
    from deepagents.backends.protocol import (ExecuteResponse,
                                              SandboxBackendProtocol)

    class SandboxFilesystemBackend(FilesystemBackend, SandboxBackendProtocol):
        """FilesystemBackend with execute() for shell commands."""

        def __init__(self, root_dir: str, timeout: int = 120):
            super().__init__(root_dir=root_dir)
            self._timeout = timeout
            self._id = str(uuid.uuid4())[:8]

        @property
        def id(self) -> str:
            return self._id

        def execute(self, command: str) -> ExecuteResponse:
            """Execute shell command in sandbox."""
            try:
                result = subprocess.run(
                    command,
                    shell=True,
                    capture_output=True,
                    text=True,
                    timeout=self._timeout,
                    cwd=str(self.cwd),
                    env={
                        **os.environ,
                        "PATH": f"/opt/homebrew/bin:/usr/local/bin:{os.environ.get('PATH', '')}",
                        "HOME": os.environ.get("HOME", "/tmp"),
                    },
                )
                output = result.stdout + (f"\n{result.stderr}" if result.stderr else "")
                truncated = len(output) > 100_000
                if truncated:
                    output = output[:100_000] + "\n... (truncated)"
                return ExecuteResponse(
                    output=output.strip() or "(no output)",
                    exit_code=result.returncode,
                    truncated=truncated,
                )
            except subprocess.TimeoutExpired:
                return ExecuteResponse(
                    output=f"Timeout after {self._timeout}s",
                    exit_code=None,
                    truncated=False,
                )
            except Exception as e:
                return ExecuteResponse(
                    output=f"Error: {e}",
                    exit_code=None,
                    truncated=False,
                )

    return SandboxFilesystemBackend(root_dir=root_dir, timeout=timeout)


# =============================================================================
# Agent Creation - DeepAgents with Progressive Skill Disclosure
# =============================================================================

def _create_llm():
    """Create LLM instance based on environment configuration.

    Supports:
    - Anthropic API (ANTHROPIC_API_KEY)
    - OpenAI API (OPENAI_API_KEY)
    - OpenAI-compatible local APIs (OPENAI_API_KEY + OPENAI_API_BASE)

    Returns:
        Configured LangChain chat model
    """
    anthropic_key = os.environ.get("ANTHROPIC_API_KEY")
    openai_key = os.environ.get("OPENAI_API_KEY")
    openai_base = os.environ.get("OPENAI_API_BASE")
    model_name = os.environ.get("LLM_MODEL", "claude-sonnet-4-5-20250929")


    if anthropic_key:
        from langchain_anthropic import ChatAnthropic
        return ChatAnthropic(
            model=model_name,
            api_key=anthropic_key,
        )
    elif openai_key:
        from langchain_openai import ChatOpenAI
        kwargs = {
            "model": model_name,
            "api_key": openai_key,
        }
        if openai_base:
            kwargs["base_url"] = openai_base
        return ChatOpenAI(**kwargs)
    else:
        raise ValueError("Either ANTHROPIC_API_KEY or OPENAI_API_KEY required")


def create_ralph_agent(mode: str):
    """Create a DeepAgent with progressive skill disclosure.

    Architecture:
    - Skills: Metadata only in system prompt, full content read on-demand
    - Subagents: Defined separately, called via task()
    - State: Maintained in workspace/ files

    Args:
        mode: One of 'completion' or 'infinite'

    Returns:
        Configured deepagent ready to invoke
    """
    from deepagents import create_deep_agent

    # Create LLM instance (handles both OpenAI and Anthropic)
    llm = _create_llm()
    print(f"  Using LLM: {llm.__class__.__name__}")

    # Initialize skills manager and discover skills
    skills_manager = SkillsManager()
    skills = skills_manager.list_skills()
    print(f"  Discovered skills: {[s['name'] for s in skills]}")

    # Build system prompt with METADATA ONLY (progressive disclosure)
    mode_prompt = get_system_prompt(mode)
    skill_metadata = skills_manager.get_skill_metadata_prompt()
    subagent_descriptions = get_subagent_descriptions()

    system_prompt = "\n\n".join([
        BASE_SYSTEM_PROMPT,
        skill_metadata,
        subagent_descriptions,
        mode_prompt,
    ])

    # Ensure workspace exists (skill defines what goes inside)
    active_ws = get_active_workspace()
    if active_ws:
        active_ws.mkdir(parents=True, exist_ok=True)
        # NOTE: No hardcoded subfolders - skill defines workspace structure
    else:
        get_workspace_root().mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # Create backend with execute() support
    backend = _create_sandbox_backend(root_dir=str(PROJECT_ROOT))

    # Create the deep agent with subagent specs
    # NOTE: No store or thread_id - Ralph mode is STATELESS
    # Filesystem (workspace/) is the only memory between iterations
    agent = create_deep_agent(
        model=llm,
        system_prompt=system_prompt,
        backend=backend,
        tools=CUSTOM_TOOLS,
        subagents=get_subagent_configs(),
    )

    return agent


def create_simple_agent(mode: str):
    """Alias for create_ralph_agent (for backward compatibility)."""
    return create_ralph_agent(mode)
