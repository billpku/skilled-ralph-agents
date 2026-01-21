# Skilled Ralph Agents

A skill-driven autonomous agent system that iteratively improves outputs through self-evaluation loops.

> This repository is based on the article: [Skills-Driven Ralph Agents in Action](https://medium.com/@yingbiao/skills-driven-ralph-agents-in-action-01d4713c0c4c)
![RALPH System Flow](./imgs/flow.png)
## Setup

**Prerequisites:**
- Python 3.11+
- [uv](https://github.com/astral-sh/uv) package manager
- [yt-dlp](https://github.com/yt-dlp/yt-dlp) (for youtube-learner skill): `brew install yt-dlp` or `pip install yt-dlp`

```bash
# Install dependencies
uv sync

# Configure environment
cp .env.example .env
```

Edit `.env` with your API keys:
```bash
# LLM (OpenRouter, OpenAI, or local endpoint)
OPENAI_API_KEY=sk-...
OPENAI_API_BASE=https://api.openai.com/v1/
LLM_MODEL=gpt-5.2

# Optional: LangSmith tracing
LANGSMITH_API_KEY=lsv2_pt_...
LANGSMITH_PROJECT=ralph-youtube-learner
LANGCHAIN_TRACING_V2=true
```

## Usage

```bash
# Auto-select skill based on topic
uv run python -m src.main "topic"

# Force specific skill
uv run python -m src.main --skill youtube-learner "Python asyncio"
uv run python -m src.main --skill html-game-builder "snake game"

# Set max iterations (stops early on DONE signal)
uv run python -m src.main -i 5 "topic"

# Run indefinitely until Ctrl+C
uv run python -m src.main --mode infinite "topic"
```

Output goes to `workspace/{topic}_{timestamp}/`.

## Adding New Skills

1. Create skill directory:
   ```
   skills/
   └── my-skill/
       └── SKILL.md
   ```

2. Write `SKILL.md` with YAML frontmatter + instructions:

```markdown
---
name: my-skill
description: One-line description for auto-selection
---

# Skill Name

## OUTPUT FILES
- `output.md` - Main deliverable
- `evaluation.json` - Self-evaluation scores

## WORKFLOW
1. Step one...
2. Step two...

## EVALUATION CRITERIA
Score each dimension 0-100:
- DIMENSION_1 (weight%): Description
- DIMENSION_2 (weight%): Description

## DONE CONDITION
Output `DONE: [summary]. Score: X/100` when score >= 70.
Otherwise output `CONTINUE: [reason]. Score: X/100`.

## evaluation.json FORMAT
```json
{
  "iteration": 1,
  "score": 85,
  "dimensions": { "dimension_1": 90, "dimension_2": 80 },
  "next_action": "What to improve or 'None - complete'"
}
```

### Key Requirements for SKILL.md

| Section | Purpose |
|---------|---------|
| **Frontmatter** | `name` and `description` for skill discovery |
| **OUTPUT FILES** | What files the agent creates in workspace |
| **WORKFLOW** | Step-by-step instructions (shell commands, tools) |
| **EVALUATION CRITERIA** | Dimensions with weights for self-scoring |
| **DONE CONDITION** | When to stop vs continue iterating |
| **JSON FORMAT** | Structure for `evaluation.json` |


