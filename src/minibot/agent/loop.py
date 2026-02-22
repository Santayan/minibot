"""Agent loop: process_direct builds context, calls LLM, optionally runs tools."""

import json
from pathlib import Path

from minibot.agent.context import ContextBuilder
from minibot.agent.tools.registry import ToolRegistry
from minibot.providers.litellm_provider import LiteLLMProvider, LLMResponse
from minibot.session.store import SessionStore


def register_db_tools(registry: ToolRegistry, config) -> None:
    """Register database tools when db is enabled and password is set. Skips if asyncpg is not installed."""
    c = config.db
    if not c.enabled or not c.password:
        return
    try:
        from minibot.agent.tools import db_tools
    except ModuleNotFoundError as e:
        if "asyncpg" in str(e):
            import warnings
            warnings.warn("Database tools disabled: install asyncpg with pip install asyncpg", UserWarning)
        return

    async def list_tables_fn():
        return await db_tools.db_list_tables_tool(c)

    async def run_query_fn(query: str):
        return await db_tools.db_run_query(c, query)

    async def run_query_params_fn(query: str, params_json: str = "[]"):
        return await db_tools.db_run_query_with_params(c, query, params_json)

    async def execute_fn(statement: str):
        return await db_tools.db_execute(c, statement)

    registry.register(
        "db_list_tables",
        "List all tables in the PostgreSQL database (public schema). Use when the user asks what tables exist.",
        {},
        [],
        list_tables_fn,
    )
    registry.register(
        "db_run_query",
        "Run a read-only SQL SELECT query and return results. Use for inspecting data. Query must be a single SELECT; use $1, $2 for parameters only if you also use db_run_query_with_params.",
        {"query": {"type": "string", "description": "SQL SELECT query"}},
        ["query"],
        run_query_fn,
    )
    registry.register(
        "db_run_query_with_params",
        "Run a parameterized SELECT query. query uses $1, $2, ... for placeholders; params_json is a JSON array of values, e.g. '[1, \"name\"]'.",
        {
            "query": {"type": "string", "description": "SQL SELECT with $1, $2, ... placeholders"},
            "params_json": {"type": "string", "description": "JSON array of parameter values"},
        },
        ["query", "params_json"],
        run_query_params_fn,
    )
    registry.register(
        "db_execute",
        "Execute a single SQL statement (INSERT, UPDATE, DELETE, etc.). Use with care.",
        {"statement": {"type": "string", "description": "SQL statement to execute"}},
        ["statement"],
        execute_fn,
    )


def register_weather_tools(registry: ToolRegistry, config) -> None:
    """Register weather tools when weather is enabled."""
    if not getattr(config, "weather", None) or not config.weather.enabled:
        return
    from minibot.agent.tools import weather_tools

    async def get_weather_fn(location: str):
        return await weather_tools.get_weather(location)

    registry.register(
        "get_weather",
        "Get current weather for a location (city name, e.g. London, New York). Use when the user asks about weather.",
        {"location": {"type": "string", "description": "City or place name"}},
        ["location"],
        get_weather_fn,
    )


def register_brave_search_tools(registry: ToolRegistry, config) -> None:
    """Register Brave Search (web + news) tools when enabled and API key is set."""
    c = getattr(config, "brave_search", None)
    if not c or not c.enabled or not c.api_key:
        return
    from minibot.agent.tools import search_tools

    async def search_fn(query: str):
        return await search_tools.brave_web_search(c.api_key, query)

    async def news_fn(query: str):
        return await search_tools.brave_news_search(c.api_key, query)

    registry.register(
        "brave_web_search",
        "Search the web using Brave Search. Use when the user asks for recent info, facts, or anything that might need a web search.",
        {"query": {"type": "string", "description": "Search query"}},
        ["query"],
        search_fn,
    )
    registry.register(
        "brave_news_search",
        "Search news articles using Brave News. Use when the user asks for news, headlines, or current events.",
        {"query": {"type": "string", "description": "News search query (topic, company, event, etc.)"}},
        ["query"],
        news_fn,
    )


def register_newsapi_tools(registry: ToolRegistry, config) -> None:
    """Register NewsAPI.org tools when enabled and API key is set."""
    c = getattr(config, "newsapi", None)
    if not c or not c.enabled or not c.api_key:
        return
    from minibot.agent.tools import newsapi_tools

    async def search_fn(query: str):
        return await newsapi_tools.newsapi_search(c.api_key, query)

    async def headlines_fn(country: str = "us", category: str = ""):
        return await newsapi_tools.newsapi_top_headlines(c.api_key, country=country, category=category)

    registry.register(
        "newsapi_search",
        "Search news articles via NewsAPI.org. Use when the user asks for news on a topic.",
        {"query": {"type": "string", "description": "News search query (topic, company, event)"}},
        ["query"],
        search_fn,
    )
    registry.register(
        "newsapi_top_headlines",
        "Get top headlines from NewsAPI.org. country: 2-letter code (us, gb). category: business, entertainment, general, health, science, sports, technology.",
        {
            "country": {"type": "string", "description": "2-letter country code e.g. us, gb (default us)"},
            "category": {"type": "string", "description": "Optional: business, entertainment, general, health, science, sports, technology"},
        },
        [],
        headlines_fn,
    )


