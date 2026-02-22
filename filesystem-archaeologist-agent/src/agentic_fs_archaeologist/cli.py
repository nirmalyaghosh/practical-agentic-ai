"""
Command-line interface for the Filesystem Archaeologist Agent.

```
# fs-archaeologist analyze-growth
# fs-archaeologist analyze-growth --csv-file custom_monitor.csv
# fs-archaeologist scan --path {path-to-folder-to-scan}
```
"""

import asyncio
import time

import typer

from agentic_fs_archaeologist.app_logger import get_logger
from agentic_fs_archaeologist.agents import OrchestratorAgent
from agentic_fs_archaeologist.config import get_settings
from agentic_fs_archaeologist.hitl import ApprovalGate
from agentic_fs_archaeologist.memory import (
    MemoryRetrieval,
    MemoryStore,
)
from agentic_fs_archaeologist.models import (
    AgentState,
    MemoryEntry,
    UserDecision,
)
from agentic_fs_archaeologist.tools.filesystem import FileSystemTools


app = typer.Typer()
logger = get_logger(__name__)


def _echo_banner():
    """
    Helper function
    """
    typer.echo(f"\n{'='*60}")
    typer.echo("Filesystem Archaeologist Agent")
    typer.echo(f"{'='*60}\n")


def _echo_and_log(message: str):
    """
    Helper function
    """
    typer.echo(message)
    logger.info(message.replace("\n", ""))


@app.command()
def analyze_growth(
    csv_file: str = typer.Option("filesystem_monitor.csv",
                                 help="CSV to analyze"),
):
    """
    Analyze directory growth patterns from CSV snapshots.
    """
    result = FileSystemTools.check_directory_changes(csv_file=csv_file)
    if "error" in result:
        typer.echo(f"Error: {result['error']}", err=True)
        raise typer.Exit(1)

    num_directories_analysed = result["num_directories_analysed"]
    num_days = result["comparison_period"]["days_between"]
    significant_changes = result["significant_changes"]
    typer.echo(f"📊 Growth Analysis ({num_days} days)")
    typer.echo(f"Directories analyzed: {num_directories_analysed}")
    typer.echo(f"Significant changes: {significant_changes}\n")

    for change in result["changes"][:10]:  # Show top 10
        status = "📈" if change["is_increasing"] else "📉"
        typer.echo(f"{status} {change["directory"]}")
        typer.echo(f"   {change["growth_mb"]:+.2f}MB "
                   f"({change["growth_percent"]:+.1f}%)")
        typer.echo(f"   Current: {change["size_current_mb"]:.2f}MB\n")


@app.command()
def info():
    """
    Helper function used to show information about the agent.
    """
    _echo_banner()
    typer.echo("  fs-archaeologist scan <path>")
    typer.echo("\nExample:")
    typer.echo("  fs-archaeologist scan ~/Downloads")
    typer.echo("")


def main():
    app()


@app.command()
def monitor(
    path: str = typer.Option("~", help="Path to monitor"),
    csv_file: str = typer.Option("filesystem_monitor.csv",
                                 help="CSV file to save to"),
):
    """
    Monitor filesystem and save path tracking to CSV.
    """

    start_ts = time.time()
    logger.info("Starting 'monitor_filesystem' run")
    result = FileSystemTools.monitor_filesystem(path=path, csv_file=csv_file)
    if "error" in result:
        typer.echo(f"Error: {result['error']}", err=True)
        raise typer.Exit(1)
    n1, n2 = result["scanned_paths"], result["total_monitored"]
    message = f"Monitored {n1} new paths, total {n2} in {csv_file}"
    num_s = time.time() - start_ts
    num_m = num_s/60
    logger.info(f"Completed 'monitor_filesystem' run in {num_m:.2f} minutes")
    logger.info(message)
    typer.echo(message)


