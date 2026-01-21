"""RALPH Mode: Skill-Driven Learning Report Generator.

Creates comprehensive markdown learning reports using SKILLS that define:
- Shell commands to execute (via execute() tool)
- Workflow and output format

Iteratively improves coverage of 6 knowledge dimensions:
  - WHAT (definition), WHY (motivation), HOW (mechanism)
  - WHEN (timeline), WHO (people), WHERE (applications)

Two modes:
  1. completion  - Stop when "DONE:" detected (default), use -i for max iterations
  2. infinite    - Run continuously, iterate to improve (Ctrl+C to stop)

Skills (--skill flag):
  - youtube-learner  - Learn from YouTube transcripts
  - html-game-builder - Create playable HTML games
  - (add more in skills/ folder)
  - AUTO-SELECT: If no --skill specified, LLM picks the best skill for the topic!

Usage:
    uv run python -m src.main "topic"                          # Auto-selects best skill
    uv run python -m src.main --skill youtube-learner "topic"  # Force specific skill
    uv run python -m src.main -i 10 "topic"                    # Up to 10 iterations, auto-stop on DONE
    uv run python -m src.main --mode infinite "topic"          # Run until Ctrl+C
    uv run python -m src.main --list                           # List all topics
    uv run python -m src.main --resume <folder>                # Resume existing topic
    uv run python -m src.main --clean <folder>                 # Clean specific topic
    uv run python -m src.main --clean-all                      # Clean all topics
"""

import argparse
import json
import os
import signal
import sys
from functools import partial
from pathlib import Path

# Force unbuffered output
print = partial(print, flush=True)

from dotenv import load_dotenv

# Load environment variables first
PROJECT_ROOT = Path(__file__).parent.parent
load_dotenv(PROJECT_ROOT / ".env")

# Set up LangSmith tracing
os.environ.setdefault("LANGCHAIN_TRACING_V2", "true")
os.environ.setdefault("LANGCHAIN_PROJECT", os.getenv("LANGSMITH_PROJECT", "ralph-youtube-learner"))
if os.getenv("LANGSMITH_API_KEY"):
    os.environ["LANGCHAIN_API_KEY"] = os.getenv("LANGSMITH_API_KEY")

from .agent import create_ralph_agent, create_simple_agent
from .evaluation import is_output_complete, get_evaluation_from_workspace
from .modes import MODE_COMPLETION, MODE_INFINITE
from .tools import clear_file_cache
from .workspace import WorkspaceManager, get_active_workspace, get_workspace_root

# Directories
OUTPUT_DIR = PROJECT_ROOT / "output"

# Global flag for graceful shutdown
shutdown_requested = False


def signal_handler(signum, frame):
    """Handle Ctrl+C gracefully."""
    global shutdown_requested
    print("\n\n[!] Shutdown requested. Finishing current iteration...")
    shutdown_requested = True


signal.signal(signal.SIGINT, signal_handler)


def initialize_workspace(topic: str):
    """Initialize workspace for a topic.

    Creates or resumes a topic workspace folder. The SKILL defines what
    files and subfolders to create inside - Python just creates the container.

    NOTE: No hardcoded files/folders here! Skills define workspace structure.
    """
    # Get or create workspace for this topic
    ws_manager = WorkspaceManager.get_instance()

    # If no active workspace, create new topic folder
    if not ws_manager.get_active_workspace():
        ws_manager.create_topic(topic)

    workspace_dir = ws_manager.get_active_workspace()
    workspace_dir.mkdir(parents=True, exist_ok=True)

    # NOTE: No hardcoded subfolders or files!
    # The skill defines what goes inside the workspace.
    # Agent creates these via write_file() based on skill instructions.

    print(f"Workspace: {workspace_dir.name}")


# =============================================================================
# Ralph Loop
# =============================================================================

