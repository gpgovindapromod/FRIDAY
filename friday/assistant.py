"""
FRIDAY Voice Assistant - Core Command Processor
"""

from datetime import datetime
from zoneinfo import ZoneInfo
import os
import random
import re
import traceback

try:
    from friday.features import (
        google_search,
        youtube_search,
        get_weather,
        get_weather_by_coords,
        search_wikipedia,
        calculate_math_expression,
        get_random_fact,
        get_random_quote,
        get_advice,
        get_news,
    )
    FEATURES_AVAILABLE = True
except ImportError as e:
    print(f"Warning: Could not import friday.features: {e}")
    FEATURES_AVAILABLE = False

try:
    from friday.automations import (
        get_word_definition,
        analyze_sentiment,
        set_reminder,
        check_reminders,
    )
    AUTOMATIONS_AVAILABLE = True
except ImportError as e:
    print(f"Warning: Could not import friday.automations: {e}")
    AUTOMATIONS_AVAILABLE = False

try:
    from friday.enhanced import advanced_features
    ENHANCED_AVAILABLE = True
except ImportError as e:
    print(f"Warning: Could not import friday.enhanced: {e}")
    ENHANCED_AVAILABLE = False
    advanced_features = None

OPENWEATHER_API_KEY = os.environ.get("OPENWEATHER_API_KEY", "")
ALLOW_LOCAL = os.environ.get("FRIDAY_LOCAL_MODE") == "1"


def _has_word(text, words):
    """Return True if any whole word in `words` appears in `text`."""
    pattern = r"\b(?:" + "|".join(re.escape(w) for w in words) + r")\b"
    return bool(re.search(pattern, text))


