// Address Suggestions: while the rider types an Origin or Destination, offer
// NYC addresses from GeoSearch autocomplete (ADR 0001) as an accessible
// listbox. Picking one only fills the field with its label; the server looks
// that text up as usual. If GeoSearch fails, the list just doesn't appear.
// (An ES module: strict, and nothing here leaks into the page's globals.)

const AUTOCOMPLETE_URL = 'https://geosearch.planninglabs.nyc/v2/autocomplete';
const MIN_CHARACTERS = 3;
const DEBOUNCE_MS = 250;
const MAX_SUGGESTIONS = 5;

// Up to MAX_SUGGESTIONS distinct labels from a GeoSearch FeatureCollection.
function labelsFrom(collection) {
  const labels = (collection.features || [])
    .map((feature) => feature.properties && feature.properties.label)
    .filter(Boolean);
  return [...new Set(labels)].slice(0, MAX_SUGGESTIONS);
}

// The Address Suggestion labels for the typed text. Throws if GeoSearch fails.
async function fetchSuggestions(text, signal) {
  const params = new URLSearchParams({ text, size: String(MAX_SUGGESTIONS) });
  // A plain GET with no custom headers: GeoSearch rejects CORS preflights.
  const response = await fetch(AUTOCOMPLETE_URL + '?' + params, { signal });
  if (!response.ok) throw new Error('GeoSearch ' + response.status);
  return labelsFrom(await response.json());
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

  const options = () => list.querySelectorAll('[role="option"]');

  function close() {
    list.hidden = true;
    list.replaceChildren();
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

  function pick(label) {
    input.value = label;
    close();
  }

  function show(labels) {
    close();
    if (labels.length === 0) return;
    labels.forEach((label, i) => {
      const option = document.createElement('li');
      option.id = list.id + '-' + i;
      option.setAttribute('role', 'option');
      option.setAttribute('aria-selected', 'false');
      option.textContent = label;
      // Keep focus in the input so the list isn't closed before the click.
      option.addEventListener('mousedown', (event) => event.preventDefault());
      option.addEventListener('click', () => pick(label));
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
      const labels = await fetchSuggestions(text, controller.signal);
      if (pending === controller && document.activeElement === input) show(labels);
    } catch (error) {
      // Suggestions are a convenience: on any failure, show nothing.
      if (pending === controller) close();
    }
  }

  input.addEventListener('input', () => {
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
      pick(options()[active].textContent);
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
