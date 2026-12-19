// Address Suggestions: while the rider types an Origin or Destination, offer
// NYC addresses and named places from Google Places Autocomplete (ADR 0003),
// as an accessible listbox. The page asks this server (/suggestions and
// /places/<id>), which holds the API key and calls Google. Picking one fills
// the field with its label and pins its point (pins.js), so the server routes
// from exactly there. If the service fails, suggestions just don't appear.
// (An ES module: strict, and nothing here leaks into the page's globals.)

import { pin, unpin } from './pins.js';

const MIN_CHARACTERS = 3;
const DEBOUNCE_MS = 250;

// A suggestion: { label, name, detail, place_id }. `name` and `detail` are
// the label split for display; `detail` may be empty.

// One autocomplete session per field, from first keystroke to pick: Google
// bills the session once rather than every keystroke.
function newSession() {
  if (crypto.randomUUID) return crypto.randomUUID();
  return Array.from(crypto.getRandomValues(new Uint8Array(16)),
    (b) => b.toString(16).padStart(2, '0')).join('');
}

async function fetchJson(url, signal) {
  const response = await fetch(url, { signal });
  if (!response.ok) throw new Error(url + ' ' + response.status);
  return response.json();
}

function fetchSuggestions(text, session, signal) {
  return fetchJson('/suggestions?' + new URLSearchParams({ q: text, session }), signal);
}

// The picked place's [lng, lat].
async function fetchPoint(placeId, session) {
  const point = await fetchJson(
    '/places/' + encodeURIComponent(placeId) + '?' + new URLSearchParams({ session }));
  return [point.lng, point.lat];
}

function addressSuggestions(input) {
  const list = document.createElement('ul');
  list.id = input.id + '-suggestions';
  list.className = 'address-suggestions';
  list.setAttribute('role', 'listbox');
  list.setAttribute('aria-label', 'Address Suggestions');
  list.hidden = true;

  const field = document.createElement('span');
  field.className = 'address-field';
  input.parentNode.insertBefore(field, input);
  field.appendChild(input);
  field.appendChild(list);

  input.setAttribute('role', 'combobox');
  input.setAttribute('aria-autocomplete', 'list');
  input.setAttribute('aria-controls', list.id);
  input.setAttribute('aria-expanded', 'false');
  input.setAttribute('autocomplete', 'off');

  let timer = null;
  let pending = null;
  let active = -1;
  let shown = [];
  let session = newSession();

  const options = () => list.querySelectorAll('[role="option"]');

  function close() {
    list.hidden = true;
    list.replaceChildren();
    shown = [];
    active = -1;
    input.setAttribute('aria-expanded', 'false');
    input.removeAttribute('aria-activedescendant');
  }

  function highlight(index) {
    const all = options();
    active = index;
    all.forEach((option, i) => {
      option.setAttribute('aria-selected', i === index ? 'true' : 'false');
    });
    if (index >= 0) {
      input.setAttribute('aria-activedescendant', all[index].id);
      all[index].scrollIntoView({ block: 'nearest' });
    } else {
      input.removeAttribute('aria-activedescendant');
    }
  }

  async function pick(suggestion) {
    input.value = suggestion.label;
    unpin(input);
    close();
    const pickedIn = session;
    session = newSession(); // the pick ends this session
    let lng, lat;
    try {
      [lng, lat] = await fetchPoint(suggestion.place_id, pickedIn);
    } catch (error) {
      return; // unpinned: the server looks the label up as typed text
    }
    // Only if the rider hasn't edited the field since picking.
    if (input.value === suggestion.label && Number.isFinite(lat) && Number.isFinite(lng)) {
      pin(input, lat, lng);
    }
  }

  function show(suggestions) {
    close();
    if (suggestions.length === 0) return;
    shown = suggestions;
    suggestions.forEach((suggestion, i) => {
      const option = document.createElement('li');
      option.id = list.id + '-' + i;
      option.setAttribute('role', 'option');
      option.setAttribute('aria-selected', 'false');
      if (suggestion.detail) {
        option.setAttribute('aria-label', suggestion.label);
        const name = document.createElement('span');
        name.className = 'suggestion-name';
        name.textContent = suggestion.name;
        const detail = document.createElement('span');
        detail.className = 'suggestion-detail';
        detail.textContent = suggestion.detail;
        option.append(name, detail);
      } else {
        option.textContent = suggestion.label;
      }
      // Keep focus in the input so the list isn't closed before the click.
      option.addEventListener('mousedown', (event) => event.preventDefault());
      option.addEventListener('click', () => pick(suggestion));
      list.appendChild(option);
    });
    list.hidden = false;
    input.setAttribute('aria-expanded', 'true');
  }

  async function suggest(text) {
    if (pending) pending.abort();
    const controller = new AbortController();
    pending = controller;
    try {
      const suggestions = await fetchSuggestions(text, session, controller.signal);
      if (pending === controller && document.activeElement === input) show(suggestions);
    } catch (error) {
      // Suggestions are a convenience: on any failure, show nothing.
      if (pending === controller) close();
    }
  }

  input.addEventListener('input', () => {
    unpin(input); // the text no longer names the picked place
    clearTimeout(timer);
    if (pending) pending.abort();
    pending = null;
    const text = input.value.trim();
    if (text.length < MIN_CHARACTERS) {
      close();
      return;
    }
    timer = setTimeout(() => suggest(text), DEBOUNCE_MS);
  });

  input.addEventListener('keydown', (event) => {
    const count = options().length;
    if (list.hidden || count === 0) return;
    if (event.key === 'ArrowDown') {
      event.preventDefault();
      highlight((active + 1) % count);
    } else if (event.key === 'ArrowUp') {
      event.preventDefault();
      highlight(active <= 0 ? count - 1 : active - 1);
    } else if (event.key === 'Enter' && active >= 0) {
      event.preventDefault();
      pick(shown[active]);
    } else if (event.key === 'Escape') {
      event.preventDefault();
      close();
    }
  });

  input.addEventListener('blur', close);
}

window.addEventListener('DOMContentLoaded', () => {
  for (const id of ['origin', 'destination']) {
    const input = document.getElementById(id);
    if (input) addressSuggestions(input);
  }
});
