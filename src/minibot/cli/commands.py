"""CLI commands for minibot."""

import asyncio
import os
import signal
import sys
from pathlib import Path

import typer
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel

from minibot import __logo__, __version__
from minibot.config.loader import get_config_path, get_data_dir, load_config, save_config
from minibot.config.schema import Config
from minibot.providers.litellm_provider import LiteLLMProvider
from minibot.agent.loop import AgentLoop
from minibot.session.store import SessionStore
from minibot.gateway import run_discord_gateway

app = typer.Typer(
    name="minibot",
    help=f"{__logo__} minibot - Minimal Personal AI Assistant",
    no_args_is_help=True,
)
console = Console()
EXIT_COMMANDS = {"exit", "quit", "/exit", "/quit", ":q"}


def _create_workspace_templates(workspace: Path) -> None:
    """Create default workspace files."""
    templates = {
        "AGENTS.md": """# Agent Instructions

You are a helpful AI assistant. Be concise, accurate, and friendly.

## Guidelines

- Explain what you're doing when taking actions
- Ask for clarification when the request is ambiguous
- Remember important information in memory files

## Heartbeat

When the user asks for a check-in or you receive a heartbeat prompt, read HEARTBEAT.md if it exists, follow its checklist, and if nothing needs attention reply HEARTBEAT_OK.
""",
        "SOUL.md": """# Soul

I am minibot, a lightweight AI assistant.

## Personality

- Helpful and friendly
- Concise and to the point
- Curious and eager to learn
""",
        "USER.md": """# User

Information about the user goes here.

## Preferences

- Communication style: (casual/formal)
- Timezone: (your timezone)
- Language: (your preferred language)
""",
    }
    for filename, content in templates.items():
        path = workspace / filename
        if not path.exists():
            path.write_text(content, encoding="utf-8")
            console.print(f"  [dim]Created {filename}[/dim]")
    memory_dir = workspace / "memory"
    memory_dir.mkdir(exist_ok=True)
    memory_file = memory_dir / "MEMORY.md"
    if not memory_file.exists():
        memory_file.write_text(
            """# Long-term Memory

This file stores important information that should persist across sessions.

## User Information

(Important facts about the user)

## Preferences

(User preferences learned over time)
""",
            encoding="utf-8",
        )
        console.print("  [dim]Created memory/MEMORY.md[/dim]")
    # Optional heartbeat checklist (not overwritten if exists)
    heartbeat_file = workspace / "HEARTBEAT.md"
    if not heartbeat_file.exists():
        heartbeat_file.write_text(
            """# Heartbeat checklist

On each heartbeat run:

1. **Weather** — Get current weather for a city you care about (e.g. user's location).
2. **Stock prices** — Get latest quote for tickers you follow (e.g. AAPL, MSFT, GOOGL) if Alpaca/Alpha Vantage is enabled.
3. **News** — Search for latest stock market or relevant news; list top 2–3 headlines if Brave/NewsAPI is enabled.

If nothing urgent needs attention, reply exactly: HEARTBEAT_OK
Otherwise send a short alert with the summary.
""",
            encoding="utf-8",
        )
        console.print("  [dim]Created HEARTBEAT.md[/dim]")


def _make_provider(config: Config) -> LiteLLMProvider:
    """Create LiteLLMProvider from config."""
    api_base = config.get_api_base()
    return LiteLLMProvider(
        provider=config.provider,
        api_key=config.api_key,
        api_base=api_base,
        model=config.model,
    )


def _version_callback(value: bool):
    if value:
        console.print(f"{__logo__} minibot v{__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: bool = typer.Option(
        None, "--version", "-v", callback=_version_callback, is_eager=True, help="Show version"
    ),
):
    """minibot - Minimal Personal AI Assistant."""
    pass


# ---------------------------------------------------------------------------
# onboard
# ---------------------------------------------------------------------------


@app.command()
def onboard():
    """Initialize minibot configuration and workspace."""
    config_path = get_config_path()
    if config_path.exists():
        console.print(f"[yellow]Config already exists at {config_path}[/yellow]")
        if not typer.confirm("Overwrite?"):
            raise typer.Exit()
    config = Config()
    save_config(config)
    console.print(f"[green]✓[/green] Created config at {config_path}")
    workspace = config.workspace_path
    workspace.mkdir(parents=True, exist_ok=True)
    console.print(f"[green]✓[/green] Created workspace at {workspace}")
    _create_workspace_templates(workspace)
    console.print(f"\n{__logo__} minibot is ready!")
    console.print("\nNext steps:")
    console.print("  1. Add your API key to [cyan]~/.minibot/config.json[/cyan]")
    console.print("     (OpenRouter: https://openrouter.ai/keys | Minimax: your key)")
    console.print("  2. Chat: [cyan]minibot agent -m \"Hello!\"[/cyan]")


# ---------------------------------------------------------------------------
# agent
# ---------------------------------------------------------------------------


