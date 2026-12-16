// Small progressive enhancements. Everything works without JavaScript.
(function () {
  "use strict";

  // Ask before destructive actions: <form data-confirm="...">
  document.addEventListener("submit", function (event) {
    var form = event.target;
    var message = form.getAttribute("data-confirm");
    if (message && !window.confirm(message)) {
      event.preventDefault();
    }
  });

  // Copy-to-clipboard buttons: <button data-copy="#element-id">
  document.querySelectorAll("[data-copy]").forEach(function (button) {
    button.addEventListener("click", function () {
      var target = document.querySelector(button.getAttribute("data-copy"));
      if (!target) return;
      var text = target.value || target.textContent;
      navigator.clipboard.writeText(text).then(function () {
        var original = button.textContent;
        button.textContent = "Copied";
        setTimeout(function () { button.textContent = original; }, 1600);
      });
    });
  });

  // Auto-submit filter selects: <select data-autosubmit>
  document.querySelectorAll("select[data-autosubmit]").forEach(function (select) {
    select.addEventListener("change", function () { select.form.submit(); });
  });

  // Close open dropdown menus when clicking elsewhere.
  document.addEventListener("click", function (event) {
    document.querySelectorAll("details.menu[open]").forEach(function (menu) {
      if (!menu.contains(event.target)) menu.removeAttribute("open");
    });
  });

  // Show the "date sent" field only when recording a letter as sent.
  var status = document.getElementById("id_status");
  var dateField = document.getElementById("id_date");
  if (status && dateField && status.tagName === "SELECT") {
    var wrapper = dateField.closest(".field");
    var sync = function () {
      if (!wrapper) return;
      var needsDate = status.value === "sent" || status.value === "received";
      wrapper.classList.toggle("is-optional", !needsDate);
      if (needsDate && !dateField.value) {
        dateField.value = new Date().toISOString().slice(0, 10);
      }
    };
    status.addEventListener("change", sync);
  }
})();
