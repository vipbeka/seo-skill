#!/usr/bin/env python3
"""Dependency-free technical + on-page SEO audit for small sites.

Python 3.8+ standard library only (runs on Android/Termux/VSCodroid, no pip).

Examples
  python3 seo_audit.py https://example.com
  python3 seo_audit.py https://example.com --max 40 --out report.md --json report.json
  python3 seo_audit.py https://example.com --urls urls.txt --no-sitemap
"""
import argparse
import gzip
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser

UA = "Mozilla/5.0 (compatible; SEOAuditSkill/1.1; +https://example.invalid/bot)"
SEV_ORDER = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3, "Info": 4}
ARABIC_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]")
IMG_CACHE = {}
NONDESCRIPTIVE = {
    "click here", "read more", "more", "here", "learn more", "this page", "details",
    "اضغط هنا", "المزيد", "اقرأ المزيد", "قراءة المزيد", "هنا", "التفاصيل", "شاهد المزيد",
}


# ---------------------------------------------------------------- fetching
def fetch(url, timeout=25, method="GET", limit=3_000_000):
    req = urllib.request.Request(url, method=method, headers={
        "User-Agent": UA,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9,ar;q=0.8",
    })
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = r.read(limit)
            if (r.headers.get("Content-Encoding") or "").lower() == "gzip":
                try:
                    body = gzip.decompress(body)
                except Exception:
                    pass
            return {"url": r.geturl(), "status": r.status, "headers": dict(r.headers),
                    "body": body, "elapsed": round(time.time() - t0, 3), "error": None}
    except urllib.error.HTTPError as e:
        body = b""
        try:
            body = e.read(200_000)
        except Exception:
            pass
        return {"url": url, "status": e.code, "headers": dict(e.headers or {}),
                "body": body, "elapsed": round(time.time() - t0, 3), "error": None}
    except Exception as e:  # network, TLS, timeout
        return {"url": url, "status": 0, "headers": {}, "body": b"",
                "elapsed": round(time.time() - t0, 3), "error": str(e)[:200]}


# ---------------------------------------------------------------- html parse
SKIP_TAGS = {"script", "style", "noscript", "template", "svg", "nav", "footer",
             "aside", "head", "button"}


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.html_attrs = {}
        self.title = ""
        self.metas = []
        self.links = []
        self.scripts = []
        self.imgs = []
        self.headings = []          # (level, text)
        self.jsonld = []            # raw JSON-LD blocks
        self.anchors = []           # (href, text)
        self.text_chunks = []
        self.inline_script_bytes = 0
        self._stack = []
        self._title_buf = []
        self._in_title = False
        self._ld_active = False
        self._ld_buf = []
        self._heading = None
        self._heading_buf = []
        self._anchor = None
        self._anchor_buf = []

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v if v is not None else "") for k, v in attrs}
        self._stack.append(tag)
        if tag == "html":
            self.html_attrs = a
        elif tag == "title":
            self._in_title = True
        elif tag == "meta":
            self.metas.append(a)
        elif tag == "link":
            self.links.append(a)
        elif tag == "script":
            self._ld_active = "ld+json" in (a.get("type") or "").lower()
            self._ld_buf = []
            self.scripts.append({"src": a.get("src", ""), "defer": "defer" in a,
                                 "async": "async" in a, "type": (a.get("type") or "").lower(),
                                 "in_head": "head" in self._stack[:-1]})
        elif tag == "img":
            self.imgs.append(a)
        elif tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self._heading = int(tag[1])
            self._heading_buf = []
        elif tag == "a":
            self._anchor = a.get("href", "")
            self._anchor_buf = []

    def handle_endtag(self, tag):
        if self._stack and self._stack[-1] == tag:
            self._stack.pop()
        elif tag in self._stack:
            while self._stack and self._stack.pop() != tag:
                pass
        if tag == "title":
            self._in_title = False
        elif tag == "script":
            if self._ld_active and self._ld_buf:
                self.jsonld.append("".join(self._ld_buf).strip())
            self._ld_active = False
            self._ld_buf = []
        elif tag in ("h1", "h2", "h3", "h4", "h5", "h6") and self._heading:
            txt = re.sub(r"\s+", " ", "".join(self._heading_buf)).strip()
            self.headings.append((self._heading, txt))
            self._heading = None
        elif tag == "a" and self._anchor is not None:
            self.anchors.append((self._anchor,
                                 re.sub(r"\s+", " ", "".join(self._anchor_buf)).strip()))
            self._anchor = None

    def handle_data(self, data):
        if self._in_title:
            self._title_buf.append(data)
            return
        if "script" in self._stack:
            if self._ld_active:
                self._ld_buf.append(data)
            else:
                self.inline_script_bytes += len(data)
            return
        if any(t in SKIP_TAGS for t in self._stack):
            return
        if self._heading:
            self._heading_buf.append(data)
        if self._anchor is not None:
            self._anchor_buf.append(data)
        if data.strip():
            self.text_chunks.append(data)

    def close(self):
        super().close()
        self.title = re.sub(r"\s+", " ", "".join(self._title_buf)).strip()


