# 🚲 PedalSafe Route Planner 🚲 

[![Tests](https://github.com/algoradix/PedalSafe/actions/workflows/test.yml/badge.svg)](https://github.com/algoradix/PedalSafe/actions/workflows/test.yml)

PedalSafe Route Planner is a web app designed to calculate and visualize the _safest_ bike routes between two locations in New York City. It factors distance, and cycling lanes level of protection, resulting in the safest and shortest way of getting from point A to B.  

**Live:** https://pedalsafe-933068277471.us-east4.run.app (Google Cloud Run; the first visit after a quiet spell takes a few seconds to wake)

![PedalSafe Route Planner](https://i.imgur.com/LuOaPRU.jpeg)

## Features
- **Dynamic Route Calculation:** Input an origin and destination to receive the optimal bike route, considering bike lane hierarchy, travel distance, and road network directionality.
- **Visualization:** View the route on an interactive map.
- **Distance and Travel Time:** Get the Route's distance and an estimated Travel Time at a Riding Speed of 10 mph.

## Tools & Technologies Used
- 🌶️ **Flask:** Web framework for handling HTTP requests and rendering templates.
- 🐼 **Geopandas:** For reading and manipulating geospatial data.
- 🕸️ **NetworkX:** For graph generation and route calculations.
- ⚙️ **Momepy:** For converting GeoDataFrames to NetworkX graphs.
- 🗺️ **Folium:** For map visualization.
- 🧭 **Google Places Autocomplete:** Address Suggestions while typing, proxied through the server so the key never reaches the browser.
- 🗺️ **NYC GeoSearch + Photon:** For looking up typed addresses and named places like restaurants (free, no API key).

## Setup
Requires Python 3.12 or newer.

1. Clone and install:
```
git clone https://github.com/aless-x-code/PedalSafe.git
cd PedalSafe
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements-dev.txt   # app + pytest + Playwright; use requirements.txt for the app only
```

Address Suggestions come from Google Places Autocomplete (Places API (New); see [ADR 0003](docs/adr/0003-google-places-for-address-suggestions.md)). Put `PEDALSAFE_GOOGLE_API_KEY=…` in `.env` (or the environment), with **Places API (New)** enabled for that key; without a key the app still runs, just with no suggestions. Typed addresses are looked up with NYC Planning Labs' [GeoSearch](https://geosearch.planninglabs.nyc/) (see [ADR 0001](docs/adr/0001-nyc-geosearch-instead-of-google.md)), which is free and covers New York City only. Named places GeoSearch doesn't know, such as restaurants, come from [Photon](https://photon.komoot.io/) (OpenStreetMap), limited to NYC (see [ADR 0002](docs/adr/0002-photon-for-named-places.md)).

2. Build the Street Network (once, and again whenever the street data changes):
```
python -m scripts.build_network
```
This reads `road_data/nyc_road_data.geojson` and writes `road_data/street_network.pickle` (git-ignored, ~20 MB, ~10 s). The app loads it at startup and refuses to start if it is missing.

Routes are chosen on Safety Cost: each Segment's length × the Safety Penalty of its Lane Class (one table, `SAFETY_PENALTY` in `scripts/routing.py`). Safety Costs are stored in the built network, so **rebuild the Street Network after changing the penalties, or if yours was built before Safety Cost routing** (an old network lacks Safety Costs and cannot plan Routes).

## Run
```
python main.py
```
Then open http://127.0.0.1:8080, enter an origin and destination, and the Route is drawn on the map with its distance and estimated Travel Time. In production, serve with `gunicorn main:app`.

## Deploy
One Cloud Run service built from the `Dockerfile`, with the Street Network built into the image. Setup, the deploy command and checks are in [`docs/deploy.md`](docs/deploy.md); the choice of host is [ADR 0004](docs/adr/0004-google-cloud-run.md).

## Tests
```
pytest
```
Runs offline; no API key or built network needed. Tests never call GeoSearch or Google: their HTTP is stubbed and the app uses a fake geocoder. CI runs the whole suite, browser tests included, on every push and pull request ([`.github/workflows/test.yml`](.github/workflows/test.yml)).

The browser tests (marked `browser`, in `tests/test_browser.py`) drive the real page in headless Chromium with [pytest-playwright](https://playwright.dev/python/), installed by `requirements-dev.txt`. Install the browser once:
```
python -m playwright install chromium
```
Each browser test serves the app on a local port (fixture Street Network, fake geocoder), and the browser may reach only that server. Run just them with `pytest -m browser` (add `--headed --slowmo 300` to watch), or skip them with `pytest -m "not browser"`.

## Benchmark
```
python -m benchmark.run
```
Measures startup, Route latency, page size and server memory against the real app, with a fake geocoder (offline, no GeoSearch calls). Details in `benchmark/README.md`.

Results on an Apple Silicon Mac (8 Routes, see `docs/benchmark.md`):

| Metric | Before refactor | After |
| --- | --- | --- |
| Route latency, median | 45.7 s | 0.008 s |
| Route latency, p95 | 49.7 s | 0.013 s |
| Route result page size | 124.1 MiB | 9.2 KiB |
| Server peak memory | 1266 MiB | 344 MiB |
| Startup | 4.6 s | 2.05 s |

## File Structure
```
main.py                  Entry point: loads the Street Network, creates the app (main:app)
scripts/
  web.py                 Flask app factory: create_app(network, geocoder)
  routing.py             build_network / plan_route / save_network / load_network
  build_network.py       Build command: street data -> road_data/street_network.pickle
  places.py              Address Suggestions from Google Places Autocomplete (server-side, key stays here)
  geocoding.py           Typed address or place -> (lng, lat) via NYC GeoSearch, else Photon; AddressNotFound, GeocoderUnavailable
  route_planner.py       generate_route: plan the Route, draw it, estimate distance and time
  maps.py                Base map and Route map (folium)
benchmark/               Latency and memory benchmark (python -m benchmark.run)
tests/                   pytest suite
templates/, static/      Page template, JS and CSS
road_data/               NYC street data (source) and the built Street Network
docs/                    benchmark.md (results), deploy.md, ROADMAP.md, adr/ (decisions)
Dockerfile               Cloud Run image: builds the Street Network, serves with gunicorn
.github/workflows/       test.yml: CI runs pytest on every push and pull request
GLOSSARY.md              Domain vocabulary (Segment, Lane Class, Route, Safety Cost, ...)
```
