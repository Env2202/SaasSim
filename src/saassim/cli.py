"""CLI entrypoint for SaasSim.

This module provides a comprehensive command-line interface for:
- Managing feature flag configurations
- Evaluating flags for users
- Viewing audit logs and replaying evaluations
- Managing segments and environments

Example usage:

    # Initialize a new project
    saassim init

    # Load and show configuration
    saassim config load config.json
    saassim config show

    # List and manage flags
    saassim flag list
    saassim flag get my-feature
    saassim flag set my-feature --enabled

    # Evaluate a flag
    saassim eval my-feature --user-id user123 --attr country:US

    # View audit logs
    saassim audit log --flag my-feature

    # Replay evaluations
    saassim replay --flag my-feature
"""

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import click
import yaml
from rich.console import Console
from rich.panel import Panel
from rich.syntax import Syntax
from rich.table import Table

from saassim import __version__
from saassim.audit import AuditLogger, AuditReplay, ConfigChangeEvent, EvaluationEvent
from saassim.engine import FeatureFlagClient
from saassim.models import (
    Flag,
    FlagConfig,
    Operator,
    Segment,
    SegmentRule,
    Variation,
)

console = Console()

# Global state for config file path
CONFIG_FILE = Path("saassim.json")
LOGS_DIR = Path("logs")


def get_config_path() -> Path:
    """Get the configuration file path."""
    return CONFIG_FILE


def set_config_path(path: str) -> None:
    """Set the configuration file path."""
    global CONFIG_FILE
    CONFIG_FILE = Path(path)


def load_config() -> FlagConfig | None:
    """Load configuration from file."""
    config_path = get_config_path()
    if not config_path.exists():
        return None

    content = config_path.read_text()
    if config_path.suffix in (".yaml", ".yml"):
        data = yaml.safe_load(content)
        return FlagConfig.model_validate(data)
    else:
        return FlagConfig.model_validate_json(content)


def save_config(config: FlagConfig) -> None:
    """Save configuration to file."""
    config_path = get_config_path()
    if config_path.suffix in (".yaml", ".yml"):
        content = yaml.dump(
            config.model_dump(exclude_none=True),
            default_flow_style=False,
            sort_keys=False,
        )
    else:
        content = config.model_dump_json(exclude_none=True, indent=2)
    config_path.write_text(content)


def get_client(audit: bool = False) -> FeatureFlagClient | None:
    """Get a feature flag client."""
    config = load_config()
    if config is None:
        console.print("[red]No configuration loaded. Use 'config load' first.[/red]")
        return None

    logs_dir = get_config_path().parent / "logs" if audit else None
    return FeatureFlagClient(config, logs_dir=logs_dir)


def parse_user_attrs(
    ctx: click.Context, param: click.Parameter, value: tuple[str, ...]
) -> dict[str, Any]:
    """Parse user attributes from command line."""
    user: dict[str, Any] = {}
    for item in value:
        if ":" in item:
            key, val = item.split(":", 1)
            # Try to parse as JSON for complex values
            try:
                user[key] = json.loads(val)
            except json.JSONDecodeError:
                # Check for boolean
                if val.lower() == "true":
                    user[key] = True
                elif val.lower() == "false":
                    user[key] = False
                else:
                    # Try to parse as number
                    try:
                        if "." in val:
                            user[key] = float(val)
                        else:
                            user[key] = int(val)
                    except ValueError:
                        user[key] = val
    return user


# Main CLI group
@click.group()
@click.version_option(version=__version__, prog_name="saassim")
@click.option("-c", "--config", "config_path", help="Configuration file path")
def main(config_path: str | None) -> None:
    """SaasSim - Offline SaaS simulator for feature-flag service.

    Simulate feature flag services locally without external dependencies.

    \b
    Examples:
        saassim init                          Initialize a new project
        saassim config load config.json       Load configuration
        saassim flag list                     List all flags
        saassim eval my-flag --user-id 123    Evaluate a flag
        saassim audit log                     View audit logs
    """
    if config_path:
        set_config_path(config_path)


