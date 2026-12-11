# Benchmark results

How to run: see [`benchmark/README.md`](../benchmark/README.md). All runs below
use stubbed Google calls, so they measure only our own server-side work.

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

To be added by #7, measured with the same command on the same machine.
