// Pins: where a picked Address Suggestion, or the rider's location, actually is.
// Each address field has a hidden "<field>_at" input holding "lat,lng". It is
// sent with the form only while it holds a pin (a disabled input isn't sent),
// so a typed address alone still makes a plain /?origin=…&destination=… URL.

function pinInput(field) {
  return document.getElementById(field.id + '-at');
}

// Pin `field` to (latitude, longitude).
export function pin(field, latitude, longitude) {
  const input = pinInput(field);
  if (!input) return;
  input.value = latitude.toFixed(6) + ',' + longitude.toFixed(6);
  input.disabled = false;
}

// Drop `field`'s pin: its text will be looked up by name instead.
export function unpin(field) {
  const input = pinInput(field);
  if (!input) return;
  input.value = '';
  input.disabled = true;
}

// Exchange two fields' pins along with their text.
export function swapPins(a, b) {
  const pinA = pinInput(a);
  const pinB = pinInput(b);
  if (!pinA || !pinB) return;
  [pinA.value, pinB.value] = [pinB.value, pinA.value];
  [pinA.disabled, pinB.disabled] = [pinB.disabled, pinA.disabled];
}