# Init command
@main.command()
@click.option("--name", default="saassim", help="Project name")
@click.option(
    "--format", "fmt", type=click.Choice(["json", "yaml"]), default="json", help="Config format"
)
def init(name: str, fmt: str) -> None:
    """Initialize a new SaasSim project.

    Creates a default configuration file and logs directory.
    """
    config_path = Path(f"saassim.{fmt}")

    if config_path.exists():
        console.print(f"[yellow]Configuration file already exists: {config_path}[/yellow]")
        if not click.confirm("Overwrite?"):
            return

    # Create default configuration
    config = FlagConfig(
        project=name,
        flags={
            "example-boolean": Flag(
                key="example-boolean",
                name="Example Boolean Flag",
                description="An example boolean feature flag",
                enabled=True,
                default_variation=True,
                tags=["example"],
            ),
            "example-string": Flag(
                key="example-string",
                name="Example String Flag",
                description="An example multivariate flag",
                enabled=True,
                variations=[
                    Variation(value="blue", weight=50),
                    Variation(value="green", weight=50),
                ],
                default_variation="blue",
                tags=["example"],
            ),
        },
        segments={
            "beta-users": Segment(
                key="beta-users",
                name="Beta Users",
                description="Users enrolled in beta testing",
                rules=[SegmentRule(attribute="beta", operator=Operator.IS_TRUE)],
            ),
        },
    )

    # Save configuration
    if fmt == "yaml":
        content = yaml.dump(
            config.model_dump(exclude_none=True),
            default_flow_style=False,
            sort_keys=False,
        )
    else:
        content = config.model_dump_json(exclude_none=True, indent=2)

    config_path.write_text(content)

    # Create logs directory
    LOGS_DIR.mkdir(exist_ok=True)

    console.print(f"[green]✓[/green] Created configuration: {config_path}")
    console.print(f"[green]✓[/green] Created logs directory: {LOGS_DIR}/")
    console.print()
    console.print("[bold]Next steps:[/bold]")
    console.print(f"  1. Edit {config_path} to add your flags")
    console.print("  2. Run [cyan]saassim flag list[/cyan] to see your flags")
    console.print("  3. Run [cyan]saassim eval example-boolean --user-id test[/cyan] to evaluate")


# Config command group
@main.group()
def config() -> None:
    """Manage configuration.

    \b
    Commands:
        load       Load configuration from file
        save       Save current configuration
        show       Show current configuration
        validate   Validate configuration file
    """
    pass


@config.command("load")
@click.argument("path", type=click.Path(exists=True))
def config_load(path: str) -> None:
    """Load configuration from a file.

    Sets the loaded file as the active configuration.
    """
    set_config_path(path)
    config_file = Path(path)

    try:
        content = config_file.read_text()
        if config_file.suffix in (".yaml", ".yml"):
            data = yaml.safe_load(content)
            config_obj = FlagConfig.model_validate(data)
        else:
            config_obj = FlagConfig.model_validate_json(content)

        console.print(f"[green]✓[/green] Loaded configuration from {path}")
        console.print(f"  Project: {config_obj.project}")
        console.print(f"  Flags: {len(config_obj.flags)}")
        console.print(f"  Segments: {len(config_obj.segments)}")
        console.print(f"  Environments: {len(config_obj.environments)}")

    except Exception as e:
        console.print(f"[red]Error loading configuration: {e}[/red]")
        sys.exit(1)


@config.command("save")
@click.option("-o", "--output", help="Output file path")
def config_save(output: str | None) -> None:
    """Save current configuration to a file."""
    config_obj = load_config()
    if config_obj is None:
        console.print("[red]No configuration loaded.[/red]")
        sys.exit(1)

    if output:
        set_config_path(output)

    save_config(config_obj)
    console.print(f"[green]✓[/green] Saved configuration to {get_config_path()}")


