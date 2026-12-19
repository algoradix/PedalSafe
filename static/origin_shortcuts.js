// Origin shortcuts:
// - "use my location" fills the Origin with the nearest NYC address to the
//   rider's current location (browser geolocation + GeoSearch reverse, ADR 0001)
//   and pins the Origin to where the rider actually is (pins.js);
// - swap exchanges Origin and Destination, with their pins, without submitting.
// (An ES module: strict, and nothing here leaks into the page's globals.)

import { pin, swapPins } from './pins.js';

const GEOSEARCH_REVERSE = 'https://geosearch.planninglabs.nyc/v2/reverse';
const OUTSIDE_NYC = "You're outside New York City";
const LOCATION_ACCESS_OFF = 'Location access is off. Type your Origin instead.';
const COULDNT_FIND_LOCATION = "Couldn't find your location. Type your Origin instead.";

// The label of the NYC address nearest to (latitude, longitude), or null
// outside NYC. Throws if GeoSearch fails.
// GeoSearch keeps NYC addresses (source "nycpad") on its "venue" layer; it has
// no "address" layer. Outside NYC the venue layer answers with nothing; without
// it, GeoSearch would answer with a country-level place, hence the source check.
async function nearestAddress(latitude, longitude) {
  const params = new URLSearchParams({
    'point.lat': latitude,
    'point.lon': longitude,
    size: 1,
    layers: 'venue',
  });
  const response = await fetch(GEOSEARCH_REVERSE + '?' + params);
  if (!response.ok) throw new Error('GeoSearch ' + response.status);
  const result = await response.json();
  const address = (result.features || []).find(
    (feature) => feature.properties.source === 'nycpad');
  return address ? address.properties.label : null;
}

window.addEventListener('DOMContentLoaded', () => {
  const origin = document.getElementById('origin');
  const destination = document.getElementById('destination');
  const status = document.getElementById('origin-status');

  async function fillOrigin(position) {
    let address;
    try {
      address = await nearestAddress(position.coords.latitude, position.coords.longitude);
    } catch (error) {
      status.textContent = COULDNT_FIND_LOCATION;
      return;
    }
    if (address === null) {
      status.textContent = OUTSIDE_NYC;
      return;
    }
    origin.value = address;
    pin(origin, position.coords.latitude, position.coords.longitude);
  }

  document.getElementById('use-my-location').addEventListener('click', () => {
    status.textContent = '';
    if (!navigator.geolocation) {
      // e.g. a page served over plain HTTP from another host
      status.textContent = COULDNT_FIND_LOCATION;
      return;
    }
    navigator.geolocation.getCurrentPosition(fillOrigin, () => {
      status.textContent = LOCATION_ACCESS_OFF;
    });
  });

  document.getElementById('swap').addEventListener('click', () => {
    [origin.value, destination.value] = [destination.value, origin.value];
    swapPins(origin, destination);
  });
});
