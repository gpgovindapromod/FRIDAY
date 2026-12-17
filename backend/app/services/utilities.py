"""Production utility services (finance, dictionary, conversions, crypto, security helpers)."""

import hashlib
import platform
import random
import secrets
import string
import urllib.parse
import requests

from backend.app.core.config import settings
from backend.app.core.security import validate_external_url

try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False

try:
    import pyshorteners
    SHORTENER_AVAILABLE = True
except ImportError:
    SHORTENER_AVAILABLE = False

try:
    import yfinance as yf
    YFINANCE_AVAILABLE = True
except ImportError:
    YFINANCE_AVAILABLE = False

try:
    from textblob import TextBlob
    TEXTBLOB_AVAILABLE = True
except ImportError:
    TEXTBLOB_AVAILABLE = False

_TO_M = {
    "mm": 0.001,
    "cm": 0.01,
    "m": 1.0,
    "meters": 1.0,
    "km": 1000.0,
    "inches": 0.0254,
    "feet": 0.3048,
    "yards": 0.9144,
    "miles": 1609.344,
}


def get_word_definition(word: str) -> dict:
    try:
        r = requests.get(
            f"https://api.dictionaryapi.dev/api/v2/entries/en/{urllib.parse.quote(word)}",
            timeout=8,
        )
        if r.status_code != 200:
            return {"error": "Definition not found."}
        out: dict[str, list[str]] = {}
        for entry in r.json():
            for m in entry.get("meanings", []):
                out.setdefault(m["partOfSpeech"], []).extend(
                    d["definition"] for d in m.get("definitions", [])
                )
        return out or {"error": "Definition not found."}
    except Exception as exc:
        return {"error": str(exc)}


def analyze_sentiment(text: str) -> str:
    if not TEXTBLOB_AVAILABLE:
        return "neutral"
    polarity = TextBlob(text).sentiment.polarity
    if polarity > 0:
        return "positive"
    if polarity < 0:
        return "negative"
    return "neutral"


def convert_length(value: float, from_unit: str, to_unit: str) -> float | None:
    f, t = _TO_M.get(from_unit.lower()), _TO_M.get(to_unit.lower())
    return None if f is None or t is None else value * f / t


def get_movie_info(movie_name: str) -> str:
    if not settings.omdb_api_key:
        return "Movie lookup requires OMDB_API_KEY to be configured."
    try:
        res = requests.get(
            "https://www.omdbapi.com/",
            params={"t": movie_name, "apikey": settings.omdb_api_key},
            timeout=10,
        )
        data = res.json()
        if data.get("Response") == "True":
            return (
                f"Movie: {data['Title']} ({data['Year']})\n"
                f"Rating: {data.get('imdbRating', 'N/A')}/10\n"
                f"Genre: {data.get('Genre', 'N/A')}\n"
                f"Plot: {data.get('Plot', 'N/A')}"
            )
        return f"Movie '{movie_name}' not found."
    except Exception as exc:
        return f"Error getting movie info: {exc}"


def shorten_url(long_url: str) -> str:
    if not SHORTENER_AVAILABLE:
        return "URL shortening is unavailable (install pyshorteners)."
    try:
        safe_url = validate_external_url(long_url, check_dns=True)
        short_url = pyshorteners.Shortener().tinyurl.short(safe_url)
        return f"Shortened URL: {short_url}"
    except Exception as exc:
        return f"Could not shorten URL: {exc}"


def get_stock_price(symbol: str) -> str:
    if not YFINANCE_AVAILABLE:
        return "Stock quotes unavailable (install yfinance)."
    try:
        ticker = yf.Ticker(symbol.upper())
        data = ticker.history(period="1d")
        if data.empty:
            return f"Stock symbol '{symbol}' not found."
        return (
            f"{symbol.upper()} Stock Information:\n"
            f"Current: ${data['Close'].iloc[-1]:.2f}\n"
            f"Open: ${data['Open'].iloc[-1]:.2f}\n"
            f"High: ${data['High'].iloc[-1]:.2f}\n"
            f"Low: ${data['Low'].iloc[-1]:.2f}"
        )
    except Exception as exc:
        return f"Error getting stock price: {exc}"


def get_crypto_price(crypto: str) -> str:
    crypto_map = {
        "btc": "bitcoin",
        "eth": "ethereum",
        "bitcoin": "bitcoin",
        "ethereum": "ethereum",
        "dogecoin": "dogecoin",
        "doge": "dogecoin",
        "xrp": "ripple",
        "ripple": "ripple",
    }
    crypto_id = crypto_map.get(crypto.lower(), crypto.lower())
    try:
        res = requests.get(
            "https://api.coingecko.com/api/v3/simple/price",
            params={"ids": crypto_id, "vs_currencies": "usd"},
            timeout=10,
        )
        data = res.json()
        if crypto_id in data:
            return f"{crypto_id.capitalize()} price: ${data[crypto_id]['usd']:,.2f} USD"
        return f"Cryptocurrency '{crypto}' not found."
    except Exception as exc:
        return f"Error getting crypto price: {exc}"


def currency_converter(amount: float, from_currency: str, to_currency: str) -> str:
    try:
        res = requests.get(
            f"https://api.exchangerate-api.com/v4/latest/{urllib.parse.quote(from_currency.upper())}",
            timeout=10,
        )
        data = res.json()
        rates = data.get("rates", {})
        if to_currency.upper() in rates:
            converted = amount * rates[to_currency.upper()]
            return f"{amount} {from_currency.upper()} = {converted:.2f} {to_currency.upper()}"
        return f"Currency '{to_currency}' not supported."
    except Exception as exc:
        return f"Error converting currency: {exc}"


def get_system_info() -> str:
    info = [f"OS: {platform.system()} {platform.release()} ({platform.machine()})"]
    if PSUTIL_AVAILABLE:
        mem = psutil.virtual_memory()
        disk = psutil.disk_usage("/")
        info.append(f"Memory: {mem.available // (1024**3)} GB free / {mem.total // (1024**3)} GB ({mem.percent}% used)")
        info.append(f"Disk: {disk.free // (1024**3)} GB free / {disk.total // (1024**3)} GB ({disk.percent}% used)")
        info.append(f"CPU Usage: {psutil.cpu_percent(interval=0.5)}%")
    return "\n".join(info)


def generate_password(length: int = 16) -> str:
    safe_len = max(12, min(int(length), 64))
    alphabet = string.ascii_letters + string.digits + "!@#$%^&*-_"
    pwd = "".join(secrets.choice(alphabet) for _ in range(safe_len))
    return f"Generated password ({safe_len} chars):\n{pwd}"


def hash_sha256(text: str) -> str:
    return f"SHA-256:\n{hashlib.sha256(text.encode('utf-8')).hexdigest()}"


def roll_dice(sides: int = 6, count: int = 1) -> str:
    sides = max(2, min(int(sides), 100))
    count = max(1, min(int(count), 10))
    results = [random.randint(1, sides) for _ in range(count)]
    return f"Rolled {count} d{sides}: {results} (Total: {sum(results)})"


def flip_coin() -> str:
    return f"Coin flip: {random.choice(['Heads', 'Tails'])}"


def random_number(min_val: int = 1, max_val: int = 100) -> str:
    lo, hi = min(int(min_val), int(max_val)), max(int(min_val), int(max_val))
    return f"Random number ({lo}-{hi}): {random.randint(lo, hi)}"