@config.command("show")
@click.option("--format", "fmt", type=click.Choice(["json", "yaml", "table"]), default="table")
def config_show(fmt: str) -> None:
    """Show current configuration."""
    config_obj = load_config()
    if config_obj is None:
        console.print("[red]No configuration loaded.[/red]")
        sys.exit(1)

    if fmt == "table":
        # Show summary table
        table = Table(title=f"Configuration: {config_obj.project}")
        table.add_column("Type", style="cyan")
        table.add_column("Count", justify="right")
        table.add_row("Flags", str(len(config_obj.flags)))
        table.add_row("Segments", str(len(config_obj.segments)))
        table.add_row("Environments", str(len(config_obj.environments)))
        console.print(table)

        # Show flags
        if config_obj.flags:
            console.print()
            flag_table = Table(title="Flags")
            flag_table.add_column("Key", style="green")
            flag_table.add_column("Name")
            flag_table.add_column("Enabled", justify="center")
            flag_table.add_column("Type")
            for key, flag in config_obj.flags.items():
                enabled = "[green]✓[/green]" if flag.enabled else "[red]✗[/red]"
                var_type = "boolean" if not flag.variations else "multivariate"
                flag_table.add_row(key, flag.name or key, enabled, var_type)
            console.print(flag_table)

        # Show segments
        if config_obj.segments:
            console.print()
            seg_table = Table(title="Segments")
            seg_table.add_column("Key", style="green")
            seg_table.add_column("Name")
            seg_table.add_column("Rules", justify="right")
            for key, seg in config_obj.segments.items():
                seg_table.add_row(key, seg.name or key, str(len(seg.rules)))
            console.print(seg_table)

    elif fmt == "json":
        console.print_json(config_obj.model_dump_json(exclude_none=True, indent=2))
    else:
        console.print(
            Syntax(
                yaml.dump(config_obj.model_dump(exclude_none=True), default_flow_style=False),
                "yaml",
                theme="monokai",
            )
        )


@config.command("validate")
@click.argument("path", type=click.Path(exists=True), required=False)
def config_validate(path: str | None) -> None:
    """Validate a configuration file."""
    config_path = Path(path) if path else get_config_path()

    if not config_path.exists():
        console.print(f"[red]Configuration file not found: {config_path}[/red]")
        sys.exit(1)

    try:
        content = config_path.read_text()
        if config_path.suffix in (".yaml", ".yml"):
            data = yaml.safe_load(content)
            FlagConfig.model_validate(data)
        else:
            FlagConfig.model_validate_json(content)

        console.print(f"[green]✓[/green] Configuration is valid: {config_path}")

    except Exception as e:
        console.print(f"[red]✗[/red] Validation failed: {e}")
        sys.exit(1)


# Flag command group
@main.group()
def flag() -> None:
    """Manage feature flags.

    \b
    Commands:
        list       List all flags
        get        Get flag details
        set        Set flag properties
        enable     Enable a flag
        disable    Disable a flag
        create     Create a new flag
        delete     Delete a flag
    """
    pass


@flag.command("list")
@click.option("--enabled/--disabled", "enabled_only", default=None, help="Filter by state")
@click.option("--tag", help="Filter by tag")
def flag_list(enabled_only: bool | None, tag: str | None) -> None:
    """List all feature flags."""
    config_obj = load_config()
    if config_obj is None:
        console.print("[red]No configuration loaded.[/red]")
        sys.exit(1)

    flags = list(config_obj.flags.values())

    # Apply filters
    if enabled_only is not None:
        flags = [f for f in flags if f.enabled == enabled_only]
    if tag:
        flags = [f for f in flags if tag in (f.tags or [])]

    if not flags:
        console.print("[yellow]No flags found.[/yellow]")
        return

    table = Table(title="Feature Flags")
    table.add_column("Key", style="green")
    table.add_column("Name")
    table.add_column("Enabled", justify="center")
    table.add_column("Default")
    table.add_column("Tags")

    for f in sorted(flags, key=lambda x: x.key):
        enabled = "[green]✓[/green]" if f.enabled else "[red]✗[/red]"
        default = str(f.default_variation) if f.default_variation is not None else "-"
        tags = ", ".join(f.tags or [])
        table.add_row(f.key, f.name or "", enabled, default, tags)

    console.print(table)


