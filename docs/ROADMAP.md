# Roadmap

## Planned

1. **Build once, serve many** — *done (PR 1, issues #1–#7)*: move data parsing and graph construction out of the request path; fix one-way direction handling; read the Google key from the environment; the route page draws only a base map with the Route on top; pytest suite and before/after benchmark; `requirements.txt` regenerated from what the code imports (Python ≥ 3.12); `.env`-based config and `.gitignore` cleanup. Results: [`docs/benchmark.md`](benchmark.md).
2. **Routing & estimates** — *Safety Cost routing done (#12; the Street Network must be rebuilt)*: route on Safety Cost, i.e. length × Safety Penalty (I ×1.0, II ×1.5, III ×2.0, none ×3.0, transitions averaged, stairs ×4.0, links ×1.0; one tunable table). Travel Time is computed locally at a 10 mph Riding Speed, shown as "≈ N min", and the Google Distance Matrix call is dropped (*Travel Time done, issue #11*).
3. **Route display** — *done (issue #14)*: draw each Segment of the Route in the colour of its Protection Level (Protected green, Painted blue, Shared orange, No lane red, Stairs dashed grey) with a legend. Show a Safety Breakdown such as "Protected 62% · Painted 25% · Shared 8% · No lane 5%".
4. **Address entry**: Address Suggestions while typing, a "use my location" button for the Origin, and an Origin ⇄ Destination swap. All geocoding moves to NYC GeoSearch and Google is removed entirely; see [ADR 0001](adr/0001-nyc-geosearch-instead-of-google.md). *GeoSearch done (#15)*: typed addresses are looked up with GeoSearch, Google and its key config are gone, the app runs with no API key, and a Playwright browser-test harness is in place for the address-entry features. *Address Suggestions done (#16)*: while typing an Origin or Destination the page offers NYC Address Suggestions from GeoSearch autocomplete (called from the browser, debounced, from 3 characters) in an accessible listbox; pick with mouse, touch or keyboard (arrows, Enter; Escape closes). Picking fills in the label and the server looks it up as typed text. If GeoSearch fails, no suggestions appear and nothing else changes.
5. **Page & sharing**: the form submits by GET, so a Route lives at a shareable `/?origin=…&destination=…` URL — *done (#18)*: `/` alone is the empty base map, a URL with only one address re-shows the form with the missing field flagged, and POST is no longer accepted. The page gets a full-height map with a side panel for inputs, results and legend, which stacks on mobile; plain CSS only.
6. **Current data**: always build from the latest NYC bike lane data via a reproducible download script; a scheduled GitHub Action rebuilds and redeploys when the source data's last-updated date changes; take raw data out of git.
   - Data source: the weekly-updated NYC street centerline (NYC Open Data `inkn-q76z`) is the single source of Lane Classes.
7. **Deploy to the web** on a free tier. Host chosen once PR 1 measures the server's memory footprint (measured: ~345 MiB peak RSS, see [`docs/benchmark.md`](benchmark.md)). No API key needed (since #15).

## Later

- **Bike lane overlay**: optionally show every NYC bike lane on the map, coloured by Protection Level.
- **Rider-selectable routing mode**: let the rider choose between "safest" (Safety Cost) and "fastest" (plain length) Routes.
