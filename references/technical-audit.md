# Technical audit

Run `python3 scripts/seo_audit.py <url> --max 40 --out audit.md` first. It covers most of the table
below. Use the commands here to confirm a single finding or to check something the script cannot see.

## The checks that matter, in order

| Check | Pass looks like | Command to confirm |
|---|---|---|
| HTTP status | 200 on every indexable page; 301 to the final URL only | `curl -sI -o /dev/null -w '%{http_code} %{redirect_url}\n' URL` |
| robots.txt | allows the paths you need, declares the sitemap | `curl -s SITE/robots.txt` |
| Sitemap | only canonical, 200, https URLs; no redirects or noindex entries | `curl -s SITE/sitemap.xml \| grep -c '<loc>'` |
| Canonical | absolute, self-referencing, same host and same path | `curl -s URL \| grep -o '<link rel="canonical"[^>]*>'` |
| Meta robots | no `noindex` on pages that should rank | `curl -s URL \| grep -o '<meta name="robots"[^>]*>'` |
| X-Robots-Tag | absent, or not noindex, on HTML responses | `curl -sI URL \| grep -i x-robots` |
| hreflang | reciprocal, self-included, one `x-default`, valid codes | script reports it |
| `<html lang>` + `dir` | `ar` pages carry `lang="ar" dir="rtl"` | `curl -s URL \| grep -o '<html[^>]*>'` |
| Titles | unique, under ~60 chars (55 Arabic) | script reports it |
| H1 | exactly one, states the page topic | `curl -s URL \| grep -o '<h1[^>]*>[^<]*'` |
| Images | WebP/AVIF, `width`/`height` set, alt on content images, `loading="lazy"` below the fold | script reports it |
| Render-blocking | no head `<script src>` without `defer`; CSS kept small | script reports it |
| Share image | 1200x630, under ~200 KB, absolute URL | `curl -s URL \| grep -o 'property="og:image"[^>]*'` |
| Structured data | valid JSON, the type the page actually is | script reports it; validate before shipping |
| Response time | HTML under ~800 ms TTFB | `curl -s -o /dev/null -w 'ttfb=%{time_starttransfer}s total=%{time_total}s\n' URL` |
| Security headers | HSTS, nosniff, referrer-policy present | `curl -sI URL` |
| Mixed content | no `http://` asset on an https page | script reports it |

## Indexation, honestly

- The `site:` operator is a rough sample, not a count, and it is unreliable. Do not use it to claim a page is or is not indexed.
- The reliable source is Search Console → URL Inspection → "Test live URL" and the indexed status. Use it for the two or three pages that matter.
- A page can be indexed and still not rank. Indexation is a prerequisite, not a result.
- Canonical is a hint. Google may keep the old canonical for up to a couple of weeks after a fix. Do not panic at day two.
- Removing `noindex` takes effect on the next crawl. Request indexing in Search Console after the fix is live, not before.

## Redirects and URLs

- One hop. `http → https → www → path` is a chain; collapse it to a single 301.
- Redirect the old URL to the closest equivalent, never to the homepage, unless nothing is close.
- Never redirect to a page that returns 404, and never redirect a page to itself.
- Trailing slash: pick one form, redirect the other, and make internal links and the sitemap agree.
- Case: URLs are case-sensitive. `/Products/X` and `/products/x` are two pages unless one redirects.
- Query strings: keep them out of the sitemap. If a parameter changes content, it needs a canonical decision, not a guess.

## JavaScript rendering

Google renders JavaScript, but on a delayed queue and with a limited budget. So:

- Anything that must rank should exist in the server HTML: title, description, H1, body copy, internal links, structured data.
- Check what a crawler sees: `curl -s URL | grep -c 'your key phrase'`. Zero hits in the HTML means the page depends on rendering.
- If a page needs JS to show its content, the honest fix is server-rendered HTML (SSG on Firebase is fine), not a hope.

## Soft 404s

A missing page that returns 200 with "not found" in the body is a soft 404. Google wastes crawl budget and may drop the URL slowly instead of immediately. On Firebase this happens when an SPA rewrite sends every path to `index.html`. Fix: let the host return a real 404 status for unknown paths.

## Crawl limits worth knowing

- Googlebot reads roughly the first 2 MB of an HTML document. Keep inline base64 images, giant inline CSS and long JSON blobs out of the head.
- Inline `<style>` blocks in the head block rendering and bloat the document. A brand intro animation written inline in the head is exactly the wrong place for it.
- Server response time is the ceiling on everything else. If TTFB is over 1 s, image optimization is a rounding error.

## After a fix

1. Re-run `seo_audit.py` on the same URL and diff the finding count.
2. Confirm the live response, not the local file: `curl -s URL | grep -o '<link rel="canonical"[^>]*>'`.
3. Deploy, then request indexing in Search Console for that URL.
4. Write down the date. Nothing is judgeable before the crawl and the next reporting window.
