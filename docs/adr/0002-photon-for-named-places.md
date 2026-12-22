# Photon for named places

NYC GeoSearch (ADR 0001) knows street addresses and landmarks but not businesses, so a rider typing a restaurant such as "Huso" got no Address Suggestion and no Route. PedalSafe now also asks Photon (`photon.komoot.io`, OpenStreetMap data), limited to a New York City bounding box, for named places. Like GeoSearch it is free, needs no API key and can be called straight from the browser. GeoSearch stays first for addresses; Photon fills in the places. A picked suggestion pins its point (`origin_at` / `destination_at` in the URL), because looking a place's label up again by text can land on the wrong building: GeoSearch turns "Huso's, Duane Street" into 152 Duane Street. Typed text that GeoSearch can't match falls back to Photon on the server.

## Considered Options

- **Google Places Autocomplete**: has the best business coverage, but it brings back the browser-exposed key and per-session billing that ADR 0001 removed.
- **Nominatim (OpenStreetMap)**: has the same data as Photon, but its usage policy forbids autocomplete-as-you-type.
- **Re-geocoding the picked label on the server**: keeps URLs to two fields, but it routes from the wrong place whenever the label doesn't parse back to the same spot.