class FRIDAYAssistant:
    """Main FRIDAY Assistant class."""

    def __init__(self):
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
        self.features = advanced_features if ENHANCED_AVAILABLE else None

    def process_command(self, query, timezone=None, coords=None):
        """Process a text/voice command and return a response string or action dict."""
        raw = query.strip()
        query = raw.lower()

        if not query:
            return "I didn't catch that. Could you please repeat?"

        if not FEATURES_AVAILABLE and _has_word(query, ["fact", "quote", "advice", "news", "weather", "wikipedia"]):
            return "That feature is currently unavailable."

        try:
            # GREETINGS (pure greetings only so "hey what's the weather" isn't swallowed)
            if re.fullmatch(r"(hi|hello|hey)[\s,!.]*(friday)?[\s,!.]*", query):
                return random.choice([
                    "Hello! How can I assist you today?",
                    "Hi there! What can I do for you?",
                    "Hey! I'm ready to assist you!",
                ])

            if "good morning" in query:
                return "Good morning! I hope you have a wonderful day ahead."

            if "good evening" in query:
                return "Good evening! How can I help you this evening?"

            if "good afternoon" in query:
                return "Good afternoon! What can I do for you today?"

            if "good night" in query:
                return "Good night! Sleep well!"

            # ABOUT FRIDAY
            if any(phrase in query for phrase in [
                "about you", "who are you", "introduce yourself",
                "what is your name", "what's your name", "whats your name", "your name"
            ]):
                return (
                    "I am FRIDAY, your AI personal assistant! I can help you with:\n\n"
                    "🔍 Web searches and information\n"
                    "🌤️ Weather updates\n"
                    "📊 System information\n"
                    "💰 Financial data (stocks, crypto)\n"
                    "🎵 Entertainment features\n"
                    "📝 Notes and tasks\n"
                    "🔐 Security tools\n"
                    "🎮 Fun and games\n\n"
                    "Just ask me what you need!"
                )

            if "how are you" in query:
                return "I'm functioning perfectly and ready to assist you! Thank you for asking."

            # HELP
            if _has_word(query, ["help", "commands"]) or "what can you do" in query:
                return (
                    "Here are some commands you can try:\n\n"
                    "📌 BASIC & FUN:\n"
                    "• \"Tell me a joke\" / \"Tell me a fact\"\n"
                    "• \"Give me a quote\" / \"Give me advice\"\n"
                    "• \"What time is it\" / \"What is today's date\"\n"
                    "• \"Roll dice\" / \"Flip coin\" / \"Random number\"\n\n"
                    "🔍 INFORMATION:\n"
                    "• \"Search Google for [query]\"\n"
                    "• \"Search YouTube for [query]\"\n"
                    "• \"What is [topic]\" (Wikipedia)\n"
                    "• \"Weather in [city]\"\n"
                    "• \"Define [word]\"\n"
                    "• \"Calculate [expression]\"\n\n"
                    "💰 FINANCIAL:\n"
                    "• \"Stock price of AAPL\"\n"
                    "• \"Crypto price of bitcoin\"\n\n"
                    "📝 PRODUCTIVITY:\n"
                    "• \"Save note [content]\" / \"Show my notes\"\n"
                    "• \"Add task [task name]\" / \"Show my tasks\"\n"
                    "• \"Remind me to [task] after [X] minutes\"\n\n"
                    "🖥️ SYSTEM & SECURITY:\n"
                    "• \"System information\"\n"
                    "• \"Take screenshot\"\n"
                    "• \"Generate password of 16\"\n\n"
                    "Try asking me anything naturally!"
                )

            # JOKES & FUN
            if _has_word(query, ["joke", "funny", "laugh"]):
                return random.choice(self.jokes)

            if _has_word(query, ["fact", "facts"]):
                if FEATURES_AVAILABLE:
                    return get_random_fact()

            if _has_word(query, ["quote", "inspire", "motivation"]):
                if FEATURES_AVAILABLE:
                    return get_random_quote()

            if _has_word(query, ["advice"]):
                if FEATURES_AVAILABLE:
                    return get_advice()

            if _has_word(query, ["news", "headlines", "headline"]):
                if FEATURES_AVAILABLE:
                    return get_news()

            if "roll dice" in query or "roll a dice" in query:
                if self.features:
                    return self.features.roll_dice()
                return f"🎲 You rolled a {random.randint(1, 6)}!"

            if "flip coin" in query or "coin flip" in query:
                if self.features:
                    return self.features.flip_coin()
                return f"🪙 Coin flip: {random.choice(['Heads', 'Tails'])}!"

            if "random number" in query:
                if self.features:
                    return self.features.random_number()
                return f"🎰 Random number: {random.randint(1, 100)}"

            # TIME & DATE
            if re.search(r"\b(what time|current time|time now|the time|time is it)\b", query) and not _has_word(query, ["remind", "reminder", "weather"]):
                try:
                    now = datetime.now(ZoneInfo(timezone)) if timezone else datetime.now()
                except Exception:
                    now = datetime.now()
                return f"⏰ The current time is {now.strftime('%I:%M %p')}"

            if re.search(r"\b(today'?s date|current date|the date|what day)\b", query):
                try:
                    now = datetime.now(ZoneInfo(timezone)) if timezone else datetime.now()
                except Exception:
                    now = datetime.now()
                return f"📅 Today is {now.strftime('%A, %B %d, %Y')}"

            # REMINDERS (client-side timer action)
            if _has_word(query, ["remind", "reminder"]):
                m = re.search(r"remind me (?:to )?(.+?)\s+(?:in|after)\s+(\d+)\s*(second|minute|hour)s?", raw, re.I)
                if not m:
                    return "Say: remind me to <task> in <N> minutes."
                task, n, unit = m.group(1), int(m.group(2)), m.group(3).lower()
                seconds = n * {"second": 1, "minute": 60, "hour": 3600}[unit]
                return {
                    "reply": f"Got it! I'll remind you to {task} in {n} {unit}(s).",
                    "action": {"type": "reminder", "task": task, "seconds": seconds},
                }

            # MATH CALCULATION
            math_match = re.search(r"(?:calculate|compute|solve|what(?:'s| is))\s+([0-9+\-*/().xX\s]+)$", query)
            if math_match and any(op in math_match.group(1) for op in ["+", "-", "*", "/", "x", "X"]):
                if FEATURES_AVAILABLE:
                    return f"🧮 Result: {calculate_math_expression(math_match.group(1).strip())}"

            # ENHANCED FEATURES
            if ENHANCED_AVAILABLE and self.features:
                if _has_word(query, ["stock", "stocks"]):
                    m = re.search(r"\bstock(?:\s+(?:price|info|value))?(?:\s+(?:of|for))?\s+(?!(?:price|info|value)\b)(\w[\w.\-]*)$", query)
                    if m:
                        return self.features.get_stock_price(m.group(1).strip())
                    return "Which stock would you like to check?"

                if _has_word(query, ["crypto", "cryptocurrency"]):
                    m = re.search(r"\b(?:crypto|cryptocurrency)(?:\s+(?:price|value))?(?:\s+(?:of|for))?\s+(?!(?:price|value)\b)(\w[\w.\-]*)$", query)
                    if m:
                        return self.features.get_crypto_price(m.group(1).strip())
                    return "Which cryptocurrency would you like to check?"

                if ALLOW_LOCAL and any(phrase in query for phrase in ["system info", "system information"]):
                    return self.features.get_system_info()

                if ALLOW_LOCAL and ("take screenshot" in query or "screenshot" in query):
                    return self.features.take_screenshot()

                if any(phrase in query for phrase in ["save note", "create note", "take a note", "add note"]):
                    note_match = re.search(r"(?:save|create|take a|add)\s+note\s+(.+)", raw, re.I)
                    if note_match:
                        content = note_match.group(1).strip()
                        words = content.split()
                        title = " ".join(words[:3]) if len(words) >= 3 else content
                        return {
                            "reply": f"✅ Note '{title}' saved.",
                            "action": {"type": "save_note", "title": title, "content": content},
                        }
                    return "What would you like to save in your note?"

                if any(phrase in query for phrase in ["show notes", "get notes", "my notes"]):
                    return {"reply": "📝 Fetching your notes...", "action": {"type": "list_notes"}}

                task_done_match = re.search(r"\b(?:done with|complete|finish|delete|remove)\s+task\s+(\d+)", query)
                if task_done_match:
                    verb = "delete" if task_done_match.group(0).startswith(("delete", "remove")) else "complete"
                    return {
                        "reply": f"✅ Task {task_done_match.group(1)} {verb}d.",
                        "action": {"type": f"{verb}_task", "index": int(task_done_match.group(1))},
                    }

                if "add task" in query or "add a task" in query:
                    task_match = re.search(r"add\s+(?:a\s+)?task\s+(.+)", raw, re.I)
                    if task_match:
                        task = task_match.group(1).strip()
                        return {
                            "reply": f"✅ Task '{task}' added.",
                            "action": {"type": "add_task", "task": task},
                        }
                    return "What task would you like to add?"

                if any(phrase in query for phrase in ["show tasks", "my tasks", "get tasks"]):
                    return {"reply": "✅ Fetching your tasks...", "action": {"type": "list_tasks"}}

                if "reminder" in query or "remind me" in query:
                    if AUTOMATIONS_AVAILABLE:
                        if "for " in query:
                            target = query.split("for ", 1)[1].strip()
                            return f"Got it! I've set a reminder for {target}."
                        if "after " in query:
                            parts = query.split("after ", 1)
                            task = parts[0].replace("remind me to ", "").replace("remind me ", "").strip()
                            time_str = parts[1].strip()
                            match = re.search(r"\d+", time_str)
                            if match:
                                t = int(match.group())
                                set_reminder(task, t * 60)
                                return f"Got it! I'll remind you to {task} in {t} minutes."
                        return "Sure, I have noted the reminder."
                    return "Reminders module is currently offline."

                if "generate password" in query:
                    length_match = re.search(r"generate password (?:of )?(\d+)", query)
                    length = int(length_match.group(1)) if length_match else 12
                    return self.features.generate_password(length)

            # YOUTUBE SEARCH
            if "youtube" in query:
                if FEATURES_AVAILABLE:
                    search_query = re.sub(r"\b(search|youtube|for|on|friday)\b", "", query).strip()
                    if search_query:
                        url = youtube_search(search_query)
                        return {
                            "reply": f"▶️ Searching YouTube for: {search_query}",
                            "action": {"type": "open_url", "url": url},
                        }
                    return "What would you like me to search on YouTube?"
                return "YouTube search feature not available."

            # GOOGLE SEARCH
            if "google search" in query or "search google" in query:
                if FEATURES_AVAILABLE:
                    search_query = query
                    for term in ["google search", "search google", "friday"]:
                        search_query = search_query.replace(term, "").strip()
                    url = google_search(search_query)
                    return {
                        "reply": f"🔍 Searching Google for: {search_query}",
                        "action": {"type": "open_url", "url": url},
                    }
                return "Google search feature not available."

            # WEATHER
            if _has_word(query, ["weather"]):
                if FEATURES_AVAILABLE:
                    city_match = re.search(r"\bweather\b.*?\b(?:in|at|for)\s+(.+?)\s*[?.!]*$", query)
                    if city_match:
                        city = city_match.group(1).strip()
                        try:
                            result = get_weather(city, OPENWEATHER_API_KEY)
                            return f"📍 Showing weather for {city}:\n{result}"
                        except Exception:
                            return f"Sorry, couldn't get weather for {city}."
                    if isinstance(coords, dict) and "lat" in coords and "lon" in coords:
                        return f"📍 {get_weather_by_coords(coords['lat'], coords['lon'])}"
                    return "Tell me a city, e.g. 'weather in London', or allow location access."
                return "Weather feature not available."

            # DEFINE WORD (before Wikipedia so "what is the meaning of X" reaches it)
            define_match = re.search(r"(?:define|(?:meaning|definition) of)\s+([a-z'-]+)", query)
            if define_match:
                if AUTOMATIONS_AVAILABLE:
                    word = define_match.group(1)
                    defs = get_word_definition(word)
                    if "error" in defs:
                        return f"Sorry, couldn't find definition for '{word}'"
                    return f"📖 Definition of '{word}':\n\n" + "\n".join(
                        f"{pos}: {'; '.join(d[:2])}" for pos, d in defs.items()
                    )
                return "Dictionary feature not available."

            # WIKIPEDIA
            wiki_match = re.match(
                r"^(?:friday\s+)?(?:wikipedia|what is|what's|who is|who's|tell me about)\s+(?:an?\s+|the\s+)?(.+)",
                query,
            )
            if wiki_match:
                if FEATURES_AVAILABLE:
                    search_query = wiki_match.group(1).strip(" ?!.")
                    if search_query:
                        try:
                            return search_wikipedia(search_query)
                        except Exception:
                            return f"Sorry, couldn't find information about {search_query}"
                    return "What would you like to know about?"
                return "Wikipedia search not available."
                return "Dictionary feature not available."

            # GOODBYE
            if _has_word(query, ["bye", "goodbye", "exit"]) or "see you" in query:
                return "Goodbye! Have a great day ahead!"

            # THANK YOU
            if "thank you" in query or "thanks" in query:
                return "You're very welcome! Happy to help anytime!"

            # DEFAULT RESPONSE
            return (
                f"I heard: '{query}'\n\n"
                "I'm not sure how to help with that yet. Try saying 'help' to see what I can do!"
            )

        except Exception as e:
            print(f"Error processing command: {e}")
            print(traceback.format_exc())
            return "Sorry, I encountered an error. Please try again or ask for 'help'."
