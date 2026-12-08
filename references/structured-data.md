# Structured data

JSON-LD in a `<script type="application/ld+json">` block. One block per entity, or one block with
`@graph`. It must be valid JSON: a broken block is ignored silently.

## What Google actually does with it

| Type | What it can earn | Honest caveat |
|---|---|---|
| Product + Offer | price, availability, review stars in results | needs `offers` with price and availability (or reviews). A supplier who quotes instead of pricing will not get a product snippet |
| Organization | knowledge panel signals, logo, sameAs links | needs `name`, `url`, `logo`, and `sameAs` to be useful |
| BreadcrumbList | the breadcrumb line in the result instead of the URL | needs 2+ items with `position`, `name`, `item` |
| FAQPage | used to earn FAQ rich results | Google restricted FAQ rich results in 2023 to authoritative government and health sites. Markup still helps understanding; do not promise the box |
| VideoObject | video thumbnail in results | needs `contentUrl`, `thumbnailUrl`, `uploadDate`, `duration` |
| LocalBusiness | local result signals | needs a real address and phone, consistent with the site |
| Article / BlogPosting | article treatment | `datePublished`, `dateModified`, `author` with a real person |

HowTo rich results were deprecated in 2023. Do not add HowTo markup expecting a result.

## Organization

```json
{
  "@context": "https://schema.org",
  "@type": "Organization",
  "name": "ZINTRA",
  "url": "https://z-intra.com/",
  "logo": "https://z-intra.com/images/logo.png",
  "description": "Supplier of dermatology and physiotherapy devices in Egypt.",
  "address": {"@type": "PostalAddress", "addressCountry": "EG", "addressLocality": "Cairo"},
  "contactPoint": {"@type": "ContactPoint", "telephone": "+20...", "contactType": "sales", "areaServed": "EG"},
  "sameAs": ["https://www.linkedin.com/company/...", "https://www.facebook.com/..."]
}
```

Only list `sameAs` URLs the business owns. A personal profile is not the company's profile.

## Product without a published price

Quote-only products are common for medical devices. Two honest options:

1. Product with `offers` omitted: helps entity understanding, no product rich result.
2. Product with `offers` carrying `priceSpecification` only if a price range is genuinely published.

Never invent a price, an availability, a rating or a review to unlock a snippet. That is a manual
action waiting to happen.

```json
{
  "@context": "https://schema.org",
  "@type": "Product",
  "name": "CN-308C Professional Stationary 308nm Phototherapy System",
  "image": ["https://z-intra.com/images/products/cn-308c-1.webp"],
  "description": "Stationary 308nm UVB phototherapy system with a large-area targeted handle for vitiligo and psoriasis.",
  "brand": {"@type": "Brand", "name": "ZINTRA"},
  "sku": "CN-308C",
  "category": "Dermatology phototherapy",
  "url": "https://z-intra.com/products/cn-308c"
}
```

## BreadcrumbList

```json
{
  "@context": "https://schema.org",
  "@type": "BreadcrumbList",
  "itemListElement": [
    {"@type": "ListItem", "position": 1, "name": "Home", "item": "https://example.com/"},
    {"@type": "ListItem", "position": 2, "name": "Products", "item": "https://example.com/products"},
    {"@type": "ListItem", "position": 3, "name": "CN-308C", "item": "https://example.com/products/cn-308c"}
  ]
}
```

## Rules

- The markup must describe what is visibly on the page. Markup that describes something else is spam.
- One `Product` per product page, and it must carry the model number in `name` or `sku`.
- Absolute URLs for `image`, `url`, `item`.
- Keep it in the server HTML, not injected after load. Google reads the rendered page, but the HTML is what gets crawled first.
- Validate before shipping: Rich Results Test and the Schema Markup Validator. Then confirm in Search Console → Enhancements after the next crawl.
- Do not duplicate an entity across blocks with different values; that is a conflict, not redundancy.
