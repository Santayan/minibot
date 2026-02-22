"""Database tools for minibot: run queries and list tables."""

from minibot.config.schema import DatabaseConfig
from minibot.db import list_tables as db_list_tables
from minibot.db import run_execute, run_query


async def db_run_query(config: DatabaseConfig, query: str) -> str:
    """Run a SELECT (or read-only) query and return results as text. Use $1, $2 for parameters (pass as extra args if needed)."""
    try:
        rows = await run_query(config, query)
        if not rows:
            return "No rows returned."
        # Format as simple table: headers + rows
        keys = list(rows[0].keys())
        lines = [" | ".join(str(k) for k in keys)]
        lines.append("-" * (len(lines[0]) if lines else 0))
        for r in rows:
            lines.append(" | ".join(str(r.get(k, "")) for k in keys))
        return "\n".join(lines)
    except Exception as e:
        return f"Error: {e}"


async def db_run_query_with_params(config: DatabaseConfig, query: str, params_json: str) -> str:
    """Run a parameterized query. query uses $1, $2, ...; params_json is a JSON array of values, e.g. '[1, \"foo\"]'."""
    import json
    try:
        params = json.loads(params_json) if params_json.strip() else []
        if not isinstance(params, list):
            params = [params]
        rows = await run_query(config, query, *params)
        if not rows:
            return "No rows returned."
        keys = list(rows[0].keys())
        lines = [" | ".join(str(k) for k in keys)]
        lines.append("-" * max(len(lines[0]), 1))
        for r in rows:
            lines.append(" | ".join(str(r.get(k, "")) for k in keys))
        return "\n".join(lines)
    except json.JSONDecodeError as e:
        return f"Invalid params_json: {e}"
    except Exception as e:
        return f"Error: {e}"


async def db_list_tables_tool(config: DatabaseConfig) -> str:
    """List all tables in the public schema."""
    try:
        tables = await db_list_tables(config)
        if not tables:
            return "No tables in public schema."
        return "Tables: " + ", ".join(tables)
    except Exception as e:
        return f"Error: {e}"


async def db_execute(config: DatabaseConfig, statement: str) -> str:
    """Execute an INSERT/UPDATE/DELETE or other statement. Use $1, $2 for parameters (pass as extra if needed)."""
    try:
        result = await run_execute(config, statement)
        return result or "OK"
    except Exception as e:
        return f"Error: {e}"
