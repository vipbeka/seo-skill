---
name: seo
description: Professional SEO work on real sites, in English or Arabic. Technical audits (crawl, indexation, canonical, hreflang, sitemap, Core Web Vitals), on-page and content fixes, keyword and search-intent research, internal linking, structured data, and Search Console measurement. Handles Arabic/English bilingual sites, RTL markup, and Arabic keyword spelling variants. Use whenever the user mentions SEO, search rankings, Google indexing, sitemap, robots.txt, hreflang, schema markup, structured data, Core Web Vitals, page speed, keywords, content briefs, or says سيو، تحسين محركات البحث، ترتيب جوجل، كلمات مفتاحية، سيو عربي، أو يطلب فحص موقع.
argument-hint: "[audit|page|keywords|schema|fix|measure] [url or topic]"
allowed-tools: Bash, Read, Write, Edit, Glob, Grep, WebFetch, WebSearch
---

# SEO

Operate like the person who has to defend the numbers later: measure first, change little, verify the change.

## Hard rules

1. **Measure before you edit.** Run the audit for the layer you are about to touch. A tag that already works is not a finding.
2. **Never invent data.** No made-up search volumes, difficulty scores, rankings or competitor traffic. Without Search Console or a paid tool, label every number as an estimate and say what it is based on.
3. **Rankings come from Search Console only.** Not from `site:` searches, not from scraping Google, not from memory. If you have not read the property, say the ranking is unknown.
4. **One change set per pass.** Fix the priority list in order, only what was asked. No unrequested redesigns, no new sections, no "while I was there" extras.
5. **Say what you did not verify.** JavaScript-rendered content, live indexation, and field Core Web Vitals all have limits. Name them.

## Pick the lane

| The ask | Do this |
|---|---|
| "audit my site", "why aren't we ranking" | `audit` → run `scripts/seo_audit.py`, read the report, then judge |
| "fix this page", "rewrite the title" | `page` → one page, `references/onpage.md` |
| "find keywords", "what should we write" | `keywords` → `scripts/keywords.py`, `references/keywords-intent.md` |
| "add schema", "rich results" | `schema` → `references/structured-data.md` |
| "make the changes" | `fix` → apply the smallest edit that fixes the finding |
| "how are we doing", "did it work" | `measure` → `references/measurement.md`, Search Console |

## Audit

The scripts sit in this skill's folder. If the working directory is not the skill folder, prefix the
path (`python3 ~/.claude/skills/seo/scripts/seo_audit.py ...`).

```bash
python3 scripts/seo_audit.py https://example.com --max 40 --out audit.md --json audit.json
python3 scripts/psi.py https://example.com --strategy both      # Core Web Vitals (field + lab)
```

Then read `audit.md` top to bottom before saying anything. The first three items are the ones worth doing this week.

Judgment, in this order. Stop at the first layer that fails:

1. **Indexable?** noindex, robots block, canonical pointing elsewhere, 4xx/5xx, soft 404s.
2. **Findable?** orphans, depth over 3 clicks, sitemap errors, JS-only content.
3. **Right page for the query?** title/H1 match the intent, Arabic and English pages target their own keywords.
4. **Worth ranking?** content depth, the facts a buyer needs, internal links with real anchors.
5. **Fast and stable?** LCP, INP, CLS, image weight, render-blocking scripts.
6. **Machine-readable?** structured data, Open Graph, breadcrumbs.
7. **Polish.** descriptions, alt text, heading order.

Severity is not importance. A missing meta description on a page nobody searches for is noise; a wrong canonical on the money page is fatal.

## Bilingual rules (read `references/arabic-rtl.md` before touching an Arabic page)

- Arabic and English are two keyword sets, not two translations. Each page earns its own title, H1 and body.
- `<html lang="ar" dir="rtl">` on Arabic pages. CSS alone does not set text direction for a crawler or a reader.
- Arabic renders wider: aim 45-55 chars for a title, 110-125 for a description.
- Model numbers and Latin brand strings stay Latin, wrapped so bidirectional text does not reorder them.
- hreflang needs every page listed, including itself, plus `x-default`. Reciprocity or Google ignores the cluster.
- The Arabic page must not be a shorter copy of the English one. Same facts, its own words, its own FAQ.

## Before editing a page

1. Read the current file. Note what already passes.
2. Change only what the finding names. Nothing else in that file.
3. Keep the URL, canonical, hreflang and analytics intact unless the finding is about them.
4. After the edit, re-run the audit on that URL and compare the finding count. Show the before and after.
5. If a fix would change URLs, redirects or the page's language targeting, stop and explain the blast radius first.

## Output

- Findings: a table (severity, page, issue, evidence, fix), first three actions on top, plus what passed so nobody rewrites it. `templates/audit-report.md` is the shape.
- Page copy: give the exact new title, description and headings, with character counts.
- Content plans: `templates/content-brief.md`.
- Code changes: modified files only, zipped, each with its path, so the user can drop them in. Nothing else in the bundle.
- Never claim a ranking, a traffic number or an indexation state you did not read from Search Console.

## Files

| File | Use |
|---|---|
| `scripts/seo_audit.py` | crawl + technical/on-page/hreflang/schema/link audit, Markdown + JSON |
| `scripts/psi.py` | PageSpeed Insights: field and lab Core Web Vitals, real savings |
| `scripts/keywords.py` | autocomplete discovery, Arabic spelling variants, on-page coverage |
| `references/technical-audit.md` | every check, its threshold, and the manual command behind it |
| `references/arabic-rtl.md` | Arabic keywords, morphology, RTL, hreflang for ar |
| `references/keywords-intent.md` | research without paid tools, intent mapping, clustering |
| `references/onpage.md` | titles, headings, product/category page anatomy, E-E-A-T |
| `references/structured-data.md` | the JSON-LD that earns results, and what Google ignores |
| `references/firebase-hosting.md` | headers, redirects, cleanUrls, soft 404s on Firebase |
| `references/measurement.md` | Search Console setup, baselines, when a change has had time |
| `sites/z-intra.json` | known-good baseline for z-intra.com; read before auditing it |
