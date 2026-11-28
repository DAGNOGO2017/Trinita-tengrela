/**
 * Micro-interactions Trinita — toasts depuis les flashs, busy sur submit.
 */
(function () {
  "use strict";

  var reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  function ensureHost() {
    var host = document.getElementById("toast-host");
    if (host) return host;
    host = document.createElement("div");
    host.id = "toast-host";
    host.className = "toast-host";
    host.setAttribute("aria-live", "polite");
    host.setAttribute("aria-atomic", "true");
    document.body.appendChild(host);
    return host;
  }

  function toast(message, category) {
    var host = ensureHost();
    var el = document.createElement("div");
    el.className = "toast";
    if (category === "ok") el.classList.add("is-ok");
    if (category === "erreur") el.classList.add("is-erreur");
    el.textContent = message;
    host.appendChild(el);
    window.setTimeout(function () {
      el.classList.add("is-out");
      window.setTimeout(function () {
        el.remove();
      }, reduceMotion ? 0 : 200);
    }, 3200);
  }

  function mirrorFlashes() {
    var items = document.querySelectorAll(".flash li");
    items.forEach(function (li) {
      var cat = "ok";
      if (li.classList.contains("erreur")) cat = "erreur";
      else if (li.classList.contains("ok")) cat = "ok";
      toast(li.textContent.trim(), cat);
    });
  }

  function wireBusySubmit() {
    document.querySelectorAll("form").forEach(function (form) {
      form.addEventListener("submit", function () {
        var btn = form.querySelector('button[type="submit"]:not(:disabled)');
        if (!btn) return;
        btn.classList.add("is-busy");
        btn.setAttribute("aria-busy", "true");
        btn.disabled = true;
      });
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", function () {
      mirrorFlashes();
      wireBusySubmit();
    });
  } else {
    mirrorFlashes();
    wireBusySubmit();
  }
})();