@flag.command("get")
@click.argument("key")
def flag_get(key: str) -> None:
    """Get details for a specific flag."""
    config_obj = load_config()
    if config_obj is None:
        console.print("[red]No configuration loaded.[/red]")
        sys.exit(1)

    flag_obj = config_obj.flags.get(key)
    if flag_obj is None:
        console.print(f"[red]Flag not found: {key}[/red]")
        sys.exit(1)

    # Show flag details
    console.print(Panel(f"[bold]{flag_obj.name or key}[/bold]", subtitle=key))

    details = Table(show_header=False, box=None)
    details.add_column("Property", style="cyan")
    details.add_column("Value")

    details.add_row("Key", flag_obj.key)
    details.add_row("Description", flag_obj.description or "-")
    details.add_row("Enabled", "[green]Yes[/green]" if flag_obj.enabled else "[red]No[/red]")
    details.add_row("Default Variation", str(flag_obj.default_variation))

    if flag_obj.tags:
        details.add_row("Tags", ", ".join(flag_obj.tags))

    console.print(details)

    # Show variations
    if flag_obj.variations:
        console.print()
        var_table = Table(title="Variations")
        var_table.add_column("Value")
        var_table.add_column("Weight", justify="right")
        for v in flag_obj.variations:
            var_table.add_row(str(v.value), f"{v.weight}%")
        console.print(var_table)

    # Show rules
    if flag_obj.rules:
        console.print()
        rule_table = Table(title="Targeting Rules")
        rule_table.add_column("Name", style="green")
        rule_table.add_column("Conditions")
        rule_table.add_column("Variation")
        rule_table.add_column("Enabled", justify="center")

        for r in flag_obj.rules:
            conditions = []
            if r.conditions:
                for c in r.conditions:
                    conditions.append(f"{c.attribute} {c.operator.value} {c.value}")
            elif r.segment:
                conditions.append(f"segment: {r.segment}")

            enabled = "[green]✓[/green]" if r.enabled else "[red]✗[/red]"
            rule_table.add_row(
                r.name or "-", ", ".join(conditions) or "-", str(r.variation), enabled
            )

        console.print(rule_table)

    # Show rollout
    if flag_obj.rollout:
        console.print()
        rollout_table = Table(title="Rollout Strategy")
        rollout_table.add_column("Property", style="cyan")
        rollout_table.add_column("Value")
        rollout_table.add_row("Percentage", f"{flag_obj.rollout.percentage}%")
        rollout_table.add_row("Bucket By", flag_obj.rollout.bucket_by)
        if flag_obj.rollout.seed:
            rollout_table.add_row("Seed", str(flag_obj.rollout.seed))
        console.print(rollout_table)


@flag.command("set")
@click.argument("key")
@click.option("--name", help="Flag name")
@click.option("--description", help="Flag description")
@click.option("--default", "default_value", help="Default variation value")
@click.option("--tag", "tags", multiple=True, help="Tags (can be used multiple times)")
def flag_set(
    key: str,
    name: str | None,
    description: str | None,
    default_value: str | None,
    tags: tuple[str, ...],
) -> None:
    """Set flag properties."""
    config_obj = load_config()
    if config_obj is None:
        console.print("[red]No configuration loaded.[/red]")
        sys.exit(1)

    flag_obj = config_obj.flags.get(key)
    if flag_obj is None:
        console.print(f"[red]Flag not found: {key}[/red]")
        sys.exit(1)

    if name:
        flag_obj.name = name
    if description is not None:
        flag_obj.description = description
    if default_value is not None:
        # Try to parse as JSON for complex values
        try:
            flag_obj.default_variation = json.loads(default_value)
        except json.JSONDecodeError:
            if default_value.lower() == "true":
                flag_obj.default_variation = True
            elif default_value.lower() == "false":
                flag_obj.default_variation = False
            else:
                flag_obj.default_variation = default_value
    if tags:
        flag_obj.tags = list(tags)

    save_config(config_obj)
    console.print(f"[green]✓[/green] Updated flag: {key}")


@flag.command("enable")
@click.argument("key")
def flag_enable(key: str) -> None:
    """Enable a feature flag."""
    config_obj = load_config()
    if config_obj is None:
        console.print("[red]No configuration loaded.[/red]")
        sys.exit(1)

    flag_obj = config_obj.flags.get(key)
    if flag_obj is None:
        console.print(f"[red]Flag not found: {key}[/red]")
        sys.exit(1)

    flag_obj.enabled = True
    save_config(config_obj)
    console.print(f"[green]✓[/green] Enabled flag: {key}")


@flag.command("disable")
@click.argument("key")
def flag_disable(key: str) -> None:
    """Disable a feature flag."""
    config_obj = load_config()
    if config_obj is None:
        console.print("[red]No configuration loaded.[/red]")
        sys.exit(1)

    flag_obj = config_obj.flags.get(key)
    if flag_obj is None:
        console.print(f"[red]Flag not found: {key}[/red]")
        sys.exit(1)

    flag_obj.enabled = False
    save_config(config_obj)
    console.print(f"[green]✓[/green] Disabled flag: {key}")


