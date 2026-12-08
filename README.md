# seo — a Claude Code skill for real SEO work

Technical audits, on-page fixes, keyword and intent research, structured data and measurement
for small sites, in English and Arabic. Built for a product site on Firebase Hosting, not an
enterprise CMS. No pip installs: the scripts use the Python 3 standard library only.

## Install (Claude Code)

Personal skills live in `~/.claude/skills/`. Unzip so the folder is `~/.claude/skills/seo/`:

```bash
mkdir -p ~/.claude/skills
cd ~/.claude/skills
unzip -o seo.zip
ls seo/SKILL.md
```

Then in Claude Code: `/seo audit https://your-site.com`.

`~` is the home folder of the terminal you run Claude Code in. `echo $HOME` shows it.

## What it adds

- **A real audit, not a checklist.** `scripts/seo_audit.py` crawls the sitemap and checks status,
  canonical, hreflang reciprocity, sitemap hygiene, robots, heading order, title/description
  length in characters, JSON-LD validity and required fields, image weight and format, alt text,
  render-blocking scripts, orphan pages and click depth, RTL/lang mismatches, share image size
  and shape, and duplicate titles across pages. It prints a severity-ranked report plus a
  "working as intended, do not rewrite" list.
- **Core Web Vitals with real numbers.** `scripts/psi.py` reads PageSpeed Insights: CrUX field
  data (75th percentile, real users) and lab data, with the fixes that carry measurable savings.
- **Arabic that is actually Arabic.** Spelling variants (أ/إ/آ/ا, ة/ه, ى/ي, ال), autocomplete
  discovery in Arabic, and on-page coverage that matches any variant instead of one exact string.
- **Judgment rules.** What to fix first, what to leave alone, what counts as evidence, and when a
  change has had enough time to be judged.

## Requirements

- Python 3.8+ (`python3 -V`). Nothing else.
- Network access to the site being audited.
- PageSpeed Insights needs no key for light use. If it returns HTTP 429, the shared quota is
  exhausted; add `--key` with a free Google API key, or skip it and rely on the audit's local
  speed checks.

## Quick start

```bash
python3 scripts/seo_audit.py https://example.com --max 40 --out audit.md
python3 scripts/psi.py https://example.com --strategy both
python3 scripts/keywords.py suggest --seed "جهاز ليزر" --hl ar --gl eg --expand
python3 scripts/keywords.py coverage --url https://example.com/products/x --terms "جهاز ليزر,البهاق"
```

## Limits, stated plainly

- The audit reads server HTML. Content injected only by JavaScript may pass a check it should fail.
- No search volume, ranking or traffic data. Those come from Search Console or a paid tool.
- PageSpeed lab scores are a simulation on a throttled phone, not your visitors.
- Structured data does not guarantee rich results. Google decides.
