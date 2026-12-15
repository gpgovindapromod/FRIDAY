"""
Automations for FRIDAY Voice Assistant
Desktop-only imports (pyttsx3, speech_recognition, pyautogui, selenium)
are wrapped in try/except so the web app works without them.
"""

import datetime
from textblob import TextBlob
from PyDictionary import PyDictionary
from friday.features import speak

try:
    import speech_recognition as sr
    SR_AVAILABLE = True
except ImportError:
    SR_AVAILABLE = False


def take_command():
    if not SR_AVAILABLE:
        return ""
    r = sr.Recognizer()
    try:
        with sr.Microphone() as source:
            print("Listening...")
            r.pause_threshold = 1
            audio = r.listen(source)
        query = r.recognize_google(audio, language='en-in')
        print(f"User said: {query}")
        return query.lower()
    except Exception:
        return ""


reminders = []


def set_reminder(task, time_interval):
    try:
        time_interval = int(time_interval)
    except ValueError:
        print("Invalid time interval. Please provide a valid integer.")
        return False
    if time_interval <= 0:
        print("Invalid time interval. Please provide a positive value.")
        return False
    current_time = datetime.datetime.now()
    reminder_time = current_time + datetime.timedelta(seconds=time_interval)
    reminders.append({"task": task, "reminder_time": reminder_time})
    return True


def check_reminders():
    current_time = datetime.datetime.now()
    triggered = []
    for reminder in list(reminders):
        if current_time >= reminder["reminder_time"]:
            speak(f"Reminder: {reminder['task']}")
            reminders.remove(reminder)
            triggered.append(reminder['task'])
    return triggered


def get_word_definition(word):
    dictionary = PyDictionary()
    try:
        definition = dictionary.meaning(word)
        if definition:
            return definition
        return {"error": "Definition not found for the given word."}
    except Exception as e:
        return {"error": f"An error occurred: {str(e)}"}


def analyze_sentiment(text):
    blob = TextBlob(text)
    sentiment = blob.sentiment
    if sentiment.polarity > 0:
        return "positive"
    if sentiment.polarity < 0:
        return "negative"
    return "neutral"


def convert_length(value, from_unit, to_unit):
    conversion_factors = {
        "meters_to_feet": 3.281, "feet_to_meters": 0.305,
        "meters_to_inches": 39.37, "inches_to_meters": 0.0254,
        "feet_to_yards": 0.3333, "yards_to_feet": 3,
        "cm_to_meters": 0.01, "meters_to_cm": 100,
        "meters_to_km": 0.001, "km_to_meters": 1000,
        "mm_to_meters": 0.001, "meters_to_mm": 1000,
        "miles_to_km": 1.60934, "km_to_miles": 0.621371,
    }
    conversion_key = f"{from_unit}_to_{to_unit}"
    if conversion_key not in conversion_factors:
        return None
    return value * conversion_factors[conversion_key]
