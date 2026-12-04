/*
 * RentOven - registration form enhancements.
 *
 * Progressive enhancement only: the form works without JavaScript and the
 * server remains the source of truth for validation.
 */
(function () {
  'use strict';

  var form = document.querySelector('[data-register-form]');
  if (!form) {
    return;
  }

  var EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
  var MESSAGES = {
    first_name: 'Enter your first name.',
    email_required: 'Enter your e-mail address.',
    email_invalid: 'Enter a valid e-mail address.',
    password_required: 'Enter a password.',
    password_mismatch: 'The two password fields didn’t match.'
  };

  var inputs = {
    firstName: form.querySelector('[name="first_name"]'),
    email: form.querySelector('[name="email"]'),
    password1: form.querySelector('[name="password1"]'),
    password2: form.querySelector('[name="password2"]')
  };
  var submitButton = form.querySelector('[data-submit]');

  function fieldOf(input) {
    return input.closest('.field');
  }

  /* --- Inline errors ---------------------------------------------------- */

  function clearError(input) {
    var field = fieldOf(input);
    field.classList.remove('field--invalid');
    input.removeAttribute('aria-invalid');
    var errors = field.querySelector('.field__errors');
    if (errors) {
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
    if (describedBy.indexOf(list.id) === -1) {
      describedBy.unshift(list.id);
      input.setAttribute('aria-describedby', describedBy.join(' '));
    }
  }

  Object.keys(inputs).forEach(function (key) {
    var input = inputs[key];
    if (input) {
      input.addEventListener('input', function () {
        if (fieldOf(input).classList.contains('field--invalid')) {
          clearError(input);
        }
      });
    }
  });

  /* --- Show / hide password -------------------------------------------- */

  [inputs.password1, inputs.password2].forEach(function (input) {
    if (!input) {
      return;
    }
    var control = input.parentElement;
    control.classList.add('field__control--password');

    var toggle = document.createElement('button');
    toggle.type = 'button';
    toggle.className = 'password-toggle';
    toggle.textContent = 'Show';
    toggle.setAttribute('aria-label', 'Show password');
    toggle.setAttribute('aria-controls', input.id);
    toggle.setAttribute('aria-pressed', 'false');

    toggle.addEventListener('click', function () {
      var visible = input.type === 'password';
      input.type = visible ? 'text' : 'password';
      toggle.textContent = visible ? 'Hide' : 'Show';
      toggle.setAttribute('aria-label', visible ? 'Hide password' : 'Show password');
      toggle.setAttribute('aria-pressed', String(visible));
      input.focus();
    });

    control.appendChild(toggle);
  });

  /* --- Password strength meter ----------------------------------------- */

  var LEVELS = [
    { label: 'Too short', className: 'is-weak' },
    { label: 'Weak', className: 'is-weak' },
    { label: 'Fair', className: 'is-fair' },
    { label: 'Good', className: 'is-good' },
    { label: 'Strong', className: 'is-strong' }
  ];

  function scorePassword(value) {
    if (value.length < 8) {
      return 0;
    }
    var score = 1;
    if (value.length >= 12) score += 1;
    if (/[a-z]/.test(value) && /[A-Z]/.test(value)) score += 1;
    if (/\d/.test(value)) score += 0.5;
    if (/[^A-Za-z0-9]/.test(value)) score += 0.5;
    if (/^\d+$/.test(value)) score = 1;
    return Math.min(4, Math.floor(score));
  }

  var meter;
  if (inputs.password1) {
    meter = document.createElement('div');
    meter.className = 'strength';
    meter.hidden = true;
    meter.innerHTML =
      '<div class="strength__bar" aria-hidden="true">' +
      '<span></span><span></span><span></span><span></span>' +
      '</div>' +
      '<p class="strength__label" aria-live="polite"></p>';
    fieldOf(inputs.password1).querySelector('.field__control').after(meter);

    inputs.password1.addEventListener('input', function () {
      var value = inputs.password1.value;
      meter.hidden = value.length === 0;
      var score = scorePassword(value);
      var level = LEVELS[score];
      meter.className = 'strength ' + level.className;
      meter.dataset.level = String(Math.max(score, 1));
      meter.querySelector('.strength__label').textContent = 'Password strength: ' + level.label;
      updateMatch();
    });
  }

  /* --- Password match hint --------------------------------------------- */

  var matchHint;
  if (inputs.password2) {
    matchHint = document.createElement('p');
    matchHint.className = 'match-hint';
    matchHint.setAttribute('aria-live', 'polite');
    matchHint.hidden = true;
    fieldOf(inputs.password2).querySelector('.field__control').after(matchHint);
    inputs.password2.addEventListener('input', updateMatch);
  }

  function updateMatch() {
    if (!matchHint) {
      return;
    }
    var value = inputs.password2.value;
    if (!value) {
      matchHint.hidden = true;
      return;
    }
    var matches = value === inputs.password1.value;
    matchHint.hidden = false;
    matchHint.textContent = matches ? 'Passwords match' : 'Passwords don’t match yet';
    matchHint.classList.toggle('is-ok', matches);
  }

  /* --- Client-side checks on submit ------------------------------------- */

  function validate() {
    var firstInvalid = null;

    function fail(input, message) {
      showError(input, message);
      firstInvalid = firstInvalid || input;
    }

    if (!inputs.firstName.value.trim()) {
      fail(inputs.firstName, MESSAGES.first_name);
    }

    var email = inputs.email.value.trim();
    if (!email) {
      fail(inputs.email, MESSAGES.email_required);
    } else if (!EMAIL_PATTERN.test(email)) {
      fail(inputs.email, MESSAGES.email_invalid);
    }

    if (!inputs.password1.value) {
      fail(inputs.password1, MESSAGES.password_required);
    } else if (inputs.password2.value !== inputs.password1.value) {
      fail(inputs.password2, MESSAGES.password_mismatch);
    }

    return firstInvalid;
  }

  form.addEventListener('submit', function (event) {
    var firstInvalid = validate();
    if (firstInvalid) {
      event.preventDefault();
      firstInvalid.focus();
      return;
    }
    submitButton.disabled = true;
    submitButton.dataset.label = submitButton.textContent;
    submitButton.textContent = 'Creating account…';
  });

  // Re-enable the button when the page is restored from the back/forward cache.
  window.addEventListener('pageshow', function () {
    if (submitButton.disabled) {
      submitButton.disabled = false;
      submitButton.textContent = submitButton.dataset.label || 'Create account';
    }
  });
})();
