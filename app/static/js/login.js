/* ---------------- login.js - small helpers for the login page ---------------- */
(function () {
    "use strict";

    var password = document.getElementById("password");

    /* ---------------- Show / hide password ---------------- */

    var toggle = document.querySelector("[data-password-toggle]");
    if (toggle && password) {
        toggle.addEventListener("click", function () {
            var showNow = password.type === "password";
            password.type = showNow ? "text" : "password";
            toggle.classList.toggle("is-on", showNow);
            var label = showNow ? "Hide password" : "Show password";
            toggle.setAttribute("aria-label", label);
            toggle.title = label;
            password.focus();
        });
    }

    /* ---------------- Caps Lock warning ---------------- */

    var capsHint = document.querySelector("[data-caps-hint]");
    if (password && capsHint) {
        password.addEventListener("keyup", function (event) {
            capsHint.hidden = !event.getModifierState("CapsLock");
        });
        password.addEventListener("blur", function () {
            capsHint.hidden = true;
        });
    }

    /* ---------------- Loading look while the form is sent ---------------- */

    var forms = document.querySelectorAll("[data-login-form]");
    for (var i = 0; i < forms.length; i++) {
        forms[i].addEventListener("submit", function (event) {
            var button = event.target.querySelector("[data-submit]");
            button.classList.add("is-loading");
            button.querySelector("[data-submit-text]").textContent = button.getAttribute("data-loading-text");
        });
    }
})();
