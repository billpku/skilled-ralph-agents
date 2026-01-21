"""Skill loader and SkillsManager for RALPH with DeepAgents.

Implements progressive disclosure pattern:
1. On init: Scan and parse only YAML frontmatter (metadata)
2. On demand: Load full SKILL.md content when agent requests via read_file()

Key Architecture Principle:
- Skills are DOCUMENTATION, not callable agents
- System prompt contains only skill METADATA (name + description)
- Agent reads full skill content on-demand via read_file("skills/[name]/SKILL.md")
"""

from pathlib import Path
from typing import Optional

import yaml


class SkillsManager:
    """Manages skill discovery and metadata for progressive disclosure.

    Skills are documentation that the agent reads on-demand, NOT injected
    into the system prompt. Only metadata (name + description) is exposed.
    """

    def __init__(self, skills_dir: Path = None):
        """Initialize SkillsManager.

        Args:
            skills_dir: Path to skills directory (default: PROJECT_ROOT/skills)
        """
        self.skills_dir = skills_dir or Path(__file__).parent.parent / "skills"
        self._metadata_cache: dict[str, dict] = {}
        self._discover_skills()

    def _discover_skills(self) -> None:
        """Scan skill directories and parse metadata."""
        if not self.skills_dir.exists():
            return

        for skill_path in self.skills_dir.iterdir():
            if not skill_path.is_dir():
                continue

            skill_md = skill_path / "SKILL.md"
            if not skill_md.exists():
                continue

            metadata = self._parse_frontmatter(skill_md)
            if metadata:
                self._metadata_cache[metadata["name"]] = metadata

    def _parse_frontmatter(self, skill_md: Path) -> Optional[dict]:
        """Parse YAML frontmatter from SKILL.md.

        Args:
            skill_md: Path to SKILL.md file

        Returns:
            Dictionary with name, description, and path, or None if parsing fails
        """
        try:
            content = skill_md.read_text()

            if not content.startswith("---"):
                return None

            parts = content.split("---", 2)
            if len(parts) < 3:
                return None

            frontmatter = yaml.safe_load(parts[1])

            return {
                "name": frontmatter.get("name", skill_md.parent.name),
                "description": frontmatter.get("description", ""),
                "path": skill_md.parent,
                "allowed_tools": frontmatter.get("allowed-tools", ""),
            }
        except Exception as e:
            print(f"Warning: Failed to parse {skill_md}: {e}")
            return None

    def list_skills(self) -> list[dict]:
        """List all discovered skills (metadata only).

        Returns:
            List of skill metadata dictionaries
        """
        return list(self._metadata_cache.values())

    def get_skill_metadata_prompt(self) -> str:
        """Generate system prompt section with skill metadata ONLY.

        This follows progressive disclosure - only names and descriptions
        are included. Agent must read_file() to get full instructions.

        Returns:
            Formatted skill metadata for system prompt
        """
        if not self._metadata_cache:
            return ""

        lines = [
            "## Skills Available (read on-demand)",
            "",
            "To use a skill, read its full instructions:",
            '  read_file("skills/[skill-name]/SKILL.md")',
            "",
        ]

        for name, metadata in self._metadata_cache.items():
            desc = metadata.get("description", "No description")
            # Truncate description to keep system prompt lean
            if len(desc) > 100:
                desc = desc[:97] + "..."
            lines.append(f"- **{name}**: {desc}")

        return "\n".join(lines)

    def get_skill_content(self, name: str) -> Optional[str]:
        """Get full skill content (for backward compatibility).

        Note: In new architecture, agent reads this via read_file() tool,
        not through system prompt injection.

        Args:
            name: Skill name

        Returns:
            Full SKILL.md content or None if not found
        """
        if name not in self._metadata_cache:
            return None

        skill_md = self._metadata_cache[name]["path"] / "SKILL.md"
        return skill_md.read_text()

    # =========================================================================
    # DEPRECATED: Full injection methods (kept for backward compatibility)
    # =========================================================================

    def build_system_prompt(self, base_prompt: str, skill_names: list[str] = None) -> str:
        """DEPRECATED: Build system prompt with full skill content injected.

        This method is kept for backward compatibility but should NOT be used
        in the new architecture. Use get_skill_metadata_prompt() instead.

        Args:
            base_prompt: Base system prompt
            skill_names: List of skill names to inject (default: all)

        Returns:
            System prompt with skill content appended
        """
        print("WARNING: build_system_prompt() is deprecated. Use get_skill_metadata_prompt() for progressive disclosure.")

        skills_to_load = skill_names or list(self._metadata_cache.keys())

        skill_sections = []
        for name in skills_to_load:
            content = self.get_skill_content(name)
            if content:
                skill_sections.append(f"## Skill: {name}\n\n{content}")

        if not skill_sections:
            return base_prompt

        skills_block = (
            "\n\n---\n\n# AVAILABLE SKILLS\n\n"
            + "\n\n---\n\n".join(skill_sections)
        )

        return base_prompt + skills_block