@flag.command("create")
@click.argument("key")
@click.option("--name", help="Flag name")
@click.option("--description", help="Flag description")
@click.option(
    "--type",
    "flag_type",
    type=click.Choice(["boolean", "string", "number", "json"]),
    default="boolean",
)
@click.option("--default", "default_value", help="Default variation value")
@click.option("--tag", "tags", multiple=True, help="Tags")
def flag_create(
    key: str,
    name: str | None,
    description: str | None,
    flag_type: str,
    default_value: str | None,
    tags: tuple[str, ...],
) -> None:
    """Create a new feature flag."""
    config_obj = load_config()
    if config_obj is None:
        console.print("[red]No configuration loaded. Use 'saassim init' first.[/red]")
        sys.exit(1)

    if key in config_obj.flags:
        console.print(f"[red]Flag already exists: {key}[/red]")
        sys.exit(1)

    default: Any
    # Parse default value based on type
    if default_value is None:
        if flag_type == "boolean":
            default = False
        elif flag_type == "string":
            default = ""
        elif flag_type == "number":
            default = 0
        else:
            default = {}
    else:
        try:
            default = json.loads(default_value)
        except json.JSONDecodeError:
            if default_value.lower() == "true":
                default = True
            elif default_value.lower() == "false":
                default = False
            else:
                try:
                    default = float(default_value) if "." in default_value else int(default_value)
                except ValueError:
                    default = default_value

    flag_obj = Flag(
        key=key,
        name=name or key,
        description=description,
        enabled=True,
        default_variation=default,
        tags=list(tags) if tags else [],
    )

    config_obj.flags[key] = flag_obj
    save_config(config_obj)
    console.print(f"[green]✓[/green] Created flag: {key}")


@flag.command("delete")
@click.argument("key")
@click.option("--force", is_flag=True, help="Force deletion without confirmation")
def flag_delete(key: str, force: bool) -> None:
    """Delete a feature flag."""
    config_obj = load_config()
    if config_obj is None:
        console.print("[red]No configuration loaded.[/red]")
        sys.exit(1)

    if key not in config_obj.flags:
        console.print(f"[red]Flag not found: {key}[/red]")
        sys.exit(1)

    if not force:
        if not click.confirm(f"Delete flag '{key}'?"):
            console.print("[yellow]Cancelled.[/yellow]")
            return

    del config_obj.flags[key]
    save_config(config_obj)
    console.print(f"[green]✓[/green] Deleted flag: {key}")


# Eval command
@main.command("eval")
@click.argument("flag_key")
@click.option("--user-id", required=True, help="User ID for evaluation")
@click.option(
    "--attr", "attrs", multiple=True, callback=parse_user_attrs, help="User attributes (key:value)"
)
@click.option("--default", "default_value", help="Default value if flag not found")
@click.option("--audit/--no-audit", default=False, help="Log evaluation to audit log")
@click.option("--json", "json_output", is_flag=True, help="Output as JSON")
def eval_flag(
    flag_key: str,
    user_id: str,
    attrs: dict[str, Any],
    default_value: str | None,
    audit: bool,
    json_output: bool,
) -> None:
    """Evaluate a feature flag for a user.

    \b
    Examples:
        saassim eval my-flag --user-id user123
        saassim eval my-flag --user-id user123 --attr country:US --attr beta:true
        saassim eval my-flag --user-id user123 --default false --audit
    """
    client = get_client(audit=audit)
    if client is None:
        sys.exit(1)

    # Build user context
    user = {"user_id": user_id, **attrs}

    # Parse default value
    default = None
    if default_value:
        try:
            default = json.loads(default_value)
        except json.JSONDecodeError:
            if default_value.lower() == "true":
                default = True
            elif default_value.lower() == "false":
                default = False
            else:
                default = default_value

    # Evaluate
    result = client.evaluate(flag_key, user, default)

    if json_output:
        output = {
            "flag_key": flag_key,
            "user_id": user_id,
            "value": result.value,
            "reason": result.reason.value,
            "matched_rule": result.matched_rule.model_dump() if result.matched_rule else None,
            "matched_segment": result.matched_segment.model_dump()
            if result.matched_segment
            else None,
        }
        console.print_json(json.dumps(output, indent=2))
    else:
        # Show result
        console.print()
        console.print(
            Panel(
                f"[bold]{result.value!r}[/bold]",
                title=f"Result: {flag_key}",
                subtitle=f"Reason: {result.reason.value}",
            )
        )

        # Show details
        if result.matched_rule:
            console.print(f"\n[cyan]Matched Rule:[/cyan] {result.matched_rule.rule_name}")
            if result.matched_rule.conditions_matched:
                console.print(f"  Conditions: {', '.join(result.matched_rule.conditions_matched)}")

        if result.matched_segment:
            console.print(f"\n[cyan]Matched Segment:[/cyan] {result.matched_segment.segment_name}")

        if result.match_detail and result.match_detail.rollout_percentage is not None:
            console.print(f"\n[cyan]Rollout:[/cyan] {result.match_detail.rollout_percentage}%")
            if result.match_detail.bucket_value is not None:
                console.print(f"  Bucket value: {result.match_detail.bucket_value:.2f}")

        if audit and client.audit_logger:
            console.print(f"\n[dim]Logged to: {client.audit_logger.logs_dir}[/dim]")


