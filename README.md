# minibot

Minimal personal AI assistant (nanobot-style MVP). CLI chat, Discord gateway, and Alpaca trading integration—all configurable and workspace-based.

## Features

- **CLI chat** — Interactive or one-shot messages via `minibot agent`
- **Discord bot** — Talk from DMs or server channels; restrict by users and channels
- **Alpaca trading** — Query portfolio, positions, quotes; place orders via natural language
- **PostgreSQL** — Run queries and list tables via natural language (env: DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD)
- **Weather** — Current weather for any city via Open-Meteo (free, no API key)
- **Brave Search** — Web search and news search via Brave Search API (same API key)
- **NewsAPI.org** — News search and top headlines (free tier; API key required)
- **Alpha Vantage** — Stock quotes and symbol search (free tier; API key required)
- **FRED** — Federal Reserve Economic Data (GDP, unemployment, inflation, rates; API key required)
- **Google (Gmail & Calendar)** — Read Gmail, add meetings/reminders to Google Calendar (OAuth)
- **Multi-provider** — OpenRouter, OpenAI, or Minimax

## Requirements

- Python 3.11+
- An API key from OpenRouter, OpenAI, or Minimax

## Install

```bash
cd clone-open-nano-bot
pip install -e .
```

## Quick start

1. **Initialize**

   ```bash
   minibot onboard
   ```

2. **Configure** — Edit `~/.minibot/config.json` and add your API key and model.

   Example (OpenRouter):

   ```json
   {
     "provider": "openrouter",
     "api_key": "sk-or-v1-xxx",
     "model": "anthropic/claude-3.5-sonnet",
     "workspace": "~/.minibot/workspace"
   }
   ```

   Example (Minimax):

   ```json
   {
     "provider": "minimax",
     "api_key": "sk-xxx",
     "model": "minimax/MiniMax-M2.1",
     "workspace": "~/.minibot/workspace"
   }
   ```

3. **Chat**

   ```bash
   minibot agent -m "What is 2+2?"
   minibot agent
   ```

   Interactive mode: type your message and press Enter. Exit with `exit`, `quit`, or Ctrl+C.

4. **Status**

   ```bash
   minibot status
   ```

---

## Discord

Talk to minibot from Discord (DMs or server channels) by running the gateway.

### Setup

