"""Private, read-only adapter for a single MCP tool. No broker account access."""
import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timezone
import hashlib
import json
import sys
import time

from mcp import ClientSession, StdioServerParameters, stdio_client
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route


@asynccontextmanager
async def connect():
    params = StdioServerParameters(command=sys.executable, args=["-m", "iran_brokers_mcp.server"])
    async with stdio_client(params) as streams:
        async with ClientSession(*streams) as session:
            await session.initialize()
            tools = (await session.list_tools()).tools
            if not any(t.name == "br_options" for t in tools):
                raise RuntimeError("br_options unavailable")
            yield session


async def query(session, symbol, side, expiry):
    result = await session.call_tool("br_options", {
        "underlying": symbol, "side": side, "expiry": expiry, "limit": 100
    }, read_timeout_seconds=35)
    if result.is_error or len(result.content) != 1 or result.content[0].type != "text":
        raise ValueError("MCP tool failed")
    raw = result.content[0].text
    obj = json.loads(raw)
    if not isinstance(obj.get("options"), list) or type(obj.get("matching")) is not int:
        raise ValueError("unexpected option chain")
    return dict(status="OK", options=obj["options"], matching=obj["matching"],
                received=datetime.now(timezone.utc).isoformat(),
                sha256=hashlib.sha256(raw.encode()).hexdigest())


@asynccontextmanager
async def lifespan(app):
    async with connect() as session:
        app.state.session = session
        app.state.cache = {}
        app.state.tasks = {}
        yield
        tasks = list(app.state.tasks.values())
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


async def refresh(state, key):
    try:
        try:
            data = await query(state.session, *key)
        except Exception:
            data = {"status":"UPSTREAM_UNAVAILABLE"}
        state.cache[key] = (time.monotonic()+ (300 if data["status"]=="OK" else 60), data)
    finally:
        state.tasks.pop(key, None)


async def chain(request):
    state = request.app.state
    key = tuple(request.query_params.get(k,"") for k in ("symbol","side","expiry"))
    if not 0 < len(key[0]) <= 100 or key[1] not in ("call","put") or len(key[2]) != 10:
        return JSONResponse({"status":"INVALID"}, status_code=400)
    state.cache = {k:v for k,v in state.cache.items() if v[0] > time.monotonic()}
    if key in state.cache:
        return JSONResponse(state.cache[key][1])
    if key not in state.tasks and len(state.tasks)<2 and len(state.cache)<128:
        state.tasks[key] = asyncio.create_task(refresh(state,key))
    return JSONResponse({"status":"PENDING"})


async def health(request):
    return JSONResponse({"status":"MCP_READY","tool":"br_options"})


app = Starlette(routes=[Route("/chain", chain), Route("/health", health)], lifespan=lifespan)
