#!/usr/bin/env python3
"""Weather agent: ask about live weather anywhere in Europe.

Uses the Open-Meteo API. Needs Python 3.9+, no API key and no extra packages.

    python weather_agent.py                               # chat
    python weather_agent.py "Will it rain in Oslo tomorrow?"
"""
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import date

GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
MAX_DAYS = 16

# country code: (country, capital, latitude, longitude)
CAPITALS = {
    "AL": ("Albania", "Tirana", 41.33, 19.82),
    "AD": ("Andorra", "Andorra la Vella", 42.51, 1.52),
    "AM": ("Armenia", "Yerevan", 40.18, 44.51),
    "AT": ("Austria", "Vienna", 48.21, 16.37),
    "AZ": ("Azerbaijan", "Baku", 40.41, 49.87),
    "BY": ("Belarus", "Minsk", 53.90, 27.57),
    "BE": ("Belgium", "Brussels", 50.85, 4.35),
    "BA": ("Bosnia and Herzegovina", "Sarajevo", 43.85, 18.36),
    "BG": ("Bulgaria", "Sofia", 42.70, 23.32),
    "HR": ("Croatia", "Zagreb", 45.81, 15.98),
    "CY": ("Cyprus", "Nicosia", 35.17, 33.36),
    "CZ": ("Czechia", "Prague", 50.09, 14.42),
    "DK": ("Denmark", "Copenhagen", 55.68, 12.57),
    "EE": ("Estonia", "Tallinn", 59.44, 24.75),
    "FI": ("Finland", "Helsinki", 60.17, 24.94),
    "FR": ("France", "Paris", 48.85, 2.35),
    "GE": ("Georgia", "Tbilisi", 41.69, 44.83),
    "DE": ("Germany", "Berlin", 52.52, 13.41),
    "GR": ("Greece", "Athens", 37.98, 23.73),
    "HU": ("Hungary", "Budapest", 47.50, 19.04),
    "IS": ("Iceland", "Reykjavik", 64.14, -21.90),
    "IE": ("Ireland", "Dublin", 53.33, -6.25),
    "IT": ("Italy", "Rome", 41.89, 12.48),
    "XK": ("Kosovo", "Pristina", 42.67, 21.17),
    "LV": ("Latvia", "Riga", 56.95, 24.11),
    "LI": ("Liechtenstein", "Vaduz", 47.14, 9.52),
    "LT": ("Lithuania", "Vilnius", 54.69, 25.28),
    "LU": ("Luxembourg", "Luxembourg", 49.61, 6.13),
    "MT": ("Malta", "Valletta", 35.90, 14.51),
    "MD": ("Moldova", "Chisinau", 47.01, 28.86),
    "MC": ("Monaco", "Monaco", 43.73, 7.42),
    "ME": ("Montenegro", "Podgorica", 42.44, 19.26),
    "NL": ("Netherlands", "Amsterdam", 52.37, 4.89),
    "MK": ("North Macedonia", "Skopje", 42.00, 21.43),
    "NO": ("Norway", "Oslo", 59.91, 10.75),
    "PL": ("Poland", "Warsaw", 52.23, 21.01),
    "PT": ("Portugal", "Lisbon", 38.72, -9.13),
    "RO": ("Romania", "Bucharest", 44.43, 26.11),
    "RU": ("Russia", "Moscow", 55.75, 37.62),
    "SM": ("San Marino", "San Marino", 43.94, 12.45),
    "RS": ("Serbia", "Belgrade", 44.80, 20.47),
    "SK": ("Slovakia", "Bratislava", 48.15, 17.11),
    "SI": ("Slovenia", "Ljubljana", 46.05, 14.51),
    "ES": ("Spain", "Madrid", 40.42, -3.70),
    "SE": ("Sweden", "Stockholm", 59.33, 18.07),
    "CH": ("Switzerland", "Bern", 46.95, 7.45),
    "TR": ("Turkey", "Ankara", 39.92, 32.85),
    "UA": ("Ukraine", "Kyiv", 50.45, 30.52),
    "GB": ("United Kingdom", "London", 51.51, -0.13),
    "VA": ("Vatican City", "Vatican City", 41.90, 12.45),
}
EUROPE = set(CAPITALS) | {"AX", "FO", "GG", "GI", "IM", "JE", "SJ"}
COUNTRIES = {row[0].lower(): code for code, row in CAPITALS.items()}
COUNTRIES.update({
    "uk": "GB", "great britain": "GB", "britain": "GB", "england": "GB",
    "bosnia": "BA", "czech republic": "CZ", "holland": "NL",
    "macedonia": "MK", "türkiye": "TR", "turkiye": "TR", "vatican": "VA",
})