def register_alphavantage_tools(registry: ToolRegistry, config) -> None:
    """Register Alpha Vantage tools (stock quote, symbol search) when enabled and API key is set."""
    c = getattr(config, "alphavantage", None)
    if not c or not c.enabled or not c.api_key:
        return
    from minibot.agent.tools import alphavantage_tools

    async def quote_fn(symbol: str):
        return await alphavantage_tools.alphavantage_quote(c.api_key, symbol)

    async def search_fn(keywords: str):
        return await alphavantage_tools.alphavantage_symbol_search(c.api_key, keywords)

    registry.register(
        "alphavantage_quote",
        "Get real-time stock quote (price, open, high, low, volume) via Alpha Vantage. Use when the user asks for a stock price or quote and Alpha Vantage is available.",
        {"symbol": {"type": "string", "description": "Stock ticker symbol e.g. AAPL, IBM"}},
        ["symbol"],
        quote_fn,
    )
    registry.register(
        "alphavantage_symbol_search",
        "Search for stock symbols and company names via Alpha Vantage. Use when the user asks to find a ticker or search for a company.",
        {"keywords": {"type": "string", "description": "Company name or ticker to search"}},
        ["keywords"],
        search_fn,
    )


def register_google_tools(registry: ToolRegistry, config) -> None:
    """Register Gmail and Google Calendar tools when enabled and credentials_file is set."""
    c = getattr(config, "google", None)
    if not c or not c.enabled or not (c.credentials_file or "").strip():
        return
    from pathlib import Path
    from minibot.agent.tools import google_tools
    creds_path = str(Path(c.credentials_file).expanduser().resolve())
    token_path = str(Path(c.token_file or "~/.minibot/google_token.json").expanduser().resolve())

    async def gmail_list_fn(query: str = "", max_results: int = 10):
        return await google_tools.gmail_list_messages(creds_path, token_path, query, max_results)

    async def gmail_get_fn(message_id: str):
        return await google_tools.gmail_get_message(creds_path, token_path, message_id)

    async def cal_create_fn(summary: str, start_time: str, end_time: str, description: str = "", reminders_minutes: str = "10,0"):
        return await google_tools.calendar_create_event(creds_path, token_path, summary, start_time, end_time, description, reminders_minutes)

    async def cal_list_fn(time_min: str, time_max: str, max_results: int = 10):
        return await google_tools.calendar_list_events(creds_path, token_path, time_min, time_max, max_results)

    registry.register(
        "gmail_list_messages",
        "List Gmail messages. Use when the user asks to read emails, check inbox, or search Gmail. query: Gmail search (e.g. is:unread, from:someone@example.com); leave empty for recent.",
        {
            "query": {"type": "string", "description": "Gmail search query (e.g. is:unread, from:user@example.com)"},
            "max_results": {"type": "integer", "description": "Max messages to return (default 10)"},
        },
        [],
        gmail_list_fn,
    )
    registry.register(
        "gmail_get_message",
        "Get full body of one Gmail message by message ID. Use after gmail_list_messages when user wants to read a specific email.",
        {"message_id": {"type": "string", "description": "Gmail message ID from list"}},
        ["message_id"],
        gmail_get_fn,
    )
    registry.register(
        "calendar_create_event",
        "Create a Google Calendar event (meeting or reminder). start_time and end_time must be ISO format e.g. 2025-02-15T14:00:00Z. Use when the user wants to add a meeting or reminder.",
        {
            "summary": {"type": "string", "description": "Event title"},
            "start_time": {"type": "string", "description": "Start in ISO format e.g. 2025-02-15T14:00:00Z"},
            "end_time": {"type": "string", "description": "End in ISO format e.g. 2025-02-15T15:00:00Z"},
            "description": {"type": "string", "description": "Optional event description"},
            "reminders_minutes": {"type": "string", "description": "Comma-separated minutes before event for reminders e.g. 10,0"},
        },
        ["summary", "start_time", "end_time"],
        cal_create_fn,
    )
    registry.register(
        "calendar_list_events",
        "List Google Calendar events between time_min and time_max (ISO format). Use when the user asks what's on their calendar.",
        {
            "time_min": {"type": "string", "description": "Start of range ISO e.g. 2025-02-10T00:00:00Z"},
            "time_max": {"type": "string", "description": "End of range ISO e.g. 2025-02-17T00:00:00Z"},
            "max_results": {"type": "integer", "description": "Max events to return"},
        },
        ["time_min", "time_max"],
        cal_list_fn,
    )


