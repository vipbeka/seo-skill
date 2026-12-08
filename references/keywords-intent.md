# Keywords and intent without paid tools

Paid tools give volume estimates. You can do professional work without them, as long as you are
honest about what you do not have: mark every volume as an estimate, and never present a guess as
a measurement.

## Where real demand shows up

| Source | What it gives | How to read it |
|---|---|---|
| Search Console → Performance → Queries | the only real demand data you own: impressions, clicks, CTR, position | start here, always. This is the truth, not an estimate |
| Google autocomplete | what people actually type, in their words and spelling | `keywords.py suggest` |
| People Also Ask | the questions Google thinks belong to the topic | search the query, read the box, answer those questions in the page |
| Related searches | adjacent intent | bottom of the results page |
| Competitor sitemaps | the pages that exist to capture demand | `curl -s COMPETITOR/sitemap.xml \| grep -o '<loc>[^<]*'` then read their titles |
| Marketplaces (Amazon.eg, Noon, Jumia) | Arabic product demand and how sellers name things | their titles and search suggestions are buyer language |
| YouTube autocomplete | demo and "how to use" demand | useful for device content |
| Reddit / Facebook groups / clinic forums | the words patients and clinic owners use | mine the phrasing, not the traffic |

`site:` and scraping Google results do not give you volume or ranking. Do not pretend they do.

## Discovery run

```bash
python3 scripts/keywords.py suggest --seed "جهاز ليزر" --hl ar --gl eg --expand --depth 2
python3 scripts/keywords.py suggest --seed "308nm phototherapy" --hl en --gl eg --expand
```

Then sort what comes back by intent, not alphabetically. Long phrases carry clearer intent and less
competition, which is what a small site should chase first.

## Intent → page type

| Intent | Query shape | Page that serves it |
|---|---|---|
| Informational | ما هو، كيف، أعراض، vs | guide or FAQ section on an existing page, not a new thin page |
| Commercial investigation | أفضل، سعر، مقارنة، review | comparison page, buyer's guide |
| Transactional | buy, price, quote, توريد | product page with a quote form |
| Navigational | brand, model number | product page, exact match |
| Local | near me, في مصر، القاهرة | supply/service page with real address and phone |

One intent, one page. Two pages chasing the same query cannibalize each other; pick one and link the
other to it.

## Judging a keyword before you chase it

Answer these in writing, in one line each:

1. Does this query end in something the business sells? If not, it is traffic, not business.
2. Can this site plausibly be the best answer? A distributor can own `توريد أجهزة فوتوثيرابي في مصر`; it will not own `laser hair removal` globally.
3. Does a page already exist for it? Then this is an on-page job, not a new page.
4. Is the intent matched by the format? A comparison query answered by a product page loses to a comparison page.

Priority = business value × winnability. A high-value query nobody can win is a distraction; a
low-value query you can win in a week is a start.

## The map

Keep one table for the whole site (`templates/keyword-map.csv`): query, language, intent, page,
type, priority, notes. Every row points at exactly one page. Rows without a page are the content
backlog, in priority order.

For a bilingual site, build the map twice. The Arabic map will not mirror the English one: Arabic
demand leans to the treatment and the local supply question, English demand leans to specification
and export.

## What to do with the map

1. Existing page + matching intent → rewrite title, H1, and the first paragraph around the query.
2. Existing page + adjacent intent → add a section that answers it, and link from the right anchor.
3. No page + commercial intent → product or comparison page, built properly, not a 300-word stub.
4. No page + informational intent → a section on the strongest existing page first. New pages only when the topic earns its own URL.

Report the map before building anything. Building ten pages on a guess is the most expensive
mistake in SEO.