def run_ralph_iteration(agent, topic: str, iteration: int, mode: str, skill: str = "youtube-learner") -> str:
    """Run one Ralph iteration using deep agents.

    Args:
        agent: Deep agent instance
        topic: Topic to research
        iteration: Current iteration number
        mode: Current mode (completion/infinite)
        skill: Skill to use (folder name in skills/)

    Returns:
        Result string: "DONE", "ITERATION_COMPLETE", or "CONTINUE"
    """
    # Build iteration message - simple and stateless (official Ralph pattern)
    # Key: Agent reads files itself, prompt just points to workspace
    skill_path = f"skills/{skill}/SKILL.md"

    if iteration == 1:
        # First iteration - fresh start
        user_message = f"""## Iteration {iteration}

TASK: {topic}

**CRITICAL**: First read `{skill_path}` - it defines EVERYTHING:
- What to create (workspace structure)
- What shell commands to use
- How to evaluate your work
- When to say DONE

Your workspace is in workspace/. The skill file tells you what files to create there.

Workflow:
1. Read {skill_path} for complete instructions
2. Check workspace/ for any existing state
3. Execute skill-defined commands
4. Create skill-defined output files
5. Self-evaluate using skill criteria
6. Write evaluation.json

ONLY use the skill specified above. Do NOT mix with other skills.

Make progress. You'll be called again.
"""
    else:
        # Subsequent iterations - improve based on filesystem state
        done_signal = "ITERATION_COMPLETE" if mode == MODE_INFINITE else "DONE"
        user_message = f"""## Iteration {iteration}

TASK: {topic}

**CRITICAL**: Use ONLY `{skill_path}` - do NOT use other skills!

Check workspace/ for your previous work and continue.

Workflow:
1. Read {skill_path} for commands and evaluation criteria
2. List workspace/ to see what exists
3. Read your evaluation.json if it exists
4. Focus on lowest-scoring dimensions
5. Execute skill commands to gather more content
6. Update your outputs
7. Re-evaluate and update evaluation.json

{"Never say DONE - infinite mode runs until user stops." if mode == MODE_INFINITE else "When score >= threshold: output DONE: [summary]. Score: X/100"}
"""

    # Retry logic for transient API errors (rate limits, 500s)
    import time
    max_retries = 5
    base_delay = 2  # seconds

    for attempt in range(max_retries):
        try:
            print(f"  Starting agent invoke...{f' (retry {attempt})' if attempt > 0 else ''}")
            # Stateless invoke - NO config/thread_id (Ralph pattern)
            # Each iteration starts fresh, filesystem is the only memory
            result = agent.invoke({"messages": [("user", user_message)]})

            # Debug: show all messages
            print(f"  Agent returned {len(result.get('messages', []))} messages")
            for i, msg in enumerate(result.get("messages", [])):
                msg_preview = str(msg.content)[:100] if msg.content else "[tool call/empty]"
                print(f"    [{i}] {msg.type}: {msg_preview}...")

            # Parse result for completion signals
            last_message = result["messages"][-1].content if result.get("messages") else ""

            if "DONE:" in last_message:
                # Verify report exists before accepting DONE
                if is_output_complete():
                    return "DONE"
                else:
                    print("  [!] Agent said DONE but report incomplete - continuing...")
                    return "CONTINUE"
            elif "ITERATION_COMPLETE:" in last_message:
                return "ITERATION_COMPLETE"
            elif "RESEARCH_COMPLETE:" in last_message or "WRITING_COMPLETE:" in last_message:
                return "ITERATION_COMPLETE"
            elif "ANALYSIS_COMPLETE:" in last_message:
                return "ITERATION_COMPLETE"

            return "CONTINUE"

        except Exception as e:
            error_str = str(e).lower()
            # Check if this is a transient error worth retrying
            is_transient = any(x in error_str for x in [
                "500", "502", "503", "504",  # Server errors
                "429", "rate limit",          # Rate limiting
                "timeout", "timed out",       # Timeouts
                "connection", "network",      # Network issues
            ])

            if is_transient and attempt < max_retries - 1:
                delay = base_delay * (2 ** attempt)  # Exponential backoff: 2, 4, 8, 16, 32 seconds
                print(f"  [!] Transient error: {e}")
                print(f"  [!] Retrying in {delay}s... (attempt {attempt + 1}/{max_retries})")
                time.sleep(delay)
                continue
            else:
                # Non-transient error or max retries reached
                print(f"  Error in iteration: {e}")
                import traceback
                traceback.print_exc()
                return "ERROR"

    # Should not reach here, but just in case
    return "ERROR"


