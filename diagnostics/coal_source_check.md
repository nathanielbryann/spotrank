# Coal source check · 2026-12-02 21:26 UTC

## 1. Yahoo Finance from the runner
- MTFV25.NYM: no rows
- MTFX25.NYM: no rows
- MTFZ25.NYM: no rows
- MTFF26.NYM: no rows
- MTFG26.NYM: no rows
- MTFH26.NYM: no rows
- MTFJ26.NYM: no rows
- MTFK26.NYM: no rows
- MTFM26.NYM: no rows
- MTFN26.NYM: no rows
- MTFQ26.NYM: no rows
- MTFU26.NYM: no rows
- MTFV26.NYM: no rows
- MTFX26.NYM: no rows
- MTFZ26.NYM: no rows
- MTFF27.NYM: no rows
- MTFG27.NYM: no rows
- MTFH27.NYM: no rows
- MTF=F: 1273 rows, 2020-12-01 → 2025-12-26, last close 96.00 vol 0; zero-volume days 1033
- MTFF27.NYM period=1mo: 0 rows
- MTFF27.NYM period=max: 0 rows
- MTFF27.NYM download: 0 rows
- MTFF27.NYM info: quoteType None, name None, exchange None
- MTFZ26.NYM period=1mo: 0 rows
- MTFZ26.NYM period=max: 0 rows
- MTFZ26.NYM download: 0 rows
- MTFZ26.NYM info: quoteType None, name None, exchange None
- MTFG27.NYM period=1mo: 0 rows
- MTFG27.NYM period=max: 0 rows
- MTFG27.NYM download: 0 rows
- MTFG27.NYM info: quoteType None, name None, exchange None
- chart endpoint MTFF27.NYM: HTTP 429, b'Too Many Requests\r\n'

## 2. ECB EUR/USD reference rate
- HTTP 200, 1539 days, latest 2026-12-02 = 1.0856 USD per EUR

## 3. CME settlements page (fallback candidate)
- page: HTTP 403, 398 chars, starts `{"message": "This IP address is blocked due to suspected web scraping activity associated with it on this CMEgroup.com p`
- productId in page: not found
- settlements JSON (product 7445): HTTP 403, `b'{"message": "This IP address is blocked due to suspected web scraping activity associated with it on this CMEgroup.com page. Use of scripts, software, spiders, '`
- settlements JSON (product 7426): HTTP 403, `b'{"message": "This IP address is blocked due to suspected web scraping activity associated with it on this CMEgroup.com page. Use of scripts, software, spiders, '`

## 4. M+1 settlement in EUR/t vs your manual coal (data/fuel_prices.csv)
- M+1 (next month): no overlap
- M (current month): no overlap
- M+2: no overlap
- MTF=F (Yahoo's continuous front): 1243 days, mean -0.01, mean |diff| 2.71 €/t
- manual values look converted from USD (4 decimals): e.g. [(datetime.date(2026, 11, 10), 118.1559), (datetime.date(2026, 11, 11), 120.967), (datetime.date(2026, 11, 12), 122.2814)]
