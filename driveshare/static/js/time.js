// Converts the UTC timestamps the server renders into the viewer's local time.
// The server only ever deals in UTC (see timeutil.py), and the local zone is a
// browser concern, so this is the one place that conversion happens.
(function () {
  const fmt = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" });

  document.querySelectorAll("time[data-local-time]").forEach((el) => {
    const when = new Date(el.getAttribute("datetime"));
    // leave the raw UTC text alone if the value is somehow unparseable
    if (!isNaN(when)) {
      el.textContent = fmt.format(when);
      el.title = el.getAttribute("datetime"); // hover shows the original UTC value
    }
  });
})();