def run_ralph_loop(topic: str, mode: str = MODE_COMPLETION, max_iterations: int = None, use_subagents: bool = True, skill: str = "youtube-learner"):
    """Ralph loop using deep agents with fresh context each iteration.

    Args:
        topic: Topic to research and create report for
        mode: One of completion, infinite
        max_iterations: Maximum iterations (None for unlimited in infinite mode)
        use_subagents: Whether to use skill-based subagents (default True)
        skill: Skill to use (folder name in skills/). Default: youtube-learner

    Returns:
        True if completed successfully, False otherwise
    """
    global shutdown_requested
    shutdown_requested = False

    print("=" * 60)
    print(f"RALPH MODE: {mode.upper()} (Skill-Driven)")
    print("=" * 60)
    print(f"\nTopic: {topic}")
    print(f"Skill: {skill} (skills/{skill}/SKILL.md)")
    print("Output: workspace/report.md (comprehensive learning guide)")

    if mode == MODE_COMPLETION:
        if max_iterations and max_iterations > 1:
            print(f"Behavior: Stop when DONE: detected (max {max_iterations} iterations)")
        else:
            print("Behavior: Stop when DONE: detected")
    elif mode == MODE_INFINITE:
        print("Behavior: Run until Ctrl+C, improving each iteration")

    if os.environ.get("LANGCHAIN_API_KEY"):
        print(f"LangSmith: Enabled (project: {os.environ.get('LANGCHAIN_PROJECT', 'default')})")
        print(f"  View traces: https://smith.langchain.com/")
    else:
        print("LangSmith: Disabled")

    # Initialize workspace
    initialize_workspace(topic)

    print("\nStarting RALPH loop...\n")

    effective_max = max_iterations or (1 if mode == MODE_COMPLETION else 100)

    for iteration in range(1, effective_max + 1):
        if shutdown_requested:
            print("\n\nGraceful shutdown completed")
            return False

        print(f"\n{'=' * 60}")
        print(f"  RALPH ITERATION {iteration}")
        print(f"{'=' * 60}")

        # Clear file cache between iterations (token optimization)
        clear_file_cache()

        try:
            # Fresh agent each iteration (Ralph pattern)
            if use_subagents:
                agent = create_ralph_agent(mode)
            else:
                agent = create_simple_agent(mode)

            result = run_ralph_iteration(agent, topic, iteration, mode, skill)

            # Read LLM's self-evaluation from workspace (for display only)
            # The LLM is the judge - Python just displays what LLM wrote
            llm_eval = get_evaluation_from_workspace()
            if llm_eval:
                score = llm_eval.get("score", 0)
                print(f"\n  [LLM Self-Evaluation: {score}/100]")

                # Show dimension coverage if available
                dims = llm_eval.get("dimensions", {})
                if dims:
                    print("\n  Dimension Coverage (LLM-evaluated):")
                    for dim, dim_score in dims.items():
                        bar = "█" * (dim_score // 10) + "░" * (10 - dim_score // 10)
                        print(f"    {dim.upper():6} │ {bar} │ {dim_score:3}%")

                # Show blind spots
                blind_spots = llm_eval.get("blind_spots", [])
                if blind_spots:
                    print(f"\n  Blind Spots: {', '.join(blind_spots[:2])}")
            else:
                print("\n  [No evaluation.json yet - agent will self-evaluate]")

            # Determine if we should stop - LLM decides via "DONE" output
            # This is the RALPH pattern: agent is the judge
            should_stop = (result == "DONE")

            if should_stop:
                print("\n" + "=" * 60)
                print("  RALPH LOOP COMPLETE")
                print("=" * 60)
                # Display LLM's final evaluation
                final_eval = get_evaluation_from_workspace()
                if final_eval:
                    print(f"\nFinal Score (LLM self-eval): {final_eval.get('score', 'N/A')}/100")
                print(f"Completed in {iteration} iteration(s)")
                ws_path = get_active_workspace()
                report_path = f"workspace/{ws_path.name}/report.md" if ws_path else "workspace/report.md"
                print(f"\nView your report:")
                print(f"  cat {report_path}")
                return True

            if result == "ERROR":
                print("  Retrying in next iteration...")

            if mode == MODE_INFINITE and result != "ERROR":
                print(f"\n  Continuing to iteration {iteration + 1}...")

        except KeyboardInterrupt:
            print("\n\nRALPH loop interrupted by user")
            return False
        except Exception as e:
            print(f"\nError in iteration {iteration}: {e}")
            import traceback
            traceback.print_exc()
            if mode != MODE_INFINITE:
                return False
            print("Continuing to next iteration...\n")

    print(f"\nMax iterations ({effective_max}) reached")

    # Display LLM's final evaluation
    final_eval = get_evaluation_from_workspace()
    if final_eval:
        final_score = final_eval.get("score", 0)
        print(f"\nFinal Score (LLM self-eval): {final_score}/100")
        return final_score >= 60

    # If no evaluation, check if report exists
    return is_output_complete()


# =============================================================================
# Cleanup and Topic Management
# =============================================================================

def list_topics():
    """List all topic workspaces."""
    ws_manager = WorkspaceManager.get_instance()
    topics = ws_manager.list_topics()

    if not topics:
        print("No topics found. Run with a topic to create one.")
        return

    print("\n" + "=" * 60)
    print("  TOPIC WORKSPACES")
    print("=" * 60)

    for i, t in enumerate(topics, 1):
        created = t["created"].strftime("%Y-%m-%d %H:%M")
        # Check for report.md to show status
        report_path = t["path"] / "report.md"
        status = "✓" if report_path.exists() else "○"

        print(f"\n  {i}. {t['topic']}")
        print(f"     Folder: {t['folder']}")
        print(f"     Created: {created}  Status: {status}")

    print("\n" + "-" * 60)
    print("  Commands:")
    print("    --resume <folder|index>  Resume existing topic")
    print("    --clean <folder>         Delete specific topic")
    print("    --clean-all              Delete all topics")
    print()


def clean_topic(folder_name: str):
    """Clean a specific topic folder."""
    ws_manager = WorkspaceManager.get_instance()
    if ws_manager.clean_topic(folder_name):
        print(f"Cleaned topic: {folder_name}")
    else:
        print(f"Topic not found: {folder_name}")


def clean_all_topics():
    """Clean all topic workspaces."""
    ws_manager = WorkspaceManager.get_instance()
    count = ws_manager.clean_all()
    print(f"Cleaned {count} topic(s)")

    # Also clean output/ for backward compatibility
    if OUTPUT_DIR.exists():
        import shutil
        for f in OUTPUT_DIR.iterdir():
            if f.name != ".gitkeep":
                if f.is_dir():
                    shutil.rmtree(f)
                else:
                    f.unlink()
        print("Cleaned output/")


# =============================================================================
# CLI
# =============================================================================

def main():
    parser = argparse.ArgumentParser(
        description="RALPH Mode: YouTube to Learning Report Generator (Deep Agents)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Modes:
  completion   Stop when "DONE:" detected (default), use -i for max iterations
  infinite     Run until Ctrl+C, each iteration improves

Knowledge Dimensions:
  WHAT   - Definition, components, structure
  WHY    - Motivation, problems solved, benefits
  HOW    - Mechanisms, processes, algorithms
  WHEN   - Timeline, evolution, milestones
  WHO    - Key people, organizations
  WHERE  - Applications, use cases

Topic Management:
  --list                    List all topic workspaces
  --resume <folder|index>   Resume existing topic
  --clean <folder>          Delete specific topic
  --clean-all               Delete all topics

Examples:
  python -m src.main "Transformer architecture"           # New topic (completion mode)
  python -m src.main -i 10 "RAG"                          # Up to 10 iterations, auto-stop
  python -m src.main --mode infinite "LLM training"       # Run until satisfied
  python -m src.main --list                               # List all topics
  python -m src.main --resume 1                           # Resume most recent
  python -m src.main --resume transformer-arch_20260116   # Resume by folder name
        """
    )

    parser.add_argument("topic", nargs="?", help="Topic to research")
    parser.add_argument("--mode", "-m", choices=[MODE_COMPLETION, MODE_INFINITE],
                        default=MODE_COMPLETION, help="RALPH mode")
    parser.add_argument("--iterations", "-i", type=int, default=None, help="Max iterations")
    parser.add_argument("--list", "-l", action="store_true", help="List all topic workspaces")
    parser.add_argument("--resume", "-r", type=str, metavar="FOLDER", help="Resume existing topic (folder name or index)")
    parser.add_argument("--clean", "-c", type=str, nargs="?", const="__prompt__", metavar="FOLDER",
                        help="Clean specific topic folder (or prompt if no folder given)")
    parser.add_argument("--clean-all", action="store_true", help="Clean all topic workspaces")
    parser.add_argument("--no-subagents", action="store_true", help="Use simple agent without subagents")
    parser.add_argument("--skill", "-s", type=str, default=None,
                        help="Skill to use (folder name in skills/). If not specified, auto-selects based on topic")

    args = parser.parse_args()

    # Handle list command
    if args.list:
        list_topics()
        return

    # Handle clean-all command
    if args.clean_all:
        confirm = input("Delete ALL topic workspaces? [y/N]: ").strip().lower()
        if confirm == "y":
            clean_all_topics()
        else:
            print("Cancelled")
        return

    # Handle clean specific topic
    if args.clean:
        if args.clean == "__prompt__":
            # --clean without folder: show list and prompt
            list_topics()
            folder = input("Enter folder name to clean (or 'cancel'): ").strip()
            if folder and folder != "cancel":
                clean_topic(folder)
        else:
            clean_topic(args.clean)
        return

    # Handle resume
    ws_manager = WorkspaceManager.get_instance()
    if args.resume:
        resumed_path = ws_manager.resume_topic(args.resume)
        if not resumed_path:
            print(f"Topic not found: {args.resume}")
            print("Use --list to see available topics")
            sys.exit(1)
        print(f"Resuming topic: {ws_manager.get_active_topic()}")
        print(f"Workspace: {resumed_path.name}")
        # Use the topic from workspace
        args.topic = ws_manager.get_active_topic()

    if not args.topic:
        print("=" * 60)
        print("  RALPH MODE: YouTube to Learning Report Generator")
        print("  Powered by Deep Agents")
        print("=" * 60)
        print()
        print("Modes:")
        print("  1. completion - Auto-stop when done (use -i for max iterations)")
        print("  2. infinite   - Run until Ctrl+C, self-improving")
        print()
        print("Output: Comprehensive markdown report covering 6 dimensions")
        print("  WHAT | WHY | HOW | WHEN | WHO | WHERE")
        print()

        args.topic = input("Enter a topic to research: ").strip()
        if not args.topic:
            print("Error: Topic cannot be empty")
            sys.exit(1)

        mode_choice = input("Select mode [1/2] (default: 1): ").strip()
        if mode_choice == "2":
            args.mode = MODE_INFINITE
        else:
            # Completion mode - ask for max iterations
            iter_input = input("Max iterations (default: 1, or enter number): ").strip()
            if iter_input:
                args.iterations = int(iter_input)

    # Auto-select skill if not specified
    if args.skill is None:
        from .skills import auto_select_skill
        print("\nAuto-selecting skill based on topic...")
        args.skill = auto_select_skill(args.topic)
        print(f"  Selected: {args.skill}")

    success = run_ralph_loop(
        args.topic,
        args.mode,
        args.iterations,
        use_subagents=not args.no_subagents,
        skill=args.skill
    )
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
