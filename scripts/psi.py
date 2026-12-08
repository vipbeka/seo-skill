#!/usr/bin/env python3
"""PageSpeed Insights: real field data (CrUX) plus lab Core Web Vitals.

No API key needed for light use. Pass --key if you have one (higher quota).
Python 3.8+ standard library only.

  python3 psi.py https://example.com
  python3 psi.py https://example.com --strategy both --json psi.json
"""
import argparse
import json
import sys
import urllib.error
import urllib.parse
import urllib.request

API = "https://www.googleapis.com/pagespeedonline/v5/runPagespeed"

LAB = [("largest-contentful-paint", "LCP", "ms", 2500, 4000),
       ("interaction-to-next-paint", "INP", "ms", 200, 500),
       ("cumulative-layout-shift", "CLS", "", 0.1, 0.25),
       ("first-contentful-paint", "FCP", "ms", 1800, 3000),
       ("total-blocking-time", "TBT (lab)", "ms", 200, 600),
       ("server-response-time", "TTFB (lab)", "ms", 800, 1800)]

FIELD = [("LARGEST_CONTENTFUL_PAINT_MS", "LCP", "ms", 2500, 4000),
         ("INTERACTION_TO_NEXT_PAINT", "INP", "ms", 200, 500),
         ("CUMULATIVE_LAYOUT_SHIFT_SCORE", "CLS", "/100", 0.1, 0.25),
         ("FIRST_CONTENTFUL_PAINT_MS", "FCP", "ms", 1800, 3000)]


def call(url, strategy, key, timeout=120):
    q = [("url", url), ("strategy", strategy),
         ("category", "performance"), ("category", "seo"),
         ("category", "accessibility"), ("category", "best-practices")]
    if key:
        q.append(("key", key))
    full = API + "?" + urllib.parse.urlencode(q)
    req = urllib.request.Request(full, headers={"User-Agent": "seo-skill/1.1"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def verdict(v, good, poor):
    if v is None:
        return "no data"
    return "good" if v <= good else ("needs work" if v <= poor else "poor")


def num(a):
    v = a.get("numericValue")
    return round(v, 3) if isinstance(v, (int, float)) else None


def summarize(data, strategy):
    lh = data.get("lighthouseResult", {}) or {}
    cats = lh.get("categories", {}) or {}
    audits = lh.get("audits", {}) or {}
    out = {"strategy": strategy, "scores": {}, "lab": [], "field": [], "opportunities": [],
           "top_failures": []}
    for c in ("performance", "seo", "accessibility", "best-practices"):
        s = (cats.get(c) or {}).get("score")
        out["scores"][c] = None if s is None else round(s * 100)
    for key, label, unit, good, poor in LAB:
        a = audits.get(key) or {}
        v = num(a)
        if v is None and label.startswith("CLS"):
            v = num(a)
        out["lab"].append({"metric": label, "value": v, "unit": unit,
                           "verdict": verdict(v, good, poor), "audit": key})
    le = data.get("loadingExperience") or {}
    metrics = le.get("metrics") or {}
    for key, label, unit, good, poor in FIELD:
        m = metrics.get(key) or {}
        v = m.get("percentile")
        if v is None:
            continue
        if unit == "/100":
            v = round(v / 100, 3)
        out["field"].append({"metric": label, "value": v, "unit": unit if unit != "/100" else "",
                             "category": m.get("category"), "verdict": verdict(v, good, poor)})
    out["field_overall"] = le.get("overall_category")
    for k, a in audits.items():
        det = a.get("details") or {}
        if det.get("type") == "opportunity":
            ms = det.get("overallSavingsMs") or 0
            by = det.get("overallSavingsBytes") or 0
            if (ms and ms > 150) or (by and by > 50_000):
                out["opportunities"].append({"audit": k, "title": a.get("title"),
                                             "savings_ms": int(ms), "savings_kb": int(by / 1024),
                                             "score": a.get("score")})
    fails = [(k, a) for k, a in audits.items()
             if a.get("score") is not None and a.get("score") < 0.9
             and (a.get("details") or {}).get("type") != "opportunity"
             and k not in [x[0] for x in LAB]]
    fails.sort(key=lambda kv: kv[1].get("score") or 0)
    for k, a in fails[:12]:
        out["top_failures"].append({"audit": k, "title": a.get("title"),
                                    "score": round((a.get("score") or 0) * 100),
                                    "display": (a.get("displayValue") or "")})
    out["opportunities"].sort(key=lambda o: -(o["savings_ms"] or 0))
    return out


def render(url, results):
    L = [f"# PageSpeed Insights: {url}", ""]
    for r in results:
        L.append(f"## {r['strategy']}")
        sc = ", ".join(f"{k} {v}" for k, v in r["scores"].items() if v is not None)
        L.append(f"Lighthouse scores: {sc}")
        L.append("")
        if r["field"]:
            L.append(f"Field data (real users, last 28 days, {r.get('field_overall') or 'n/a'}):")
            L.append("")
            L.append("| Metric | 75th percentile | Verdict |")
            L.append("|---|---|---|")
            for f in r["field"]:
                L.append(f"| {f['metric']} | {f['value']} {f['unit']} | {f['verdict']} |")
            L.append("")
        else:
            L.append("No field data: not enough Chrome traffic for this URL yet. "
                     "Lab numbers below are a simulation, not your visitors.")
            L.append("")
        L.append("| Lab metric | Value | Verdict |")
        L.append("|---|---|---|")
        for f in r["lab"]:
            L.append(f"| {f['metric']} | {f['value']} {f['unit']} | {f['verdict']} |")
        L.append("")
        if r["opportunities"]:
            L.append("Biggest measurable savings:")
            L.append("")
            L.append("| Fix | Saves | Audit id |")
            L.append("|---|---|---|")
            for o in r["opportunities"][:8]:
                saves = []
                if o["savings_ms"]:
                    saves.append(f"{o['savings_ms']} ms")
                if o["savings_kb"]:
                    saves.append(f"{o['savings_kb']} KB")
                L.append(f"| {o['title']} | {', '.join(saves) or '-'} | `{o['audit']}` |")
            L.append("")
        if r["top_failures"]:
            L.append("Other failing audits:")
            for f in r["top_failures"]:
                L.append(f"- {f['title']} (score {f['score']}) {f['display']}")
            L.append("")
    L.append("Note: Lighthouse mobile is throttled to a mid-range phone on slow 4G. "
             "It shows the cost of a page, not how your visitors actually connect.")
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser(description="PageSpeed Insights field + lab CWV.")
    ap.add_argument("url")
    ap.add_argument("--strategy", default="mobile", choices=["mobile", "desktop", "both"])
    ap.add_argument("--key", default=None, help="optional Google API key")
    ap.add_argument("--json", dest="json_out")
    ap.add_argument("--timeout", type=int, default=120)
    o = ap.parse_args()
    strategies = ["mobile", "desktop"] if o.strategy == "both" else [o.strategy]
    results = []
    for s in strategies:
        try:
            results.append(summarize(call(o.url, s, o.key, o.timeout), s))
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")[:300]
            print(f"[{s}] HTTP {e.code}: {body}", file=sys.stderr)
        except Exception as e:
            print(f"[{s}] {e}", file=sys.stderr)
    if not results:
        sys.exit(1)
    print(render(o.url, results))
    if o.json_out:
        with open(o.json_out, "w", encoding="utf-8") as fh:
            json.dump(results, fh, ensure_ascii=False, indent=2)
        print(f"[written] {o.json_out}", file=sys.stderr)


if __name__ == "__main__":
    main()
