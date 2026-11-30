"""Highlights for each posting, read from the description the job board returned.

Four items: salary, degree, language, experience (years of work experience, with the field when it is stated).
An item the board does not state is left out of data/details.json, and the site shows it as "Not Listed".
Everything is a function of the raw files, so `python -m jobwatcher.build` rebuilds details.json too.
"""
import html
import json
import re
from pathlib import Path

from .paths import DATA

DETAILS = DATA / "details.json"
ITEMS = ("salary", "degree", "language", "experience")


# ---------------------------------------------------------------- text of a posting

def _strip_html(value) -> str:
    text = html.unescape(str(value or ""))          # Greenhouse returns escaped HTML
    text = re.sub(r"(?i)<\s*(br|/p|/li|/h\d|/div|/ul)\s*/?>", "\n", text)
    text = re.sub(r"<[^>]+>", " ", html.unescape(text))
    text = text.replace("\xa0", " ")
    return re.sub(r"[ \t]+", " ", text)


def posting_text(ats, job) -> str:
    if ats == "greenhouse":
        return _strip_html(job.get("content"))
    if ats == "lever":
        parts = [job.get("descriptionPlain"), job.get("additionalPlain")]
        for item in job.get("lists") or []:
            parts += [item.get("text"), _strip_html(item.get("content"))]
        return "\n".join(p for p in parts if p)
    if ats == "ashby":
        return job.get("descriptionPlain") or _strip_html(job.get("descriptionHtml"))
    return ""


def _sentences(text):
    for chunk in re.split(r"\n+|(?<=[.!?])\s+(?=[A-Z•\-*])", text):
        chunk = chunk.strip(" •-*\t")
        if chunk:
            yield chunk


# ---------------------------------------------------------------- salary

_CUR = r"(?:US\$|CA\$|C\$|A\$|S\$|[$£€]|USD|CAD|GBP|EUR|SGD|AUD)"
_NUM = r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?"
_AMT = rf"{_CUR}\s?(?:{_NUM})\s?[kK]?(?![\w.]*\s?(?:million|billion|[mMbB]\b))"
SALARY_RE = re.compile(rf"{_AMT}(?:\s?(?:-|–|—|to|and)\s?(?:{_CUR}\s?)?(?:{_NUM})\s?[kK]?)?")
_SAL_CONTEXT = re.compile(r"salary|compensation|pay\b|base\b|range|annual|per year|a year|/\s?yr|/\s?hr|per hour|hourly|OTE|wage|cash", re.I)


_NOT_PAY = re.compile(r"bonus|relocat|stipend|reimburs|401|budget|allowance|equity|stock|fund\b|grant|benefit|sign-on|signing|wellness|learning|per diem|"
    r"\bhra\b|fertility|insurance|coverage|\bhsa\b|\bfsa\b|childcare|adoption|surrogacy|tuition|lifetime|medical|dental|vision|pension|up to \$", re.I)


def _money(value, currency):
    symbol = {"USD": "$", "CAD": "CA$", "GBP": "£", "EUR": "€", "SGD": "S$", "AUD": "A$"}.get((currency or "").upper(), "")
    prefix = symbol or (f"{currency} " if currency else "")
    return f"{prefix}{int(value):,}" if float(value).is_integer() else f"{prefix}{value:,.2f}"


def _structured_salary(ats, job) -> str:
    if ats == "lever":
        r = job.get("salaryRange") or {}
        if r.get("min") is not None and r.get("max") is not None:
            interval = str(r.get("interval") or "").replace("per-", "").replace("-", " ")
            tail = f" {('per ' + interval) if interval else ''}".rstrip()
            return f"{_money(r['min'], r.get('currency'))} – {_money(r['max'], r.get('currency'))}{tail}"
    if ats == "ashby":
        for comp in (job.get("compensation") or {}).get("summaryComponents") or []:
            if comp.get("compensationType") == "Salary" and comp.get("minValue") is not None:
                lo, hi = comp["minValue"], comp.get("maxValue")
                per = {"1 YEAR": "per year", "1 HOUR": "per hour", "1 MONTH": "per month"}.get(str(comp.get("intervalString") or comp.get("interval")), "")
                rng = _money(lo, comp.get("currencyCode")) + (f" – {_money(hi, comp.get('currencyCode'))}" if hi and hi != lo else "")
                return f"{rng} {per}".strip()
    return ""