def parse_html(body):
    html = body.decode("utf-8", "replace") if body else ""
    p = PageParser()
    try:
        p.feed(html)
        p.close()
    except Exception:
        pass
    return p, html


# ---------------------------------------------------------------- helpers
def est_px(s):
    """Rough rendered width at ~20px for titles / ~14px meta. Arabic is wider."""
    px = 0.0
    for ch in s or "":
        if ARABIC_RE.match(ch):
            px += 9.2
        elif ch == " ":
            px += 5.0
        elif ch.isupper():
            px += 10.6
        elif ch in "iljtfr.,:;|!'()[]":
            px += 5.0
        else:
            px += 8.6
    return int(px)


def norm_url(u, base):
    try:
        u = urllib.parse.urljoin(base, u.strip())
        s = urllib.parse.urlsplit(u)
        if s.scheme not in ("http", "https"):
            return None
        path = s.path or "/"
        return urllib.parse.urlunsplit((s.scheme, s.netloc.lower(), path, s.query, ""))
    except Exception:
        return None


def host_of(u):
    try:
        return urllib.parse.urlsplit(u).netloc.lower().replace("www.", "")
    except Exception:
        return ""


def image_dims(data):
    """Return (width, height) for PNG/JPEG/WebP/GIF bytes, else (0, 0)."""
    try:
        if data[:8] == b"\x89PNG\r\n\x1a\n":
            return int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
        if data[:2] == b"\xff\xd8":
            i = 2
            while i < len(data) - 9:
                if data[i] != 0xFF:
                    i += 1
                    continue
                marker = data[i + 1]
                if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB):
                    h = int.from_bytes(data[i + 5:i + 7], "big")
                    w = int.from_bytes(data[i + 7:i + 9], "big")
                    return w, h
                seg = int.from_bytes(data[i + 2:i + 4], "big")
                i += 2 + seg
            return 0, 0
        if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
            fmt = data[12:16]
            if fmt == b"VP8X":
                w = int.from_bytes(data[24:27], "little") + 1
                h = int.from_bytes(data[27:30], "little") + 1
                return w, h
            if fmt == b"VP8 ":
                return (int.from_bytes(data[26:28], "little") & 0x3FFF,
                        int.from_bytes(data[28:30], "little") & 0x3FFF)
            if fmt == b"VP8L":
                b = int.from_bytes(data[21:25], "little")
                return (b & 0x3FFF) + 1, ((b >> 14) & 0x3FFF) + 1
        if data[:6] in (b"GIF87a", b"GIF89a"):
            return int.from_bytes(data[6:8], "little"), int.from_bytes(data[8:10], "little")
    except Exception:
        pass
    return 0, 0


def meta(page, key, attr="name"):
    for m in page.metas:
        if (m.get(attr) or "").lower() == key.lower():
            return m.get("content", "")
    return ""


def link_rel(page, rel):
    out = []
    for l in page.links:
        rels = (l.get("rel") or "").lower().split()
        if rel in rels:
            out.append(l)
    return out


def find_jsonld_nodes(objs, wanted=None):
    """Yield every dict node in a JSON-LD structure (handles @graph)."""
    stack = list(objs)
    while stack:
        n = stack.pop()
        if isinstance(n, list):
            stack.extend(n)
        elif isinstance(n, dict):
            t = n.get("@type")
            types = t if isinstance(t, list) else [t]
            types = [x for x in types if isinstance(x, str)]
            yield n, types
            if "@graph" in n:
                stack.extend(n["@graph"])


def words(text):
    return len(re.findall(r"[\w\u0600-\u06FF]+", text or ""))


def has_arabic(s):
    return bool(ARABIC_RE.search(s or ""))


def looks_like_product(u):
    return bool(re.search(r"/(products?|shop|item|p)/", u, re.I))


# ---------------------------------------------------------------- crawl
def sitemap_urls(base, sitemap_arg, timeout):
    seeds = []
    if sitemap_arg and sitemap_arg != "auto":
        seeds = [sitemap_arg]
    else:
        r = fetch(base.rstrip("/") + "/robots.txt", timeout=timeout)
        for line in (r["body"] or b"").decode("utf-8", "replace").splitlines():
            if line.lower().startswith("sitemap:"):
                seeds.append(line.split(":", 1)[1].strip())
        if not seeds:
            seeds = [base.rstrip("/") + "/sitemap.xml"]
    urls, seen_sm = [], set()
    queue = list(seeds)
    while queue and len(urls) < 5000:
        sm = queue.pop(0)
        if sm in seen_sm:
            continue
        seen_sm.add(sm)
        r = fetch(sm, timeout=timeout)
        if r["status"] != 200:
            continue
        text = (r["body"] or b"").decode("utf-8", "replace")
        locs = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", text)
        if "<sitemapindex" in text:
            queue.extend(locs)
        else:
            urls.extend(locs)
    # dedupe, keep order
    out, seen = [], set()
    for u in urls:
        u = u.replace("&amp;", "&")
        if u not in seen:
            seen.add(u)
            out.append(u)
    return out, seen_sm


