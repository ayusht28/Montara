// Runs before first paint so the page never flashes the wrong theme.
(function () {
  var saved = null;
  try {
    saved = localStorage.getItem("montara-theme");
  } catch (e) {
    /* storage can be blocked; fall through to the system setting */
  }
  var light = window.matchMedia("(prefers-color-scheme: light)").matches;
  document.documentElement.dataset.theme =
    saved === "light" || saved === "dark" ? saved : light ? "light" : "dark";
})();
