"""
Automations for FRIDAY Voice Assistant
"""

import datetime
import urllib.parse
import requests
from friday.features import speak

try:
    from textblob import TextBlob
except ImportError:
    TextBlob = None

try:
    import speech_recognition as sr
    SR_AVAILABLE = True
except ImportError:
    SR_AVAILABLE = False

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


def take_command():
    if not SR_AVAILABLE:
        return ""
    r = sr.Recognizer()
    try:
        with sr.Microphone() as source:
            print("Listening...")
            r.pause_threshold = 1
            audio = r.listen(source)
        query = r.recognize_google(audio, language="en-in")
        print(f"User said: {query}")
        return query.lower()
    except Exception:
        return ""


reminders = []


def set_reminder(task, time_interval):
    try:
        time_interval = int(time_interval)
    except ValueError:
        return False
    if time_interval <= 0:
        return False
    reminder_time = datetime.datetime.now() + datetime.timedelta(seconds=time_interval)
    reminders.append({"task": task, "reminder_time": reminder_time})
    return True


def check_reminders(announce=False):
    current_time = datetime.datetime.now()
    triggered = []
    for reminder in list(reminders):
        if current_time >= reminder["reminder_time"]:
            if announce:
                speak(f"Reminder: {reminder['task']}")
            reminders.remove(reminder)
            triggered.append(reminder["task"])
    return triggered


def get_word_definition(word):
    try:
        r = requests.get(
            f"https://api.dictionaryapi.dev/api/v2/entries/en/{urllib.parse.quote(word)}",
            timeout=8,
        )
        if r.status_code != 200:
            return {"error": "Definition not found."}
        out = {}
        for entry in r.json():
            for m in entry.get("meanings", []):
                out.setdefault(m["partOfSpeech"], []).extend(
                    d["definition"] for d in m.get("definitions", [])
                )
        return out or {"error": "Definition not found."}
    except Exception as e:
        return {"error": str(e)}


def analyze_sentiment(text):
    if TextBlob is None:
        return "neutral"
    polarity = TextBlob(text).sentiment.polarity
    if polarity > 0:
        return "positive"
    if polarity < 0:
        return "negative"
    return "neutral"


def convert_length(value, from_unit, to_unit):
    f, t = _TO_M.get(from_unit.lower()), _TO_M.get(to_unit.lower())
    return None if f is None or t is None else value * f / t
