"""Discord gateway: forward messages to AgentLoop and send replies."""

import asyncio
import os
import sys
from datetime import datetime
from typing import TYPE_CHECKING

import discord

if TYPE_CHECKING:
    from minibot.agent.loop import AgentLoop
    from minibot.config.schema import Config, DiscordConfig

DISCORD_MESSAGE_LIMIT = 2000
DEBUG = os.environ.get("MINIBOT_DISCORD_DEBUG", "").lower() in ("1", "true", "yes")


def _chunk_message(text: str, limit: int = DISCORD_MESSAGE_LIMIT) -> list[str]:
    """Split text into chunks at or under limit, trying to break at newlines."""
    if len(text) <= limit:
        return [text] if text else []
    chunks = []
    rest = text
    while rest:
        if len(rest) <= limit:
            chunks.append(rest)
            break
        segment = rest[:limit]
        last_newline = segment.rfind("\n")
        if last_newline > limit // 2:
            cut = last_newline + 1
        else:
            cut = limit
        chunks.append(rest[:cut])
        rest = rest[cut:].lstrip("\n") if rest[cut:].startswith("\n") else rest[cut:]
    return chunks


def _allowed_user_ids(dc: "DiscordConfig") -> set[str]:
    """Normalize allow_from to a set of string IDs (handles JSON numbers)."""
    out: set[str] = set()
    for x in dc.allow_from or []:
        out.add(str(x).strip())
    return out


def _allowed_channel_ids(dc: "DiscordConfig") -> set[str]:
    """Normalize allow_channels to a set of string IDs (handles JSON numbers)."""
    out: set[str] = set()
    for x in dc.allow_channels or []:
        out.add(str(x).strip())
    return out


HEARTBEAT_OK_TOKEN = "HEARTBEAT_OK"


def _is_heartbeat_ack(reply: str, ack_max_chars: int) -> bool:
    """True if reply is effectively HEARTBEAT_OK (ack, do not deliver)."""
    text = reply.strip()
    if not text:
        return True
    upper = text.upper()
    if upper.startswith(HEARTBEAT_OK_TOKEN):
        text = text[len(HEARTBEAT_OK_TOKEN) :].strip()
        upper = text.upper()
    if upper.endswith(HEARTBEAT_OK_TOKEN):
        text = text[: -len(HEARTBEAT_OK_TOKEN)].strip()
    return len(text) <= ack_max_chars


def _in_active_hours(start: str, end: str) -> bool:
    """True if current time is inside [start, end) (HH:MM). Empty start/end = no limit."""
    if not start and not end:
        return True
    try:
        now = datetime.now().time()
        if start:
            t_start = datetime.strptime(start.strip(), "%H:%M").time()
        else:
            t_start = datetime.min.time()
        if end:
            t_end = datetime.strptime(end.strip(), "%H:%M").time()
        else:
            t_end = datetime.max.time()
        if t_start <= t_end:
            return t_start <= now < t_end
        return now >= t_start or now < t_end
    except (ValueError, AttributeError):
        return True