# Audit command group
@main.group()
def audit() -> None:
    """View and manage audit logs.

    \b
    Commands:
        log       View audit log entries
        summary   Show evaluation summary
        clear     Clear audit logs
    """
    pass


@audit.command("log")
@click.option("--flag", "flag_key", help="Filter by flag key")
@click.option(
    "--type",
    "event_type",
    type=click.Choice(["evaluation", "config_save", "config_load", "config_rollback"]),
    help="Filter by event type",
)
@click.option("--limit", default=20, help="Maximum number of entries to show")
@click.option("--since", help="Show events since (e.g., '1h', '1d', '2024-01-01')")
@click.option("--json", "json_output", is_flag=True, help="Output as JSON")
def audit_log(
    flag_key: str | None, event_type: str | None, limit: int, since: str | None, json_output: bool
) -> None:
    """View audit log entries."""
    config_obj = load_config()
    if config_obj is None:
        console.print("[red]No configuration loaded.[/red]")
        sys.exit(1)

    logger = AuditLogger(get_config_path().parent / "logs", project=config_obj.project)

    if logger.get_event_count() == 0:
        console.print("[yellow]No audit logs found.[/yellow]")
        return

    # Parse since time
    start_time = None
    if since:
        if since.endswith("h"):
            start_time = datetime.now(timezone.utc) - timedelta(hours=int(since[:-1]))
        elif since.endswith("d"):
            start_time = datetime.now(timezone.utc) - timedelta(days=int(since[:-1]))
        else:
            try:
                start_time = datetime.fromisoformat(since).replace(tzinfo=timezone.utc)
            except ValueError:
                console.print(f"[red]Invalid time format: {since}[/red]")
                sys.exit(1)

    # Get events
    event_types = [event_type] if event_type else None
    flag_keys = [flag_key] if flag_key else None

    events = logger.read_events(
        start_time=start_time,
        event_types=event_types,
        flag_keys=flag_keys,
        limit=limit,
    )

    if not events:
        console.print("[yellow]No matching events found.[/yellow]")
        return

    if json_output:
        output = [e.model_dump() for e in events]
        console.print_json(json.dumps(output, indent=2, default=str))
    else:
        table = Table(title="Audit Log")
        table.add_column("Time", style="dim")
        table.add_column("Type", style="cyan")
        table.add_column("Details")

        for event in events:
            time_str = (
                event.timestamp.split("T")[1][:8] if "T" in event.timestamp else event.timestamp
            )

            if isinstance(event, EvaluationEvent):
                details = f"[green]{event.flag_key}[/green] = {event.result_value!r} " \
                    f"({event.result_reason})"
            elif isinstance(event, ConfigChangeEvent):
                details = f"v{event.version_to} - {', '.join(event.changes[:3])}"
                if len(event.changes) > 3:
                    details += "..."
            else:
                details = str(event.event_type)

            table.add_row(time_str, event.event_type.value, details)

        console.print(table)
        console.print(f"\n[dim]Showing {len(events)} of {logger.get_event_count()} events[/dim]")