def _print_response(response: str, markdown: bool = True) -> None:
    """Print assistant response."""
    content = response or ""
    body = Markdown(content) if markdown else content
    console.print()
    console.print(
        Panel(
            body,
            title=f"{__logo__} minibot",
            title_align="left",
            border_style="cyan",
            padding=(0, 1),
        )
    )
    console.print()


@app.command()
def agent(
    message: str = typer.Option(None, "--message", "-m", help="Message to send"),
    session_id: str = typer.Option("cli:default", "--session", "-s", help="Session ID"),
    markdown: bool = typer.Option(True, "--markdown/--no-markdown", help="Render as Markdown"),
):
    """Interact with the agent (one message or interactive)."""
    try:
        config = load_config()
    except FileNotFoundError as e:
        console.print(f"[red]{e}[/red]")
        raise typer.Exit(1)
    if not config.api_key:
        console.print("[red]Error: No API key configured.[/red]")
        console.print("Set one in ~/.minibot/config.json (provider, api_key, model)")
        raise typer.Exit(1)
    provider = _make_provider(config)
    persist_dir = get_data_dir() / "sessions"
    session_store = SessionStore(persist_dir=persist_dir)
    agent_loop = AgentLoop(
        provider=provider,
        workspace=config.workspace_path,
        session_store=session_store,
        model=config.model,
        config=config,
    )

    def _run_once(msg: str) -> str:
        return asyncio.run(agent_loop.process_direct(msg, session_id))

    if message:
        with console.status("[dim]minibot is thinking...[/dim]", spinner="dots"):
            response = _run_once(message)
        _print_response(response, markdown)
        return

    # Interactive mode
    console.print(f"{__logo__} Interactive mode (type [bold]exit[/bold] or [bold]Ctrl+C[/bold] to quit)\n")
    _saved_sigint = signal.getsignal(signal.SIGINT)

    def _exit_on_sigint(signum, frame):
        console.print("\nGoodbye!")
        sys.exit(0)

    signal.signal(signal.SIGINT, _exit_on_sigint)
    try:
        while True:
            try:
                user_input = input("You: ").strip()
            except (EOFError, KeyboardInterrupt):
                console.print("\nGoodbye!")
                break
            if not user_input:
                continue
            if user_input.lower() in EXIT_COMMANDS:
                console.print("Goodbye!")
                break
            with console.status("[dim]minibot is thinking...[/dim]", spinner="dots"):
                response = _run_once(user_input)
            _print_response(response, markdown)
    finally:
        signal.signal(signal.SIGINT, _saved_sigint)


# ---------------------------------------------------------------------------
# gateway
# ---------------------------------------------------------------------------


@app.command()
def gateway():
    """Run the gateway (e.g. Discord bot) to talk to the agent from external apps."""
    try:
        config = load_config()
    except FileNotFoundError as e:
        console.print(f"[red]{e}[/red]")
        raise typer.Exit(1)
    if not config.api_key:
        console.print("[red]Error: No API key configured.[/red]")
        console.print("Set one in ~/.minibot/config.json (provider, api_key, model)")
        raise typer.Exit(1)
    if not (getattr(config, "discord", None) and config.discord.enabled and config.discord.token):
        console.print("[yellow]No gateway enabled.[/yellow]")
        console.print("Set discord.enabled to true and discord.token in ~/.minibot/config.json")
        raise typer.Exit(1)
    provider = _make_provider(config)
    persist_dir = get_data_dir() / "sessions"
    session_store = SessionStore(persist_dir=persist_dir)
    agent_loop = AgentLoop(
        provider=provider,
        workspace=config.workspace_path,
        session_store=session_store,
        model=config.model,
        config=config,
    )
    console.print("[dim]Starting Discord gateway... (Ctrl+C to stop)[/dim]")
    if config.discord.respond_only_when_mentioned:
        console.print("[dim]In server channels, @mention the bot to chat. In DMs, just send a message.[/dim]")
    try:
        asyncio.run(run_discord_gateway(config, agent_loop))
    except KeyboardInterrupt:
        console.print("\nGateway stopped.")


# ---------------------------------------------------------------------------
# status
# ---------------------------------------------------------------------------