WMO = {
    0: "clear sky", 1: "mainly clear", 2: "partly cloudy", 3: "overcast",
    45: "fog", 48: "freezing fog", 51: "light drizzle", 53: "drizzle",
    55: "heavy drizzle", 56: "light freezing drizzle", 57: "freezing drizzle",
    61: "light rain", 63: "rain", 65: "heavy rain", 66: "light freezing rain",
    67: "freezing rain", 71: "light snow", 73: "snow", 75: "heavy snow",
    77: "snow grains", 80: "light showers", 81: "showers",
    82: "violent showers", 85: "light snow showers", 86: "heavy snow showers",
    95: "thunderstorm", 96: "thunderstorm with hail",
    99: "thunderstorm with heavy hail",
}
WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday",
            "saturday", "sunday"]
STOPWORDS = set("""
a about am an and any are at be by can celsius chance check cloudy cold
compare conditions could current currently degrees do does feel feels find
forecast for get give going have hello hey hi hot how how's humid humidity i
in is it it's its like live look me my near need now of on or outside please
rain raining rainy report right see show should snow snowing snowy storm
stormy sun sunny take tell temperature temperatures than thanks that the there
to today tonight umbrella versus vs warm warmer colder weather what what's
whats when will wind windy with would you
""".split())

HELP = """Ask me things like:
  What's the weather in Paris?
  Will it rain in Oslo tomorrow?
  5 day forecast for Athens
  Weekend weather in Romania
  Compare Rome and Madrid
  Where is it warmest in Europe?
Follow-ups such as "and tomorrow?" reuse the last place. Type quit to leave."""


class WeatherError(Exception):
    """A problem that can be shown to the user as is."""


def fetch_json(url, params):
    """GET a JSON document from Open-Meteo."""
    request = urllib.request.Request(
        url + "?" + urllib.parse.urlencode(params, safe=","),
        headers={"User-Agent": "Weather-agent/1.0"})
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        if error.code == 429:
            raise WeatherError("The weather service's rate limit was reached. "
                               "Try again later.") from error
        raise WeatherError(
            f"The weather service returned error {error.code}.") from error
    except (OSError, ValueError) as error:
        raise WeatherError(
            f"I couldn't reach the weather service ({error}).") from error


def capital(code):
    country, city, lat, lon = CAPITALS[code]
    return {"name": city, "country": country, "latitude": lat, "longitude": lon}


def in_europe(place):
    if place.get("country_code") == "RU":
        return -10 < place["longitude"] < 60  # west of the Urals
    return place.get("country_code") in EUROPE


def find_place(name, fetch=fetch_json):
    """Turn a city or country name into a European location."""
    code = COUNTRIES.get(re.sub(r"^the ", "", name.lower()))
    if code:
        return capital(code)
    results = fetch(GEOCODE_URL, {"name": name, "count": 100,
                                  "language": "en"}).get("results", [])
    matches = [place for place in results if in_europe(place)]
    if matches:
        return matches[0]
    if results:
        raise WeatherError(f"{results[0]['name']} "
                           f"({results[0].get('country', 'unknown country')}) "
                           "is outside Europe, and I only cover Europe.")
    raise WeatherError(f'I couldn\'t find "{name}" in Europe. '
                       "Check the spelling or try a nearby city.")


