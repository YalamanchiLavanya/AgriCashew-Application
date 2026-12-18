import json
import re
import secrets
import time
from functools import wraps
from urllib.parse import quote
from urllib.request import urlopen

from flask import flash, redirect, session, url_for

from database import MarketQueries
from decimal import Decimal, InvalidOperation

DEMO = "Demo data"
# ------------------------------------------------------------------
#  CSRF - stops other websites from submitting your forms for you
# ------------------------------------------------------------------
def csrf_token():
    """Every <form method="post"> in the templates includes this as a hidden field."""
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_urlsafe(32)
    return session["csrf_token"]


def csrf_ok(submitted):
    expected = session.get("csrf_token", "")
    return bool(expected) and secrets.compare_digest(expected.encode(), (submitted or "").encode())


# ------------------------------------------------------------------
#  Login guard: put @login_required("FARMER") above a route
# ------------------------------------------------------------------
def login_required(role):
    def decorator(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            if not session.get("id") or session.get("role") != role:
                flash(f"Please log in as a {role.lower()} to continue.", "info")
                return redirect(url_for("login", role=role.lower()))
            return view(*args, **kwargs)
        return wrapper
    return decorator


# ------------------------------------------------------------------
#  Weather: live from Open-Meteo, falls back to the saved weather table
# ------------------------------------------------------------------
WMO = {
    0: "Clear sky", 1: "Mostly clear", 2: "Partly cloudy", 3: "Overcast", 45: "Fog", 48: "Fog",
    51: "Light drizzle", 53: "Drizzle", 55: "Heavy drizzle", 61: "Light rain", 63: "Rain", 65: "Heavy rain",
    80: "Rain showers", 81: "Rain showers", 82: "Violent showers", 95: "Thunderstorm", 96: "Thunderstorm",
    99: "Thunderstorm",
}
_cache = {}          # place -> (time, data): don't call the weather service on every page load
CACHE_SECONDS = 900


def geocode(place):
    """'Srikakulam' -> {'latitude', 'longitude', 'label'} for the best match in India, or None."""
    try:
        geo = json.load(urlopen(
            f"https://geocoding-api.open-meteo.com/v1/search?name={quote(place)}&count=1"
            "&language=en&format=json&countryCode=IN", timeout=4))
        if not geo.get("results"):
            return None
        g = geo["results"][0]
        return {"latitude": g["latitude"], "longitude": g["longitude"],
                "label": ", ".join(x for x in (g.get("name"), g.get("admin1")) if x)}
    except Exception:
        return None


def live_weather(place):
    key = place.lower()
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < CACHE_SECONDS:
        return hit[1]
    try:
        g = geocode(place)
        if not g:
            return None
        w = json.load(urlopen(
            f"https://api.open-meteo.com/v1/forecast?latitude={g['latitude']}&longitude={g['longitude']}"
            "&current=temperature_2m,relative_humidity_2m,wind_speed_10m,precipitation,weather_code&timezone=auto",
            timeout=4))
        c = w["current"]
        data = {"place": g["label"],              # the place the service MATCHED, not just what was typed
                "temp": c["temperature_2m"], "humidity": c["relative_humidity_2m"], "wind": c["wind_speed_10m"],
                "rain": c["precipitation"], "text": WMO.get(c["weather_code"], "Current conditions"),
                "source": "live", "as_of": str(c.get("time", "")).replace("T", " "), "is_demo": False}
        _cache[key] = (time.time(), data)
        return data
    except Exception:
        return None


def get_weather(address):
    """address like 'Srikakulam, Andhra Pradesh' -> weather dict, or None.
    dict['source'] is 'live' (as_of = reading time) or 'saved' (as_of = the saved row's date)."""
    place = (address or "").split(",")[0].strip()
    if not place:
        return None
    data = live_weather(place)
    if data:
        return data
    row = MarketQueries.storedWeather(place)
    if row:
        return {"place": row["location"], "temp": row["temperature_c"], "humidity": row["humidity_percent"],
                "wind": None, "rain": row["rainfall_mm"], "text": row["condition_text"], "source": "saved",
                "as_of": fmt_date(row["weather_date"]), "is_demo": row.get("source") == DEMO}
    return None

def parse_coordinates(lat_raw, lon_raw):
    """Farm location from the form -> (Decimal lat, Decimal lon), or raises ValueError.
    The range is India's, which also catches the classic mistake of swapping the two boxes."""
    try:
        lat, lon = Decimal((lat_raw or "").strip()), Decimal((lon_raw or "").strip())
    except InvalidOperation:
        raise ValueError("Latitude and longitude must be numbers, like 18.2949 and 83.8938.")
    if not (lat.is_finite() and lon.is_finite()):
        raise ValueError("Latitude and longitude must be real numbers.")
    if not (Decimal(6) <= lat <= Decimal(38) and Decimal(68) <= lon <= Decimal(98)):
        raise ValueError("That is outside India. Latitude should be about 8-37 and longitude about 68-97 "
                         "(did you swap them?).")
    return lat.quantize(Decimal("0.0000001")), lon.quantize(Decimal("0.0000001"))

MAX_HARVEST_KG = Decimal("1000000")
_QUANTITY_RE = re.compile(r"[0-9]+(\.[0-9]{1,2})?")


def parse_quantity(raw):
    """Returns a Decimal, or raises ValueError(message) to show the farmer."""
    text = (raw or "").strip()

    if not text:
        raise ValueError("Enter the harvest quantity in kg.")

    if not _QUANTITY_RE.fullmatch(text):
        if re.fullmatch(r"-?[0-9]*\.?[0-9]+", text) and "." in text and len(text.split(".")[1]) > 2:
            raise ValueError("Quantity can have at most 2 decimal places, like 125.50.")
        raise ValueError("Quantity must be a number like 200 or 125.5 (digits only, no letters or commas).")

    qty = Decimal(text)

    if qty <= 0:
        raise ValueError("Quantity must be greater than 0.")

    if qty > MAX_HARVEST_KG:
        raise ValueError("Quantity is too large. Enter at most 1,000,000 kg.")

    return qty


def profile_error(name, phone, address, experience):
    """Same checks for registration and both profile forms. Returns a message or None."""
    if not name or len(name) > 100:
        return "Enter a name up to 100 characters."

    if not re.fullmatch(r"[0-9]{10}", phone):
        return "Enter a valid 10-digit mobile number."

    if not address or len(address) > 255:
        return "Enter your address (up to 255 characters)."

    if not (experience.isascii() and experience.isdigit()) or int(experience) > 80:
        return "Experience must be a number of years (0-80)."

    return None

# ------------------------------------------------------------------
#  Small formatters used by the templates
# ------------------------------------------------------------------
def fmt_date(value):
    return str(value or "")[:10]


def number(value):
    """250.50 -> '250.5'   180.0 -> '180'"""
    try:
        return f"{float(value):.2f}".rstrip("0").rstrip(".")
    except (TypeError, ValueError):
        return ""


def inr(value):
    """875000 -> '₹8,75,000' (Indian digit grouping)"""
    try:
        n = int(round(float(value)))
    except (TypeError, ValueError):
        return ""
    s = str(abs(n))
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        s = ",".join(parts) + "," + tail
    return ("-" if n < 0 else "") + "₹" + s