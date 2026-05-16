"""CLI entry point for AI Code Governance System."""

import json
import logging
import os
import sys

import click
import yaml
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich import print as rprint

from orchestrator import GovernanceOrchestrator

console = Console()


def load_config(config_path: str | None = None) -> dict:
    """Load configuration from YAML file."""
    paths = [
        config_path,
        "config/local.yaml",
        "config/default.yaml",
    ]
    for p in paths:
        if p and os.path.exists(p):
            with open(p, "r") as f:
                config = yaml.safe_load(f) or {}
            # Resolve env vars
            _resolve_env_vars(config)
            return config
    return {}


def _resolve_env_vars(obj):
    """Recursively resolve ${ENV_VAR} patterns in config."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, str) and v.startswith("${") and v.endswith("}"):
                env_key = v[2:-1]
                obj[k] = os.environ.get(env_key, v)
            elif isinstance(v, (dict, list)):
                _resolve_env_vars(v)
    elif isinstance(obj, list):
        for i, item in enumerate(obj):
            if isinstance(item, str) and item.startswith("${") and item.endswith("}"):
                env_key = item[2:-1]
                obj[i] = os.environ.get(env_key, item)
            elif isinstance(item, (dict, list)):
                _resolve_env_vars(item)


@click.group()
@click.option("--config", "-c", default=None, help="Path to config file")
@click.option("--verbose", "-v", is_flag=True, help="Enable verbose logging")
@click.pass_context
def cli(ctx, config, verbose):
    """🤖 AI Code Governance System — intelligent code quality management."""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )
    ctx.ensure_object(dict)
    ctx.obj["config"] = load_config(config)


@cli.command()
@click.option("--repo", "-r", required=True, help="Path to the repository")
@click.option("--commits", "-n", default=100, help="Number of recent commits to analyze")
@click.option("--ci", is_flag=True, help="Run in CI mode (gate checks)")
@click.option("--output", "-o", default=None, help="Output file for JSON report")
@click.pass_context
def analyze(ctx, repo, commits, ci, output):
    """Analyze a repository for code governance issues."""
    config = ctx.obj["config"]

    console.print(Panel(
        f"[bold blue]AI Code Governance[/]\n"
        f"Repository: {repo}\n"
        f"Commits: {commits}\n"
        f"CI Mode: {'ON' if ci else 'OFF'}",
        title="🚀 Starting Analysis",
    ))

    orchestrator = GovernanceOrchestrator(repo, config)

    with console.status("[bold green]Running governance pipeline..."):
        report = orchestrator.run(max_commits=commits, ci_mode=ci)

    # Display results
    _display_report(report)

    # Save report
    if output:
        with open(output, "w") as f:
            json.dump(report, f, indent=2, default=str)
        console.print(f"\n[dim]Report saved to {output}[/]")

    # Exit code for CI
    if ci and not report.get("safe_to_apply", True):
        console.print("\n[bold red]❌ CI GATE: Changes exceed risk threshold![/]")
        sys.exit(1)


@cli.command()
@click.option("--repo", "-r", required=True, help="Path to the repository")
@click.option("--days", "-d", default=30, help="Look back period in days")
@click.pass_context
def hotspots(ctx, repo, days):
    """Show code hotspots (most frequently changed files)."""
    from analyzers import GitAnalyzer

    git = GitAnalyzer(repo)
    hotspots = git.find_hotspots(days=days)

    table = Table(title=f"🔥 Code Hotspots (last {days} days)")
    table.add_column("File", style="cyan")
    table.add_column("Changes", justify="right", style="yellow")
    table.add_column("Authors", justify="right")
    table.add_column("Risk", style="bold")

    for hs in hotspots[:20]:
        risk_style = {"high": "red", "medium": "yellow", "low": "green"}.get(
            hs["risk_indicator"], "white"
        )
        table.add_row(
            hs["path"],
            str(hs["changes"]),
            str(hs["authors"]),
            f"[{risk_style}]{hs['risk_indicator'].upper()}[/]",
        )

    console.print(table)


@cli.command()
@click.option("--repo", "-r", required=True, help="Path to the repository")
@click.option("--format", "-f", "fmt", default="text", type=click.Choice(["text", "json", "html"]))
@click.pass_context
def report(ctx, repo, fmt):
    """Generate a governance report for a repository."""
    config = ctx.obj["config"]
    orchestrator = GovernanceOrchestrator(repo, config)

    with console.status("[bold green]Generating report..."):
        result = orchestrator.run()

    if fmt == "json":
        click.echo(json.dumps(result, indent=2, default=str))
    elif fmt == "html":
        _generate_html_report(result)
    else:
        _display_report(result)


def _display_report(report: dict):
    """Display governance report in the terminal."""
    risk = report.get("overall_risk", 0)
    risk_color = "red" if risk >= 0.7 else "yellow" if risk >= 0.5 else "green"

    console.print()
    console.print(Panel(
        f"[bold {risk_color}]Risk Score: {risk:.1%}[/]\n"
        f"Safe to Apply: {'✅ Yes' if report.get('safe_to_apply') else '❌ No'}\n"
        f"Duration: {report.get('duration_seconds', 0):.1f}s",
        title="📊 Governance Report",
    ))

    # Analysis summary
    analysis = report.get("stages", {}).get("analysis", {})
    if analysis:
        console.print("\n[bold]Findings Summary:[/]")
        for sev, count in analysis.get("by_severity", {}).items():
            icon = {"high": "🔴", "medium": "🟠", "low": "🟡", "info": "🔵"}.get(sev, "⚪")
            console.print(f"  {icon} {sev}: {count}")

    # Refactoring summary
    refactor = report.get("stages", {}).get("refactoring", {})
    patches = refactor.get("patches", [])
    if patches:
        console.print(f"\n[bold]Refactoring Suggestions: {len(patches)}[/]")
        for p in patches[:5]:
            console.print(f"  📝 {p.get('file', '')}:{p.get('line', '')} — {p.get('description', '')}")

    # CI gate
    ci_gate = report.get("stages", {}).get("ci_gate", {})
    if ci_gate:
        passed = ci_gate.get("passed", False)
        console.print(f"\n[bold]CI Gate: {'✅ PASSED' if passed else '❌ BLOCKED'}[/]")


def _generate_html_report(report: dict):
    """Generate an HTML governance report."""
    html = f"""<!DOCTYPE html>
<html>
<head>
    <title>AI Code Governance Report</title>
    <style>
        body {{ font-family: -apple-system, sans-serif; max-width: 900px; margin: 40px auto; padding: 0 20px; }}
        .risk {{ font-size: 2em; font-weight: bold; }}
        .low {{ color: #22c55e; }} .medium {{ color: #eab308; }}
        .high {{ color: #f97316; }} .critical {{ color: #ef4444; }}
        table {{ border-collapse: collapse; width: 100%; margin: 20px 0; }}
        th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
        th {{ background: #f5f5f5; }}
    </style>
</head>
<body>
    <h1>🤖 AI Code Governance Report</h1>
    <p>Repository: <code>{report.get('repo', 'unknown')}</code></p>
    <p class="risk {('critical' if report.get('overall_risk', 0) >= 0.7 else 'high' if report.get('overall_risk', 0) >= 0.5 else 'medium' if report.get('overall_risk', 0) >= 0.3 else 'low')}">
        Risk: {report.get('overall_risk', 0):.1%}
    </p>
    <p>Duration: {report.get('duration_seconds', 0):.1f}s</p>
</body>
</html>"""
    click.echo(html)


if __name__ == "__main__":
    cli()
