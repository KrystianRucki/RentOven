/*
 * RentOven - order form enhancements.
 *
 * Progressive enhancement only: the form works without JavaScript and the
 * server remains the source of truth for validation. Messages here match the
 * ones the server sends, so the customer sees the same text either way.
 */
(function () {
  'use strict';

  var form = document.querySelector('[data-order-form]');
  if (!form) {
    return;
  }

  var firingTypes = Array.prototype.slice.call(form.querySelectorAll('[name="firing_type"]'));
  var itemCount = form.querySelector('[name="item_count"]');
  var notes = form.querySelector('[name="notes"]');
  var submitButton = form.querySelector('[data-submit]');
  var SIDES = [
    { input: form.querySelector('[name="package_length_cm"]'), name: 'length' },
    { input: form.querySelector('[name="package_width_cm"]'), name: 'width' },
    { input: form.querySelector('[name="package_height_cm"]'), name: 'height' }
  ];
  var NOTES_WARNING_FROM = 0.9;

  function fieldOf(input) {
    return input.closest('.field');
  }

  function bounds(input) {
    return { min: Number(input.getAttribute('min')), max: Number(input.getAttribute('max')) };
  }

  /* --- Inline errors (same markup as the server renders) ---------------- */

  function clearError(input) {
    var field = fieldOf(input);
    field.classList.remove('field--invalid');
    input.removeAttribute('aria-invalid');
    var errors = field.querySelector('.field__errors');
    if (errors) {
      var describedBy = (input.getAttribute('aria-describedby') || '').split(' ').filter(function (id) {
        return id && id !== errors.id;
      });
      if (describedBy.length) {
        input.setAttribute('aria-describedby', describedBy.join(' '));
      } else {
        input.removeAttribute('aria-describedby');
      }
      errors.remove();
    }
  }

  function showError(input, message) {
    clearError(input);
    var field = fieldOf(input);
    var list = document.createElement('ul');
    list.className = 'field__errors';
    list.id = input.id + '_error';
    var item = document.createElement('li');
    item.textContent = message;
    list.appendChild(item);
    field.querySelector('.field__control').after(list);
    field.classList.add('field--invalid');
    input.setAttribute('aria-invalid', 'true');
    var describedBy = (input.getAttribute('aria-describedby') || '').split(' ').filter(Boolean);
    describedBy.unshift(list.id);
    input.setAttribute('aria-describedby', describedBy.join(' '));
  }

  [itemCount, notes].concat(SIDES.map(function (side) { return side.input; })).forEach(function (input) {
    input.addEventListener('input', function () {
      if (fieldOf(input).classList.contains('field--invalid')) {
        clearError(input);
      }
    });
  });

  firingTypes.forEach(function (radio) {
    radio.addEventListener('change', function () {
      clearError(firingTypes[0]);
    });
  });

  /* --- Checks ------------------------------------------------------------ */

  // Returns 'required', 'invalid', 'min_value', 'max_value' or '' for a whole-number input.
  function numberProblem(input) {
    if (input.validity && input.validity.badInput) {
      return 'invalid';
    }
    var raw = input.value.trim();
    if (!raw) {
      return 'required';
    }
    var value = Number(raw);
    if (!Number.isInteger(value)) {
      return 'invalid';
    }
    var limit = bounds(input);
    if (value < limit.min) {
      return 'min_value';
    }
    if (value > limit.max) {
      return 'max_value';
    }
    return '';
  }

  function itemMessage(problem) {
    return {
      required: 'Enter the number of items.',
      invalid: 'Enter a whole number of items.',
      min_value: 'An order needs at least 1 item.',
      max_value: 'You can send up to ' + bounds(itemCount).max + ' items in one order.'
    }[problem];
  }

  function sideMessage(problem, side) {
    return {
      required: 'Enter the package ' + side.name + ' in cm.',
      invalid: 'Enter the package ' + side.name + ' as a whole number of cm.',
      min_value: 'The package ' + side.name + ' must be at least 1 cm.',
      max_value: 'The package ' + side.name + ' can be at most ' + bounds(side.input).max + ' cm.'
    }[problem];
  }

  function validate() {
    var firstInvalid = null;

    function fail(input, message) {
      showError(input, message);
      firstInvalid = firstInvalid || input;
    }

    // Errors for the radio group are attached to its first option.
    if (firingTypes.length && !firingTypes.some(function (radio) { return radio.checked; })) {
      fail(firingTypes[0], 'Choose a firing type.');
    }

    var itemProblem = numberProblem(itemCount);
    if (itemProblem) {
      fail(itemCount, itemMessage(itemProblem));
    }

    SIDES.forEach(function (side) {
      var problem = numberProblem(side.input);
      if (problem) {
        fail(side.input, sideMessage(problem, side));
      }
    });

    var maxNotes = Number(notes.getAttribute('maxlength'));
    if (maxNotes && notes.value.length > maxNotes) {
      fail(notes, 'Notes can be at most ' + maxNotes + ' characters (you entered ' + notes.value.length + ').');
    }

    return { firstInvalid: firstInvalid, overItemLimit: itemProblem === 'max_value' };
  }

  /* --- Item limit popup -------------------------------------------------- */

  var dialog = document.querySelector('[data-item-limit-dialog]');

  function showItemLimitDialog() {
    if (dialog && typeof dialog.showModal === 'function' && !dialog.open) {
      dialog.showModal();
    }
  }

  if (dialog) {
    // Closing the popup puts the cursor back in the field to correct.
    dialog.addEventListener('close', function () {
      itemCount.focus();
      itemCount.select();
    });

    // Clicking the dark backdrop closes it too.
    dialog.addEventListener('click', function (event) {
      if (event.target === dialog) {
        dialog.close();
      }
    });

    itemCount.addEventListener('change', function () {
      if (numberProblem(itemCount) === 'max_value') {
        showItemLimitDialog();
      }
    });
  }

  /* --- Notes character counter ------------------------------------------ */

  var maxNotesLength = Number(notes.getAttribute('maxlength'));
  if (maxNotesLength) {
    var counter = document.createElement('p');
    counter.className = 'char-counter';
    counter.id = notes.id + '_counter';
    fieldOf(notes).querySelector('.field__control').after(counter);
    notes.setAttribute(
      'aria-describedby',
      ((notes.getAttribute('aria-describedby') || '') + ' ' + counter.id).trim()
    );

    var updateCounter = function () {
      var length = notes.value.length;
      counter.textContent = length + ' / ' + maxNotesLength;
      counter.classList.toggle('is-near-limit', length >= maxNotesLength * NOTES_WARNING_FROM);
    };
    notes.addEventListener('input', updateCounter);
    updateCounter();
  }

  /* --- Submit: check, then lock against double submission --------------- */

  form.addEventListener('submit', function (event) {
    if (form.dataset.submitting) {
      // Second click or Enter while the first request is on its way.
      event.preventDefault();
      return;
    }

    var result = validate();
    if (result.firstInvalid) {
      event.preventDefault();
      if (result.overItemLimit) {
        showItemLimitDialog();
      } else {
        result.firstInvalid.focus();
      }
      return;
    }

    form.dataset.submitting = '1';
    submitButton.disabled = true;
    submitButton.setAttribute('aria-busy', 'true');
    submitButton.dataset.label = submitButton.textContent;
    submitButton.textContent = 'Placing order…';
  });

  // Coming back with the browser's Back button can restore the page with the
  // button still locked, so unlock it whenever the page is shown.
  window.addEventListener('pageshow', function () {
    delete form.dataset.submitting;
    submitButton.disabled = false;
    submitButton.removeAttribute('aria-busy');
    if (submitButton.dataset.label) {
      submitButton.textContent = submitButton.dataset.label;
    }
  });
})();
