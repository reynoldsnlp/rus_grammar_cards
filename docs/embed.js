/*
 * Umbrella pages (card views and combined sections) show other pages of the
 * site in <iframe class="embed"> elements. This script makes each embedded
 * page look like part of the umbrella page:
 *
 *   - the iframe grows to the height of its content, and keeps fitting it
 *     as the window is resized (this also works for umbrellas nested in
 *     umbrellas);
 *   - the embedded page gets class "embedded" on <html>, which style.css
 *     uses to drop the breadcrumbs, page margins, etc.;
 *   - links inside the embedded page open in the whole window.
 *
 * Options, as attributes on the iframe:
 *
 *   data-only="h1, .footnotes"   show only these top-level parts of <main>
 *   data-hide=".footnotes"       hide these parts of the page
 *   data-class="columns-4"       extra classes for the embedded <html>
 *
 * The content itself always comes from the embedded page, so it is never
 * duplicated. This needs the pages to be served over http(s) (GitHub Pages,
 * or `python3 -m http.server -d docs` locally): browsers don't let a page
 * look inside iframes opened from file:// URLs, so there the iframes keep a
 * fixed height and scroll.
 */
(function () {
  "use strict";

  function setup(frame) {
    var doc;
    try {
      doc = frame.contentDocument;
    } catch (e) {
      return; // not same-origin (e.g. file://): leave the fallback height
    }
    if (!doc || !doc.body || doc.location.href === "about:blank" ||
        doc.documentElement.classList.contains("embedded")) {
      return;
    }
    var root = doc.documentElement;
    root.classList.add("embedded");
    (frame.dataset.class || "").split(/\s+/).forEach(function (c) {
      if (c) root.classList.add(c);
    });

    var css = "";
    if (frame.dataset.hide) {
      css += frame.dataset.hide + " { display: none !important; }\n";
    }
    if (frame.dataset.only) {
      css += "main > :not(" + frame.dataset.only + ") { display: none !important; }\n";
    }
    if (css) {
      var style = doc.createElement("style");
      style.textContent = css;
      doc.head.appendChild(style);
    }
    if (!doc.querySelector("base")) {
      var base = doc.createElement("base");
      base.target = "_top";
      doc.head.appendChild(base);
    }

    function fit() {
      var h = Math.ceil(doc.body.getBoundingClientRect().height);
      if (h && frame.style.height !== h + "px") frame.style.height = h + "px";
    }
    frame.classList.add("fitted");
    fit();
    if ("ResizeObserver" in window) {
      new ResizeObserver(fit).observe(doc.body);
    } else {
      window.addEventListener("resize", fit);
    }
    if (doc.fonts && doc.fonts.ready) doc.fonts.ready.then(fit);
  }

  function init() {
    document.querySelectorAll("iframe.embed").forEach(function (frame) {
      frame.addEventListener("load", function () { setup(frame); });
      if (frame.contentDocument && frame.contentDocument.readyState === "complete") {
        setup(frame);
      }
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