# Legacy functions for backward compatibility
def load_skill(skill_path: str | Path) -> dict:
    """Load a skill from SKILL.md and convert to subagent config.

    Args:
        skill_path: Path to the SKILL.md file

    Returns:
        Dictionary with skill metadata and instructions
    """
    content = Path(skill_path).read_text()

    # Parse YAML frontmatter (between --- markers)
    if content.startswith("---"):
        parts = content.split("---", 2)
        if len(parts) >= 3:
            metadata = yaml.safe_load(parts[1]) or {}
            instructions = parts[2].strip()
        else:
            metadata = {}
            instructions = content
    else:
        metadata = {}
        instructions = content

    # Parse allowed-tools as list
    allowed_tools_raw = metadata.get("allowed-tools", "")
    if isinstance(allowed_tools_raw, str):
        allowed_tools = [t.strip() for t in allowed_tools_raw.split(",") if t.strip()]
    else:
        allowed_tools = list(allowed_tools_raw) if allowed_tools_raw else []

    return {
        "name": metadata.get("name", Path(skill_path).parent.name),
        "description": metadata.get("description", ""),
        "system_prompt": instructions,
        "allowed_tools": allowed_tools,
    }


def discover_skills(skills_dir: str | Path) -> list[dict]:
    """Discover all skills in a directory.

    Args:
        skills_dir: Path to skills directory

    Returns:
        List of skill dictionaries
    """
    skills_path = Path(skills_dir)
    if not skills_path.exists():
        return []

    skills = []
    for skill_folder in skills_path.iterdir():
        if skill_folder.is_dir():
            skill_file = skill_folder / "SKILL.md"
            if skill_file.exists():
                skills.append(load_skill(skill_file))

    return skills


def auto_select_skill(topic: str, skills_dir: str | Path = None) -> str:
    """Auto-select the best skill for a given topic using LLM.

    Makes a quick LLM call to analyze the topic and choose the most
    appropriate skill from available options.

    Args:
        topic: The user's task/topic description
        skills_dir: Path to skills directory (default: PROJECT_ROOT/skills)

    Returns:
        Name of the selected skill (e.g., "youtube-learner", "html-game-builder")
    """
    import os

    # Discover available skills
    skills_path = Path(skills_dir) if skills_dir else Path(__file__).parent.parent / "skills"
    skills = discover_skills(skills_path)

    if not skills:
        print("  No skills found, defaulting to youtube-learner")
        return "youtube-learner"

    if len(skills) == 1:
        selected = skills[0]["name"]
        print(f"  Only one skill available: {selected}")
        return selected

    # Build skill descriptions for LLM
    skill_descriptions = []
    for s in skills:
        skill_descriptions.append(f"- {s['name']}: {s['description']}")
    skills_text = "\n".join(skill_descriptions)
    skill_names = [s["name"] for s in skills]

    # Create prompt for skill selection
    selection_prompt = f"""Given this task/topic and available skills, select the BEST skill to use.

TASK: {topic}

AVAILABLE SKILLS:
{skills_text}

RULES:
- If the task involves creating a game, app, or interactive HTML → use html-game-builder
- If the task involves learning, research, guides, or information → use youtube-learner
- Choose based on the PRIMARY goal of the task

Respond with ONLY the skill name, nothing else. One of: {', '.join(skill_names)}"""

    # Quick LLM call for selection
    try:
        anthropic_key = os.environ.get("ANTHROPIC_API_KEY")
        openai_key = os.environ.get("OPENAI_API_KEY")
        openai_base = os.environ.get("OPENAI_API_BASE")
        model_name = os.environ.get("LLM_MODEL", "claude-sonnet-4-5-20250929")

        if anthropic_key:
            from langchain_anthropic import ChatAnthropic
            llm = ChatAnthropic(model=model_name, api_key=anthropic_key, max_tokens=100)
        elif openai_key:
            from langchain_openai import ChatOpenAI
            kwargs = {"model": model_name, "api_key": openai_key, "max_tokens": 100}
            if openai_base:
                kwargs["base_url"] = openai_base
            llm = ChatOpenAI(**kwargs)
        else:
            print("  No LLM configured, defaulting to youtube-learner")
            return "youtube-learner"

        # Make the selection call
        response = llm.invoke(selection_prompt)
        selected = response.content.strip().lower()

        # Validate response is a known skill
        if selected in skill_names:
            return selected

        # Try to find partial match
        for name in skill_names:
            if name in selected or selected in name:
                return name

        # Default fallback
        print(f"  LLM returned unknown skill '{selected}', defaulting to youtube-learner")
        return "youtube-learner"

    except Exception as e:
        print(f"  Skill auto-selection failed: {e}")
        print("  Defaulting to youtube-learner")
        return "youtube-learner"
