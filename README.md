# Weather-agent
An agent that gives you real time information about the weather all around Europe

## Run it

You need Python 3.9 or newer. There is nothing to install and no API key.

```bash
git clone https://github.com/giginume54-star/Weather-agent.git
cd Weather-agent
python weather_agent.py
```

Or ask a single question:

```bash
python weather_agent.py "Will it rain in Oslo tomorrow?"
```

## What you can ask

- What's the weather in Paris?
- 5 day forecast for Athens (up to 16 days)
- Weekend weather in Romania
- Compare Rome and Madrid
- Where is it warmest in Europe? (also coldest, windiest, wettest)
- Follow-ups such as "and tomorrow?"

A country name gives the weather in its capital. Europe-wide rankings compare
capitals. Questions are matched by rules, in English, without an AI model.

## Use it in your own code

```python
from weather_agent import WeatherAgent

print(WeatherAgent().ask("Weather in Berlin"))
```

## Tests

```bash
python -m unittest
```

## Data

Weather data by [Open-Meteo.com](https://open-meteo.com/), licensed under
CC BY 4.0. Place search is based on GeoNames. Current conditions come from
15-minute weather model data. The free API is for non-commercial use, with
fewer than 10,000 calls a day.