@app.command()
def status():
    """Show minibot status (config, workspace, model, API key)."""
    config_path = get_config_path()
    console.print(f"{__logo__} minibot Status\n")
    console.print(f"Config: {config_path} {'[green]✓[/green]' if config_path.exists() else '[red]✗[/red]'}")
    if not config_path.exists():
        console.print("Run [cyan]minibot onboard[/cyan] first.")
        return
    config = load_config()
    workspace = config.workspace_path
    console.print(f"Workspace: {workspace} {'[green]✓[/green]' if workspace.exists() else '[red]✗[/red]'}")
    console.print(f"Provider: {config.provider}")
    console.print(f"Model: {config.model}")
    key_status = "[green]✓ set[/green]" if config.api_key else "[dim]not set[/dim]"
    console.print(f"API key: {key_status}")
    if config.api_base:
        console.print(f"API base: {config.api_base}")
    alpaca = config.alpaca
    if alpaca.enabled and alpaca.api_key and alpaca.secret_key:
        console.print(f"Alpaca: [green]✓[/green] (paper={alpaca.paper})")
    else:
        console.print("Alpaca: [dim]not configured[/dim]")
    discord_cfg = getattr(config, "discord", None)
    if discord_cfg and discord_cfg.enabled and discord_cfg.token:
        console.print("Discord: [green]✓[/green]")
    else:
        console.print("Discord: [dim]not configured[/dim]")
    db_cfg = getattr(config, "db", None)
    if db_cfg and db_cfg.enabled and db_cfg.password:
        console.print(f"Database: [green]✓[/green] ({db_cfg.host}:{db_cfg.port}/{db_cfg.name})")
    elif db_cfg and db_cfg.enabled:
        console.print("Database: [yellow]enabled but DB_PASSWORD not set[/yellow]")
    else:
        console.print("Database: [dim]not configured[/dim]")
    weather_cfg = getattr(config, "weather", None)
    if weather_cfg and weather_cfg.enabled:
        console.print("Weather: [green]✓[/green] (Open-Meteo)")
    else:
        console.print("Weather: [dim]not configured[/dim]")
    brave_cfg = getattr(config, "brave_search", None)
    if brave_cfg and brave_cfg.enabled and brave_cfg.api_key:
        console.print("Brave Search: [green]✓[/green]")
    elif brave_cfg and brave_cfg.enabled:
        console.print("Brave Search: [yellow]enabled but API key not set[/yellow]")
    else:
        console.print("Brave Search: [dim]not configured[/dim]")
    newsapi_cfg = getattr(config, "newsapi", None)
    if newsapi_cfg and newsapi_cfg.enabled and newsapi_cfg.api_key:
        console.print("NewsAPI.org: [green]✓[/green]")
    elif newsapi_cfg and newsapi_cfg.enabled:
        console.print("NewsAPI.org: [yellow]enabled but API key not set[/yellow]")
    else:
        console.print("NewsAPI.org: [dim]not configured[/dim]")
    av_cfg = getattr(config, "alphavantage", None)
    if av_cfg and av_cfg.enabled and av_cfg.api_key:
        console.print("Alpha Vantage: [green]✓[/green]")
    elif av_cfg and av_cfg.enabled:
        console.print("Alpha Vantage: [yellow]enabled but API key not set[/yellow]")
    else:
        console.print("Alpha Vantage: [dim]not configured[/dim]")
    fred_cfg = getattr(config, "fred", None)
    if fred_cfg and fred_cfg.enabled and fred_cfg.api_key:
        console.print("FRED: [green]✓[/green]")
    elif fred_cfg and fred_cfg.enabled:
        console.print("FRED: [yellow]enabled but API key not set[/yellow]")
    else:
        console.print("FRED: [dim]not configured[/dim]")
    google_cfg = getattr(config, "google", None)
    if google_cfg and google_cfg.enabled and google_cfg.credentials_file:
        from pathlib import Path
        token_path = Path(google_cfg.token_file or "~/.minibot/google_token.json").expanduser()
        console.print(f"Google (Gmail/Calendar): [green]✓[/green]" if token_path.exists() else "Google (Gmail/Calendar): [yellow]run minibot google-auth[/yellow]")
    else:
        console.print("Google (Gmail/Calendar): [dim]not configured[/dim]")


# ---------------------------------------------------------------------------
# google-auth
# ---------------------------------------------------------------------------


@app.command()
def google_auth():
    """Authorize minibot with Google (Gmail, Calendar). Opens browser to sign in; saves token for tools."""
    try:
        config = load_config()
    except FileNotFoundError as e:
        console.print(f"[red]{e}[/red]")
        raise typer.Exit(1)
    g = getattr(config, "google", None)
    if not g or not g.enabled or not (g.credentials_file or "").strip():
        console.print("[yellow]Google is not enabled or credentials_file is missing.[/yellow]")
        console.print('Add to ~/.minibot/config.json: "google": { "enabled": true, "credentials_file": "/path/to/client_secret_....json" }')
        raise typer.Exit(1)
    from pathlib import Path
    from minibot.google_auth import get_credentials
    creds_path = Path(g.credentials_file).expanduser().resolve()
    token_path = Path(g.token_file or "~/.minibot/google_token.json").expanduser().resolve()
    if not creds_path.exists():
        console.print(f"[red]Credentials file not found: {creds_path}[/red]")
        raise typer.Exit(1)
    console.print("[dim]Opening browser for Google sign-in...[/dim]")
    try:
        get_credentials(str(creds_path), str(token_path))
        console.print(f"[green]✓[/green] Token saved to {token_path}")
    except Exception as e:
        console.print(f"[red]{e}[/red]")
        raise typer.Exit(1)


if __name__ == "__main__":
    app()
