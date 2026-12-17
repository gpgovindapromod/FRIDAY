"""Built-in FRIDAY tools with SSRF and input sanitization guards."""

from datetime import datetime, timedelta, timezone as dt_timezone
import httpx

from backend.app.ai.character import PERSONA_MODES, build_situational_briefing
from backend.app.ai.media import generate_image_cloudflare
from backend.app.core.config import settings
from backend.app.core.security import sanitize_package_name, sanitize_phone, validate_external_url
from backend.app.services.info import (
    calculate_math_expression,
    get_advice,
    get_news,
    get_random_fact,
    get_random_quote,
    get_weather,
    get_weather_by_coords,
    google_search_url,
    search_wikipedia,
    youtube_search_url,
)
from backend.app.services.utilities import (
    analyze_sentiment,
    convert_length,
    currency_converter,
    generate_password,
    get_crypto_price,
    get_movie_info,
    get_stock_price,
    get_system_info,
    get_word_definition,
    hash_sha256,
    shorten_url,
)
from backend.app.tools.registry import ToolContext, ToolRegistry, ToolResult


async def _web_search(query: str) -> str:
    if settings.tavily_api_key:
        async with httpx.AsyncClient(timeout=12.0) as client:
            res = await client.post(
                "https://api.tavily.com/search",
                json={"api_key": settings.tavily_api_key, "query": query, "max_results": 4},
            )
            if res.status_code == 200:
                results = res.json().get("results", [])
                if results:
                    return "\n".join(
                        f"- {r.get('title')}: {r.get('content', '')[:220]} ({r.get('url')})"
                        for r in results
                    )
    async with httpx.AsyncClient(timeout=10.0) as client:
        res = await client.get(
            "https://api.duckduckgo.com/",
            params={"q": query, "format": "json", "no_html": 1, "skip_disambig": 1},
        )
        data = res.json()
        abstract = data.get("AbstractText")
        topics = [t.get("Text") for t in data.get("RelatedTopics", [])[:4] if isinstance(t, dict) and t.get("Text")]
        parts = [p for p in [abstract, *topics] if p]
        if parts:
            return "\n".join(parts)
    return f"No instant summary found. Search URL: {google_search_url(query)}"