1. **Create a bot** — [Discord Developer Portal](https://discord.com/developers/applications) → New Application → Bot tab → Add Bot. Copy the **Bot Token**.
2. **Enable Message Content Intent** — Bot tab → Privileged Gateway Intents → turn **MESSAGE CONTENT INTENT** on. Required for the bot to read message text.
3. **Invite the bot** — OAuth2 → URL Generator: scope **bot**, permissions **Send Messages**, **Read Message History**. Open the URL and add the bot to your server.

### Configuration

Add to `~/.minibot/config.json`:

```json
"discord": {
  "enabled": true,
  "token": "your-bot-token",
  "allow_from": [],
  "allow_channels": [],
  "respond_only_when_mentioned": true
}
```

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `enabled` | bool | `false` | Enable Discord gateway |
| `token` | string | `""` | Bot token from Discord Developer Portal |
| `allow_from` | list[str] | `[]` | User IDs allowed to chat; empty = everyone |
| `allow_channels` | list[str] | `[]` | Channel IDs where the bot replies; empty = all channels |
| `respond_only_when_mentioned` | bool | `true` | In server channels, only reply when @mentioned; DMs always reply |

### Discord config examples

**Respond everywhere, no restrictions**

```json
"discord": {
  "enabled": true,
  "token": "your-token",
  "allow_from": [],
  "allow_channels": [],
  "respond_only_when_mentioned": false
}
```

**Respond only when @mentioned, only in specific channels**

```json
"discord": {
  "enabled": true,
  "token": "your-token",
  "allow_from": [],
  "allow_channels": ["1234567890123456789", "9876543210987654321"],
  "respond_only_when_mentioned": true
}
```

**Restrict to specific users and channels**

```json
"discord": {
  "enabled": true,
  "token": "your-token",
  "allow_from": ["111111111111111111", "222222222222222222"],
  "allow_channels": ["1234567890123456789"],
  "respond_only_when_mentioned": false
}
```

### Getting IDs (Developer Mode required)

1. User Settings → App Settings → Advanced → Developer Mode → **On**
2. **User ID:** Right-click your avatar → Copy User ID
3. **Channel ID:** Right-click the channel name → Copy Channel ID

In threads, the parent channel ID also allows messages in that thread.

### Running the gateway

```bash
minibot gateway
```

Keep it running; Ctrl+C to stop.

**Quick test:** Send `ping` in a DM or @mention the bot in a server. It should reply `pong`.

### Running the gateway continuously (no terminal)

**Option 1: tmux or screen**

```bash
# tmux
tmux new -s minibot
minibot gateway
# Detach: Ctrl+B, then D. Reattach: tmux attach -s minibot
```

**Option 2: launchd (macOS, survives reboot)**

Create `~/Library/LaunchAgents/com.minibot.gateway.plist`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>com.minibot.gateway</string>
  <key>ProgramArguments</key>
  <array>
    <string>/usr/bin/env</string>
    <string>minibot</string>
    <string>gateway</string>
  </array>
  <key>RunAtLoad</key>
  <true/>
  <key>KeepAlive</key>
  <true/>
  <key>StandardOutPath</key>
  <string>/tmp/minibot-gateway.log</string>
  <key>StandardErrorPath</key>
  <string>/tmp/minibot-gateway.err</string>
</dict>
</plist>
```

Use the full path from `which minibot` if installed in a venv/conda. Load with:

```bash
launchctl load ~/Library/LaunchAgents/com.minibot.gateway.plist
```

### Discord troubleshooting

| Issue | Solution |
|-------|----------|
| Bot doesn't reply in server channels | With `respond_only_when_mentioned: true`, you must @mention the bot (e.g. `@YourBot hello`) |
| Bot ignores messages in some channels | Add those channel IDs to `allow_channels`; leave empty to allow all |
| `message.content` empty / bot can't read messages | Enable **MESSAGE CONTENT INTENT** in Discord Developer Portal → your app → Bot → Privileged Gateway Intents |
| Login fails | Check token; if reset in the portal, update `discord.token` in config |

**Debug mode:** Run `MINIBOT_DISCORD_DEBUG=1 minibot gateway` to see when messages are received and why they might be skipped:

- `[Discord] skipped: in server and not @mentioned`
- `[Discord] skipped: author X not in allow_from`
- `[Discord] skipped: channel X not in allow_channels`

---

## Heartbeat (optional)

When the **Discord gateway** is running, minibot can run periodic “heartbeat” check-ins: the agent reads `HEARTBEAT.md` from your workspace, follows its checklist (e.g. weather, stock prices, news), and either replies **HEARTBEAT_OK** (nothing to report) or sends an alert to Discord.

1. **Workspace** — Ensure `HEARTBEAT.md` exists in your workspace (`~/.minibot/workspace`). Run `minibot onboard` to create it if needed. Edit it with a short checklist (e.g. “Get weather for NYC”, “Quote AAPL/MSFT”, “Top 2 stock headlines”). Keep it short to limit token use.

2. **Enable in config** — Add to `~/.minibot/config.json`:

   ```json
   "heartbeat": {
     "enabled": true,
     "every_minutes": 30,
     "target": "last",
     "ack_max_chars": 300,
     "active_hours_start": "08:00",
     "active_hours_end": "22:00"
   }
   ```

   | Option | Default | Description |
   |--------|---------|-------------|
   | `enabled` | `false` | Run periodic heartbeats when the gateway is running |
   | `every_minutes` | `30` | Interval between heartbeat runs (minutes) |
   | `target` | `"last"` | Where to send alerts: `"last"` = last channel that messaged the bot, `"none"` = don’t send (still run the agent) |
   | `target_channel_id` | `""` | Optional fixed Discord channel ID for all alerts (overrides `target: "last"`) |
   | `ack_max_chars` | `300` | If the reply is HEARTBEAT_OK plus this many characters or less, it’s treated as “nothing to report” and not sent |
   | `active_hours_start` / `active_hours_end` | `""` | Optional window (HH:MM) in local time; heartbeats are skipped outside this window |

3. **Run the gateway** — `minibot gateway`. On startup you’ll see “Heartbeat enabled: every 30m, target=last” when heartbeat is on. The agent runs every `every_minutes`; if it has something to report (e.g. from your HEARTBEAT.md checklist), it sends it to the target channel; otherwise it replies HEARTBEAT_OK and no message is sent.

**Tip:** You can add weather, specific stock prices, and latest stock/market news to `HEARTBEAT.md`; the agent will use the weather, Alpaca/Alpha Vantage, and Brave/NewsAPI tools during each run. Watch rate limits (e.g. Alpha Vantage free tier) if you run heartbeats often.

---

## Alpaca (trading)

With Alpaca enabled, minibot can answer questions about your account, positions, quotes, and place orders via natural language.

1. Get [Alpaca API keys](https://alpaca.markets) (paper or live).
2. Add to `~/.minibot/config.json`:

   ```json
   "alpaca": {
     "enabled": true,
     "api_key": "your-alpaca-key",
     "secret_key": "your-alpaca-secret",
     "paper": true
   }
   ```

   Optional overrides (leave empty to use defaults):

   - `base_url` — Trading API: `https://paper-api.alpaca.markets` (paper) or `https://api.alpaca.markets` (live)
   - `data_url` — Market Data API: `https://data.alpaca.markets`

3. Chat: e.g. “What’s my portfolio?”, “Get quote for AAPL”, “Buy 10 shares of AAPL at market”.

**Tools:** `alpaca_get_account`, `alpaca_get_positions`, `alpaca_get_quote`, `alpaca_place_order`.

---

## PostgreSQL database

With the database enabled, minibot can run SQL queries and list tables so you can ask questions about your data in natural language.

1. **Run PostgreSQL** (e.g. in Docker):

   ```bash
   docker run -d --name postgres -e POSTGRES_PASSWORD=trade_db -p 5432:5432 postgres
   ```

2. **Set environment variables** (recommended so the password is not in config):

   ```bash
   export DB_HOST=localhost
   export DB_PORT=5432
   export DB_NAME=postgres
   export DB_USER=postgres
   export DB_PASSWORD=trade_db
   ```

   These override any `db` section in config.

3. **Enable in config** — Add to `~/.minibot/config.json`:

   ```json
   "db": {
     "enabled": true,
     "host": "localhost",
     "port": 5432,
     "name": "postgres",
     "user": "postgres",
     "password": ""
   }
   ```

   Leave `password` empty and set `DB_PASSWORD` in the environment, or put the password here if you prefer.

4. **Chat** — e.g. “What tables are in the database?”, “Run SELECT * FROM users LIMIT 5”, “How many rows are in orders?”.

**Tools:** `db_list_tables`, `db_run_query`, `db_run_query_with_params`, `db_execute`.

---

## Weather

Current weather for any city, no API key required (uses [Open-Meteo](https://open-meteo.com/)).

1. Add to `~/.minibot/config.json`:
   ```json
   "weather": {
     "enabled": true
   }
   ```
2. Ask the agent: e.g. “What’s the weather in London?”, “Weather in Tokyo”.

**Tool:** `get_weather(location)`.

---

## Brave Search (web + news)

Enable web and news search so the agent can look up current information and headlines. One API key for both. Requires a [Brave Search API key](https://api.search.brave.com/).

1. Get an API key from the [Brave Search API dashboard](https://api-dashboard.search.brave.com/).
2. Add to `~/.minibot/config.json`:
   ```json
   "brave_search": {
     "enabled": true,
     "api_key": "YOUR_BRAVE_SEARCH_API_KEY"
   }
   ```
   Or set the key via environment (recommended so it’s not in config):  
   `export BRAVE_SEARCH_API_KEY=your_key` and in config only: `"brave_search": { "enabled": true }`.
3. Ask the agent anything that needs web results, e.g. “What’s the latest news on X?”, “Search for Python asyncio tutorials.”

**Tools:** `brave_web_search(query)` (web), `brave_news_search(query)` (news).

**Security:** Do not commit your API key. Prefer `BRAVE_SEARCH_API_KEY` in the environment.

---

## NewsAPI.org

Get news search and top headlines from [NewsAPI.org](https://newsapi.org/) (free tier available).

1. Get an API key at [newsapi.org/register](https://newsapi.org/register).
2. Add to `~/.minibot/config.json`:
   ```json
   "newsapi": {
     "enabled": true,
     "api_key": "YOUR_NEWSAPI_KEY"
   }
   ```
   Or set the key via environment: `export NEWSAPI_API_KEY=your_key` and in config only: `"newsapi": { "enabled": true }`.
3. Ask the agent for news or headlines, e.g. “News about Bitcoin”, “Top headlines in the US”, “Business headlines UK.”

**Tools:** `newsapi_search(query)` (search articles), `newsapi_top_headlines(country, category)` (top headlines by country/category).

Free tier has rate limits. Do not commit your API key.

---

## Alpha Vantage

Get stock quotes and symbol search from [Alpha Vantage](https://www.alphavantage.co/) (free tier: 25 requests/day).

1. Get an API key at [alphavantage.co/support/#api-key](https://www.alphavantage.co/support/#api-key).
2. Add to `~/.minibot/config.json`:
   ```json
   "alphavantage": {
     "enabled": true,
     "api_key": "YOUR_ALPHAVANTAGE_KEY"
   }
   ```
   Or set via environment: `export ALPHAVANTAGE_API_KEY=your_key` and in config: `"alphavantage": { "enabled": true }`.
3. Ask the agent for stock prices or to find symbols, e.g. “Quote for AAPL”, “What’s the ticker for Tesla?”, “Find stock symbol for Apple.”

**Tools:** `alphavantage_quote(symbol)` (real-time quote), `alphavantage_symbol_search(keywords)` (find ticker by company name).

Free tier is rate-limited. Do not commit your API key.

---

## FRED (Federal Reserve Economic Data)

Query economic data (GDP, unemployment, inflation, interest rates) from [FRED](https://fred.stlouisfed.org/) at the St. Louis Fed.

1. Get an API key at [fred.stlouisfed.org/docs/api/api_key.html](https://fred.stlouisfed.org/docs/api/api_key.html).
2. Add to `~/.minibot/config.json`:
   ```json
   "fred": {
     "enabled": true,
     "api_key": "YOUR_FRED_API_KEY"
   }
   ```
   Or set via environment: `export FRED_API_KEY=your_key` and in config: `"fred": { "enabled": true }`.
3. Ask the agent for economic data, e.g. “Latest GDP”, “Unemployment rate”, “Search FRED for inflation”, “Federal funds rate.”

**Tools:** `fred_series_search(search_text)` (find series by keyword), `fred_series_observations(series_id, limit)` (get latest data for a series).

Do not commit your API key.

---

## Google (Gmail & Calendar)

Read Gmail and add events or reminders to Google Calendar. Uses OAuth 2.0 (one-time sign-in in the browser).

1. **Google Cloud Console**: Create a project, enable **Gmail API** and **Google Calendar API**, create **OAuth 2.0 Client ID** (Desktop app), download the client secret JSON.
2. **Config** — Add to `~/.minibot/config.json`:
   ```json
   "google": {
     "enabled": true,
     "credentials_file": "/path/to/client_secret_....json",
     "token_file": "~/.minibot/google_token.json"
   }
   ```
   Or set `GOOGLE_CREDENTIALS_FILE` and optionally `GOOGLE_TOKEN_FILE` in the environment.
3. **Authorize** — Run once (opens browser to sign in):
   ```bash
   minibot google-auth
   ```
4. Ask the agent to read emails (“Check my inbox”, “Unread emails”), add meetings (“Add meeting tomorrow 2pm”), or list calendar (“What’s on my calendar this week?”).

**Tools:** `gmail_list_messages(query)`, `gmail_get_message(message_id)`, `calendar_create_event(...)`, `calendar_list_events(time_min, time_max)`.

Do not commit your credentials or token files.

---

## Commands

| Command | Description |
|---------|-------------|
| `minibot onboard` | Initialize config & workspace |
| `minibot agent -m "..."` | Send one message and print reply |
| `minibot agent` | Interactive chat |
| `minibot gateway` | Run Discord gateway |
| `minibot status` | Show config path, model, API key |
| `minibot google-auth` | Authorize Google (Gmail/Calendar); opens browser once |

---

## Troubleshooting

**`minibot: command not found`** — The CLI is only available after installing the package. From the project root:

```bash
pip install -e .
# or, if you use pip3 / python3 -m pip:
pip3 install -e .
```

This requires **Python 3.11+**. If your default `python3` is older (e.g. 3.9), install 3.11 and use it when installing, for example:

- **Homebrew:** `brew install python@3.11` then `python3.11 -m pip install -e .`
- **pyenv:** `pyenv install 3.11 && pyenv local 3.11` then `pip install -e .`

After installing, ensure the directory that contains the `minibot` script is on your `PATH` (e.g. `~/.local/bin` or your venv’s `bin`).

**Run without installing** (e.g. to try the gateway before installing): install dependencies into a venv with Python 3.11+, then from the project root:

```bash
PYTHONPATH=src python -m minibot gateway
```

---

## Security

Store your API key only in `~/.minibot/config.json` on your machine. Do not commit that file or paste keys into code.