def parse_when(text):
    """Return (kind, value, text without the time words)."""
    patterns = [
        (r"\bin (\d+) days?\b( time)?", "offset"),
        (r"\b(?:(?:for|over|in) )?(?:the )?(?:next )?(\d+)[- ]days?\b", "days"),
        (r"\b(?:the )?day after tomorrow\b", 2),
        (r"\btomorrow(?:'s)?\b", 1),
        (r"\b(?:(?:for|on|at|over) )?(?:the |this )?weekend\b", "weekend"),
        (r"\b(?:(?:for|over) )?(?:the |this |next )?(?:week|7 days)\b", "week"),
        (r"\b(?:(?:for|on) )?(?:this |next )?(" + "|".join(WEEKDAYS) + r")\b",
         "weekday"),
        (r"\bforecast\b", "forecast"),
    ]
    for pattern, kind in patterns:
        match = re.search(pattern, text, re.I)
        if not match:
            continue
        rest = text[:match.start()] + " " + text[match.end():]
        if kind in ("offset", "days"):
            return kind, int(match[1]), rest
        if kind == "weekday":
            return kind, WEEKDAYS.index(match[1].lower()), rest
        if isinstance(kind, int):
            return "offset", kind, rest
        if kind == "weekend":
            return kind, None, rest
        return "days", 7 if kind == "week" else 3, rest
    return "now", None, text


def parse_places(text):
    """Pull place names out of a question, with its time words removed."""
    text = re.sub(r"\bbosnia (?:and|&) herzegovina\b", "bosnia", text, flags=re.I)
    text = text.replace("’", "'")
    places = []
    for part in re.split(r"\s+(?:and|or|vs\.?|versus|than)\s+|\s*&\s*", text,
                         flags=re.I):
        after = re.split(r"\b(?:in|for|at|near)\s+", part, flags=re.I)
        words = re.sub(r"[?!.;:\"]", " ", after[-1]).split()
        if len(after) == 1:
            words = [w for w in words if w.lower().strip(",") not in STOPWORDS]
        while words and words[-1].lower().strip(",") in STOPWORDS:
            words.pop()
        while words and words[0].lower().strip(",") in STOPWORDS - {"the"}:
            words.pop(0)
        name = " ".join(words).strip(" ,'")
        if name:
            places.append(name)
    return places


def pick_days(kind, value, dates):
    """Choose which positions of the daily forecast answer the question."""
    if kind == "days":
        return list(range(min(value, len(dates))))
    if kind == "offset":
        return [value] if value < len(dates) else []
    parsed = [date.fromisoformat(d) for d in dates]
    if kind == "weekday":
        return [i for i, d in enumerate(parsed) if d.weekday() == value][:1]
    if kind == "weekend":
        first = next(i for i, d in enumerate(parsed) if d.weekday() >= 5)
        return [i for i in (first, first + 1)
                if i < len(parsed) and parsed[i].weekday() >= 5]
    return []


def number(value, unit="", digits=0):
    if value is None:
        return "n/a"
    return f"{round(value, digits) + 0:.{digits}f}{unit}"


def describe(code):
    return WMO.get(code, "unknown conditions")


def label(place):
    country = place.get("country", "")
    if not country or country == place["name"]:
        return place["name"]
    return f"{place['name']}, {country}"


