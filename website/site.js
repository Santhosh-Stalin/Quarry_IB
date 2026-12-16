// Motion here only explains or orients: sections fade in as they are reached, the pipeline lights up in order,
// and a thin bar shows reading progress. All of it is off under prefers-reduced-motion.
(function () {
  var reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // reading progress
  var bar = document.getElementById("bar");
  function progress() {
    var h = document.documentElement.scrollHeight - innerHeight;
    bar.style.width = (h > 0 ? Math.min(100, scrollY / h * 100) : 0) + "%";
    if (scrollY < 200) [].forEach.call(document.querySelectorAll(".top nav a[aria-current]"), function (a) { a.removeAttribute("aria-current"); });
  }
  addEventListener("scroll", progress, { passive: true });
  progress();

  // current section in the nav
  var links = [].slice.call(document.querySelectorAll(".top nav a[href^='#']"));
  var secs = links.map(function (a) { return document.querySelector(a.getAttribute("href")); });
  if ("IntersectionObserver" in window) {
    var nav = new IntersectionObserver(function (es) {
      es.forEach(function (e) {
        if (e.isIntersecting && scrollY >= 200) links.forEach(function (a) {
          if (a.getAttribute("href") === "#" + e.target.id) a.setAttribute("aria-current", "true"); else a.removeAttribute("aria-current");
        });
      });
    }, { rootMargin: "-30% 0px -60% 0px" });
    secs.forEach(function (s) { if (s) nav.observe(s); });
  }

  if (reduce || !("IntersectionObserver" in window)) {
    document.documentElement.className = "";
    return;
  }

  // reveal sections once
  var io = new IntersectionObserver(function (es) {
    es.forEach(function (e) { if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); } });
  }, { threshold: 0.12 });
  [].forEach.call(document.querySelectorAll(".reveal, .flow, .compare"), function (el) { io.observe(el); });

})();
