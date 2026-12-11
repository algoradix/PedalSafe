# Roadmap

## Planned

1. **Build once, serve many** — *done (PR 1, issues #1–#7)*: move data parsing and graph construction out of the request path; fix one-way direction handling; read the Google key from the environment; the route page draws only a base map with the Route on top; pytest suite and before/after benchmark; `requirements.txt` regenerated from what the code imports (Python ≥ 3.12); `.env`-based config and `.gitignore` cleanup. Results: [`docs/benchmark.md`](benchmark.md).
2. **Safety Cost routing + current data**: route on length × Safety Penalty (I ×1.0, II ×1.5, III ×2.0, none ×3.0, transitions averaged, stairs ×4.0, links ×1.0; one tunable table); always build from the latest NYC bike lane data via a reproducible download script; a scheduled GitHub Action rebuilds and redeploys when the source data's last-updated date changes; take raw data out of git.
   - Data source: the weekly-updated NYC street centerline (NYC Open Data `inkn-q76z`) is the single source of Lane Classes.
3. **Deploy to the web** on a free tier. Host chosen once PR 1 measures the server's memory footprint (measured: ~345 MiB peak RSS, see [`docs/benchmark.md`](benchmark.md)); the Google key is restricted to the Geocoding API with a quota cap first.

## Later

- **Rider-selectable routing mode**: let the rider choose between "safest" (Safety Cost) and "fastest" (plain length) Routes.