def _persist_decisions_to_memory(
        memory: MemoryRetrieval,
        decisions: list[UserDecision]) -> None:
    """
    Helper function used to persist user decisions to memory
    with detailed logging.
    """
    _echo_and_log("\nSaving decisions to memory...")

    for decision in decisions:
        # Extract pattern
        pattern = memory._extract_pattern(decision.path)

        # Log detailed information about what we're saving
        logger.info(f"Processing decision save: path={decision.path}, "
                    f"decision={decision.status.value}")
        logger.info(f"Extracted pattern: {pattern}")

        # Check if pattern already exists
        existing = memory.store.find_by_pattern(pattern)
        if existing:
            logger.info(f"Existing pattern found: "
                        f"approval_rate={existing.approval_rate:.2%}, "
                        f"approval_count={existing.approval_count}, "
                        f"rejection_count={existing.rejection_count}")
        else:
            logger.info("New pattern: will create initial memory entry")

        # Create memory entry
        entry = MemoryEntry(
            path_pattern=pattern,
            file_type=decision.classification.file_type,
            directory_type=decision.classification.directory_type,
            user_decision=decision.status,
            confidence=decision.classification.confidence,
        )

        # Log the entry structure
        entry_details = (f"path_pattern={entry.path_pattern}, "
                         f"file_type={entry.file_type}, "
                         f"directory_type={entry.directory_type}, "
                         f"user_decision={entry.user_decision.value}, "
                         f"confidence={entry.confidence.value}")
        logger.info(f"Saving MemoryEntry: {entry_details}")

        memory.store.save(entry)

        # Verify what was actually saved (read back from DB)
        refreshed = memory.store.find_by_pattern(pattern)
        if refreshed:
            final_details = (f"approval_count={refreshed.approval_count}, "
                             f"rejection_count={refreshed.rejection_count}, "
                             f"approval_rate={refreshed.approval_rate:.2%}")
            logger.info(f"After save - memory state: {final_details}")


@app.command()
def scan(
    path: str = typer.Option(None, help="Path to scan for cleanup "
                             "(optional for autonomous mode)"),
    model: str = typer.Option(None, help="OpenAI model to use"),
):
    """
    Scan a directory for cleanup opportunities.
    """

    # Check API key
    settings = get_settings()
    if not settings.openai_api_key:
        error_message = "OPENAI_API_KEY environment variable not set"
        typer.echo(f"Error: {error_message}", err=True)
        raise typer.Exit(1)

    # Run async scan
    asyncio.run(scan_async(path=path, model=model))


async def scan_async(path: str, model: str):
    """
    Async scan implementation.
    """

    _echo_banner()
    if path:
        _echo_and_log(f"Scanning: {path}\n")
    else:
        _echo_and_log("Scanning autonomously (no target path specified)\n")

    # Initialize memory
    store = MemoryStore()
    memory = MemoryRetrieval(store=store)

    # Initialize orchestrator
    orchestrator = OrchestratorAgent()

    # Create initial state
    context = {}
    if path is not None:
        context["target_path"] = path
    state = AgentState(context=context)

    # Execute workflow
    result = await orchestrator.execute(state)

    if not result.success:
        typer.echo(f"Error: {result.error}", err=True)
        return

    # Show reasoning
    _echo_and_log("Workflow completed!\n")
    for line in result.reasoning:
        _echo_and_log(line)

    # Get classifications
    all_classifications = result.data.get("classifications", []) \
        if result.data else []

    # Filter to only show cleanup opportunities
    # (DELETE or REVIEW recommendations)
    classifications = [
        c for c in all_classifications
        if hasattr(c, 'recommendation') and
        c.recommendation in ['delete', 'review']
    ]

    _echo_and_log(f"\nTotal items analyzed: {len(all_classifications)}")
    _echo_and_log(f"Cleanup opportunities found: {len(classifications)}")

    if not classifications:
        _echo_and_log("\nNo cleanup opportunities found.")
        return

    # HITL: Request approval
    approval_gate = ApprovalGate()
    decisions = approval_gate.request_approval(classifications)

    # Save decisions to memory
    _echo_and_log("\nSaving decisions to memory...")
    _persist_decisions_to_memory(memory=memory, decisions=decisions)

    _echo_and_log("Done! Decisions saved for future sessions.")
    _echo_and_log("\nNote: MVP stops here (no actual deletion)")


if __name__ == "__main__":
    main()
