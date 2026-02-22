"""Gmail and Google Calendar tools for minibot."""

import asyncio
import base64

from minibot.google_auth import get_credentials


def _gmail_list_sync(credentials_path: str, token_path: str, query: str, max_results: int):
    """Sync Gmail list; run in thread."""
    from googleapiclient.discovery import build
    creds = get_credentials(credentials_path, token_path)
    service = build("gmail", "v1", credentials=creds)
    result = service.users().messages().list(userId="me", q=query or None, maxResults=max_results).execute()
    messages = result.get("messages") or []
    out = []
    for m in messages:
        msg = service.users().messages().get(userId="me", id=m["id"], format="metadata", metadataHeaders=["From", "Subject", "Date"]).execute()
        headers = {h["name"]: h["value"] for h in msg.get("payload", {}).get("headers", [])}
        from_ = headers.get("From", "")
        subj = headers.get("Subject", "")
        date = headers.get("Date", "")
        snippet = (msg.get("snippet") or "").strip()[:200]
        out.append(f"From: {from_}\nSubject: {subj}\nDate: {date}\n{snippet}")
    return "\n\n---\n\n".join(out) if out else "No messages found."


def _gmail_get_message_sync(credentials_path: str, token_path: str, message_id: str):
    """Sync get one Gmail message body; run in thread."""
    from googleapiclient.discovery import build
    creds = get_credentials(credentials_path, token_path)
    service = build("gmail", "v1", credentials=creds)
    msg = service.users().messages().get(userId="me", id=message_id, format="full").execute()
    headers = {h["name"]: h["value"] for h in msg.get("payload", {}).get("headers", [])}
    from_ = headers.get("From", "")
    subj = headers.get("Subject", "")
    date = headers.get("Date", "")
    body = ""
    payload = msg.get("payload") or {}
    if "body" in payload and payload["body"].get("data"):
        body = base64.urlsafe_b64decode(payload["body"]["data"]).decode("utf-8", errors="replace")
    elif "parts" in payload:
        for part in payload["parts"]:
            if part.get("mimeType") == "text/plain" and part.get("body", {}).get("data"):
                body = base64.urlsafe_b64decode(part["body"]["data"]).decode("utf-8", errors="replace")
                break
    return f"From: {from_}\nSubject: {subj}\nDate: {date}\n\n{body}" if body else f"From: {from_}\nSubject: {subj}\nDate: {date}\n(No text body)"


def _calendar_create_event_sync(credentials_path: str, token_path: str, summary: str, start_time: str, end_time: str, description: str, reminders_minutes: list[int]):
    """Sync create Calendar event; run in thread."""
    from googleapiclient.discovery import build
    creds = get_credentials(credentials_path, token_path)
    service = build("calendar", "v3", credentials=creds)
    body = {
        "summary": summary or "Event",
        "description": description or "",
        "start": {"dateTime": start_time, "timeZone": "UTC"},
        "end": {"dateTime": end_time, "timeZone": "UTC"},
    }
    if reminders_minutes:
        body["reminders"] = {"useDefault": False, "overrides": [{"method": "popup", "minutes": m} for m in reminders_minutes[:5]]}
    event = service.events().insert(calendarId="primary", body=body).execute()
    return f"Created event: {event.get('htmlLink', '')}"


def _calendar_list_events_sync(credentials_path: str, token_path: str, time_min: str, time_max: str, max_results: int):
    """Sync list Calendar events; run in thread."""
    from googleapiclient.discovery import build
    creds = get_credentials(credentials_path, token_path)
    service = build("calendar", "v3", credentials=creds)
    result = service.events().list(
        calendarId="primary",
        timeMin=time_min,
        timeMax=time_max,
        maxResults=max_results,
        singleEvents=True,
        orderBy="startTime",
    ).execute()
    events = result.get("items") or []
    out = []
    for e in events:
        start = (e.get("start") or {}).get("dateTime") or (e.get("start") or {}).get("date") or "?"
        summary = e.get("summary") or "(no title)"
        out.append(f"{start}: {summary}")
    return "\n".join(out) if out else "No events in range."


async def gmail_list_messages(credentials_path: str, token_path: str, query: str = "", max_results: int = 10) -> str:
    """List Gmail messages. query: Gmail search (e.g. is:unread, from:user@example.com)."""
    if not (credentials_path or "").strip():
        return "Google credentials not configured (credentials_file missing)."
    try:
        return await asyncio.to_thread(_gmail_list_sync, credentials_path, token_path, query or "", max_results)
    except FileNotFoundError as e:
        return str(e)
    except Exception as e:
        return f"Gmail error: {e}"


async def gmail_get_message(credentials_path: str, token_path: str, message_id: str) -> str:
    """Get full body of one Gmail message by ID (from gmail_list_messages)."""
    if not (credentials_path or "").strip():
        return "Google credentials not configured."
    try:
        return await asyncio.to_thread(_gmail_get_message_sync, credentials_path, token_path, message_id)
    except Exception as e:
        return f"Gmail error: {e}"


async def calendar_create_event(
    credentials_path: str,
    token_path: str,
    summary: str,
    start_time: str,
    end_time: str,
    description: str = "",
    reminders_minutes: str = "10,0",
) -> str:
    """Create a Google Calendar event. start_time and end_time in ISO format (e.g. 2025-02-15T14:00:00Z). reminders_minutes: comma-separated (e.g. 10,0 for 10 min and at time)."""
    if not (credentials_path or "").strip():
        return "Google credentials not configured."
    try:
        mins = [int(x.strip()) for x in reminders_minutes.split(",") if x.strip()]
    except ValueError:
        mins = [10, 0]
    try:
        return await asyncio.to_thread(
            _calendar_create_event_sync,
            credentials_path,
            token_path,
            summary or "Event",
            start_time,
            end_time,
            description or "",
            mins,
        )
    except Exception as e:
        return f"Calendar error: {e}"


async def calendar_list_events(credentials_path: str, token_path: str, time_min: str, time_max: str, max_results: int = 10) -> str:
    """List Google Calendar events between time_min and time_max (ISO format)."""
    if not (credentials_path or "").strip():
        return "Google credentials not configured."
    try:
        return await asyncio.to_thread(_calendar_list_events_sync, credentials_path, token_path, time_min, time_max, max_results)
    except Exception as e:
        return f"Calendar error: {e}"
