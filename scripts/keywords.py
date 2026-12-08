#!/usr/bin/env python3
"""Arabic/English keyword discovery and on-page coverage, no paid tools.

  python3 keywords.py suggest --seed "جهاز ليزر" --hl ar --gl eg --expand --depth 2
  python3 keywords.py suggest --seed "laser hair removal device" --hl en --gl eg
  python3 keywords.py variants --terms "اجهزة ليزر,إزالة الشعر"
  python3 keywords.py coverage --url https://example.com/products/x --terms "جهاز ليزر,ازالة الشعر"

Python 3.8+ standard library only.
"""
import argparse
import itertools
import json
import re
import sys
import time
import urllib.parse
import urllib.request

UA = "Mozilla/5.0 (compatible; SEOKeywordSkill/1.1)"
SUGGEST = "https://suggestqueries.google.com/complete/search"

AR_LETTERS = list("ابتثجحخدذرزسشصضطظعغفقكلمنهوي")
AR_PREFIXES = ["ازاي", "افضل", "سعر", "اسعار", "طريقة", "ما هو", "تجربتي", "فوائد", "اضرار"]
EN_PREFIXES = ["how to", "best", "price", "vs", "for", "what is", "review"]

TASHKEEL = re.compile(r"[\u0610-\u061A\u064B-\u0652\u0670\u0640]")


def normalize(s):
    s = TASHKEEL.sub("", s or "")
    s = re.sub(r"[أإآٱ]", "ا", s)
    s = s.replace("ة", "ه").replace("ى", "ي").replace("ؤ", "و").replace("ئ", "ي")
    s = re.sub(r"\s+", " ", s)
    return s.strip()


def _word_variants(w):
    n = normalize(w)
    vs = {w, n}
    article = n.startswith("\u0627\u0644") and len(n) > 3 and n[2] != "\u0627"
    if n.startswith("\u0627") and not article:
        for a in ("\u0623", "\u0625", "\u0622"):
            vs.add(a + n[1:])
    if article and len(n) > 4 and n[2] == "\u0627":
        for a in ("\u0623", "\u0625", "\u0622"):
            vs.add(n[:2] + a + n[3:])
    if n.endswith("\u0647"):
        vs.add(n[:-1] + "\u0629")
    if n.endswith("\u0629"):
        vs.add(n[:-1] + "\u0647")
    if n.endswith("\u064a"):
        vs.add(n[:-1] + "\u0649")
    if n.endswith("\u0649"):
        vs.add(n[:-1] + "\u064a")
    return sorted(vs)


def has_ar(s):
    return bool(re.search(r"[\u0600-\u06FF]", s or ""))


def variants(term):
    """Spellings a searcher might type for the same term (Arabic forms only)."""
    if not has_ar(term):
        return [term.strip()]
    words = [w for w in normalize(term).split(" ") if w]
    if not words:
        return []
    sets = [_word_variants(words[0])[:4]] + [_word_variants(w)[:2] for w in words[1:]]
    out = {" ".join(combo) for combo in itertools.product(*sets)}
    first, rest = words[0], words[1:]
    if first.startswith("\u0627\u0644") and len(first) > 4:
        out.add(" ".join([first[2:]] + rest))
    else:
        out.add(" ".join(["\u0627\u0644" + first] + rest))
    if term.strip():
        out.add(term.strip())
    return sorted(out)[:16]


def suggest(q, hl, gl, timeout=15):
    url = SUGGEST + "?" + urllib.parse.urlencode(
        {"client": "firefox", "hl": hl, "gl": gl, "q": q})
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read().decode("utf-8", "replace"))
        return [s for s in (data[1] if len(data) > 1 else []) if isinstance(s, str)]
    except Exception:
        return []


