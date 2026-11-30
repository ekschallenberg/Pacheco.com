/* "Matches My Preferences": plain rules, run in the browser on every page load, so new postings are checked
   automatically after each daily run. Edit the settings below to change what matches.
   (This file is public; it holds preferences only.) */
(function () {
  const PREFS = {
    // where: office or hybrid roles in these places (roles that are only "Remote" never match)
    places: [
      ["New York", /new york|\bnyc\b|manhattan|brooklyn/i],
      ["Chicago", /chicago|\bchi\b/i],
      ["Europe", /london|\buk\b|united kingdom|ireland|dublin|german|berlin|munich|paris|france|amsterdam|netherlands|madrid|barcelona|spain|milan|italy|rome|zurich|switzerland|geneva|stockholm|sweden|warsaw|poland|lisbon|portugal|copenhagen|denmark|prague|vienna|austria|brussels|belgium|luxembourg|oslo|norway|helsinki|finland|athens|greece|budapest|romania|europe|emea/i],
    ],
    // what: finance, with wealth management as a favorite
    field: /financ|wealth|invest(?!igat)|portfolio|capital markets|treasur|audit|account(?:ing|ant)\b|controller|credit|underwrit|fp&a|retire|banking|brokerage|equity|trading|\btax/i,
    favorite: /wealth/i,                      // overrides the "not these jobs" list below
    notThese: /engineer|developer|scientist|designer|software|machine learning|recruit|marketing|legal|counsel|attorney|product manager|solutions architect|deployment strategist|sales|account executive|partnership|partner\b/i,
    // level: early career (skips senior titles, and roles asking for 4 or more years)
    senior: /\b(senior|sr\.?|staff|principal|director|head|vp|vice president|lead|chief|president|executive)\b|\bmanager\b(?!.*\b(relationship|client)\b)(?<!relationship manager)(?<!client manager)/i,
    maxYearsRequired: 3,
    salaryFloor: 70000,                       // annual US dollars; hourly pay and unlisted pay are not filtered
  };

  const firstNumber = text => { const m = /\d+/.exec(text || ""); return m ? +m[0] : null; };
  function maxAnnualDollars(salary) {
    const nums = [...String(salary || "").matchAll(/\$\s?(\d[\d,]*)(?:\.\d+)?\s?([kK])?/g)]
      .map(m => parseFloat(m[1].replace(/,/g, "")) * (m[2] ? 1000 : 1)).filter(n => n >= 1000);
    return nums.length ? Math.max(...nums) : null;
  }

  /* row: a history row. detail: its entry in details.json (may be undefined). Returns {ok, why} */
  function matches(row, detail) {
    const d = detail || {}, title = row.title || "", loc = row.location || "";
    const place = PREFS.places.find(([, rx]) => rx.test(loc));
    if (!place) return { ok: false };
    if (/^\s*(remote|us-remote|uk-remote)\b/i.test(loc) && !/hybrid|office/i.test(loc)) return { ok: false };
    if (!PREFS.field.test(title)) return { ok: false };
    if (PREFS.notThese.test(title) && !PREFS.favorite.test(title)) return { ok: false };
    if (PREFS.senior.test(title)) return { ok: false };
    const years = firstNumber(d.experience);
    if (years !== null && years > PREFS.maxYearsRequired) return { ok: false };
    if (/^PhD$/.test(d.degree || "")) return { ok: false };
    if (d.language && /[A-Za-z]/.test(d.language.replace(/English/g, ""))) return { ok: false };  // asks for another language
    const pay = maxAnnualDollars(d.salary);
    if (pay !== null && pay < PREFS.salaryFloor) return { ok: false };
    const why = [place[0]];
    if (PREFS.favorite.test(title)) why.push("Wealth");
    if (/intern|early career|new grad|graduate|university|\bI\b/i.test(title)) why.push("Early Career");
    return { ok: true, why };
  }
  window.JWPrefs = { matches, PREFS };
})();
