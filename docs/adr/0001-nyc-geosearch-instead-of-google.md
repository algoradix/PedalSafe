# NYC GeoSearch instead of Google Maps

PedalSafe looks up addresses, Address Suggestions and the rider's current location with NYC Planning Labs' GeoSearch (`geosearch.planninglabs.nyc`), and computes Travel Time locally from Route length at a fixed Riding Speed. It no longer uses Google Maps. GeoSearch is free, needs no API key and can be called straight from the browser. Its NYC-only coverage is no loss, because the street network covers only NYC. Dropping Google removes the API key, billing and quota from deployment.

## Considered Options

- **Google Geocoding + Places Autocomplete**: gives the best match quality worldwide, but it needs a browser-exposed key, is billed per autocomplete session, and returns addresses outside NYC that we can't route anyway.
- **Google Distance Matrix for Travel Time**: is a deprecated legacy API with a cost on every call. It only scaled Google's own bike-route time to our Route's length, and a fixed Riding Speed gives an equally rough estimate with no external dependency.