def salary_of(ats, job, text) -> str:
    found = _structured_salary(ats, job)
    if found:
        return found
    seen = []
    previous = ""
    for sentence in _sentences(text):
        before, previous = previous, sentence
        # a range on its own line ("New York City: $120,000 - $135,000") takes its context from the line above
        if not (_SAL_CONTEXT.search(sentence) or _SAL_CONTEXT.search(before)) or _NOT_PAY.search(sentence):
            continue
        for m in SALARY_RE.finditer(sentence):
            value = re.sub(r"\s+", " ", m.group(0)).strip()
            is_range = bool(re.search(r"\d\s?[kK]?\s?(?:-|–|—|to|and)\s?(?:" + _CUR + r"\s?)?\d", value))
            # a single amount only counts when the sentence says it is pay
            if not is_range and not re.search(r"salary|base pay|hourly|per hour|/\s?hr|target earnings|\bOTE\b", sentence + " " + before, re.I):
                continue
            if value not in seen:
                seen.append(value)
    if not seen:
        return ""
    return seen[0] + (" (more ranges listed)" if len(seen) > 1 else "")


# ---------------------------------------------------------------- degree

_LEVELS = [
    ("PhD", re.compile(r"\bph\.?\s?d\b|doctorate|doctoral", re.I)),
    ("Master's", re.compile(r"\bmaster'?s?\b|\bmba\b|\bm\.?s\.? (?:degree|in)\b|graduate degree|advanced degree|\bcfa\b", re.I)),
    ("Bachelor's", re.compile(r"\bbachelor'?s?\b|\bb\.?[sa]\.? (?:degree|in)\b|\bbs/ba\b|\bba/bs\b|undergraduate degree|four[- ]year degree|(?:university|college) degree|\bbs\b|\bb\.a\b", re.I)),
    ("Associate's", re.compile(r"\bassociate'?s? degree\b", re.I)),
]
_NOT_REQUIRED = re.compile(r"no degree|degree (?:is )?not required|without a degree|degree isn'?t required", re.I)
_PREFERRED = re.compile(r"prefer|a plus|nice to have|bonus|ideal|advantage", re.I)
_FIELD_RE = re.compile(r"degree\s+(?:or equivalent\s+)?in\s+(?:an?\s+|a related field such as\s+)?([A-Za-z][A-Za-z &/,\-]{2,70}?)(?=[.;:)(]|\s+or\s+(?:equivalent|related|a related|similar|relevant|higher|master|bachelor|phd)|\s+from\b|\s+with\b|\s+and\b\s+\d|$)", re.I)
_FIELD_NOISE = re.compile(r"^(?:a|an|the|related|relevant|equivalent|one of)\b", re.I)


def degree_of(text) -> str:
    for sentence in _sentences(text):
        if _NOT_REQUIRED.search(sentence):
            return "Not required"
        levels = [name for name, rx in _LEVELS if rx.search(sentence)]
        if not levels:
            continue
        if not re.search(r"degree|\bmba\b|\bbs\b|\bba\b|bachelor|master|ph\.?d|doctor|associate|\bcfa\b", sentence, re.I):
            continue
        label = " or ".join(levels[:2]) + " degree" if levels != ["PhD"] else "PhD"
        field = _FIELD_RE.search(sentence)
        if field and not _FIELD_NOISE.match(field.group(1).strip()):
            f = re.sub(r"\s+", " ", field.group(1)).strip(" ,/-")
            if 3 <= len(f) <= 60:
                label += f" in {f}"
        if _PREFERRED.search(sentence) and not re.search(r"requir|must|minimum", sentence, re.I):
            label += " (preferred)"
        return label
    return ""


# ---------------------------------------------------------------- language

