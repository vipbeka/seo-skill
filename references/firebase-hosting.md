# Firebase Hosting, for SEO

## firebase.json settings that change SEO

```json
{
  "hosting": {
    "public": "public",
    "cleanUrls": true,
    "trailingSlash": false,
    "headers": [
      {"source": "**/*.@(jpg|jpeg|png|webp|avif|svg|woff2)",
       "headers": [{"key": "Cache-Control", "value": "public, max-age=31536000, immutable"}]},
      {"source": "**/*.@(js|css)",
       "headers": [{"key": "Cache-Control", "value": "public, max-age=31536000, immutable"}]},
      {"source": "/**",
       "headers": [
         {"key": "Strict-Transport-Security", "value": "max-age=31536000; includeSubDomains"},
         {"key": "X-Content-Type-Options", "value": "nosniff"},
         {"key": "Referrer-Policy", "value": "strict-origin-when-cross-origin"}
       ]}
    ],
    "redirects": [
      {"source": "/old-path", "destination": "/new-path", "type": 301}
    ]
  }
}
```

- `cleanUrls: true` serves `/about` from `about.html` and redirects `/about.html`. Pick this or `trailingSlash` and stay consistent with your internal links and sitemap.
- `trailingSlash: false` makes `/about/` redirect to `/about`. Two URLs for one page splits signals.
- HTML must not be cached long: a stale HTML file keeps pointing at deleted asset hashes. Only fingerprint-named assets get `immutable`.
- Cache headers for assets are the cheapest speed win there is.

## Soft 404s (the Firebase trap)

A single-page app with a rewrite rule sends every unknown path to `index.html` with status 200.
Google indexes those as real pages. Fix by serving a real `404.html` (Firebase does this
automatically for paths that do not match a file or rewrite) and avoiding a catch-all rewrite for
routes that should not exist.

Check: `curl -sI https://site/definitely-not-a-page` should return `404`, not `200`.

## i18n

Two clean shapes on Firebase:

- Static folders: `/ar/...` built as its own directory. Simple, crawlable, no rewrites.
- Rewrites per locale: `/ar/**` → `/ar/index.html`. Fine, but then every Arabic page needs its own real URL, not a client-side route.

Never serve Arabic and English from one URL with a client-side toggle. Google indexes one version
of a URL; the other language disappears.

## Deploy and verify

```bash
firebase deploy --only hosting
curl -sI https://site/ | head -20
curl -s https://site/sitemap.xml | grep -c '<loc>'
curl -s https://site/robots.txt
```

After deploy: confirm the new title is in the live HTML (`curl -s URL | grep -o '<title>[^<]*'`),
not only in the local build. A deploy that "succeeded" can still serve the old file from cache.

## Preview channels

Preview URLs are `noindex` by design. Do not use them to test whether a page can rank; test on the
live domain.
