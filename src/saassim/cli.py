"""CLI entrypoint for SaasSim."""

import click
from rich.console import Console

from saassim import __version__

console = Console()


@click.group()
@click.version_option(version=__version__, prog_name="saassim")
def main() -> None:
    """SaasSim - Offline SaaS simulator for feature-flag service.

    Simulate feature flag services locally without external dependencies.
    """
    pass


@main.command()
def init() -> None:
    """Initialize a new SaasSim project."""
    console.print("[green]Initializing SaasSim project...[/green]")
    console.print("[yellow]Configuration files will be created here.[/yellow]")


@main.command()
@click.option("--port", default=8080, help="Port to run the simulator on")
def start(port: int) -> None:
    """Start the feature flag simulator."""
    console.print(f"[green]Starting SaasSim on port {port}...[/green]")
    console.print("[yellow]Simulator is not yet implemented.[/yellow]")


@main.command()
@click.argument("flag_name")
@click.option("--enabled/--disabled", default=True, help="Flag state")
def flag(flag_name: str, enabled: bool) -> None:
    """Manage feature flags."""
    state = "enabled" if enabled else "disabled"
    console.print(f"[green]Feature flag '{flag_name}' is now {state}.[/green]")


if __name__ == "__main__":
    main()
