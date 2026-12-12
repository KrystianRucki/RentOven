/*
 * RentOven - order form enhancements.
 *
 * Progressive enhancement only: the form works without JavaScript and the
 * server remains the source of truth for validation.
 */
(function () {
  'use strict';

  var form = document.querySelector('[data-order-form]');
  if (!form) {
    return;
  }

  var itemCount = form.querySelector('[name="item_count"]');

  /* --- Item limit popup -------------------------------------------------- */

  var dialog = document.querySelector('[data-item-limit-dialog]');
  var maxItems = dialog ? parseInt(dialog.dataset.maxItems, 10) : NaN;

  function overItemLimit() {
    var value = Number(itemCount.value);
    return Number.isInteger(value) && value > maxItems;
  }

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
      if (overItemLimit()) {
        showItemLimitDialog();
      }
    });

    form.addEventListener('submit', function (event) {
      if (overItemLimit()) {
        event.preventDefault();
        showItemLimitDialog();
      }
    });
  }
})();
