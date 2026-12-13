# 🚲 PedalSafe Route Planner 🚲 

PedalSafe Route Planner is a web app designed to calculate and visualize the _safest_ bike routes between two locations in New York City. It factors distance, and cycling lanes level of protection, resulting in the safest and shortest way of getting from point A to B.  

![PedalSafe Route Planner](https://i.imgur.com/LuOaPRU.jpeg)

## Features
- **Dynamic Route Calculation:** Input an origin and destination to receive the optimal bike route, considering bike lane hierarchy, travel distance, and road network directionality.
- **Visualization:** View the route on an interactive map.
- **Distance and Time Estimates:** Get estimated distance and travel time for the bike route.

## Tools & Technologies Used
- 🌶️ **Flask:** Web framework for handling HTTP requests and rendering templates.
- 🐼 **Geopandas:** For reading and manipulating geospatial data.
- 🕸️ **NetworkX:** For graph generation and route calculations.
- ⚙️ **Momepy:** For converting GeoDataFrames to NetworkX graphs.
- 🗺️ **Folium:** For map visualization.
- 🧭 **Google Maps API:** For geocoding addresses and estimating travel times.

## Setup
Requires Python 3.12 or newer.

1. Clone and install:
```
git clone https://github.com/aless-x-code/PedalSafe.git
cd PedalSafe
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements-dev.txt   # app + pytest; use requirements.txt for the app only
```

2. Add your Google Maps API key. It is read from the `GOOGLE_MAPS_API_KEY` environment variable; either export it, or copy the example file and fill it in (`.env` is git-ignored):
```
cp .env.example .env
```
Only two Google APIs are used: the **Geocoding API** (typed address → coordinates) and the legacy **Distance Matrix API** (bicycling travel time). Enable just those on the key.

3. Build the Street Network (once, and again whenever the street data changes):
```
python -m scripts.build_network
```
This reads `road_data/nyc_road_data.geojson` and writes `road_data/street_network.pickle` (git-ignored, ~20 MB, ~10 s). The app loads it at startup and refuses to start if it is missing.

Routes are chosen on Safety Cost: each Segment's length × the Safety Penalty of its Lane Class (one table, `SAFETY_PENALTY` in `scripts/routing.py`). Safety Costs are stored in the built network, so **rebuild the Street Network after changing the penalties, or if yours was built before Safety Cost routing** (an old network lacks Safety Costs and cannot plan Routes).

## Run
```
python main.py
```
Then open http://127.0.0.1:8080, enter an origin and destination, and the Route is drawn on the map with its distance and estimated travel time. In production, serve with `gunicorn main:app`.

## Tests
```
pytest
```
Runs offline; no API key or built network needed.

## Benchmark
```
python -m benchmark.run
```
Measures startup, Route latency, page size and server memory against the real app, with Google calls stubbed (offline, no key). Details in `benchmark/README.md`.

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
  geocoding.py           Typed address -> (lng, lat) via Google; AddressNotFound
  route_planner.py       generate_route: plan the Route, draw it, estimate distance and time
  maps.py                Base map and Route map (folium)
  google_client.py       Shared Google Maps client (geocoding, travel time)
  config.py              Reads GOOGLE_MAPS_API_KEY from the environment / .env
benchmark/               Latency and memory benchmark (python -m benchmark.run)
tests/                   pytest suite
templates/, static/      Page template, JS and CSS
road_data/               NYC street data (source) and the built Street Network
docs/                    benchmark.md (results), ROADMAP.md
GLOSSARY.md              Domain vocabulary (Segment, Lane Class, Route, Safety Cost, ...)
```
