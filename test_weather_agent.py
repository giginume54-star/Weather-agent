"""Offline tests: python -m unittest"""
import unittest
from datetime import date, timedelta

import weather_agent as wa

START = date(2026, 12, 27)  # a Sunday
CITIES = {
    "paris": ("Paris", "France", "FR", 48.85, 2.35),
    "oslo": ("Oslo", "Norway", "NO", 59.91, 10.75),
    "rome": ("Rome", "Italy", "IT", 41.89, 12.48),
    "nice": ("Nice", "France", "FR", 43.70, 7.27),
    "tokyo": ("Tokyo", "Japan", "JP", 35.68, 139.69),
}


def fake_fetch(url, params):
    if url == wa.GEOCODE_URL:
        row = CITIES.get(params["name"].lower())
        if not row:
            return {}
        keys = ("name", "country", "country_code", "latitude", "longitude")
        return {"results": [dict(zip(keys, row))]}
    current = {
        "time": "2026-12-27T12:00", "temperature_2m": -0.2,
        "apparent_temperature": -4.0, "relative_humidity_2m": 80,
        "precipitation": 0.0, "weather_code": 3, "wind_speed_10m": 12.0,
        "wind_gusts_10m": 25.0}
    if "," in str(params["latitude"]):
        return [{"current": dict(current, temperature_2m=float(lat))}
                for lat in params["latitude"].split(",")]
    n = params["forecast_days"]
    return {"current": current, "daily": {
        "time": [str(START + timedelta(days=i)) for i in range(n)],
        "weather_code": [61] * n, "temperature_2m_max": [5.0] * n,
        "temperature_2m_min": [-1.0] * n, "precipitation_sum": [2.4] * n,
        "precipitation_probability_max": [None] + [70] * (n - 1),
        "wind_speed_10m_max": [20.0] * n}}


class ParsingTest(unittest.TestCase):
    def test_places(self):
        cases = {
            "What's the weather in Paris?": ["Paris"],
            "Will it rain in Oslo tomorrow?": ["Oslo"],
            "weather for tomorrow in Paris": ["Paris"],
            "5 day forecast for Athens": ["Athens"],
            "Weekend weather in Romania": ["Romania"],
            "compare Rome and Madrid": ["Rome", "Madrid"],
            "Is it hot and sunny in Nice right now?": ["Nice"],
            "is Rome warmer than Oslo?": ["Rome", "Oslo"],
            "weather in Bosnia and Herzegovina": ["bosnia"],
            "weather in Paris on Friday": ["Paris"],
            "weather in Berlin for the next 3 days": ["Berlin"],
            "weather in Berlin in 3 days": ["Berlin"],
            "Bucharest": ["Bucharest"],
            "weather in the Netherlands": ["the Netherlands"],
            "London weather today": ["London"],
            "and tomorrow?": [],
        }
        for question, expected in cases.items():
            with self.subTest(question):
                rest = wa.parse_when(question)[2]
                self.assertEqual(wa.parse_places(rest), expected)

    def test_when(self):
        self.assertEqual(wa.parse_when("Oslo in 3 days")[:2], ("offset", 3))
        self.assertEqual(wa.parse_when("Oslo next 3 days")[:2], ("days", 3))
        self.assertEqual(wa.parse_when("Oslo friday")[:2], ("weekday", 4))
        self.assertEqual(wa.parse_when("Oslo this week")[:2], ("days", 7))

    def test_weekend(self):
        dates = [str(START + timedelta(days=i)) for i in range(8)]
        self.assertEqual(wa.pick_days("weekend", None, dates), [0])
        self.assertEqual(wa.pick_days("weekend", None, dates[1:]), [5, 6])


class AgentTest(unittest.TestCase):
    def setUp(self):
        self.agent = wa.WeatherAgent(fake_fetch)

    def test_current(self):
        answer = self.agent.ask("Weather in Paris?")
        self.assertIn("Paris, France: overcast, 0°C", answer)
        self.assertIn("chance n/a", answer)

    def test_follow_up(self):
        self.agent.ask("Weather in Oslo")
        answer = self.agent.ask("and tomorrow?")
        self.assertIn("Oslo, Norway", answer)
        self.assertIn("Mon 28 Dec", answer)

    def test_country_uses_capital(self):
        self.assertIn("Bucharest, Romania", self.agent.ask("weather in Romania"))
        self.assertIn("Amsterdam", self.agent.ask("weather in the Netherlands"))

    def test_multi_day(self):
        answer = self.agent.ask("5 day forecast for Rome")
        self.assertEqual(len(answer.splitlines()), 6)
        self.assertIn("16 days", self.agent.ask("Rome in 16 days"))

    def test_compare(self):
        answer = self.agent.ask("compare Rome and Paris")
        self.assertIn("Rome", answer)
        self.assertIn("Paris", answer)

    def test_outside_and_unknown(self):
        self.assertIn("outside Europe", self.agent.ask("weather in Tokyo"))
        self.assertIn("couldn't find", self.agent.ask("weather in Xyzzy"))

    def test_europe_ranking(self):
        lines = self.agent.ask("Where is it warmest in Europe?").splitlines()
        self.assertIn("Reykjavik", lines[1])  # fake temperature = latitude
        lines = self.agent.ask("coldest place in Europe").splitlines()
        self.assertIn("Nicosia", lines[1])


if __name__ == "__main__":
    unittest.main()
