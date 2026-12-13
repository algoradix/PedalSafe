'use strict';

// Address Suggestions: while the rider types an Origin or Destination, offer
// NYC addresses from GeoSearch autocomplete (ADR 0001) as an accessible
// listbox. Picking one only fills the field with its label; the server looks
// that text up as usual. If GeoSearch fails, the list just doesn't appear.
(function () {
  var AUTOCOMPLETE_URL = 'https://geosearch.planninglabs.nyc/v2/autocomplete';
  var MIN_CHARACTERS = 3;
  var DEBOUNCE_MS = 250;
  var MAX_SUGGESTIONS = 5;

  function addressSuggestions(input) {
    var list = document.createElement('ul');
    list.id = input.id + '-suggestions';
    list.className = 'address-suggestions';
    list.setAttribute('role', 'listbox');
    list.setAttribute('aria-label', 'Address Suggestions');
    list.hidden = true;

    var field = document.createElement('span');
    field.className = 'address-field';
    input.parentNode.insertBefore(field, input);
    field.appendChild(input);
    field.appendChild(list);

    input.setAttribute('role', 'combobox');
    input.setAttribute('aria-autocomplete', 'list');
    input.setAttribute('aria-controls', list.id);
    input.setAttribute('aria-expanded', 'false');
    input.setAttribute('autocomplete', 'off');

    var timer = null;
    var pending = null;
    var active = -1;

    function options() {
      return list.querySelectorAll('[role="option"]');
    }

    function close() {
      list.hidden = true;
      list.replaceChildren();
      active = -1;
      input.setAttribute('aria-expanded', 'false');
      input.removeAttribute('aria-activedescendant');
    }

    function highlight(index) {
      var all = options();
      active = index;
      all.forEach(function (option, i) {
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
      labels.forEach(function (label, i) {
        var option = document.createElement('li');
        option.id = list.id + '-' + i;
        option.setAttribute('role', 'option');
        option.setAttribute('aria-selected', 'false');
        option.textContent = label;
        // Keep focus in the input so the list isn't closed before the click.
        option.addEventListener('mousedown', function (event) {
          event.preventDefault();
        });
        option.addEventListener('click', function () {
          pick(label);
        });
        list.appendChild(option);
      });
      list.hidden = false;
      input.setAttribute('aria-expanded', 'true');
    }

    function labelsFrom(collection) {
      var seen = {};
      return (collection.features || [])
        .map(function (feature) { return feature.properties && feature.properties.label; })
        .filter(function (label) {
          if (!label || seen[label]) return false;
          seen[label] = true;
          return true;
        })
        .slice(0, MAX_SUGGESTIONS);
    }

    function suggest(text) {
      if (pending) pending.abort();
      var controller = new AbortController();
      pending = controller;
      var params = new URLSearchParams({ text: text, size: String(MAX_SUGGESTIONS) });
      // A plain GET with no custom headers: GeoSearch rejects CORS preflights.
      fetch(AUTOCOMPLETE_URL + '?' + params, { signal: controller.signal })
        .then(function (response) {
          if (!response.ok) throw new Error('GeoSearch ' + response.status);
          return response.json();
        })
        .then(function (collection) {
          if (pending === controller && document.activeElement === input) {
            show(labelsFrom(collection));
          }
        })
        .catch(function () {
          // Suggestions are a convenience: on any failure, show nothing.
          if (pending === controller) close();
        });
    }

    input.addEventListener('input', function () {
      clearTimeout(timer);
      if (pending) pending.abort();
      pending = null;
      var text = input.value.trim();
      if (text.length < MIN_CHARACTERS) {
        close();
        return;
      }
      timer = setTimeout(function () { suggest(text); }, DEBOUNCE_MS);
    });

    input.addEventListener('keydown', function (event) {
      var count = options().length;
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

  document.addEventListener('DOMContentLoaded', function () {
    ['origin', 'destination'].forEach(function (id) {
      var input = document.getElementById(id);
      if (input) addressSuggestions(input);
    });
  });
})();