def crawl(urls, timeout, workers=6):
    def one(u):
        r = fetch(u, timeout=timeout)
        return u, r
    results = {}
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for u, r in ex.map(one, urls):
            results[u] = r
    return results


# ---------------------------------------------------------------- checks
def add(findings, sev, page, issue, evidence, fix, ref=""):
    findings.append({"severity": sev, "page": page, "issue": issue,
                     "evidence": evidence, "fix": fix, "ref": ref})


def analyze_site(base, urls, crawl_res, robots, sitemap_set, opts):
    findings = []
    home = base.rstrip("/") + "/"
    pages = {}
    for u in urls:
        r = crawl_res.get(u)
        if not r or r["status"] != 200 or "html" not in (r["headers"].get("Content-Type", "text/html").lower()):
            continue
        p, raw = parse_html(r["body"])
        pages[u] = {"url": u, "final": r["url"], "parser": p, "raw": raw,
                    "bytes": len(r["body"]), "elapsed": r["elapsed"],
                    "headers": r["headers"]}

    # ---- per-page checks
    titles, descs = {}, {}
    for u, info in pages.items():
        p = info["parser"]
        sev_url = u.replace(base.rstrip("/"), "") or "/"
        title = p.title
        titles.setdefault(title, []).append(u)

        if not title:
            add(findings, "Critical", sev_url, "Missing <title>", "no <title> element",
                "Add a unique title: primary keyword + qualifier + brand.", "onpage")
        else:
            n = len(title)
            px = est_px(title)
            hi, lo = (60, 55) if has_arabic(title) else (65, 60)
            if n > hi:
                add(findings, "High", sev_url, "Title likely truncated in the result",
                    f"{n} chars. Google shows about 60 English chars or 55 Arabic ones.",
                    "Rewrite to one clear phrase under 60 chars: keyword first, brand last.", "onpage")
            elif n > lo:
                add(findings, "Low", sev_url, "Title close to the truncation point",
                    f"{n} chars", "Trim a few words so the brand survives the cut.", "onpage")
            elif n < 20:
                add(findings, "Low", sev_url, "Title very short", f"{n} chars",
                    "Use the space: add the qualifier buyers search for.", "onpage")

        desc = meta(p, "description")
        descs.setdefault(desc, []).append(u)
        if not desc:
            add(findings, "High", sev_url, "Missing meta description", "no description meta",
                "Write 140-160 chars with the benefit + a call to action.", "onpage")
        else:
            dn = len(desc)
            if dn > 175:
                add(findings, "Medium", sev_url, "Meta description likely truncated",
                    f"{dn} chars. Google shows about 155-160 English chars, about 120 Arabic ones.",
                    "Rewrite to 140-155 chars: what it is, who it is for, one call to action.", "onpage")
            elif dn < 70:
                add(findings, "Low", sev_url, "Meta description too thin", f"{dn} chars",
                    "Expand with what the page answers and who it is for.", "onpage")
            if has_arabic(desc) and dn > 145:
                add(findings, "Info", sev_url, "Arabic description runs long",
                    f"{dn} Arabic chars", "Aim for 110-125 Arabic chars; Arabic renders wider than English.", "arabic")

        h1s = [h for lvl, h in p.headings if lvl == 1]
        if not h1s:
            add(findings, "High", sev_url, "No H1", "0 h1 elements", "One H1 that states the page topic.", "onpage")
        elif len(h1s) > 1:
            add(findings, "Medium", sev_url, "Multiple H1", f"{len(h1s)} h1 elements: {h1s[:3]}",
                "Keep one H1; demote the rest to H2.", "onpage")

        # heading order
        levels = [lvl for lvl, _ in p.headings]
        prev = 0
        skips = []
        for lvl in levels:
            if prev and lvl > prev + 1:
                skips.append(f"h{prev}->h{lvl}")
            prev = lvl
        if skips:
            add(findings, "Low", sev_url, "Heading levels skip", ", ".join(skips[:4]),
                "Step down one level at a time so the outline is machine-readable.", "onpage")

        # canonical
        cans = link_rel(p, "canonical")
        if not cans:
            add(findings, "High", sev_url, "No canonical tag", "no rel=canonical",
                "Add a self-referencing absolute canonical on every indexable page.", "technical")
        else:
            href = cans[0].get("href", "")
            if not href.startswith("http"):
                add(findings, "Medium", sev_url, "Canonical is not absolute", href,
                    "Use the full https URL.", "technical")
            else:
                cu = norm_url(href, u)
                if cu and host_of(cu) != host_of(u):
                    add(findings, "Critical", sev_url, "Canonical points to another host", href,
                        "Point the canonical at this page's own URL.", "technical")
                elif cu and cu.rstrip("/") != u.rstrip("/"):
                    add(findings, "Medium", sev_url, "Canonical differs from the page URL", href,
                        "Make canonical match the URL you link to and list in the sitemap.", "technical")
            if len(cans) > 1:
                add(findings, "High", sev_url, "Multiple canonical tags", f"{len(cans)} rel=canonical",
                    "Leave exactly one.", "technical")

        # robots meta / header
        rb = (meta(p, "robots") or "") + " " + (info["headers"].get("X-Robots-Tag", "") or "")
        if "noindex" in rb.lower():
            in_sm = any(norm_url(s, base) == u for s in sitemap_set)
            add(findings, "Critical" if in_sm else "Info", sev_url, "Page is noindex",
                rb.strip(), "Remove noindex if this page should rank." + (" It is in the sitemap, so this contradicts the sitemap." if in_sm else ""),
                "technical")

        # lang / dir / rtl
        lang = (p.html_attrs.get("lang") or "").strip()
        direction = (p.html_attrs.get("dir") or "").strip().lower()
        if not lang:
            add(findings, "Medium", sev_url, "Missing <html lang>", "no lang attribute",
                "Set lang per page (en / ar).", "arabic")
        if has_arabic(title + " " + " ".join(h1s)):
            if lang and not lang.lower().startswith("ar"):
                add(findings, "High", sev_url, "Arabic content but lang is not ar", f'lang="{lang}"',
                    'Set <html lang="ar" dir="rtl"> on Arabic pages.', "arabic")
            if direction != "rtl":
                add(findings, "High", sev_url, "Arabic page without dir=rtl", f'dir="{direction or "unset"}"',
                    'Set dir="rtl" on the html element (CSS alone does not fix text direction for crawlers or readers).', "arabic")

        # hreflang
        alts = [l for l in p.links if (l.get("hreflang") or "").strip()]
        hl = {}
        for l in alts:
            code = l["hreflang"].strip()
            target = norm_url(l.get("href", ""), u)
            if code in hl and hl[code] != target:
                add(findings, "High", sev_url, f"Duplicate hreflang {code} with different URLs",
                    f"{hl[code]} vs {target}", "Keep one URL per language code.", "technical")
            hl[code] = target
            if not re.match(r"^(x-default|[a-z]{2,3}(-[A-Za-z]{2,4})?)$", code):
                add(findings, "Low", sev_url, f"Unusual hreflang code {code}", code,
                    "Use ISO 639-1 plus optional region, e.g. ar, ar-EG, en.", "technical")
        if alts:
            if "x-default" not in hl:
                add(findings, "Medium", sev_url, "hreflang without x-default", f"codes: {sorted(hl)}",
                    "Add x-default pointing at the page you want for unmatched languages.", "technical")
            self_code = lang.split("-")[0].lower() if lang else None
            if self_code and self_code not in hl:
                add(findings, "Medium", sev_url, "hreflang set has no self reference",
                    f"lang={lang}, hreflang={sorted(hl)}", "Every page in a cluster lists itself too.", "technical")
            if self_code and self_code in hl and hl[self_code] and hl[self_code].rstrip("/") != u.rstrip("/"):
                add(findings, "Medium", sev_url, "Self hreflang points elsewhere",
                    f'{self_code} -> {hl[self_code]}', "Self hreflang must be this page's own URL.", "technical")

        # social / share image
        og_img = meta(p, "og:image", "property") or meta(p, "og:image", "name")
        for prop in ("og:title", "og:description", "og:url", "og:type"):
            if not (meta(p, prop, "property") or meta(p, prop, "name")):
                add(findings, "Low", sev_url, f"Missing {prop}", "absent",
                    "Add Open Graph tags so links preview correctly in WhatsApp and social.", "onpage")
        if og_img:
            if not og_img.startswith("http"):
                add(findings, "Medium", sev_url, "og:image is not absolute", og_img,
                    "Use a full https URL.", "onpage")
            else:
                if og_img not in IMG_CACHE:
                    IMG_CACHE[og_img] = fetch(og_img, timeout=opts.timeout, limit=400_000)
                ir = IMG_CACHE[og_img]
                if ir["status"] == 200:
                    w, h = image_dims(ir["body"][:200_000])
                    size = len(ir["body"])
                    if w and h:
                        ratio = round(w / h, 2)
                        bad_shape = ratio < 1.5
                        if bad_shape:
                            add(findings, "Medium", sev_url, "Share image is too square for previews",
                                f"{w}x{h} ({ratio}:1); previews want 1.91:1",
                                "Export 1200x630. A square image gets cropped or shrunk in WhatsApp and Facebook.", "onpage")
                        elif abs(ratio - 1.91) > 0.25:
                            add(findings, "Low", sev_url, "Share image is not the ideal shape",
                                f"{w}x{h} ({ratio}:1); ideal is 1.91:1",
                                "Export 1200x630 so nothing important sits at the edges.", "onpage")
                        if w < 1200 and not bad_shape:
                            add(findings, "Low", sev_url, "Share image is small", f"{w}x{h}",
                                "Use 1200x630 for crisp previews.", "onpage")
                    if size > 300_000:
                        add(findings, "Medium", sev_url, "Share image is heavy",
                            f"{size // 1024} KB", "Keep under ~200 KB so WhatsApp fetches it.", "onpage")

        # structured data
        nodes = []
        for block in p.jsonld:
            try:
                nodes.append(json.loads(block))
            except Exception as e:
                add(findings, "Medium", sev_url, "Invalid JSON-LD block", str(e)[:120],
                    "Fix the JSON so the block parses; Google ignores broken blocks.", "schema")
        found_types = {}
        for node, types in find_jsonld_nodes(nodes):
            for t in types:
                found_types.setdefault(t, []).append(node)
        if not nodes:
            add(findings, "High" if looks_like_product(u) else "Medium", sev_url,
                "No structured data", "no application/ld+json",
                "Add the type that fits the page (Product, Organization, BreadcrumbList, FAQPage).", "schema")
        if looks_like_product(u) and "Product" not in found_types:
            add(findings, "High", sev_url, "Product page without Product schema",
                f"found: {sorted(found_types)[:8]}",
                "Add Product with name, image, description, brand, sku and offers (price, priceCurrency, availability, url).",
                "schema")
        if "Product" in found_types:
            for prod in found_types["Product"]:
                missing = [k for k in ("name", "image", "description") if not prod.get(k)]
                if missing:
                    add(findings, "Medium", sev_url, "Product schema missing fields", ", ".join(missing),
                        "Google needs name, image and description to show a product result.", "schema")
                offers = prod.get("offers")
                if not offers:
                    add(findings, "Medium", sev_url, "Product schema has no offers",
                        "offers absent",
                        "Add Offer with price, priceCurrency, availability and url, or leave it out and rely on other types.",
                        "schema")
                else:
                    offs = offers if isinstance(offers, list) else [offers]
                    for off in offs:
                        if not isinstance(off, dict):
                            continue
                        for k in ("price", "priceCurrency", "availability"):
                            if not off.get(k):
                                add(findings, "Low", sev_url, f"Offer missing {k}", "absent",
                                    "Add it, or drop Offer entirely if price is quote-only.", "schema")
        if "Organization" in found_types:
            for org in found_types["Organization"]:
                if not org.get("sameAs"):
                    add(findings, "Medium", sev_url, "Organization without sameAs", "sameAs absent",
                        "Link the real profiles you own (LinkedIn, Facebook, Instagram, YouTube). Trust signal for E-E-A-T.",
                        "schema")
        if "BreadcrumbList" in found_types:
            for bc in found_types["BreadcrumbList"]:
                items = bc.get("itemListElement") or []
                if len(items) < 2:
                    add(findings, "Low", sev_url, "BreadcrumbList too shallow", f"{len(items)} item(s)",
                        "List home > category > page.", "schema")
                for it in items:
                    if isinstance(it, dict) and not (it.get("name") and it.get("item")):
                        add(findings, "Low", sev_url, "Breadcrumb item missing name or item",
                            json.dumps(it)[:120], "Each item needs position, name and item URL.", "schema")

        # images
        imgs = p.imgs
        imgs = [i for i in imgs if (i.get("src") or "").strip()]
        noalt = [i.get("src", "")[:60] for i in imgs if not (i.get("alt") or "").strip()]
        if noalt:
            add(findings, "Medium", sev_url, "Images without alt", f"{len(noalt)}/{len(imgs)} e.g. {noalt[:3]}",
                "Describe the product and the model number. Empty alt is correct only for decoration.", "onpage")
        legacy = [i.get("src", "") for i in imgs if re.search(r"\.(png|jpe?g|gif)(\?|$)", i.get("src", ""), re.I)]
        if len(legacy) > 3:
            add(findings, "Medium", sev_url, "Images not in WebP/AVIF", f"{len(legacy)} legacy files",
                "Convert to WebP and keep the same dimensions. This is usually the biggest LCP win.", "technical")
        lazy = [i for i in imgs if (i.get("loading") or "").lower() == "lazy"]
        if len(imgs) > 6 and len(lazy) == 0:
            add(findings, "Medium", sev_url, "No lazy loading", f"{len(imgs)} images, 0 loading=lazy",
                "Lazy-load everything below the fold; never the hero image.", "technical")
        if imgs and not any((i.get("fetchpriority") or "").lower() == "high" for i in imgs):
            add(findings, "Info", sev_url, "No fetchpriority=high on the hero", "absent",
                "Mark the LCP image fetchpriority=high and preload it if it sits deep in the HTML.", "technical")

        # render-blocking / weight
        head_scripts = [s for s in p.scripts if s["src"] and s["in_head"] and not (s["defer"] or s["async"])]
        if head_scripts:
            add(findings, "High", sev_url, "Render-blocking scripts in head",
                f"{len(head_scripts)} e.g. {[s['src'][:50] for s in head_scripts][:3]}",
                "Add defer (or async for independent widgets). Test after: layout and order of execution change.",
                "technical")
        if info["bytes"] > 300_000:
            add(findings, "Medium", sev_url, "HTML document is heavy", f"{info['bytes'] // 1024} KB",
                "Move inline CSS/JS to cached files; Googlebot reads the first 2 MB only, but readers wait on all of it.",
                "technical")
        if re.search(r'(?:src|href)="http://', info["raw"][:400000]):
            add(findings, "High", sev_url, "Mixed content (http:// resources on https)", "found http:// asset",
                "Switch to https:// or protocol-relative.", "technical")

        # thin content
        text = " ".join(p.text_chunks)
        wc = words(text)
        if wc < 120:
            add(findings, "Medium" if looks_like_product(u) else "Low", sev_url, "Thin content",
                f"~{wc} words in the body (nav/footer excluded)",
                "Add the facts a buyer needs: what it treats, who it is for, specs, what is in the box, supply and warranty.",
                "onpage")

        # anchors
        bad = [t for _, t in p.anchors if t.strip().lower() in NONDESCRIPTIVE]
        if bad:
            add(findings, "Low", sev_url, "Non-descriptive anchor text", f"{len(bad)} e.g. {bad[:3]}",
                "Use the target page's topic as the anchor.", "onpage")

        # internal links
        internal = set()
        for href, _ in p.anchors:
            nu = norm_url(href, u) if href and not href.startswith(("#", "mailto:", "tel:", "javascript:")) else None
            if nu and host_of(nu) == host_of(u):
                internal.add(nu)
        info["internal"] = internal

    # ---- site-level checks
    for t, us in titles.items():
        if t and len(us) > 1:
            add(findings, "High", ", ".join(sorted(u.replace(base.rstrip('/'), '') for u in us))[:200],
                "Duplicate titles across pages", f'"{t[:80]}" on {len(us)} pages',
                "Give every page its own title; duplicates compete with each other.", "onpage")
    for d, us in descs.items():
        if d and len(us) > 1:
            add(findings, "Medium", ", ".join(sorted(u.replace(base.rstrip('/'), '') for u in us))[:200],
                "Duplicate meta descriptions", f"{len(us)} pages share one description",
                "Write one per page; they are ad copy for the result.", "onpage")

    # hreflang reciprocity
    for u, info in pages.items():
        for l in info["parser"].links:
            if not l.get("hreflang"):
                continue
            target = norm_url(l.get("href", ""), u)
            if target in pages and target != u:
                back = [x.get("hreflang") for x in pages[target]["parser"].links if x.get("hreflang")]
                code = l["hreflang"]
                if not back:
                    add(findings, "High", u.replace(base.rstrip("/"), "/"),
                        "hreflang target does not link back", f"{code} -> {target}",
                        "hreflang must be reciprocal or Google ignores the cluster.", "technical")

    # orphans + depth
    inbound = {u: set() for u in pages}
    for u, info in pages.items():
        for target in info.get("internal", ()):
            if target in inbound and target != u:
                inbound[target].add(u)
    depth = {home: 0} if home in pages else {}
    frontier = [home] if home in pages else []
    while frontier:
        nxt = []
        for u in frontier:
            for t in pages.get(u, {}).get("internal", ()):
                if t in pages and t not in depth:
                    depth[t] = depth[u] + 1
                    nxt.append(t)
        frontier = nxt
    for u, info in pages.items():
        if u != home and not inbound.get(u):
            add(findings, "High", u.replace(base.rstrip("/"), "/"), "Orphan page",
                "no internal links point here from the crawled pages",
                "Link it from the category page, a related block or the footer so it can be found and rank.",
                "technical")
        d = depth.get(u)
        if d is not None and d > 3:
            add(findings, "Medium", u.replace(base.rstrip("/"), "/"), "Deep in the click path",
                f"{d} clicks from home", "Bring important pages within 3 clicks.", "technical")

    # sitemap hygiene
    if not sitemap_set:
        add(findings, "Critical", "/sitemap.xml", "No sitemap found", "robots.txt has no Sitemap and /sitemap.xml failed",
            "Publish sitemap.xml and declare it in robots.txt.", "technical")
    for s in sitemap_set:
        if s.startswith("http://"):
            add(findings, "Medium", s, "Sitemap lists an http:// URL", s, "List the https version.", "technical")
        if re.search(r"[A-Z]", urllib.parse.urlsplit(s).path):
            add(findings, "Low", s, "Sitemap URL has uppercase letters", s, "Use lowercase paths.", "technical")
        if re.search(r"[?#]", s):
            add(findings, "Low", s, "Sitemap URL has a query or fragment", s, "List clean canonical URLs only.", "technical")
        r = crawl_res.get(s)
        if r and r["status"] not in (200,):
            add(findings, "High", s.replace(base.rstrip("/"), "/"), "Sitemap URL does not return 200",
                f"status {r['status']}", "Remove it or fix it; a sitemap full of errors loses trust.", "technical")
        elif r and r["url"].rstrip("/") != s.rstrip("/"):
            add(findings, "Medium", s.replace(base.rstrip("/"), "/"), "Sitemap URL redirects",
                f"-> {r['url']}", "List the final URL, not the redirect.", "technical")

    # robots
    if robots:
        txt = robots.lower()
        if re.search(r"user-agent:\s*\*\s*(?:\n|.){0,200}?disallow:\s*/\s*(?:\n|$)", txt):
            add(findings, "Critical", "/robots.txt", "robots.txt blocks the whole site", "Disallow: / for *",
                "Remove the blanket disallow.", "technical")
        if "sitemap:" not in txt:
            add(findings, "Medium", "/robots.txt", "robots.txt has no Sitemap line", "absent",
                "Add Sitemap: https://site/sitemap.xml", "technical")
        blocked = [b for b in ("oai-searchbot", "claude-searchbot", "perplexitybot", "googlebot")
                   if re.search(r"user-agent:\s*" + b, txt) and re.search(
                       r"user-agent:\s*" + b + r"[\s\S]{0,80}?disallow:\s*/\s*(?:\n|$)", txt)]
        if blocked:
            add(findings, "Info", "/robots.txt", "AI/search crawlers blocked",
                ", ".join(blocked), "Intended? Blocking a search crawler removes you from those answers.", "technical")
    else:
        add(findings, "Medium", "/robots.txt", "No robots.txt", "request failed",
            "Add a minimal robots.txt with a Sitemap line.", "technical")

    # security / caching headers on home
    hr = pages.get(home, {}).get("headers", {})
    for h, sev, why in (("Strict-Transport-Security", "Low", "HSTS"),
                        ("X-Content-Type-Options", "Low", "nosniff"),
                        ("Referrer-Policy", "Low", "referrer policy"),
                        ("Content-Security-Policy", "Info", "CSP")):
        if not any(k.lower() == h.lower() for k in hr):
            add(findings, sev, "/", f"Missing {h}", "header absent",
                f"Set it in the host config ({why}). Security and trust, not a ranking factor on its own.", "firebase")
    cc = next((v for k, v in hr.items() if k.lower() == "cache-control"), "")
    if cc and "no-store" in cc.lower():
        add(findings, "Medium", "/", "HTML sent with no-store", cc,
            "Cache HTML for a short time so repeat visits are fast.", "firebase")

    # server response time (home)
    home_info = pages.get(home)
    if home_info and home_info["elapsed"] > 1.2:
        add(findings, "Medium", "/", "Slow server response",
            f"{home_info['elapsed']:.2f}s for the HTML (redirects included)",
            "Check hosting region and caching. Everything else on the page waits behind this.",
            "technical")

    # duplicates: same path with and without trailing slash
    paths = {}
    for u in pages:
        paths.setdefault(u.rstrip("/"), set()).add(u)
    for p_, variants in paths.items():
        if len(variants) > 1:
            add(findings, "Medium", "/", "Same page served at two URLs", ", ".join(sorted(variants)),
                "Pick one form, redirect the other.", "technical")

    return findings, pages, depth


