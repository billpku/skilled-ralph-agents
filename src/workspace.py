"""Workspace manager for isolated topic management.

Each topic gets its own subfolder under workspace/.
The actual contents are SKILL-DEFINED - see each skill's SKILL.md
"Workspace Structure" section for what files that skill creates.

Common across all skills:
- evaluation.json: Self-evaluation scores

Folder naming: {slug}_{timestamp} (e.g., transformer-architecture_20260116_110500)
"""

import json
import re
import shutil
from datetime import datetime
from pathlib import Path
from typing import Optional

PROJECT_ROOT = Path(__file__).parent.parent
WORKSPACE_ROOT = PROJECT_ROOT / "workspace"
TOPICS_INDEX = WORKSPACE_ROOT / "topics.json"


class WorkspaceManager:
    """Singleton workspace manager for topic isolation."""

    _instance: Optional["WorkspaceManager"] = None
    _active_workspace: Optional[Path] = None
    _active_topic: Optional[str] = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    @classmethod
    def get_instance(cls) -> "WorkspaceManager":
        """Get or create the singleton instance."""
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    @classmethod
    def reset(cls):
        """Reset the singleton (for testing)."""
        cls._instance = None
        cls._active_workspace = None
        cls._active_topic = None

    @staticmethod
    def create_slug(topic: str, max_words: int = 5) -> str:
        """Convert topic to URL-friendly slug.

        Args:
            topic: Raw topic string
            max_words: Maximum number of words to keep (default 5)

        Returns:
            Lowercase slug with hyphens, max 5 words
        """
        slug = topic.lower().strip()
        # Remove special characters except spaces and hyphens
        slug = re.sub(r'[^a-z0-9\s-]', '', slug)
        # Replace spaces and multiple hyphens with single hyphen
        slug = re.sub(r'[\s_-]+', '-', slug)
        # Remove leading/trailing hyphens
        slug = slug.strip('-')
        # Limit to max_words
        words = slug.split('-')[:max_words]
        return '-'.join(words)

    def create_topic(self, topic: str) -> Path:
        """Create new topic folder and set as active.

        Args:
            topic: Topic name/description

        Returns:
            Path to the new topic workspace folder
        """
        # Ensure workspace root exists
        WORKSPACE_ROOT.mkdir(parents=True, exist_ok=True)

        # Generate folder name
        slug = self.create_slug(topic)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        folder_name = f"{slug}_{timestamp}"

        # Create topic folder (empty - skill defines what goes inside)
        topic_dir = WORKSPACE_ROOT / folder_name
        topic_dir.mkdir(parents=True, exist_ok=True)
        # NOTE: No hardcoded subfolders - skill defines workspace structure

        # Set as active workspace
        self._active_workspace = topic_dir
        self._active_topic = topic

        # Update topics index
        self._update_topics_index(folder_name, topic)

        return topic_dir

    def resume_topic(self, identifier: str) -> Optional[Path]:
        """Resume existing topic by folder name or index.

        Args:
            identifier: Folder name or numeric index (1 = most recent)

        Returns:
            Path to topic folder, or None if not found
        """
        topics = self.list_topics()

        if not topics:
            return None

        # Check if identifier is numeric index
        if identifier.isdigit():
            index = int(identifier) - 1  # 1-based to 0-based
            if 0 <= index < len(topics):
                folder_name = topics[index]["folder"]
            else:
                return None
        else:
            # Match by folder name (exact or partial)
            folder_name = None
            for t in topics:
                if t["folder"] == identifier or t["folder"].startswith(identifier):
                    folder_name = t["folder"]
                    break
            if not folder_name:
                return None

        topic_dir = WORKSPACE_ROOT / folder_name
        if not topic_dir.exists():
            return None

        # Set as active workspace
        self._active_workspace = topic_dir

        # Try to recover topic name from knowledge_map
        km_path = topic_dir / "knowledge_map.json"
        if km_path.exists():
            try:
                km = json.loads(km_path.read_text())
                self._active_topic = km.get("topic", folder_name)
            except json.JSONDecodeError:
                self._active_topic = folder_name
        else:
            self._active_topic = folder_name

        return topic_dir

    def list_topics(self) -> list[dict]:
        """List all topics sorted by creation time (most recent first).

        Returns:
            List of dicts with folder, topic, created keys
        """
        if not WORKSPACE_ROOT.exists():
            return []

        topics = []
        for item in WORKSPACE_ROOT.iterdir():
            if item.is_dir() and item.name != ".gitkeep" and "_" in item.name:
                # Parse timestamp from folder name
                parts = item.name.rsplit("_", 2)
                if len(parts) >= 3:
                    try:
                        date_str = parts[-2]
                        time_str = parts[-1]
                        created = datetime.strptime(f"{date_str}_{time_str}", "%Y%m%d_%H%M%S")
                    except ValueError:
                        created = datetime.fromtimestamp(item.stat().st_ctime)
                else:
                    created = datetime.fromtimestamp(item.stat().st_ctime)

                # Try to get topic from knowledge_map
                km_path = item / "knowledge_map.json"
                if km_path.exists():
                    try:
                        km = json.loads(km_path.read_text())
                        topic = km.get("topic", item.name)
                    except json.JSONDecodeError:
                        topic = item.name
                else:
                    topic = item.name

                topics.append({
                    "folder": item.name,
                    "topic": topic,
                    "created": created,
                    "path": item,
                })

        # Sort by creation time, most recent first
        topics.sort(key=lambda x: x["created"], reverse=True)
        return topics

    def clean_topic(self, folder_name: str) -> bool:
        """Delete a specific topic folder.

        Args:
            folder_name: Name of folder to delete

        Returns:
            True if deleted, False if not found
        """
        topic_dir = WORKSPACE_ROOT / folder_name
        if topic_dir.exists() and topic_dir.is_dir():
            shutil.rmtree(topic_dir)
            self._remove_from_topics_index(folder_name)

            # Clear active if it was the deleted topic
            if self._active_workspace == topic_dir:
                self._active_workspace = None
                self._active_topic = None
            return True
        return False

    def clean_all(self) -> int:
        """Delete all topic folders.

        Returns:
            Number of folders deleted
        """
        count = 0
        if WORKSPACE_ROOT.exists():
            for item in WORKSPACE_ROOT.iterdir():
                if item.is_dir() and item.name != ".gitkeep":
                    shutil.rmtree(item)
                    count += 1
                elif item.is_file() and item.name not in [".gitkeep", "topics.json"]:
                    item.unlink()
                    count += 1

        # Reset topics index
        if TOPICS_INDEX.exists():
            TOPICS_INDEX.unlink()

        # Clear active workspace
        self._active_workspace = None
        self._active_topic = None

        return count

    def get_active_workspace(self) -> Optional[Path]:
        """Get the currently active workspace path.

        Returns:
            Path to active topic folder, or None if not set
        """
        return self._active_workspace

    def get_active_topic(self) -> Optional[str]:
        """Get the currently active topic name.

        Returns:
            Topic name, or None if not set
        """
        return self._active_topic

    def check_legacy_workspace(self) -> bool:
        """Check if there are files at workspace root (legacy format).

        Returns:
            True if legacy files exist
        """
        if not WORKSPACE_ROOT.exists():
            return False

        legacy_files = ["report.md", "knowledge_map.json", "blind_spots.json",
                       "audience_profile.json", "query_history.json"]

        for f in legacy_files:
            if (WORKSPACE_ROOT / f).exists():
                return True

        # Check for transcripts folder at root
        transcripts_dir = WORKSPACE_ROOT / "transcripts"
        if transcripts_dir.exists() and any(transcripts_dir.iterdir()):
            return True

        return False

    def migrate_legacy_workspace(self) -> Optional[Path]:
        """Migrate legacy workspace files to a new topic folder.

        Returns:
            Path to migrated topic folder, or None if no migration needed
        """
        if not self.check_legacy_workspace():
            return None

        # Try to get topic from existing knowledge_map
        km_path = WORKSPACE_ROOT / "knowledge_map.json"
        topic = "migrated-topic"
        if km_path.exists():
            try:
                km = json.loads(km_path.read_text())
                topic = km.get("topic", topic)
            except json.JSONDecodeError:
                pass

        # Create new topic folder
        slug = self.create_slug(topic)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        folder_name = f"{slug}_{timestamp}"
        topic_dir = WORKSPACE_ROOT / folder_name
        topic_dir.mkdir(parents=True, exist_ok=True)

        # Move files
        legacy_files = ["report.md", "knowledge_map.json", "blind_spots.json",
                       "audience_profile.json", "query_history.json"]

        for f in legacy_files:
            src = WORKSPACE_ROOT / f
            if src.exists():
                shutil.move(str(src), str(topic_dir / f))

        # Move research notes
        for f in WORKSPACE_ROOT.glob("research_notes*.md"):
            shutil.move(str(f), str(topic_dir / f.name))

        # Move transcripts folder
        src_transcripts = WORKSPACE_ROOT / "transcripts"
        if src_transcripts.exists():
            dst_transcripts = topic_dir / "transcripts"
            if dst_transcripts.exists():
                shutil.rmtree(dst_transcripts)
            shutil.move(str(src_transcripts), str(dst_transcripts))

        # Update topics index
        self._update_topics_index(folder_name, topic)

        # Set as active
        self._active_workspace = topic_dir
        self._active_topic = topic

        return topic_dir

    def _update_topics_index(self, folder_name: str, topic: str):
        """Add or update topic in index file."""
        index = {}
        if TOPICS_INDEX.exists():
            try:
                index = json.loads(TOPICS_INDEX.read_text())
            except json.JSONDecodeError:
                index = {}

        index[folder_name] = {
            "topic": topic,
            "created": datetime.now().isoformat(),
        }

        TOPICS_INDEX.write_text(json.dumps(index, indent=2))

    def _remove_from_topics_index(self, folder_name: str):
        """Remove topic from index file."""
        if not TOPICS_INDEX.exists():
            return

        try:
            index = json.loads(TOPICS_INDEX.read_text())
            if folder_name in index:
                del index[folder_name]
                TOPICS_INDEX.write_text(json.dumps(index, indent=2))
        except json.JSONDecodeError:
            pass


# Module-level convenience functions
def get_active_workspace() -> Optional[Path]:
    """Get the currently active workspace path.

    Returns:
        Path to active topic folder, or None if not set
    """
    return WorkspaceManager.get_instance().get_active_workspace()


def get_workspace_root() -> Path:
    """Get the workspace root directory.

    Returns:
        Path to workspace/ directory
    """
    return WORKSPACE_ROOT
