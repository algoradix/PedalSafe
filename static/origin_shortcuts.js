'use strict';

// Origin shortcuts:
// - "use my location" fills the Origin with the nearest NYC address to the
//   rider's current location (browser geolocation + GeoSearch reverse, ADR 0001);
// - swap exchanges Origin and Destination without submitting.

const GEOSEARCH_REVERSE = 'https://geosearch.planninglabs.nyc/v2/reverse';
const COULDNT_FIND_LOCATION = "Couldn't find your location. Type your Origin instead.";

// The label of the NYC address nearest to (latitude, longitude), or null
// outside NYC. There GeoSearch answers with nothing or with a coarse,
// country-level place that isn't an NYC address (source "nycpad").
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
  const address = result.features.find(function (feature) {
    return feature.properties.source === 'nycpad';
  });
  return address ? address.properties.label : null;
}

window.addEventListener('DOMContentLoaded', function () {
  const origin = document.getElementById('origin');
  const destination = document.getElementById('destination');
  const status = document.getElementById('origin-status');

  document.getElementById('use-my-location').addEventListener('click', function () {
    status.textContent = '';
    if (!navigator.geolocation) {
      status.textContent = COULDNT_FIND_LOCATION;
      return;
    }
    navigator.geolocation.getCurrentPosition(async function (position) {
      let address;
      try {
        address = await nearestAddress(position.coords.latitude, position.coords.longitude);
      } catch (error) {
        status.textContent = COULDNT_FIND_LOCATION;
        return;
      }
      if (address === null) {
        status.textContent = "You're outside New York City";
        return;
      }
      origin.value = address;
    }, function () {
      status.textContent = 'Location access is off. Type your Origin instead.';
    });
  });

  document.getElementById('swap').addEventListener('click', function () {
    const originAddress = origin.value;
    origin.value = destination.value;
    destination.value = originAddress;
  });
});
