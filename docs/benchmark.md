# Benchmark results

How to run: see [`benchmark/README.md`](../benchmark/README.md). All runs below
use a stubbed geocoder (Google at the time; a fake geocoder since GeoSearch
replaced it, #15), so they measure only our own server-side work.

Command:

```
python -m benchmark.run --json results.json
```

8 Route requests over the 4 fixed Origin/Destination pairs in
`benchmark/places.py` (each pair twice), sequential, single-threaded server.
Machine: Apple Silicon Mac, macOS 26, Python 3.13.

## Baseline (before the refactor)

Code: `refactor/build-once` at eba8164 (#2 landed: env-var key, regenerated
requirements; routing pipeline unchanged from `main`).

| Metric | Value |
| --- | --- |
| Startup (launch to first home page) | 4.6 s |
| Home page latency (median of 3) | 1.73 s |
| Route latency, median | 45.7 s |
| Route latency, p95 | 49.7 s |
| Route latency, min / max | 43.5 / 49.7 s |
| Route result page size (median) | 124.1 MiB |
| Server peak resident memory | 1266 MiB |

Per-request Route latencies (s): 43.53, 45.61, 45.27, 46.65, 47.35, 45.74,
49.68, 44.90 — no clear upward trend over 8 requests; the per-request cost is
dominated by re-parsing and re-writing the street data and rebuilding the graph.
The result page embeds the whole NYC street network, hence its size.

## After (the refactor)

Code: `refactor/build-once` at a361e2c (#2–#6 landed), Street Network built
first with `python -m scripts.build_network` (~10 s, 19 MB pickle). Same
command, same machine, same 8 requests.

| Metric | Before | After | Change |
| --- | --- | --- | --- |
| Startup (launch to first home page) | 4.6 s | 2.05 s | 2.2× faster |
| Home page latency (median of 3) | 1.73 s | 0.006 s | ~290× faster |
| Route latency, median | 45.7 s | 0.008 s | ~5,800× faster |
| Route latency, p95 | 49.7 s | 0.013 s | ~3,800× faster |
| Route latency, min / max | 43.5 / 49.7 s | 0.006 / 0.013 s | |
| Route result page size (median) | 124.1 MiB | 9.2 KiB | ~13,500× smaller |
| Server peak resident memory | 1266 MiB | 344 MiB | 3.7× less |

Per-request Route latencies (s): 0.008, 0.013, 0.008, 0.011, 0.006, 0.008,
0.007, 0.009. Parsing the street data and building the graph now happen once,
in the build command; each Route is a nearest-point lookup (k-d tree) plus one
shortest-path search on the already-loaded Street Network. The result page
draws map tiles with only the Route on top, not the whole street network.

**Memory for hosting (roadmap item 3):** the server peaks at ~345 MiB with the
NYC Street Network loaded, so a free tier needs at least 512 MiB of RAM per
worker process; run a single worker (each extra worker loads its own copy).