@audit.command("summary")
@click.option("--flag", "flag_key", help="Filter by flag key")
@click.option("--since", help="Show events since (e.g., '1h', '1d')")
def audit_summary(flag_key: str | None, since: str | None) -> None:
    """Show evaluation summary statistics."""
    config_obj = load_config()
    if config_obj is None:
        console.print("[red]No configuration loaded.[/red]")
        sys.exit(1)

    logger = AuditLogger(get_config_path().parent / "logs", project=config_obj.project)
    replay = AuditReplay(logger)

    # Parse since time
    start_time = None
    if since:
        if since.endswith("h"):
            start_time = datetime.now(timezone.utc) - timedelta(hours=int(since[:-1]))
        elif since.endswith("d"):
            start_time = datetime.now(timezone.utc) - timedelta(days=int(since[:-1]))

    summary = replay.get_evaluation_summary(flag_key=flag_key, start_time=start_time)

    console.print(
        Panel(
            f"[bold]{summary['total_evaluations']}[/bold] evaluations", title="Evaluation Summary"
        )
    )

    if summary["flags"]:
        for flag, stats in summary["flags"].items():
            console.print(f"\n[cyan]{flag}[/cyan]: {stats['count']} evaluations")

            # Show reason breakdown
            for reason, count in stats["reasons"].items():
                console.print(f"  {reason}: {count}")

            # Show value breakdown
            console.print("  Values:")
            for value, count in stats["values"].items():
                console.print(f"    {value}: {count}")


@audit.command("clear")
@click.option("--force", is_flag=True, help="Force clear without confirmation")
def audit_clear(force: bool) -> None:
    """Clear all audit logs."""
    config_obj = load_config()
    if config_obj is None:
        console.print("[red]No configuration loaded.[/red]")
        sys.exit(1)

    logger = AuditLogger(get_config_path().parent / "logs", project=config_obj.project)
    count = logger.get_event_count()

    if count == 0:
        console.print("[yellow]No audit logs to clear.[/yellow]")
        return

    if not force:
        console.print(f"[yellow]This will delete {count} audit log entries.[/yellow]")
        if not click.confirm("Continue?"):
            console.print("[yellow]Cancelled.[/yellow]")
            return

    logger.clear_logs()
    console.print(f"[green]✓[/green] Cleared {count} audit log entries")


# Replay command
@main.command("replay")
@click.option("--flag", "flag_key", help="Replay evaluations for a specific flag")
@click.option("--limit", default=10, help="Maximum number of evaluations to replay")
@click.option("--verify", is_flag=True, help="Verify replay integrity")
def replay_cmd(flag_key: str | None, limit: int, verify: bool) -> None:
    """Replay historical evaluations.

    Re-evaluates historical flag evaluations from the audit log
    to verify configuration changes don't break existing behavior.
    """
    config_obj = load_config()
    if config_obj is None:
        console.print("[red]No configuration loaded.[/red]")
        sys.exit(1)

    logger = AuditLogger(get_config_path().parent / "logs", project=config_obj.project)

    if logger.get_event_count() == 0:
        console.print("[yellow]No audit logs found.[/yellow]")
        return

    replay = AuditReplay(logger)

    if verify:
        # Verify integrity
        console.print("[cyan]Verifying replay integrity...[/cyan]")
        result = replay.verify_replay_integrity(config_obj)

        console.print()
        console.print(
            Panel(
                f"[bold]{result['matches']}/{result['total_evaluations']}[/bold] evaluations match",
                title="Integrity Check",
                subtitle="green" if result["mismatches"] == 0 else "red",
            )
        )

        if result["mismatches"] > 0:
            console.print("\n[red]Mismatches found:[/red]")
            for detail in result["mismatch_details"]:
                console.print(f"  [yellow]{detail['flag_key']}[/yellow] at {detail['timestamp']}")
                for diff in detail["differences"]:
                    console.print(f"    {diff}")

    else:
        # Replay specific evaluations
        if flag_key:
            results = replay.replay_flag_evaluations(flag_key, config_obj, limit=limit)
        else:
            results = replay.replay_all_evaluations(config_obj, limit=limit)

        if not results:
            console.print("[yellow]No evaluations found to replay.[/yellow]")
            return

        table = Table(title="Replay Results")
        table.add_column("Flag", style="green")
        table.add_column("Original", justify="center")
        table.add_column("Replayed", justify="center")
        table.add_column("Match", justify="center")

        matches = 0
        for r in results:
            match_str = "[green]✓[/green]" if r.matches else "[red]✗[/red]"
            if r.matches:
                matches += 1
            table.add_row(
                r.original_event.flag_key, str(r.original_value), str(r.replayed_value), match_str
            )

        console.print(table)
        console.print(f"\n[bold]{matches}/{len(results)}[/bold] evaluations match")