def cmd_suggest(o):
    seeds = o.seed
    queue, seen, found, requests = list(seeds), set(), {}, 0
    depth = max(1, o.depth)
    for level in range(depth):
        nxt = []
        for q in queue:
            if requests >= o.max_requests:
                break
            requests += 1
            for s in suggest(q, o.hl, o.gl):
                key = normalize(s)
                if key not in seen:
                    seen.add(key)
                    found[s] = q
                    nxt.append(s)
            time.sleep(0.35)
        if level + 1 < depth:
            queue = []
            for s in nxt[: o.max_requests // 2]:
                queue.append(s)
                if o.expand:
                    queue.extend([s + " " + w for w in (o.hl == "ar" and ["سعر", "تجربة"] or ["price"])])
    if o.expand:
        extra = []
        stems = list(seeds) + [s for s in list(found)[:12]]
        for st in stems:
            if o.hl == "ar":
                extra.extend([st + " " + l for l in AR_LETTERS[:6]])
                extra.extend([p + " " + st for p in AR_PREFIXES])
            else:
                extra.extend([st + " " + l for l in "abcdef"])
                extra.extend([p + " " + st for p in EN_PREFIXES])
        for q in extra:
            if requests >= o.max_requests:
                break
            requests += 1
            for s in suggest(q, o.hl, o.gl):
                key = normalize(s)
                if key not in seen:
                    seen.add(key)
                    found[s] = q
            time.sleep(0.3)
    rows = sorted(found.items(), key=lambda kv: (-len(kv[0].split()), kv[0]))
    if o.json:
        print(json.dumps([{"keyword": k, "from": v, "variants": variants(k)} for k, v in rows],
                         ensure_ascii=False, indent=2))
        return
    print(f"# {len(rows)} suggestions for {', '.join(seeds)} (hl={o.hl}, gl={o.gl}, {requests} requests)\n")
    print("| Keyword | Asked from | Variants to match on the page |")
    print("|---|---|---|")
    for k, v in rows:
        vs = [x for x in variants(k) if x != normalize(k)][:1]
        print(f"| {k} | {v} | {', '.join([normalize(k)] + vs)} |")
    print("\nLongest phrases first: they carry the clearest intent and the least competition.")


def cmd_variants(o):
    for t in o.terms.split(","):
        print(f"{t.strip()} ->")
        for v in variants(t):
            print(f"   {v}")


def page_text(url, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": UA,
                                               "Accept-Language": "ar,en;q=0.8"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read(3_000_000).decode("utf-8", "replace")
    raw = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", raw)
    raw = re.sub(r"(?s)<[^>]+>", " ", raw)
    raw = re.sub(r"&[a-z]+;", " ", raw)
    return re.sub(r"\s+", " ", raw)


def cmd_coverage(o):
    text = page_text(o.url)
    norm_text = normalize(text)
    total_words = len(norm_text.split())
    print(f"# Coverage on {o.url}\n{total_words} words of visible text\n")
    print("| Term | Variant found | Count | Density per 1000 words | Verdict |")
    print("|---|---|---|---|---|")
    for term in [t.strip() for t in o.terms.split(",") if t.strip()]:
        hits = [(v, norm_text.count(normalize(v))) for v in variants(term)]
        hits = [(v, c) for v, c in hits if c]
        count = max([c for _, c in hits], default=0)
        dens = round(count * 1000 / total_words, 1) if total_words else 0
        verdict = "missing" if not count else ("thin" if dens < 2 else
                                              ("stuffed" if dens > 25 else "ok"))
        best = term if hits else "-"
        print(f"| {term} | {best} | {count} | {dens} | {verdict} |")
    print("\nDensity is a smell test, not a target. Missing terms mean the page does not answer "
          "the query; stuffed means it reads like it was written for a robot.")


def main():
    ap = argparse.ArgumentParser(description="Keyword discovery and coverage.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("suggest")
    s.add_argument("--seed", action="append", required=True)
    s.add_argument("--hl", default="ar")
    s.add_argument("--gl", default="eg")
    s.add_argument("--depth", type=int, default=2)
    s.add_argument("--expand", action="store_true")
    s.add_argument("--max-requests", type=int, default=45)
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=cmd_suggest)
    v = sub.add_parser("variants")
    v.add_argument("--terms", required=True)
    v.set_defaults(func=cmd_variants)
    c = sub.add_parser("coverage")
    c.add_argument("--url", required=True)
    c.add_argument("--terms", required=True)
    c.set_defaults(func=cmd_coverage)
    o = ap.parse_args()
    o.func(o)


if __name__ == "__main__":
    main()
