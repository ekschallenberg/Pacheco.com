/* Shared by every page: navigation, data loading, CSV parsing, service worker registration. */
(function () {
  const PAGES = [["index.html", "Today"], ["browse.html", "Browse"], ["market.html", "Market"]];
  const here = location.pathname.split("/").pop() || "index.html";
  const nav = document.getElementById("nav");
  if (nav) {
    // one sticky header: the page buttons on top, the new-postings ticker in its own row underneath
    nav.className = "site-header";
    nav.innerHTML = '<div class="navrow"><a class="brand" href="index.html">Job<small>Watcher</small></a>' + PAGES.map(([h, t]) =>
      `<a class="link" href="${h}"${h === here ? ' aria-current="page"' : ""}>${t}</a>`).join("") + '</div>' +
      '<div class="ticker" id="ticker" hidden aria-label="New postings"></div>';
  }

  function parseCSV(text) {
    const rows = []; let row = [], field = "", q = false;
    for (let i = 0; i < text.length; i++) {
      const c = text[i];
      if (q) {
        if (c === '"') { if (text[i + 1] === '"') { field += '"'; i++; } else q = false; } else field += c;
      } else if (c === '"') q = true;
      else if (c === ",") { row.push(field); field = ""; }
      else if (c === "\n") { row.push(field); rows.push(row); row = []; field = ""; }
      else if (c !== "\r") field += c;
    }
    if (field !== "" || row.length) { row.push(field); rows.push(row); }
    const head = rows.shift() || [];
    return rows.filter(r => r.length === head.length).map(r => Object.fromEntries(head.map((h, i) => [h, r[i]])));
  }

  async function getText(path) {
    const r = await fetch(path, { cache: "no-cache" });
    if (!r.ok) throw new Error(path + " " + r.status);
    return r.text();
  }
  let historyPromise = null;  // shared by the page and the ticker so the file is read once
  function loadHistory() {
    if (!historyPromise) historyPromise = getText("data/history.csv").then(t => parseCSV(t).map(r => Object.assign(r, {
      in_role: r.in_role === "true", first_run: r.first_run === "true" })));
    historyPromise.catch(() => { historyPromise = null; });
    return historyPromise;
  }
  /* highlights per posting: {posting_id: {salary, degree, language, experience}}; an item that is missing is "Not Listed" */
  async function loadDetails() { try { return JSON.parse(await getText("data/details.json")); } catch (e) { return {}; } }
  async function loadStatus() { return JSON.parse(await getText("data/status.json")); }
  function esc(s) { return String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])); }
  function dayNum(d) { const [y, m, dd] = d.split("-").map(Number); return Date.UTC(y, m - 1, dd) / 86400000; }

  const SMALL = new Set(["a", "an", "and", "as", "at", "but", "by", "for", "in", "of", "on", "or", "the", "to", "vs", "per"]);
  /* Capitalize the main words of a heading; leave small words lowercase (except first/after a colon) and keep words that already have capitals (FP&A, USA). */
  function titleCase(text) {
    let startOfClause = true;
    return String(text).split(/(\s+)/).map(tok => {
      if (/^\s*$/.test(tok)) return tok;
      const m = tok.match(/^([^A-Za-z0-9]*)(.*)$/), lead = m[1], word = m[2];
      let out = word;
      if (word && !/[A-Z]/.test(word.slice(1)) && /^[a-z]/.test(word) && (startOfClause || !SMALL.has(word.toLowerCase().replace(/[^a-z]/g, "")))) out = word[0].toUpperCase() + word.slice(1);
      startOfClause = /[:;]$/.test(tok);
      return lead + out;
    }).join("");
  }
  const fmt = n => (n === null || n === undefined || n === "" ? "" : Number(n).toLocaleString("en-US"));
  const ATS = { greenhouse: "Greenhouse", lever: "Lever", ashby: "Ashby" };
  /* "greenhouse-stripe" + employer "Stripe" -> "Greenhouse: Stripe" */
  function sourceLabel(name, employer) {
    const i = name.indexOf("-"), ats = name.slice(0, i), token = name.slice(i + 1);
    return `${ATS[ats] || titleCase(ats)}: ${employer || titleCase(token)}`;
  }

  window.JW = { parseCSV, loadHistory, loadDetails, loadStatus, esc, dayNum, titleCase, fmt, sourceLabel };

  /* Ticker: postings first seen in the last 7 days up to the latest run (not counting first-run postings), newest first. */
  async function startTicker() {
    const box = document.getElementById("ticker");
    if (!box) return;
    let rows;
    try { rows = await loadHistory(); } catch (e) { return; }
    const last = rows.reduce((m, r) => (r.last_seen > m ? r.last_seen : m), "");
    if (!last) return;
    const fresh = rows.filter(r => !r.first_run && dayNum(last) - dayNum(r.first_seen) <= 6 && r.status === "open")
      .sort((a, b) => (a.first_seen === b.first_seen ? (a.in_role === b.in_role ? 0 : a.in_role ? -1 : 1) : (a.first_seen < b.first_seen ? 1 : -1)))
      .slice(0, 40);
    const items = fresh.length ? fresh.map(r => `<a class="tick" href="${esc(r.url)}" target="_blank" rel="noopener"><b>${esc(r.employer)}</b> ${esc(r.title || "(untitled)")}<span>${esc(r.location || "")}</span></a>`).join("")
      : '<span class="tick">No new postings this week. Check back after the next daily run.</span>';
    box.innerHTML = `<div class="tick-label">New This Week</div><div class="tick-window"><div class="tick-track">` +
      `<div class="tick-set">${items}</div><div class="tick-set" aria-hidden="true">${items}</div></div></div>`;
    box.hidden = false;
    const track = box.querySelector(".tick-track");
    const width = box.querySelector(".tick-set").scrollWidth;
    track.style.setProperty("--tick-seconds", Math.max(20, Math.round(width / 70)) + "s");  // about 70px per second
  }
  startTicker();

  if ("serviceWorker" in navigator) navigator.serviceWorker.register("sw.js").catch(() => {});
})();