# Segment command group
@main.group()
def segment() -> None:
    """Manage user segments.

    \b
    Commands:
        list       List all segments
        get        Get segment details
        create     Create a new segment
        delete     Delete a segment
    """
    pass


@segment.command("list")
def segment_list() -> None:
    """List all segments."""
    config_obj = load_config()
    if config_obj is None:
        console.print("[red]No configuration loaded.[/red]")
        sys.exit(1)

    if not config_obj.segments:
        console.print("[yellow]No segments found.[/yellow]")
        return

    table = Table(title="Segments")
    table.add_column("Key", style="green")
    table.add_column("Name")
    table.add_column("Rules", justify="right")
    table.add_column("Match", justify="center")

    for key, seg in config_obj.segments.items():
        match_type = "ALL" if seg.match_all else "ANY"
        table.add_row(key, seg.name or key, str(len(seg.rules)), match_type)

    console.print(table)


@segment.command("get")
@click.argument("key")
def segment_get(key: str) -> None:
    """Get segment details."""
    config_obj = load_config()
    if config_obj is None:
        console.print("[red]No configuration loaded.[/red]")
        sys.exit(1)

    seg = config_obj.segments.get(key)
    if seg is None:
        console.print(f"[red]Segment not found: {key}[/red]")
        sys.exit(1)

    console.print(Panel(f"[bold]{seg.name or key}[/bold]", subtitle=key))

    details = Table(show_header=False, box=None)
    details.add_column("Property", style="cyan")
    details.add_column("Value")

    details.add_row("Key", seg.key)
    details.add_row("Description", seg.description or "-")
    details.add_row("Match Type", "All rules" if seg.match_all else "Any rule")

    console.print(details)

    if seg.rules:
        console.print()
        rule_table = Table(title="Rules")
        rule_table.add_column("#", justify="right")
        rule_table.add_column("Attribute")
        rule_table.add_column("Operator")
        rule_table.add_column("Value")
        rule_table.add_column("Negate", justify="center")

        for i, r in enumerate(seg.rules, 1):
            neg = "[yellow]✓[/yellow]" if r.negate else ""
            rule_table.add_row(str(i), r.attribute, r.operator.value, str(r.value), neg)

        console.print(rule_table)


@segment.command("check")
@click.argument("segment_key")
@click.option("--user-id", required=True, help="User ID")
@click.option("--attr", "attrs", multiple=True, callback=parse_user_attrs, help="User attributes")
def segment_check(segment_key: str, user_id: str, attrs: dict[str, Any]) -> None:
    """Check if a user is in a segment."""
    client = get_client()
    if client is None:
        sys.exit(1)

    user = {"user_id": user_id, **attrs}
    result = client.is_user_in_segment(segment_key, user)

    if result:
        console.print(
            f"[green]✓[/green] User [cyan]{user_id}[/cyan] is in segment [cyan]{segment_key}[/cyan]"
        )
    else:
        console.print(
            f"[red]✗[/red] User [cyan]{user_id}[/cyan] is NOT in segment [cyan]{segment_key}[/cyan]"
        )


# Environment command group
@main.group()
def env() -> None:
    """Manage environments.

    \b
    Commands:
        list       List all environments
        get        Get environment details
    """
    pass


@env.command("list")
def env_list() -> None:
    """List all environments."""
    config_obj = load_config()
    if config_obj is None:
        console.print("[red]No configuration loaded.[/red]")
        sys.exit(1)

    if not config_obj.environments:
        console.print("[yellow]No environments found.[/yellow]")
        return

    table = Table(title="Environments")
    table.add_column("Key", style="green")
    table.add_column("Name")
    table.add_column("Overrides", justify="right")

    for key, env in config_obj.environments.items():
        table.add_row(key, env.name or key, str(len(env.flag_overrides)))

    console.print(table)


if __name__ == "__main__":
    main()
