# Google Places for Address Suggestions

Address Suggestions now come from Google Places Autocomplete (Places API (New)), restricted to a New York City rectangle. This replaces GeoSearch autocomplete and Photon in the browser. GeoSearch and Photon gave poor suggestions for the way riders actually type: partial names, businesses and loose spellings. This partly reverses ADR 0001.

ADR 0001 objected to Google for two reasons: its browser-exposed key and its per-session billing. The browser now never calls Google. It asks this server's `/suggestions?q=…&session=…` and `/places/<id>?session=…`, and `scripts/places.py` calls Google with the key from `PEDALSAFE_GOOGLE_API_KEY`. One session token runs from a field's first keystroke to the pick, so Google bills each pick as one session. The location lookup asks only for the `location` field. A picked suggestion is still pinned (`origin_at` / `destination_at`), as in ADR 0002.

Typed text that was never picked is still geocoded on the server with GeoSearch, then Photon (ADRs 0001, 0002). The app still runs with no key: it just offers no suggestions.

## Considered Options

- **Google's `PlaceAutocompleteElement` web component in the browser**: needs no server code, but it exposes the key, brings Google's own dropdown styling, and is hard to stub in the browser tests.
- **Keeping GeoSearch + Photon**: free, but the suggestion quality was the reason for this change.

## Consequences

- `/suggestions` is a public, billed endpoint. It answers only for 3–200 characters, but nothing else rate-limits it. Restrict the key to Places API (New) and set a quota in Google Cloud.
- If the rider submits before the picked place's location comes back, the label is geocoded as typed text instead.
