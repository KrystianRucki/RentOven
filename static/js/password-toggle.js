/*
 * RentOven - "Show / Hide" button for every password field inside .field__control.
 * Used on the registration and login pages.
 */
(function () {
  'use strict';

  document.querySelectorAll('.field__control input[type="password"]').forEach(function (input) {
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
})();