def register_fred_tools(registry: ToolRegistry, config) -> None:
    """Register FRED (Federal Reserve Economic Data) tools when enabled and API key is set."""
    c = getattr(config, "fred", None)
    if not c or not c.enabled or not c.api_key:
        return
    from minibot.agent.tools import fred_tools

    async def observations_fn(series_id: str, limit: int = 10):
        return await fred_tools.fred_series_observations(c.api_key, series_id, limit)

    async def search_fn(search_text: str):
        return await fred_tools.fred_series_search(c.api_key, search_text)

    registry.register(
        "fred_series_observations",
        "Get latest data observations for a FRED economic series (e.g. GDP, UNRATE, FEDFUNDS, CPIAUCSL). Use when the user asks for economic data, GDP, unemployment, inflation, interest rates, etc.",
        {
            "series_id": {"type": "string", "description": "FRED series ID e.g. GDP, UNRATE, FEDFUNDS"},
            "limit": {"type": "integer", "description": "Number of latest observations (default 10)"},
        },
        ["series_id"],
        observations_fn,
    )
    registry.register(
        "fred_series_search",
        "Search FRED for economic data series by keyword. Use to find series IDs when the user asks about GDP, unemployment, inflation, or other economic indicators.",
        {"search_text": {"type": "string", "description": "Search keywords e.g. GDP, unemployment, federal funds rate"}},
        ["search_text"],
        search_fn,
    )


def register_alpaca_tools(registry: ToolRegistry, config) -> None:
    """Register Alpaca tools when alpaca is enabled."""
    from minibot.agent.tools import alpaca_tools
    c = config.alpaca
    if not c.enabled or not c.api_key or not c.secret_key:
        return

    async def account_fn():
        return await alpaca_tools.alpaca_get_account(c)

    async def positions_fn():
        return await alpaca_tools.alpaca_get_positions(c)

    async def quote_fn(symbol: str):
        return await alpaca_tools.alpaca_get_quote(c, symbol)

    async def order_fn(symbol: str, side: str, quantity: float, order_type: str, limit_price=None, stop_price=None):
        return await alpaca_tools.alpaca_place_order(c, symbol, side, quantity, order_type, limit_price, stop_price)

    registry.register(
        "alpaca_get_account",
        "Get Alpaca account info (buying power, equity, cash, status). Use when user asks about their account or portfolio value.",
        {},
        [],
        account_fn,
    )
    registry.register(
        "alpaca_get_positions",
        "Get all open stock positions. Use when user asks about their positions, holdings, or what they own.",
        {},
        [],
        positions_fn,
    )
    registry.register(
        "alpaca_get_quote",
        "Get latest bid/ask quote for a stock symbol. Use when user asks for price or quote of a symbol.",
        {"symbol": {"type": "string", "description": "Stock symbol e.g. AAPL"}},
        ["symbol"],
        quote_fn,
    )
    registry.register(
        "alpaca_place_order",
        "Place a stock order. Use when user wants to buy or sell. order_type: market, limit, stop, or stop_limit.",
        {
            "symbol": {"type": "string", "description": "Stock symbol e.g. AAPL"},
            "side": {"type": "string", "description": "buy or sell"},
            "quantity": {"type": "number", "description": "Number of shares"},
            "order_type": {"type": "string", "description": "market, limit, stop, or stop_limit"},
            "limit_price": {"type": "number", "description": "Limit price (for limit or stop_limit)"},
            "stop_price": {"type": "number", "description": "Stop price (for stop or stop_limit)"},
        },
        ["symbol", "side", "quantity", "order_type"],
        order_fn,
    )


