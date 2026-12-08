# Arabic and RTL SEO

Arabic pages are not translated English pages. They are separate pages competing for different
queries, in a script that renders wider, with spelling variation that a naive string match misses.

## Spelling variants: the same query, many forms

Searchers type the same word several ways. A page matches only if it contains the form Google
normalizes to, so write the common form and let variants cover the rest.

| Variation | Example | Handle it by |
|---|---|---|
| Hamza forms | أ إ آ ا | write the common form; match all forms in coverage checks |
| Ta marbuta / ha | ة / ه | both appear; the normalized form ends in ه |
| Alef maqsura / ya | ى / ي | same word, two spellings |
| Definite article | ال | `جهاز` and `الجهاز` are different strings, same topic |
| Diacritics, tatweel | ـَ ــ | ignored by search; strip them before matching |
| Dialect vs MSA | ازاي vs كيف | pick one voice per page; do not mix |
| Latin model numbers | CN-308C, 308nm, UVB | keep them Latin and exact; people search the code |

`python3 scripts/keywords.py variants --terms "إزالة الشعر"` prints the forms to cover.
`python3 scripts/keywords.py coverage --url URL --terms "..."` checks a live page against all of them.

## Title and description width

Arabic glyphs are wider than Latin at the same font size, and Google measures pixels:

- Title: 45-55 Arabic characters. Over 60 will be cut.
- Description: 110-125 Arabic characters.
- Put the Arabic query first. Brand last, and accept losing it to truncation on long titles.
- Never machine-translate an English title. It reads like a translation and it targets English word order.

## Markup

```html
<html lang="ar" dir="rtl">
```

- `dir="rtl"` on the `html` element. CSS `direction` alone does not fix text direction for a crawler, a screen reader, or a copy-paste.
- Use logical CSS properties (`margin-inline-start`, `padding-inline-end`) so the same component works in both directions.
- Wrap Latin model numbers and codes inside Arabic sentences so bidirectional reordering does not scramble them:
  `<span dir="ltr">CN-308C</span>` or the Unicode isolates U+2066 … U+2069.
- Numbers: Western digits (308) in titles and specs. Arabic-Indic digits (٣٠٨) appear in body text sometimes; Google reads both, so do not "fix" one into the other.
- Fonts: an Arabic webfont must be subset, or it will dominate LCP on mobile.

## hreflang for Arabic

- One Arabic version for all Arabic speakers: `ar`. Use `ar-EG` only when the content is genuinely Egypt-specific and you also serve another Arabic variant. Two Arabic variants with near-identical content compete with each other.
- Every page in the cluster lists every page, including itself, plus `x-default`.
- `x-default` is the page for unmatched languages. On a supplier site aimed at international buyers, that is usually English.
- hreflang does not improve rankings. It picks the right version for the user. Wrong reciprocity means Google ignores the whole cluster.
- Keep the URL structure stable: `/ar` prefix or an `ar` subdomain, one choice, permanent. `/ar/products/x` and `/products/x-ar` both work; what breaks is changing your mind later.

## Content parity

The Arabic page must carry the same facts as the English one: indications, specs, what is in the box,
supply, warranty, service, contact. A shorter Arabic page is a page that cannot rank for the
commercial queries, because it does not answer them.

Where Arabic earns extra: local trust. Delivery inside Egypt, service and spare parts, a phone
number a human answers, payment terms, and the questions Egyptian clinic buyers actually ask
("بتوصل امتى", "في ضمان", "في تدريب على الجهاز"). Those do not belong on the English page.

## Keyword sets that are not translations

- Arabic buyers search the treatment, not the product category: `علاج البهاق`, `علاج الصدفية`, `جهاز فوتوثيرابي`, `ليزر إزالة الشعر`.
- English buyers search supply and specification: `308nm phototherapy system supplier`, `excimer laser platform clinic`.
- Brand and model queries exist in both (`ZINTRA`, `CN-308C`) and belong on the product page in both languages, exact.
- Check both before writing: `python3 scripts/keywords.py suggest --seed "علاج البهاق" --hl ar --gl eg --expand` and the same seed in `--hl en`.

## Common Arabic SEO mistakes

- English keyword stuffed into an Arabic sentence, untranslated.
- Arabic title that is a literal translation, twice as long as it should be.
- Arabic page missing `dir="rtl"`, so punctuation and numbers land on the wrong side.
- Arabic and English pages sharing one canonical, which deletes one of them from the index.
- Arabic page with `lang="en"` because the template hardcodes it.
- hreflang present but not reciprocal, so neither version is targeted.
