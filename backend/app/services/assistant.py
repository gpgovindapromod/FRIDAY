"""Deterministic fast-path / offline command processor for FRIDAY."""

from datetime import datetime
import random
import re
from typing import Any
from zoneinfo import ZoneInfo

from backend.app.core.config import settings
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
    flip_coin,
    generate_password,
    get_crypto_price,
    get_stock_price,
    get_system_info,
    get_word_definition,
    random_number,
    roll_dice,
)


def _has_word(text: str, words: list[str]) -> bool:
    pattern = r"\b(?:" + "|".join(re.escape(w) for w in words) + r")\b"
    return bool(re.search(pattern, text))


class FRIDAYAssistant:
    """Offline/deterministic command processor used as fast-path fallback."""

    def __init__(self) -> None:
        self.jokes = [
            "Why don't skeletons fight each other? They don't have the guts!",
            "What's a vampire's favorite fruit? A blood orange!",
            "Did you hear about the mathematician who's afraid of negative numbers? He'll stop at nothing to avoid them!",
            "Why did the scarecrow win an award? Because he was outstanding in his field!",
            "How does a penguin build its house? Igloos it together!",
            "Why did the bicycle fall over? Because it was two-tired!",
            "What do you call fake spaghetti? An impasta!",
            "Why don't scientists trust atoms? Because they make up everything!",
        ]

    def process_command(
        self,
        query: str,
        timezone: str | None = None,
        coords: dict[str, float] | None = None,
    ) -> str | dict[str, Any]:
        raw = query.strip()
        q = raw.lower()

        if not q:
            return "I didn't catch that. Could you please repeat?"

        if re.fullmatch(r"(hi|hello|hey)[\s,!.]*(friday)?[\s,!.]*", q):
            return random.choice([
                "At your service, Sir. All primary systems are online.",
                "Good to see you, Sir. Telemetry is nominal—how may I assist?",
                "F.R.I.D.A.Y. online and standing by. What is our first objective?",
            ])

        if "good morning" in q:
            return "Good morning! I hope you have a wonderful day ahead."
        if "good evening" in q:
            return "Good evening! How can I help you this evening?"
        if "good afternoon" in q:
            return "Good afternoon! What can I do for you today?"
        if "good night" in q:
            return "Good night! Sleep well!"

        if any(p in q for p in ["about you", "who are you", "introduce yourself", "your name"]):
            return (
                "I am F.R.I.D.A.Y., your personal AI chief-of-staff. "
                "I manage live reconnaissance, market telemetry, weather, notes, tasks, "
                "visual synthesis, and connected device operations."
            )

        if "how are you" in q:
            return "All diagnostics are within optimal parameters, Sir. Ready when you are."

        if _has_word(q, ["help", "commands"]) or "what can you do" in q:
            return (
                "Available commands:\n"
                "• Weather in <city> / current time / today's date\n"
                "• Calculate <expression> / Define <word> / What is <topic>\n"
                "• Stock price of <symbol> / Crypto price of <coin>\n"
                "• Save note <content> / Add task <task> / Remind me to <task> in <N> minutes\n"
                "• Search Google for <query> / Search YouTube for <query>\n"
                "• Generate password / Roll dice / Flip coin / News / Fact / Quote"
            )

        if _has_word(q, ["joke", "funny", "laugh"]):
            return random.choice(self.jokes)
        if _has_word(q, ["fact", "facts"]):
            return get_random_fact()
        if _has_word(q, ["quote", "inspire", "motivation"]):
            return get_random_quote()
        if _has_word(q, ["advice"]):
            return get_advice()
        if _has_word(q, ["news", "headlines", "headline"]):
            return get_news()
        if "roll dice" in q or "roll a dice" in q:
            return roll_dice()
        if "flip coin" in q or "coin flip" in q:
            return flip_coin()
        if "random number" in q:
            return random_number()

        if re.search(r"\b(what time|current time|time now|the time|time is it)\b", q) and not _has_word(q, ["remind", "reminder", "weather"]):
            try:
                now = datetime.now(ZoneInfo(timezone)) if timezone else datetime.now()
            except Exception:
                now = datetime.now()
            return f"The current time is {now.strftime('%I:%M %p')}"

        if re.search(r"\b(today'?s date|current date|the date|what day)\b", q):
            try:
                now = datetime.now(ZoneInfo(timezone)) if timezone else datetime.now()
            except Exception:
                now = datetime.now()
            return f"Today is {now.strftime('%A, %B %d, %Y')}"

        if _has_word(q, ["remind", "reminder"]):
            m = re.search(r"remind me (?:to )?(.+?)\s+(?:in|after)\s+(\d+)\s*(second|minute|hour)s?", raw, re.I)
            if not m:
                return "Say: remind me to <task> in <N> minutes."
            task, n, unit = m.group(1), int(m.group(2)), m.group(3).lower()
            seconds = n * {"second": 1, "minute": 60, "hour": 3600}[unit]
            return {
                "reply": f"Got it! I'll remind you to {task} in {n} {unit}(s).",
                "action": {"type": "reminder", "task": task, "seconds": seconds},
            }

        math_match = re.search(r"(?:calculate|compute|solve|what(?:'s| is))\s+([0-9+\-*/().xX\s]+)$", q)
        if math_match and any(op in math_match.group(1) for op in ["+", "-", "*", "/", "x", "X"]):
            return f"Result: {calculate_math_expression(math_match.group(1).strip())}"

        if _has_word(q, ["stock", "stocks"]):
            m = re.search(r"\bstock(?:\s+(?:price|info|value))?(?:\s+(?:of|for))?\s+(?!(?:price|info|value)\b)(\w[\w.\-]*)$", q)
            return get_stock_price(m.group(1).strip()) if m else "Which stock would you like to check?"

        if _has_word(q, ["crypto", "cryptocurrency"]):
            m = re.search(r"\b(?:crypto|cryptocurrency)(?:\s+(?:price|value))?(?:\s+(?:of|for))?\s+(?!(?:price|value)\b)(\w[\w.\-]*)$", q)
            return get_crypto_price(m.group(1).strip()) if m else "Which cryptocurrency would you like to check?"

        if settings.allow_local_mode and any(p in q for p in ["system info", "system information"]):
            return get_system_info()

        if any(p in q for p in ["save note", "create note", "take a note", "add note"]):
            note_match = re.search(r"(?:save|create|take a|add)\s+note\s+(.+)", raw, re.I)
            if note_match:
                content = note_match.group(1).strip()
                words = content.split()
                title = " ".join(words[:3]) if len(words) >= 3 else content
                return {
                    "reply": f"Note '{title}' saved.",
                    "action": {"type": "save_note", "title": title, "content": content},
                }
            return "What would you like to save in your note?"

        if any(p in q for p in ["show notes", "get notes", "my notes"]):
            return {"reply": "Fetching your notes...", "action": {"type": "list_notes"}}

        task_done_match = re.search(r"\b(?:done with|complete|finish|delete|remove)\s+task\s+(\d+)", q)
        if task_done_match:
            verb = "delete" if task_done_match.group(0).startswith(("delete", "remove")) else "complete"
            return {
                "reply": f"Task {task_done_match.group(1)} {verb}d.",
                "action": {"type": f"{verb}_task", "index": int(task_done_match.group(1))},
            }

        if "add task" in q or "add a task" in q:
            task_match = re.search(r"add\s+(?:a\s+)?task\s+(.+)", raw, re.I)
            if task_match:
                task = task_match.group(1).strip()
                return {"reply": f"Task '{task}' added.", "action": {"type": "add_task", "task": task}}
            return "What task would you like to add?"

        if any(p in q for p in ["show tasks", "my tasks", "get tasks"]):
            return {"reply": "Fetching your tasks...", "action": {"type": "list_tasks"}}

        if "generate password" in q:
            length_match = re.search(r"generate password (?:of )?(\d+)", q)
            return generate_password(int(length_match.group(1)) if length_match else 16)

        if "youtube" in q:
            search_query = re.sub(r"\b(search|youtube|for|on|friday)\b", "", q).strip()
            if search_query:
                return {"reply": f"Searching YouTube for: {search_query}", "action": {"type": "open_url", "url": youtube_search_url(search_query)}}
            return "What would you like me to search on YouTube?"

        if "google search" in q or "search google" in q:
            search_query = q
            for term in ["google search", "search google", "friday"]:
                search_query = search_query.replace(term, "").strip()
            return {"reply": f"Searching Google for: {search_query}", "action": {"type": "open_url", "url": google_search_url(search_query)}}

        if _has_word(q, ["weather"]):
            city_match = re.search(r"\bweather\b.*?\b(?:in|at|for)\s+(.+?)\s*[?.!]*$", q)
            if city_match:
                city = city_match.group(1).strip()
                return f"Showing weather for {city}:\n{get_weather(city, settings.openweather_api_key)}"
            if isinstance(coords, dict) and "lat" in coords and "lon" in coords:
                return get_weather_by_coords(coords["lat"], coords["lon"])
            return "Tell me a city, e.g. 'weather in London', or allow location access."

        define_match = re.search(r"(?:define|(?:meaning|definition) of)\s+([a-z'-]+)", q)
        if define_match:
            word = define_match.group(1)
            defs = get_word_definition(word)
            if "error" in defs:
                return f"Sorry, couldn't find definition for '{word}'"
            return f"Definition of '{word}':\n\n" + "\n".join(
                f"{pos}: {'; '.join(d[:2])}" for pos, d in defs.items()
            )

        wiki_match = re.match(
            r"^(?:friday\s+)?(?:wikipedia|what is|what's|who is|who's|tell me about)\s+(?:an?\s+|the\s+)?(.+)",
            q,
        )
        if wiki_match:
            search_query = wiki_match.group(1).strip(" ?!.")
            return search_wikipedia(search_query) if search_query else "What would you like to know about?"

        if _has_word(q, ["bye", "goodbye", "exit"]) or "see you" in q:
            return "Goodbye! Have a great day ahead!"
        if "thank you" in q or "thanks" in q:
            return "You're very welcome! Happy to help anytime!"

        return f"I heard: '{q}'. Try saying 'help' to see what I can do!"