class WeatherAgent:
    """Answers questions and remembers the last places for follow-ups."""

    def __init__(self, fetch=fetch_json):
        self.fetch = fetch
        self.last_places = []

    def ask(self, question):
        try:
            return self._answer(question.strip())
        except WeatherError as error:
            return str(error)

    def _answer(self, question):
        if not question or question.lower().strip("?!. ") in (
                "help", "hi", "hello", "hey"):
            return HELP
        ranking = re.search(r"\b(warmest|hottest|coldest|coolest|windiest|"
                            r"wettest)\b", question, re.I)
        kind, value, rest = parse_when(question)
        if ranking or re.search(r"\beurope(?:an)?\b", question, re.I):
            if kind != "now":
                return ("I can only compare all of Europe for right now. "
                        "Name a city for a forecast.")
            return self.europe(ranking[1].lower() if ranking else "warmest")

        names = parse_places(rest)
        if names:
            places = [find_place(name, self.fetch) for name in names[:5]]
        elif self.last_places:
            places = self.last_places
        else:
            return "Which European city or country?\n\n" + HELP
        if kind in ("days", "offset") and (
                value > MAX_DAYS or (kind == "offset" and value >= MAX_DAYS)):
            return f"Forecasts only reach {MAX_DAYS} days, today included."
        self.last_places = places
        wants_rain = re.search(r"\b(rain\w*|umbrella|wet)\b", question, re.I)
        return "\n\n".join(
            self.report(place, kind, value, bool(wants_rain))
            for place in places)

    def report(self, place, kind="now", value=None, wants_rain=False):
        data = self.fetch(FORECAST_URL, {
            "latitude": place["latitude"], "longitude": place["longitude"],
            "timezone": "auto",
            "forecast_days": MAX_DAYS if kind in ("days", "offset") else 8,
            "current": "temperature_2m,apparent_temperature,"
                       "relative_humidity_2m,precipitation,weather_code,"
                       "wind_speed_10m,wind_gusts_10m",
            "daily": "weather_code,temperature_2m_max,temperature_2m_min,"
                     "precipitation_sum,precipitation_probability_max,"
                     "wind_speed_10m_max",
        })
        try:
            if kind == "now":
                return self._now(place, data, wants_rain)
            daily = data["daily"]
            lines = [f"Forecast for {label(place)}"]
            for i in pick_days(kind, value, daily["time"]):
                lines.append("  " + self._day(daily, i))
            return "\n".join(lines)
        except (KeyError, IndexError) as error:
            raise WeatherError(
                "The weather service sent an incomplete answer.") from error

    @staticmethod
    def _now(place, data, wants_rain):
        now, daily = data["current"], data["daily"]
        lines = [
            f"{label(place)}: {describe(now['weather_code'])}, "
            f"{number(now['temperature_2m'], '°C')} "
            f"(feels like {number(now['apparent_temperature'], '°C')})",
            f"  Humidity {number(now['relative_humidity_2m'], '%')}, "
            f"wind {number(now['wind_speed_10m'], ' km/h')}, "
            f"gusts {number(now['wind_gusts_10m'], ' km/h')}",
            f"  Today: {number(daily['temperature_2m_min'][0], '°C')} to "
            f"{number(daily['temperature_2m_max'][0], '°C')}, precipitation "
            f"chance {number(daily['precipitation_probability_max'][0], '%')}",
            f"  Updated {now['time'].replace('T', ' ')} local time",
        ]
        if wants_rain:
            falling = (now["precipitation"] or 0) > 0
            lines.insert(1, "  Precipitation is falling right now."
                         if falling else "  No precipitation right now.")
        return "\n".join(lines)

    @staticmethod
    def _day(daily, i):
        day = date.fromisoformat(daily["time"][i])
        return (
            f"{day:%a %d %b}: {describe(daily['weather_code'][i])}, "
            f"{number(daily['temperature_2m_min'][i], '°C')} to "
            f"{number(daily['temperature_2m_max'][i], '°C')}, precipitation "
            f"{number(daily['precipitation_probability_max'][i], '%')} / "
            f"{number(daily['precipitation_sum'][i], ' mm', 1)}, "
            f"wind up to {number(daily['wind_speed_10m_max'][i], ' km/h')}")

    def europe(self, ranking="warmest"):
        """Rank the current weather in every European capital."""
        places = [capital(code) for code in CAPITALS]
        rows = self.fetch(FORECAST_URL, {
            "latitude": ",".join(str(p["latitude"]) for p in places),
            "longitude": ",".join(str(p["longitude"]) for p in places),
            "current": "temperature_2m,weather_code,wind_speed_10m,"
                       "precipitation",
        })
        field = {"windiest": "wind_speed_10m",
                 "wettest": "precipitation"}.get(ranking, "temperature_2m")
        pairs = [(p, r["current"]) for p, r in zip(places, rows)
                 if r["current"].get(field) is not None]
        pairs.sort(key=lambda pair: pair[1][field],
                   reverse=ranking not in ("coldest", "coolest"))
        lines = [f"European capitals right now, {ranking} first"]
        for place, now in pairs[:10]:
            lines.append(
                f"  {label(place)}: {number(now['temperature_2m'], '°C', 1)}, "
                f"{describe(now['weather_code'])}, "
                f"wind {number(now['wind_speed_10m'], ' km/h')}, "
                f"precipitation {number(now['precipitation'], ' mm', 1)}")
        return "\n".join(lines)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    agent = WeatherAgent()
    if len(sys.argv) > 1:
        print(agent.ask(" ".join(sys.argv[1:])))
        return
    print("Europe weather agent (data: Open-Meteo.com)\n\n" + HELP)
    while True:
        try:
            question = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return
        if question.lower() in ("quit", "exit", "bye"):
            return
        print("\n" + agent.ask(question))


if __name__ == "__main__":
    main()
