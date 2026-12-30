/* Features: Adds shared navigation, alert, and textarea behavior. */
(function () {
  "use strict";

  const navToggle = document.getElementById("nav-toggle");
  const primaryNav = document.getElementById("primary-nav");

  if (navToggle && primaryNav) {
    navToggle.addEventListener("click", function () {
      const isOpen = primaryNav.classList.toggle("is-open");
      navToggle.setAttribute("aria-expanded", String(isOpen));
    });
    document.addEventListener("click", function (event) {
      const clickedInside = primaryNav.contains(event.target);
      const clickedToggle = navToggle.contains(event.target);
      if (!clickedInside && !clickedToggle) {
        primaryNav.classList.remove("is-open");
        navToggle.setAttribute("aria-expanded", "false");
      }
    });
  }

  function resizeTextarea(textarea) {
    textarea.style.height = "auto";
    textarea.style.height = textarea.scrollHeight + "px";
  }

  document.querySelectorAll("textarea").forEach(function (textarea) {
    resizeTextarea(textarea);
    textarea.addEventListener("input", function () {
      resizeTextarea(textarea);
    });
  });

  function hideFlash(flash) {
    flash.classList.add("is-hiding");
    window.setTimeout(function () {
      flash.remove();
    }, 220);
  }

  document.querySelectorAll(".flash").forEach(function (flash) {
    const closeButton = flash.querySelector(".flash-close");
    if (closeButton) {
      closeButton.addEventListener("click", function () {
        hideFlash(flash);
      });
    }
    window.setTimeout(function () {
      if (flash.isConnected) {
        hideFlash(flash);
      }
    }, 6500);
  });
})();