def build_default_registry() -> ToolRegistry:
    reg = ToolRegistry()

    reg.register(
        name="web_search",
        description="Search the live web for recent events, facts, or documentation.",
        parameters={"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]},
        handler=lambda query: _web_search(query),
    )
    reg.register(
        name="search_wikipedia",
        description="Look up a concise Wikipedia summary for a topic.",
        parameters={"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]},
        handler=lambda query: search_wikipedia(query),
    )
    reg.register(
        name="get_weather",
        description="Get current weather for a city or user's GPS coordinates.",
        parameters={"type": "object", "properties": {"city": {"type": "string"}}},
        handler=lambda ctx, city="": (
            get_weather(city, settings.openweather_api_key)
            if city
            else (
                get_weather_by_coords(ctx.coords["lat"], ctx.coords["lon"])
                if isinstance(ctx.coords, dict) and "lat" in ctx.coords and "lon" in ctx.coords
                else "No city or GPS coordinates available."
            )
        ),
    )
    reg.register(
        name="get_news",
        description="Fetch current top technology headlines.",
        parameters={"type": "object", "properties": {}},
        handler=lambda: get_news(),
    )
    reg.register(
        name="define_word",
        description="Look up English dictionary definitions for a word.",
        parameters={"type": "object", "properties": {"word": {"type": "string"}}, "required": ["word"]},
        handler=lambda word: get_word_definition(word),
    )
    reg.register(
        name="get_movie_info",
        description="Fetch movie ratings, genre, year, and plot summary from OMDB.",
        parameters={"type": "object", "properties": {"title": {"type": "string"}}, "required": ["title"]},
        handler=lambda title: get_movie_info(title),
    )
    reg.register(
        name="calculate_math",
        description="Safely evaluate arithmetic expressions (+, -, *, /, //, %, parentheses).",
        parameters={"type": "object", "properties": {"expression": {"type": "string"}}, "required": ["expression"]},
        handler=lambda expression: calculate_math_expression(expression),
    )
    reg.register(
        name="convert_length",
        description="Convert between mm, cm, m, meters, km, inches, feet, yards, and miles.",
        parameters={
            "type": "object",
            "properties": {
                "value": {"type": "number"},
                "from_unit": {"type": "string"},
                "to_unit": {"type": "string"},
            },
            "required": ["value", "from_unit", "to_unit"],
        },
        handler=lambda value, from_unit, to_unit: (
            f"{value} {from_unit} = {res:.4g} {to_unit}"
            if (res := convert_length(float(value), from_unit, to_unit)) is not None
            else f"Unsupported length units: {from_unit} -> {to_unit}"
        ),
    )
    reg.register(
        name="generate_password",
        description="Generate a cryptographically secure random password.",
        parameters={"type": "object", "properties": {"length": {"type": "integer", "minimum": 12, "maximum": 64}}},
        handler=lambda length=16: generate_password(length),
    )
    reg.register(
        name="hash_text",
        description="Generate a SHA-256 cryptographic digest for text.",
        parameters={"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]},
        handler=lambda text: hash_sha256(text),
    )
    reg.register(
        name="shorten_url",
        description="Shorten a public http/https URL via TinyURL.",
        parameters={"type": "object", "properties": {"url": {"type": "string"}}, "required": ["url"]},
        handler=lambda url: shorten_url(url),
    )
    reg.register(
        name="analyze_sentiment",
        description="Analyze sentiment polarity of text.",
        parameters={"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]},
        handler=lambda text: analyze_sentiment(text),
    )
    reg.register(
        name="get_inspiration",
        description="Fetch a random fact, motivational quote, or piece of advice.",
        parameters={
            "type": "object",
            "properties": {"kind": {"type": "string", "enum": ["fact", "quote", "advice"]}},
            "required": ["kind"],
        },
        handler=lambda kind: get_random_fact() if kind == "fact" else get_random_quote() if kind == "quote" else get_advice(),
    )
    reg.register(
        name="get_stock_price",
        description="Get current stock quote for a ticker symbol (e.g. AAPL, NVDA).",
        parameters={"type": "object", "properties": {"symbol": {"type": "string"}}, "required": ["symbol"]},
        handler=lambda symbol: get_stock_price(symbol),
    )
    reg.register(
        name="get_crypto_price",
        description="Get current USD price for a cryptocurrency (bitcoin, ethereum, dogecoin, xrp).",
        parameters={"type": "object", "properties": {"coin": {"type": "string"}}, "required": ["coin"]},
        handler=lambda coin: get_crypto_price(coin),
    )
    reg.register(
        name="convert_currency",
        description="Convert an amount between ISO currency codes (e.g. USD to INR).",
        parameters={
            "type": "object",
            "properties": {
                "amount": {"type": "number"},
                "from_currency": {"type": "string"},
                "to_currency": {"type": "string"},
            },
            "required": ["amount", "from_currency", "to_currency"],
        },
        handler=lambda amount, from_currency, to_currency: currency_converter(float(amount), from_currency, to_currency),
    )
    reg.register(
        name="save_note",
        description="Save a persistent note synced across Web and Android.",
        parameters={
            "type": "object",
            "properties": {"title": {"type": "string"}, "content": {"type": "string"}},
            "required": ["title", "content"],
        },
        handler=lambda ctx, title, content: ToolResult(
            output=f"Saved note '{title}'.",
            action={"type": "sync_notes"},
        ) if ctx.memory.save_note(ctx.user_id, title[:120], content[:5000]) else ToolResult(output="Failed to save note."),
    )
    reg.register(
        name="list_notes",
        description="List the user's saved notes.",
        parameters={"type": "object", "properties": {}},
        handler=lambda ctx: ctx.memory.list_notes(ctx.user_id, limit=20),
    )
    reg.register(
        name="add_task",
        description="Add a task to the user's synced to-do list.",
        parameters={
            "type": "object",
            "properties": {
                "task": {"type": "string"},
                "priority": {"type": "integer", "minimum": 1, "maximum": 3},
                "due_date": {"type": "string"},
            },
            "required": ["task"],
        },
        handler=lambda ctx, task, priority=1, due_date="": ToolResult(
            output=f"Added task: {task}",
            action={"type": "sync_tasks"},
        ) if ctx.memory.add_task(ctx.user_id, task[:500], priority, due_date[:40]) else ToolResult(output="Failed."),
    )
    reg.register(
        name="list_tasks",
        description="List pending and completed tasks.",
        parameters={"type": "object", "properties": {"include_completed": {"type": "boolean"}}},
        handler=lambda ctx, include_completed=False: ctx.memory.list_tasks(ctx.user_id, include_completed=include_completed),
    )
    reg.register(
        name="complete_task",
        description="Mark a task ID as completed.",
        parameters={"type": "object", "properties": {"task_id": {"type": "integer"}}, "required": ["task_id"]},
        handler=lambda ctx, task_id: ToolResult(
            output="Task marked complete." if ctx.memory.complete_task(ctx.user_id, int(task_id)) else f"Task {task_id} not found.",
            action={"type": "sync_tasks"},
        ),
    )
    reg.register(
        name="delete_task",
        description="Delete a task by its numeric ID.",
        parameters={"type": "object", "properties": {"task_id": {"type": "integer"}}, "required": ["task_id"]},
        handler=lambda ctx, task_id: ToolResult(
            output="Task deleted." if ctx.memory.delete_task(ctx.user_id, int(task_id)) else f"Task {task_id} not found.",
            action={"type": "sync_tasks"},
        ),
    )
    reg.register(
        name="add_contact",
        description="Save a contact to the user's synced directory.",
        parameters={
            "type": "object",
            "properties": {"name": {"type": "string"}, "phone": {"type": "string"}, "email": {"type": "string"}},
            "required": ["name"],
        },
        handler=lambda ctx, name, phone="", email="": ctx.memory.add_contact(ctx.user_id, name[:120], phone[:30], email[:120]),
    )
    reg.register(
        name="find_contact",
        description="Search saved contacts by name.",
        parameters={"type": "object", "properties": {"name": {"type": "string"}}, "required": ["name"]},
        handler=lambda ctx, name: ctx.memory.find_contacts(ctx.user_id, name),
    )
    reg.register(
        name="set_reminder",
        description="Schedule a reminder after N seconds.",
        parameters={
            "type": "object",
            "properties": {"task": {"type": "string"}, "seconds": {"type": "integer", "minimum": 1}},
            "required": ["task", "seconds"],
        },
        handler=lambda ctx, task, seconds: _create_reminder(ctx, task, int(seconds)),
    )
    reg.register(
        name="remember_fact",
        description="Store a user preference, habit, or personal fact into long-term memory.",
        parameters={
            "type": "object",
            "properties": {
                "fact": {"type": "string"},
                "category": {"type": "string", "enum": ["preference", "work", "personal", "general"]},
            },
            "required": ["fact"],
        },
        handler=lambda ctx, fact, category="general": ctx.memory.remember(ctx.user_id, fact[:1000], category),
    )
    reg.register(
        name="recall_memories",
        description="Search long-term semantic memory for relevant facts.",
        parameters={"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]},
        handler=lambda ctx, query: ctx.memory.recall(ctx.user_id, query, limit=5),
    )
    reg.register(
        name="open_url",
        description="Open a safe http/https web URL, Google search, or YouTube search on the client.",
        parameters={
            "type": "object",
            "properties": {
                "url": {"type": "string"},
                "search_youtube": {"type": "string"},
                "search_google": {"type": "string"},
            },
        },
        handler=_handle_open_url,
    )
    reg.register(
        name="android_device_action",
        description=(
            "Execute a native Android device action: set_alarm (hour, minute, label), "
            "open_app (package_or_name), dial_call (phone), send_sms (phone, message), or share_text (text)."
        ),
        parameters={
            "type": "object",
            "properties": {
                "action_name": {
                    "type": "string",
                    "enum": ["set_alarm", "open_app", "dial_call", "send_sms", "share_text"],
                },
                "params": {"type": "object"},
            },
            "required": ["action_name", "params"],
        },
        handler=_handle_android_action,
    )
    reg.register(
        name="generate_image",
        description="Generate an AI image from a text prompt using Flux-1-Schnell.",
        parameters={"type": "object", "properties": {"prompt": {"type": "string"}}, "required": ["prompt"]},
        handler=_handle_generate_image,
    )
    reg.register(
        name="update_persona_preferences",
        description=(
            "Update how F.R.I.D.A.Y. addresses the user (e.g. 'Sir', 'Boss', name), switch persona mode "
            "(friday_classic, tactical_brief, deep_architect, witty_banter), or set home_city."
        ),
        parameters={
            "type": "object",
            "properties": {
                "address_as": {"type": "string"},
                "persona_mode": {
                    "type": "string",
                    "enum": list(PERSONA_MODES.keys()),
                },
                "home_city": {"type": "string"},
            },
        },
        handler=lambda ctx, address_as=None, persona_mode=None, home_city=None: ToolResult(
            output=f"Updated preferences: {ctx.memory.update_preferences(ctx.user_id, address_as=address_as, persona_mode=persona_mode, home_city=home_city)}",
            action={"type": "sync_preferences"},
        ),
    )
    reg.register(
        name="get_status_briefing",
        description="Generate a F.R.I.D.A.Y. situational briefing covering time, weather, pending tasks, and due reminders.",
        parameters={"type": "object", "properties": {}},
        handler=lambda ctx: build_situational_briefing(
            prefs=ctx.memory.get_preferences(ctx.user_id),
            pending_tasks=ctx.memory.list_tasks(ctx.user_id, include_completed=False, limit=10),
            due_reminders=ctx.memory.pop_due_reminders(ctx.user_id),
            timezone=ctx.timezone,
            coords=ctx.coords,
        )["briefing"],
    )
    reg.register(
        name="get_system_info",
        description="Get host OS, CPU, RAM, and disk metrics when local mode is enabled.",
        parameters={"type": "object", "properties": {}},
        handler=lambda ctx: (
            get_system_info()
            if (ctx.allow_local or settings.allow_local_mode)
            else "Local system metrics are disabled."
        ),
    )

    return reg


def _create_reminder(ctx: ToolContext, task: str, seconds: int) -> ToolResult:
    safe_seconds = max(1, min(seconds, 31_536_000))
    trigger_at = (datetime.now(dt_timezone.utc) + timedelta(seconds=safe_seconds)).isoformat()
    ctx.memory.add_reminder(ctx.user_id, task[:300], trigger_at)
    return ToolResult(
        output=f"Reminder scheduled for '{task}' in {safe_seconds} seconds.",
        action={"type": "reminder", "task": task[:300], "seconds": safe_seconds, "trigger_at": trigger_at},
    )


def _handle_open_url(url: str = "", search_youtube: str = "", search_google: str = "") -> ToolResult:
    target = url
    if search_youtube:
        target = youtube_search_url(search_youtube)
    elif search_google:
        target = google_search_url(search_google)
    if not target:
        return ToolResult(output="No URL or search query provided.")
    safe_url = validate_external_url(target, check_dns=False)
    return ToolResult(output=f"Opening {safe_url}", action={"type": "open_url", "url": safe_url})


async def _handle_generate_image(prompt: str) -> ToolResult:
    img_b64 = await generate_image_cloudflare(prompt)
    if not img_b64:
        return ToolResult(output="Image generation unavailable. Configure CLOUDFLARE_API_TOKEN and CLOUDFLARE_ACCOUNT_ID.")
    mime_type = "image/jpeg" if img_b64.startswith("/9j/") else "image/png"
    return ToolResult(
        output=f"Generated image for: {prompt}",
        action={"type": "generated_image", "prompt": prompt[:300], "mime_type": mime_type, "data_base64": img_b64},
    )


def _handle_android_action(ctx: ToolContext, action_name: str, params: dict) -> ToolResult:
    safe_params = dict(params or {})
    if action_name in {"dial_call", "send_sms"} and "phone" in safe_params:
        safe_params["phone"] = sanitize_phone(str(safe_params["phone"]))
    if action_name == "open_app" and "package_or_name" in safe_params:
        safe_params["package_or_name"] = sanitize_package_name(str(safe_params["package_or_name"]))
    needs_confirm = action_name in {"dial_call", "send_sms"}
    action_payload = {"type": f"android_{action_name}", **safe_params}
    if needs_confirm:
        action_payload["requires_confirmation"] = True
    return ToolResult(
        output=f"Prepared Android action '{action_name}'.",
        action=action_payload,
        requires_confirmation=needs_confirm,
    )
