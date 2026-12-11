# Benchmark

Measures end-to-end Route latency and server memory against the real web app.
Results are recorded in [`docs/benchmark.md`](../docs/benchmark.md).

## Run

From the project root, with the project's virtualenv active:

```
python -m benchmark.run
```

This starts the app (`main:app`) in a child process on a free local port, waits
for the home page, loads it 3 more times, then plans 8 Routes one after another
over a fixed set of NYC Origin/Destination pairs (`benchmark/places.py`). It
prints startup time, home page latency, median/p95 Route latency, the median
result page size and the server's peak resident memory.

Options:

- `--requests N` — number of Route requests (default 8)
- `--home-requests N` — extra home page loads to time (default 3)
- `--app module:attr` — the WSGI app to serve; use `module:factory()` to call an
  app factory (default `main:app`)
- `--json FILE` — also write raw results (including every latency) as JSON
- `--real-google` — call Google with `GOOGLE_MAPS_API_KEY` instead of the stub
- `--startup-timeout S` — how long to wait for the app to come up (default 600)

## Google calls are stubbed by default

So that runs are offline, free, deterministic and measure only our own
server-side work, `benchmark/server.py` patches `googlemaps.Client.geocode` and
`googlemaps.Client.distance_matrix` before loading the app. Any code that uses
the `googlemaps` client gets canned answers: the coordinates in
`benchmark/places.py` for the fixed addresses, and a straight-line distance at
15 km/h for travel time. A dummy key is set, so no real key is needed or used.

Pass `--real-google` to measure with real Google calls instead (costs API
quota, adds network latency, and results vary between runs).

## Notes

- The server is single-threaded and requests are sequential, so latencies are
  per-request service times, not throughput under load.
- Peak RSS is read inside the server process from `getrusage` via
  `GET /__benchmark__/memory`, a route added only by the benchmark launcher.
- The pre-refactor app rewrites `road_data/road_data_bike_mod.geojson` on every
  Route; run `git checkout -- road_data/` afterwards when benchmarking it.
