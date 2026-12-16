"""
Basic Features for FRIDAY Voice Assistant
Includes free, open-source, no-API-key integrations (Open-Meteo, Wikipedia REST, ZenQuotes, UselessFacts, AdviceSlip).
"""

import ast
import datetime
import operator
import urllib.parse
import webbrowser
import requests

_HEADERS = {"User-Agent": "FRIDAY-Voice-Assistant/1.0 (https://github.com/friday-assistant)"}
_SESSION = requests.Session()
_SESSION.headers.update(_HEADERS)

# pyttsx3 is a desktop/Windows-only library — skip gracefully in web/server mode
try:
    import pyttsx3
    engine = pyttsx3.init()
    voices = engine.getProperty('voices')
    if voices:
        engine.setProperty('voice', voices[0].id)
    engine.setProperty('rate', 180)
    TTS_AVAILABLE = True
except Exception:
    engine = None
    TTS_AVAILABLE = False

_SAFE_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}


def _eval_ast(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _SAFE_OPERATORS:
        return _SAFE_OPERATORS[type(node.op)](_eval_ast(node.left), _eval_ast(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _SAFE_OPERATORS:
        return _SAFE_OPERATORS[type(node.op)](_eval_ast(node.operand))
    raise ValueError("Unsupported expression")


def speak(audio):
    """Speak the given audio text (falls back to print in server mode)."""
    print(f"FRIDAY: {audio}")
    if TTS_AVAILABLE and engine:
        try:
            engine.say(audio)
            engine.runAndWait()
        except Exception:
            pass


def google_search(query):
    return f"https://www.google.com/search?q={urllib.parse.quote_plus(query)}"


def youtube_search(query):
    return f"https://www.youtube.com/results?search_query={urllib.parse.quote_plus(query)}"


def open_website(website_name):
    url = f"https://www.{website_name}.com"
    webbrowser.open(url)
    return f"Opening {website_name}"


def get_current_time():
    time_str = datetime.datetime.now().strftime("%I:%M %p")
    result = f"Sir, the time is {time_str}"
    speak(result)
    return result


def get_weather_by_coords(lat, lon):
    """Fetch current weather from Open-Meteo using client latitude/longitude."""
    try:
        weather = _SESSION.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": lat,
                "longitude": lon,
                "current": "temperature_2m,relative_humidity_2m,wind_speed_10m",
            },
            timeout=10,
        ).json()
        cur = weather.get("current", {})
        return (
            f"Current location weather: {cur.get('temperature_2m')}°C, "
            f"Humidity: {cur.get('relative_humidity_2m')}%, "
            f"Wind: {cur.get('wind_speed_10m')} km/h."
        )
    except Exception as e:
        return f"Could not retrieve weather data: {e}"


def get_weather(city, api_key=""):
    """Get weather using OpenWeatherMap if api_key is provided, otherwise free Open-Meteo (no key required)."""
    if api_key:
        try:
            response = requests.get(
                "https://api.openweathermap.org/data/2.5/weather",
                params={"appid": api_key, "q": city, "units": "metric"},
                timeout=10,
            )
            data = response.json()
            if data.get("cod") == 200:
                main = data["main"]
                return (
                    f"The temperature in {city} is {main['temp']}°C "
                    f"with {data['weather'][0]['description']}. Humidity: {main['humidity']}%."
                )
        except Exception:
            pass

    # Free Open-Meteo fallback (no API key needed)
    try:
        geo = requests.get(
            "https://geocoding-api.open-meteo.com/v1/search",
            params={"name": city, "count": 1},
            timeout=10,
        ).json()
        results = geo.get("results")
        if not results:
            return f"Sorry, I could not find the city '{city}'."
        loc = results[0]
        weather = requests.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": loc["latitude"],
                "longitude": loc["longitude"],
                "current": "temperature_2m,relative_humidity_2m,wind_speed_10m",
            },
            timeout=10,
        ).json()
        cur = weather.get("current", {})
        return (
            f"Weather in {loc['name']}, {loc.get('country', '')}: "
            f"{cur.get('temperature_2m')}°C, Humidity: {cur.get('relative_humidity_2m')}%, "
            f"Wind: {cur.get('wind_speed_10m')} km/h."
        )
    except Exception as e:
        return f"Could not retrieve weather data: {e}"


def search_wikipedia(query):
    """Fetch a concise summary using Wikipedia's official REST API."""
    try:
        slug = urllib.parse.quote(query.strip().replace(" ", "_"))
        url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{slug}"
        res = requests.get(url, headers=_HEADERS, timeout=10)
        if res.status_code == 404:
            return f"I could not find a Wikipedia page for '{query}'."
        if res.status_code != 200:
            return f"Wikipedia returned status {res.status_code} for '{query}'."
        data = res.json()
        if data.get("type") == "disambiguation":
            return f"'{query}' has multiple meanings on Wikipedia. Please be more specific."
        extract = data.get("extract")
        if extract:
            return f"According to Wikipedia: {extract}"
        return f"No summary available for '{query}'."
    except Exception as e:
        return f"An error occurred while searching Wikipedia: {e}"


def get_random_fact():
    """Fetch a random fact from UselessFacts (free, no API key)."""
    try:
        res = requests.get(
            "https://uselessfacts.jsph.pl/api/v2/facts/random",
            params={"language": "en"},
            timeout=8,
        ).json()
        return f"💡 Fact: {res.get('text', 'No fact found.')}"
    except Exception as e:
        return f"Could not fetch a fact right now: {e}"


def get_random_quote():
    """Fetch an inspirational quote from ZenQuotes (free, no API key)."""
    try:
        res = requests.get("https://zenquotes.io/api/random", timeout=8).json()
        if isinstance(res, list) and res:
            return f"💬 \"{res[0].get('q')}\" — {res[0].get('a')}"
        return "Could not fetch a quote right now."
    except Exception as e:
        return f"Could not fetch a quote right now: {e}"


def get_advice():
    """Fetch random advice from AdviceSlip (free, no API key)."""
    try:
        res = requests.get("https://api.adviceslip.com/advice", timeout=8).json()
        slip = res.get("slip", {})
        return f"🧭 Advice: {slip.get('advice', 'Stay curious!')}"
    except Exception as e:
        return f"Could not fetch advice right now: {e}"


def get_news():
    """Fetch top news headlines from Hacker News Algolia API (free, no API key)."""
    try:
        res = _SESSION.get(
            "https://hn.algolia.com/api/v1/search",
            params={"tags": "front_page", "hitsPerPage": 5},
            timeout=8,
        ).json()
        hits = res.get("hits", [])
        if not hits:
            return "No headlines available right now."
        lines = [f"• {h.get('title')}" for h in hits if h.get("title")]
        return "📰 Tech Headlines:\n" + "\n".join(lines)
    except Exception as e:
        return f"Could not fetch news right now: {e}"


def calculate_math_expression(expression):
    try:
        cleaned = expression.replace('x', '*').replace('X', '*').strip()
        tree = ast.parse(cleaned, mode='eval')
        result = _eval_ast(tree.body)
        return str(result)
    except Exception:
        return "Sorry, I could not calculate that."