def build_report(base, findings, pages, depth, elapsed, opts):
    findings.sort(key=lambda f: (SEV_ORDER.get(f["severity"], 9), f["page"]))
    counts = {}
    for f in findings:
        counts[f["severity"]] = counts.get(f["severity"], 0) + 1
    lines = []
    lines.append(f"# SEO audit: {base}")
    lines.append("")
    lines.append(f"Crawled {len(pages)} HTML pages in {elapsed:.0f}s. "
                 + ", ".join(f"{k}: {counts[k]}" for k in ("Critical", "High", "Medium", "Low", "Info") if k in counts))
    lines.append("")
    top = [f for f in findings if f["severity"] in ("Critical", "High")][:3]
    if top:
        lines.append("## Start with these three")
        for i, f in enumerate(top, 1):
            lines.append(f"{i}. **{f['issue']}** on `{f['page']}`. {f['fix']}")
        lines.append("")
    lines.append("## Findings")
    lines.append("")
    lines.append("| Severity | Page | Issue | Evidence | Fix |")
    lines.append("|---|---|---|---|---|")
    groups, order = {}, []
    for f in findings:
        key = (f["severity"], f["issue"], str(f["evidence"])[:120])
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].append(f["page"])
    for key in order:
        sev, issue, ev = key
        pages_hit = groups[key]
        where = pages_hit[0] if len(pages_hit) == 1 else f"{len(pages_hit)} pages"
        fix = next(f["fix"] for f in findings if (f["severity"], f["issue"], str(f["evidence"])[:120]) == key)
        lines.append(f"| {sev} | `{where}` | {issue} | {ev} | {fix} |")
    lines.append("")
    passing = []
    if pages:
        ok_canon = sum(1 for i in pages.values() if link_rel(i["parser"], "canonical"))
        ok_hl = sum(1 for i in pages.values() if any(l.get("hreflang") for l in i["parser"].links))
        ok_title = sum(1 for i in pages.values() if i["parser"].title)
        passing = [f"{ok_title}/{len(pages)} pages have a title",
                   f"{ok_canon}/{len(pages)} pages have a canonical",
                   f"{ok_hl}/{len(pages)} pages carry hreflang"]
    lines.append("## Working as intended (do not rewrite)")
    for p_ in passing:
        lines.append(f"- {p_}")
    lines.append("- Anything not listed above passed the automated checks. Re-check manually before changing it.")
    lines.append("")
    lines.append("## Caveats")
    lines.append("- Automated checks see server HTML, not what JavaScript renders. A check that fails here is real; "
                 "one that passes may still differ after JS.")
    lines.append("- No search volume, ranking or traffic data is included. Those come from Search Console, not from this report.")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description="Dependency-free SEO audit.")
    ap.add_argument("url", help="site root, e.g. https://example.com")
    ap.add_argument("--max", type=int, default=40, help="max pages to crawl (default 40)")
    ap.add_argument("--urls", help="file with one URL per line instead of the sitemap")
    ap.add_argument("--sitemap", default="auto", help="sitemap URL, or auto")
    ap.add_argument("--no-sitemap", action="store_true", help="crawl only the given URL")
    ap.add_argument("--timeout", type=int, default=25)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--out", help="write the markdown report here")
    ap.add_argument("--json", dest="json_out", help="write raw findings as JSON here")
    opts = ap.parse_args()

    base = opts.url.rstrip("/")
    if not base.startswith("http"):
        base = "https://" + base

    t0 = time.time()
    robots = fetch(base + "/robots.txt", timeout=opts.timeout)
    robots_txt = (robots["body"] or b"").decode("utf-8", "replace") if robots["status"] == 200 else ""

    if opts.no_sitemap:
        urls, sm = [base + "/"], set()
    elif opts.urls:
        with open(opts.urls, encoding="utf-8") as fh:
            urls = [norm_url(l.strip(), base) for l in fh if l.strip() and not l.startswith("#")]
        urls = [u for u in urls if u][: opts.max]
        _, sm = sitemap_urls(base, opts.sitemap, opts.timeout)
    else:
        urls, sm = sitemap_urls(base, opts.sitemap, opts.timeout)
        urls = urls[: opts.max]

    if not urls:
        urls = [base + "/"]
    if base + "/" not in urls and base not in urls:
        urls.insert(0, base + "/")

    crawl_res = crawl(urls, opts.timeout, opts.workers)
    findings, pages, depth = analyze_site(base, urls, crawl_res, robots_txt, set(sm) | set(urls), opts)
    report = build_report(base, findings, pages, depth, time.time() - t0, opts)

    print(report)
    if opts.out:
        with open(opts.out, "w", encoding="utf-8") as fh:
            fh.write(report)
        print(f"\n[written] {opts.out}", file=sys.stderr)
    if opts.json_out:
        with open(opts.json_out, "w", encoding="utf-8") as fh:
            json.dump({"base": base, "pages": list(pages), "findings": findings,
                       "depth": depth, "sitemap": sorted(sm)}, fh, ensure_ascii=False, indent=2)
        print(f"[written] {opts.json_out}", file=sys.stderr)


if __name__ == "__main__":
    main()