async def run_discord_gateway(config: "Config", agent_loop: "AgentLoop") -> None:
    """Run the Discord client; blocks until the bot is stopped."""
    dc = config.discord
    token = (dc.token or "").strip()
    if not token:
        raise ValueError("Discord token is required when discord.enabled is True")

    # Explicit intents: receive messages in guilds and DMs, and read message content
    intents = discord.Intents.default()
    intents.message_content = True
    intents.messages = True

    allowed_ids = _allowed_user_ids(dc)
    allowed_channel_ids = _allowed_channel_ids(dc)
    last_channel_ref: list = [None]  # [0] = last channel that sent a message (for heartbeat alerts)

    async def on_message(message: discord.Message) -> None:
        if message.author.bot:
            return
        def _debug(msg: str) -> None:
            if DEBUG:
                print(msg, flush=True)

        _debug(f"[Discord] message from {message.author} in {message.channel} (guild={message.guild})")
        # In a guild (server channel): optionally respond only when @mentioned
        if message.guild is not None and dc.respond_only_when_mentioned:
            bot_id = message.client.user.id if message.client.user else None
            mentioned_ids = {m.id for m in message.mentions}
            # Fallback: Discord may not populate message.mentions; check content for <@!BOT_ID>
            content_raw = (message.content or "").strip()
            mention_in_content = bot_id is not None and (
                f"<@{bot_id}>" in content_raw or f"<@!{bot_id}>" in content_raw
            )
            bot_mentioned = (
                bot_id is not None
                and (bot_id in mentioned_ids or mention_in_content)
            )
            _debug(f"[Discord] bot_id={bot_id} mentioned_ids={mentioned_ids} mention_in_content={mention_in_content}")
            if not bot_mentioned:
                _debug("[Discord] skipped: in server and not @mentioned")
                return
            # Strip the bot mention from content so the agent gets clean text
            content = content_raw
            if message.client.user and message.client.user.mention in content:
                content = content.replace(message.client.user.mention, "", 1).strip()
            # Also strip raw <@!id> / <@id> if mention string wasn't used
            if bot_id is not None:
                for prefix in (f"<@!{bot_id}>", f"<@{bot_id}>"):
                    if content.startswith(prefix):
                        content = content[len(prefix):].strip()
                        break
            if not content:
                _debug("[Discord] skipped: no content after stripping mention")
                return
            _debug(f"[Discord] passed mention check, content={content[:80]!r}")
        else:
            content = (message.content or "").strip()
            if not content:
                return
        # Allow list (empty = allow all)
        if allowed_ids and str(message.author.id) not in allowed_ids:
            _debug(f"[Discord] skipped: author {message.author.id} not in allow_from")
            return
        # Channel allow list: only applies to guild channels; DMs (guild=None) always pass
        if message.guild is not None and allowed_channel_ids:
            channel_id_str = str(message.channel.id)
            # Threads: also allow if parent channel is in allow_channels
            parent_id = getattr(message.channel, "parent_id", None)
            parent_id_str = str(parent_id) if parent_id else None
            if channel_id_str not in allowed_channel_ids and (
                parent_id_str is None or parent_id_str not in allowed_channel_ids
            ):
                _debug(f"[Discord] skipped: channel {channel_id_str} not in allow_channels")
                return
        # Simple test: "ping" -> "pong" (no LLM) to verify bot receives and sends
        if content.lower() == "ping":
            try:
                await message.channel.send("pong")
                _debug("[Discord] sent pong")
            except Exception as e:
                _debug(f"[Discord] send failed: {e}")
            return
        last_channel_ref[0] = message.channel
        _debug(f"[Discord] processing: {content[:80]!r}...")
        session_key = f"discord:{message.channel.id}"
        try:
            response = await agent_loop.process_direct(content, session_key=session_key)
        except Exception as e:
            response = f"Error: {e!s}"
            if DEBUG:
                import traceback
                traceback.print_exc()
                sys.stdout.flush()
        if not response:
            return
        for chunk in _chunk_message(response):
            try:
                await message.channel.send(chunk)
            except Exception as e:
                _debug(f"[Discord] send failed: {e}")
                raise

    async def heartbeat_loop(
        client: discord.Client,
    ) -> None:
        """Run periodic heartbeat; send alerts to target channel or suppress HEARTBEAT_OK."""
        hb = getattr(config, "heartbeat", None)
        if not hb or not hb.enabled:
            return
        every_seconds = max(60, hb.every_minutes * 60)
        while True:
            await asyncio.sleep(every_seconds)
            if not _in_active_hours(hb.active_hours_start, hb.active_hours_end):
                continue
            try:
                reply = await agent_loop.process_direct(
                    hb.prompt,
                    session_key="heartbeat:main",
                    is_heartbeat=True,
                )
            except Exception as e:
                if DEBUG:
                    print(f"[Discord] heartbeat error: {e}", flush=True)
                continue
            if _is_heartbeat_ack(reply, hb.ack_max_chars):
                continue
            if hb.target == "none":
                continue
            channel = None
            if hb.target_channel_id and hb.target_channel_id.strip():
                channel = client.get_channel(int(hb.target_channel_id.strip()))
            if channel is None and hb.target == "last":
                channel = last_channel_ref[0]
            if channel is None:
                continue
            for chunk in _chunk_message(reply):
                try:
                    await channel.send(chunk)
                except Exception as e:
                    if DEBUG:
                        print(f"[Discord] heartbeat send failed: {e}", flush=True)
                    break

    class MinibotDiscordClient(discord.Client):
        async def on_ready(self) -> None:
            print(f"Discord gateway: logged in as {self.user}")
            print("  In servers: @mention the bot to chat. In DMs: just send a message.")
            print("  Send 'ping' to test (bot replies 'pong').")
            hb = getattr(config, "heartbeat", None)
            if hb and hb.enabled:
                asyncio.create_task(heartbeat_loop(self))
                print(f"  Heartbeat enabled: every {hb.every_minutes}m, target={hb.target}")

        async def on_message(self, message: discord.Message) -> None:
            await on_message(message)

    client = MinibotDiscordClient(intents=intents)
    try:
        await client.start(token)
    except discord.LoginFailure as e:
        raise SystemExit(f"Discord login failed (check your token and that the bot is not reset): {e}") from e
    except Exception as e:
        raise SystemExit(f"Discord gateway error: {e}") from e