class AgentLoop:
    """Agent: context + provider + session; optional tools (e.g. Alpaca)."""

    def __init__(
        self,
        provider: LiteLLMProvider,
        workspace: Path,
        session_store: SessionStore,
        model: str | None = None,
        tools_registry: ToolRegistry | None = None,
        config=None,
    ):
        self.provider = provider
        self.workspace = workspace
        self.session_store = session_store
        self.model = model or provider.get_default_model()
        self.context = ContextBuilder(workspace)
        self.tools = tools_registry or ToolRegistry()
        if config:
            if getattr(config, "alpaca", None) and config.alpaca.enabled:
                register_alpaca_tools(self.tools, config)
            if getattr(config, "db", None) and config.db.enabled and config.db.password:
                register_db_tools(self.tools, config)
            if getattr(config, "weather", None) and config.weather.enabled:
                register_weather_tools(self.tools, config)
            if getattr(config, "brave_search", None) and config.brave_search.enabled and config.brave_search.api_key:
                register_brave_search_tools(self.tools, config)
            if getattr(config, "newsapi", None) and config.newsapi.enabled and config.newsapi.api_key:
                register_newsapi_tools(self.tools, config)
            if getattr(config, "alphavantage", None) and config.alphavantage.enabled and config.alphavantage.api_key:
                register_alphavantage_tools(self.tools, config)
            if getattr(config, "fred", None) and config.fred.enabled and config.fred.api_key:
                register_fred_tools(self.tools, config)
            if getattr(config, "google", None) and config.google.enabled and config.google.credentials_file:
                register_google_tools(self.tools, config)
        self.max_iterations = 20

    async def process_direct(
        self,
        content: str,
        session_key: str = "cli:default",
        is_heartbeat: bool = False,
    ) -> str:
        """Process one user message; run tool loop if LLM requests tools."""
        session = self.session_store.get_or_create(session_key)
        history = session.get_history()
        messages = self.context.build_messages(
            history, content, include_heartbeat=is_heartbeat
        )
        tool_defs = self.tools.get_definitions()
        # Nudge the LLM to use Alpaca tools for portfolio/account questions
        if tool_defs and messages and messages[0].get("role") == "system":
            extra = []
            if self.tools.has_tool("alpaca_get_account"):
                extra.append("You have Alpaca trading tools. When the user asks about their portfolio, account, balance, positions, or holdings, you MUST call alpaca_get_account or alpaca_get_positions and use the returned data in your reply. Do not say you lack access without calling the tool first.")
            if self.tools.has_tool("db_list_tables"):
                extra.append("You have database tools (db_list_tables, db_run_query, db_run_query_with_params, db_execute). When the user asks about data in the database, list tables first if needed, then run SELECT queries to answer. Use parameterized queries for user-provided values.")
            if self.tools.has_tool("get_weather"):
                extra.append("You have a get_weather(location) tool. When the user asks about weather anywhere, call it with the location (city name) and use the result in your reply.")
            if self.tools.has_tool("brave_web_search"):
                extra.append("You have brave_web_search(query) for web search and brave_news_search(query) for news. Use brave_news_search when the user asks for news, headlines, or current events; use brave_web_search for general facts or when news search is not enough. Call the appropriate tool and use the results in your reply.")
            if self.tools.has_tool("newsapi_search"):
                extra.append("You have newsapi_search(query) and newsapi_top_headlines(country, category) from NewsAPI.org. Use them when the user asks for news or top headlines; you can use both Brave news and NewsAPI for broader coverage.")
            if self.tools.has_tool("alphavantage_quote"):
                extra.append("You have alphavantage_quote(symbol) and alphavantage_symbol_search(keywords) for stock quotes and ticker search via Alpha Vantage. Use them when the user asks for a stock price or to find a symbol (e.g. if Alpaca quote is not needed or as an alternative).")
            if self.tools.has_tool("fred_series_observations"):
                extra.append("You have fred_series_search(search_text) and fred_series_observations(series_id) for Federal Reserve Economic Data (FRED). Use when the user asks about GDP, unemployment, inflation, interest rates, or other economic indicators; search first to find series IDs if needed.")
            if self.tools.has_tool("gmail_list_messages"):
                extra.append("You have gmail_list_messages(query) and gmail_get_message(message_id) to read Gmail. You have calendar_create_event and calendar_list_events for Google Calendar. Use them when the user asks to read emails, add meetings/reminders, or check their calendar.")
            if extra:
                messages[0]["content"] = messages[0]["content"] + "\n\n" + " ".join(extra)
        iteration = 0
        final_content = ""

        while iteration < self.max_iterations:
            iteration += 1
            response = await self.provider.chat(
                messages=messages,
                model=self.model,
                tools=tool_defs if tool_defs else None,
            )
            if response.has_tool_calls:
                tool_call_dicts = [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {"name": tc.name, "arguments": json.dumps(tc.arguments)},
                    }
                    for tc in response.tool_calls
                ]
                messages = self.context.add_assistant_message(
                    messages, response.content, tool_calls=tool_call_dicts
                )
                for tc in response.tool_calls:
                    result = await self.tools.execute(tc.name, tc.arguments)
                    messages = self.context.add_tool_result(messages, tc.id, tc.name, result)
            else:
                final_content = response.content or ""
                break

        if not final_content and iteration >= self.max_iterations:
            final_content = "I completed processing but have no final response."

        session.add_message("user", content)
        session.add_message("assistant", final_content)
        session.save()
        return final_content