_LANGS = ("English|Spanish|French|German|Portuguese|Italian|Dutch|Mandarin|Cantonese|Chinese|Japanese|Korean|Hindi|Arabic|Russian|"
          "Polish|Turkish|Hebrew|Vietnamese|Thai|Indonesian|Swedish|Danish|Norwegian|Finnish|Czech|Hungarian|Romanian|Greek|Ukrainian|Tagalog")
_LANG_RE = re.compile(rf"\b({_LANGS})\b")
_LANG_CUE = re.compile(r"fluen|proficien|native|bilingual|multilingual|written and (?:spoken|verbal)|(?:spoken|verbal) and written|business[- ]level|language skills?|working knowledge|conversational", re.I)


def language_of(text) -> str:
    langs = []
    for sentence in _sentences(text):
        if not _LANG_CUE.search(sentence):
            continue
        for m in _LANG_RE.finditer(sentence):
            near = sentence[max(0, m.start() - 60): m.end() + 60]
            if _LANG_CUE.search(near) and m.group(1) not in langs:
                langs.append(m.group(1))
    return ", ".join(langs)


# ---------------------------------------------------------------- experience

_EXP_RE = re.compile(
    r"(?:(?:minimum|min\.?|at least|over|more than)\s+(?:of\s+)?)?"
    r"(\d{1,2})\s*(\+|(?:-|–|to)\s*(\d{1,2}))?\s*\+?\s*years?[’']?s?\s*(?:of\s+)?"
    r"((?:[\w&/\-,’' ]{0,70}?)\bexperience\b|(?:in|as|within)\s+[^.;:\n]{3,70})"
    r"(?:\s+(?:in|with|as|within|working)\s+([^.;:\n()]{3,70}))?", re.I)
_TRAIL = re.compile(r"\s*(?:,?\s*(?:is|are)\s+(?:required|preferred)|\(?(?:required|preferred)\)?|a plus|or (?:equivalent|more|similar)|is a plus|and (?:a|an|the|strong|proven)\b.*)$", re.I)


def experience_of(text) -> str:
    for sentence in _sentences(text):
        m = _EXP_RE.search(sentence)
        if not m:
            continue
        low, plus, high, middle, tail = m.group(1), m.group(2), m.group(3), m.group(4), m.group(5)
        n = int(low)
        if n == 0 or n > 30 or re.search(r"\b(?:we|our|company|since)\b", sentence[: m.start()], re.I) and n >= 10:
            continue
        years = f"{low}–{high} years" if high else (f"{low}+ years" if plus or re.search(r"minimum|at least|over|more than|\+", sentence[max(0, m.start() - 20): m.end()], re.I) else f"{low} years")
        field = ""
        if tail:
            field = tail
        elif re.match(r"(?:in|as|within)\s", middle or "", re.I):
            field = re.sub(r"^(?:in|as|within)\s+", "", middle, flags=re.I)
        field = re.split(r",|;| such as | like | including | e\.g\.| and/or | or | and | with | where | who | to | that ", re.sub(r"\s+", " ", field), maxsplit=1, flags=re.I)[0]
        field = _TRAIL.sub("", field).strip(" ,/-")
        field = re.sub(r"^(?:a|an|the|similar|related|relevant)\s+", "", field, flags=re.I)
        if len(field) < 3 or re.match(r"(?:a\s+)?(?:role|similar|related|relevant|position|field|industry)\b", field, re.I):
            field = ""
        if len(field) > 50:
            field = field[:47].rsplit(" ", 1)[0] + "…"
        return f"{years} in {field}" if field else years
    return ""


# ---------------------------------------------------------------- whole posting

def extract(ats, job) -> dict:
    """The highlights found for one raw posting; items the board does not state are omitted."""
    text = posting_text(ats, job)
    found = {
        "salary": salary_of(ats, job, text),
        "degree": degree_of(text),
        "language": language_of(text),
        "experience": experience_of(text),
    }
    return {k: v for k, v in found.items() if v}


def write_details(details, path=DETAILS) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(details, fh, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        fh.write("\n")
