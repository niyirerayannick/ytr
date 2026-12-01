(function () {
  "use strict";

  document.querySelectorAll("[data-password-toggle]").forEach(function (button) {
    button.addEventListener("click", function () {
      var input = document.getElementById(button.getAttribute("aria-controls"));
      if (!input) return;

      var visible = input.type === "password";
      input.type = visible ? "text" : "password";
      button.setAttribute("aria-pressed", String(visible));
      button.setAttribute(
        "aria-label",
        visible ? button.dataset.hideLabel : button.dataset.showLabel
      );
      button.querySelector("[data-show-label]").hidden = visible;
      button.querySelector("[data-hide-label]").hidden = !visible;
    });
  });
})();
