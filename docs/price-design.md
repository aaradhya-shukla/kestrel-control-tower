# Competitor price scraper: design (not built)

**Status: designed, not built.** It is the first add-back (D-22), and the ask screen answers the
price question (Q6) with "not built yet". Nothing here runs. The figures come from my planning
analysis of the `bazaarpulse_site/` pages in the pack. They are **to re-verify when built**: a
parser test or a real-data check should pin each one before anything is shown to the client.

## Assumption

"Competitor price" means the **shelf prices competing retailers show for Kestrel's own SKUs**,
compared with Kestrel's price for the same SKU, by city and category. It does not mean other
distributors' wholesale prices, which the site does not show.

"Lowest observed" means the lowest of **today's in-stock shelf prices**, not the lowest price ever
seen (open question 11).

## What the site looks like (to re-verify when built)

**Four price formats, one per city.** Each city needs its own parser:

| City | How the price is written |
|---|---|
| Bengaluru | a data attribute in paise |
| Delhi | text, `Rs.` |
| Mumbai | a `₹` span |
| Chennai | bold text, `INR` |

**The pager trap.** `?p=N` returns page 1 again in Bengaluru and Chennai, so a naive walk loops
on the first page and looks complete. The real pages are `index_pN.html` (the site's
`PAGINATION.txt` says so). The scraper follows those files and stops when a page brings no new
listing IDs.

**Duplicates and gaps.**
- 8 listings appear on two listing pages. They are de-duplicated by listing ID.
- 3 listings (387, 458, 777) have no detail page. They keep their card price and are marked as
  having no history.

**Politeness.** `robots.txt` disallows `/internal/` and `/admin/` and asks for a 1 s crawl delay.
The scraper obeys both. The internal margin sheet under `/internal/` is **never fetched**: it is
off limits, and a competitor's margins are not what the client asked for.

**Scope of the crawl.** The 66 listing pages (about 1 minute at 1 s a page) carry today's prices
and are enough for the gap view. The 1,134 detail pages (about 20 minutes) only add price
history, which is out of scope (D-29), so they are not fetched by default.

## Matching listings to Kestrel SKUs (to re-verify when built)

Names are normalised before matching:
- remove noise words: `Combo`, `Pack of`, `(New)`, `Best Before`, `Family Pack`;
- expand abbreviations: `Sel.` → Select, `Inst.` → Instant, `Frzn` → Frozen;
- map the brand spelling `AmritValley` → `Amrit Valley`.

With these rules **all 1,137 listings match** a Kestrel SKU, and every listing's MRP agrees with
Kestrel's MRP for that SKU. The MRP agreement is the check that a match is right, and a match
whose MRP disagrees would be rejected, not shown.

## What the data says (to re-verify when built)

- **The card price disagrees with its own history** (the detail page's latest price) on 94% of
  listings. The card price is what a shopper sees, so it is the one used, and the disagreement
  goes on the data-quality panel.
- **194 listings are priced above MRP**, 168 of them in stock. They are flagged, not dropped:
  selling above MRP is a finding in itself.
- **Coverage:** 316 of Kestrel's 341 SKUs are listed somewhere. 12 of the top 20 SKUs by value
  are listed in Mumbai, 10 of them in stock.

## Design

1. **Scrape** each city's listing pages into `raw.listings` (city, listing ID, name as shown,
   price in paise, MRP, in-stock, page, fetched at), one row per listing. Re-runs upsert by
   (city, listing ID). An ingest run log row per run, as for freight.
2. **Match** in the clean layer with the rules above. Every listing either matches with an MRP
   agreement or lands in an "unmatched" list on the data-quality panel.
3. **Mart** `price_gap` by city and category: Kestrel price vs competitor shelf price per SKU,
   median gap, SKUs listed, in stock and above MRP. Governed like the other metrics: a registry
   entry and one SQL template, so the ask screen can answer Q6.
4. **Tests:** one parser test per price format (paise attribute, `Rs.`, `₹`, `INR`) on a saved
   page, a pager test that `?p=2` is not trusted, a matching test for each normalisation rule,
   and real-data checks that pin the figures above once they are re-verified.

Not planned: price history (detail pages), scheduled scraping, or alerts on price moves.
