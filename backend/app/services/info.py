"""Information retrieval & safe arithmetic services (weather, Wikipedia, news, facts, quotes, math)."""

import ast
import operator
import urllib.parse
import requests

_HEADERS = {"User-Agent": "FRIDAY-Assistant/2.0"}
_SESSION = requests.Session()
_SESSION.headers.update(_HEADERS)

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


def _eval_ast(node: ast.AST) -> float | int:
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _SAFE_OPERATORS:
        return _SAFE_OPERATORS[type(node.op)](_eval_ast(node.left), _eval_ast(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _SAFE_OPERATORS:
        return _SAFE_OPERATORS[type(node.op)](_eval_ast(node.operand))
    raise ValueError("Unsupported expression")


def calculate_math_expression(expression: str) -> str:
    """Safely evaluate basic arithmetic via AST without eval()."""
    try:
        cleaned = expression.replace("x", "*").replace("X", "*").strip()
        tree = ast.parse(cleaned, mode="eval")
        return str(_eval_ast(tree.body))
    except Exception:
        return "Sorry, I could not calculate that."


def google_search_url(query: str) -> str:
    return f"https://www.google.com/search?q={urllib.parse.quote_plus(query)}"


def youtube_search_url(query: str) -> str:
    return f"https://www.youtube.com/results?search_query={urllib.parse.quote_plus(query)}"


def get_weather_by_coords(lat: float, lon: float) -> str:
    """Fetch current weather from Open-Meteo using latitude and longitude."""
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
    except Exception as exc:
        return f"Could not retrieve weather data: {exc}"


def get_weather(city: str, api_key: str = "") -> str:
    """Get weather using OpenWeatherMap if configured, otherwise free Open-Meteo."""
    if api_key:
        try:
            response = _SESSION.get(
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

    try:
        geo = _SESSION.get(
            "https://geocoding-api.open-meteo.com/v1/search",
            params={"name": city, "count": 1},
            timeout=10,
        ).json()
        results = geo.get("results")
        if not results:
            return f"Sorry, I could not find the city '{city}'."
        loc = results[0]
        weather = _SESSION.get(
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
    except Exception as exc:
        return f"Could not retrieve weather data: {exc}"


def search_wikipedia(query: str) -> str:
    """Fetch a concise summary using Wikipedia's REST v1 API."""
    try:
        slug = urllib.parse.quote(query.strip().replace(" ", "_"))
        url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{slug}"
        res = _SESSION.get(url, timeout=10)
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
    except Exception as exc:
        return f"An error occurred while searching Wikipedia: {exc}"


def get_random_fact() -> str:
    try:
        res = _SESSION.get(
            "https://uselessfacts.jsph.pl/api/v2/facts/random",
            params={"language": "en"},
            timeout=8,
        ).json()
        return f"Fact: {res.get('text', 'No fact found.')}"
    except Exception as exc:
        return f"Could not fetch a fact right now: {exc}"


def get_random_quote() -> str:
    try:
        res = _SESSION.get("https://zenquotes.io/api/random", timeout=8).json()
        if isinstance(res, list) and res:
            return f"\"{res[0].get('q')}\" — {res[0].get('a')}"
        return "Could not fetch a quote right now."
    except Exception as exc:
        return f"Could not fetch a quote right now: {exc}"


def get_advice() -> str:
    try:
        res = _SESSION.get("https://api.adviceslip.com/advice", timeout=8).json()
        return f"Advice: {res.get('slip', {}).get('advice', 'Stay curious!')}"
    except Exception as exc:
        return f"Could not fetch advice right now: {exc}"


def get_news() -> str:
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
        return "Tech Headlines:\n" + "\n".join(lines)
    except Exception as exc:
        return f"Could not fetch news right now: {exc}"
