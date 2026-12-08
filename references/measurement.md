# Measurement

Without this file, everything else is opinion.

## Set up Search Console once

1. Add a property. For a site on Firebase, use a **Domain property** (`z-intra.com`) and verify with a DNS TXT record at the registrar. It covers http, https, www and every subdomain.
2. If DNS is not reachable, add a **URL-prefix property** for `https://site/` and verify with the HTML file method: put the verification file in the Firebase `public` folder and deploy.
3. Submit the sitemap: Sitemaps → add `sitemap.xml`. Status should read "Success" with a discovered URL count.
4. For the two or three pages that matter, run URL Inspection → Test live URL, then Request indexing after a fix is live.

Search Console shows a sample of queries, not all traffic. Treat the trend as the signal, not the
absolute numbers.

## Baseline before touching anything

Fill this in before the first change, per page that matters:

| Page | Query | Impressions | Clicks | CTR | Avg position | Indexed? | Date |
|---|---|---|---|---|---|---|---|

That table is what makes a later claim honest. Without it, "it improved" is a feeling.

## Cadence

- **Weekly:** glance at Performance (28-day view), Coverage/Pages, and Core Web Vitals. Look for a step change, not daily noise.
- **After a fix:** write down the date. Indexation takes days; rankings take weeks. Judge nothing before two weeks, and prefer four.
- **Monthly:** the query table, sorted by impressions. High impressions with low CTR means the title or description is wrong, not the ranking.
- **Quarterly:** content gaps, comparison pages, internal link debt.

## What counts as evidence a fix worked

| Fix | Evidence |
|---|---|
| Title or description rewrite | CTR moves while impressions stay flat |
| Canonical correction | the right URL appears in Coverage and in the results |
| Schema added | Enhancements shows the item valid and indexed |
| Speed work | field Core Web Vitals (CrUX) move at the 75th percentile; lab scores move immediately but prove less |
| New page | it gets indexed, then earns impressions for the target query |
| Internal links added | the target page's impressions rise and crawl frequency increases |

None of these is "we rank #1". That claim needs the position column from Search Console, for a named
query, on a named date.

## Reporting to a client or an owner

- Lead with what changed and the date.
- Separate what you did from what Google did.
- Show the query table for the pages you touched, before and after.
- Say what is still unknown: seasonality, competitor moves, algorithm updates.
- Never present an estimate as a measurement. If a number came from a tool's model, say so.

## Analytics

If GA4 is on the site, the one event worth setting up is the quote form submission, with the page
and the product as parameters. Then "SEO traffic" becomes "quotes from organic search", which is the
number the business actually cares about. Everything else is a proxy.
