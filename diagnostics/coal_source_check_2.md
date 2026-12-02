# Coal source check, ICE and EEX · 2026-12-02 21:29 UTC

## A. ICE product page in headless Chrome (API2 Rotterdam Coal Futures, ATW)
- page: HTTP 200, title `API2 Rotterdam Coal Futures Pricing`
- visible text starts: `ICE | NYSE | LOGIN | WEBICE | Solutions | Resources | Insights | About Us | Return to Product List | Product Spec | Data | Expiry Details | Margin Rates | Additional Information | Reports | Trading | Energy | Coal |  | ICE Futures Europe |  | API2 Rotterdam Coal Futures | CONTRACT	LAST	TIME(GMT)	% CHANGE	VOLUME |  DEC26	140.250	12/2/2026 | 2:14 P`
- data requests captured: 20
  - 200 application/json https://www.ice.com/marketdata/api/productguide/charting/contract-data?productId=517&hubId=681&mode=2 · `[ {
  "marketId" : 6265637,
  "marketStrip" : "Dec26",
  "endDate" : 1798693200000,
  "lastPrice" : 140.25,
  "volume" : 55,
  "lastTime" : "12/02/2026 02:14 PM GMT",
  "change" : 1.8148820326678765
}`
  - 200 application/json https://www.ice.com/marketdata/api/productguide/charting/data/current-day?mode=2&marketId=6265637 · `{
  "marketId" : 6265637,
  "bars" : [ [ "Wed Dec 02 10:10:00 2026", 138.5 ], [ "Wed Dec 02 10:20:00 2026", 138.7 ], [ "Wed Dec 02 10:30:00 2026", 138.65 ], [ "Wed Dec 02 13:00:00 2026", 139.0 ], [ "W`
  - 200 application/json https://cdn.cookielaw.org/consent/7dbefd05-1227-4bff-ae65-9abec4b96b09/7dbefd05-1227-4bff-ae65-9abec4b96b09.json · `{"CookieSPAEnabled":false,"CookieSameSiteNoneEnabled":false,"CookieV2CSPEnabled":false,"MultiVariantTestingEnabled":false,"UseV2":true,"MobileSDK":false,"SkipGeolocation":true,"ScriptType":"PRODUCTION`
  - 200 application/json https://cdn.cookielaw.org/consent/7dbefd05-1227-4bff-ae65-9abec4b96b09/018e1539-b04a-7d95-bd93-2bba1a1eb760/en.json · `{"DomainData":{"pclifeSpanYr":"Year","pclifeSpanYrs":"Years","pclifeSpanSecs":"A few seconds","pclifeSpanWk":"Week","pclifeSpanWks":"Weeks","pccontinueWithoutAcceptText":"Continue without Accepting","`
  - 200 application/json https://cdn.cookielaw.org/scripttemplates/6.21.0/assets/otFlat.json · `
            {
                "name": "otFlat",
                "html": "PGRpdiBpZD0ib25ldHJ1c3QtYmFubmVyLXNkayIgY2xhc3M9Im90RmxhdCI+PGRpdiByb2xlPSJhbGVydGRpYWxvZyIgYXJpYS1kZXNjcmliZWRieT0ib25ldHJ1c3`
  - 200 application/json https://cdn.cookielaw.org/scripttemplates/6.21.0/assets/v2/otPcPanel.json · `
        {
            "name": "otPcPanel",
            "html": "PGRpdiBpZD0ib25ldHJ1c3QtcGMtc2RrIiBjbGFzcz0ib3RQY1BhbmVsIG90LWhpZGUgb3QtZmFkZS1pbiIgcm9sZT0iYWxlcnRkaWFsb2ciIGFyaWEtbW9kYWw9InRydWUiPjw`
  - 200 text/css https://cdn.cookielaw.org/scripttemplates/6.21.0/assets/otCommonStyles.css · `#onetrust-banner-sdk{-ms-text-size-adjust:100%;-webkit-text-size-adjust:100%}#onetrust-banner-sdk .onetrust-vendors-list-handler{cursor:pointer;color:#1f96db;font-size:inherit;font-weight:bold;text-de`
  - 200 application/json https://ice-privacy.my.onetrust.com/request/v1/consentreceipts · `{"receipt":"eyJraWQiOiJ6c3VyMWxObkNrdzU5OEN5bU4vM0M0WjgxSmZCbnlvdGZtWDBrNG1qQ0FJK1Q4Tzl5WkN4T0VmU3ozWDE5YU12dmszQTdldWpBelF5M0NFNzJwbDBydz09IiwiYWxnIjoiSFM1MTIifQ.eyJtb2MiOiJDT09LSUUiLCJzdWIiOiJDb29ra`
  - 200  https://www.google.com/ccm/collect?rcb=18&frm=0&apvc=1&auid=975465572.1796247002&dt=API2%20Rotterdam%20Coal%20Futures%20Pricing&tid=AW-1070529556&en=page_view&dl=https%3A%2F%2Fwww.ice.com%2Fproducts%2 · ``
  - 200  https://www.google.com/rmkt/collect/961252303/?random=1796247002426&cv=11&fst=1796247002426&fmt=8&bg=ffffff&guid=ON&async=1&en=gtag.config&gtm=45be6c10v9118094458za208zd9118094458xecxf1&gcd=13n3n3l3l5 · ``
  - 200  https://www.google.com/rmkt/collect/1070529556/?random=1796247002396&cv=11&fst=1796247002396&fmt=8&bg=ffffff&guid=ON&async=1&en=gtag.config&gtm=45be6c10v9118094458za208zd9118094458xecxf1&gcd=13n3n3l3l · ``
  - 204  https://ad.doubleclick.net/ccm/s/collect?auid=975465572.1796247002&gtm=45be6c10v9118094458za208zd9118094458xecxf1&fmt=8 · ``
  - 200 application/json; charset https://api.company-target.com/api/v3/ip.json?referrer=&page=https%3A%2F%2Fwww.ice.com%2Fproducts%2F243%2FAPI2-Rotterdam-Coal-Futures%2Fdata%3FmarketId%3D6265637&page_title=API2%20Rotterdam%20Coal%20F · `{"access_type":"identified_non_business","audience":"SMB","audience_segment":"","digital_domain":null,"information_level":"Basic","isp":false,"region_name":"Iowa","registry_area_code":null,"registry_c`
  - 200 text/html https://tag-logger.demandbase.com/bg9s?x-amz-cf-id=yaM778R9IhUSNrmqRwW3Z1X9P2Im5v4_omlPDE7KRV4X6fGU_8WF5A==&api-version=v3 · ``
  - 204 text/plain https://analytics.google.com/g/collect?v=2&tid=G-7G9V8DMW5D&gtm=45je6c10v899888688z8831420595za20gzb831420595zd831420595xf1&_p=1796246999137&_gaz=1&gcs=G111&gcd=13n3n3l3l5l1&npa=0&dma=0&_eu=AAAAACAC&c · ``
  - 204 text/plain https://analytics.google.com/g/collect?v=2&tid=G-YD3BL4P73W&gtm=45je6c10v899888796z8831420595za20gzb831420595zd831420595xf1&_p=1796246999137&_gaz=1&gcs=G111&gcd=13n3n3l3l5l1&npa=0&dma=0&_eu=AAAAAGAC&c · ``
  - 307  https://pippio.com/api/sync?pid=5324&it=1&iv=a1061782172d2cd9a9f32ae4f63821aa48a0fbb93067252345f7bd97c2f90792791426b5417dce21&_=2 · `<Response.body: Response body is unavailable for redirect responses>`
  - 204  https://px.ads.linkedin.com/wa/?medium=fetch&fmt=g · ``
  - 200 application/json https://insight.adsrvr.org/track/realtimeconversion · `{"Message":null,"EventResponses":[]}`
  - 204 text/plain https://analytics.google.com/g/collect?v=2&tid=G-7G9V8DMW5D&gtm=45je6c10v899888688za20ozb831420595zd831420595xf1&_p=1796246999137&gcs=G111&gcd=13n3n3l3l5l1&npa=0&dma=0&_eu=AAAAACQC&cid=1766928755.1796 · ``

## B. ICE endpoints with plain HTTP (no browser)
- HTTP 200 https://www.ice.com/marketdata/api/productguide/charting/contract-data?productId=517&hubId=681&mode=2 · `[ {
  "marketId" : 6265637,
  "marketStrip" : "Dec26",
  "endDate" : 1798693200000,
  "lastPrice" : 140.25,
  "volume" : 55,
  "lastTime" : "12/02/2026 02:14 PM GMT",
  "change" : 1.8148820326678765
}, {
  "marketId" : 6890759,
  "marketStr`
- HTTP 200 https://www.ice.com/marketdata/api/productguide/charting/data/current-day?mode=2&marketId=6265637 · `{
  "marketId" : 6265637,
  "bars" : [ [ "Wed Dec 02 10:10:00 2026", 138.5 ], [ "Wed Dec 02 10:20:00 2026", 138.7 ], [ "Wed Dec 02 10:30:00 2026", 138.65 ], [ "Wed Dec 02 13:00:00 2026", 139.0 ], [ "Wed Dec 02 13:10:00 2026", 139.45 ], [ "W`
- HTTP 404 https://www.ice.com/api/productguide/charting/contract-data?productId=243&hubId=403 · `<!DOCTYPE html><html lang="en" data-is-cms-page="true" class="scroll-smooth"><head><meta charset="utf-8"/><meta name="viewport" content="width=device-width, initial-scale=1, minimum-scale=1"/><meta http-equiv="X-UA-Compatible" content="IE=e`
- HTTP 200 https://www.ice.com/marketdata/api/productguide/charting/contract-data?productId=243&hubId=403 · `[ ]`
- HTTP 404 https://www.ice.com/api/productguide/charting/data/historical?marketId=6265637&historicalSpan=2 · `b'<!DOCTYPE html><html lang="en" data-is-cms-page="true" class="scroll-smooth"><head><meta charset="utf-8"/><meta name="viewport" content="width=device-width, initial-scale=1, minimum-scale=1"/><meta http-equiv="X-UA-Compatible" content="IE=e'`
- HTTP 200 https://www.ice.com/marketdata/api/productguide/charting/data/historical?marketId=6265637&historicalSpan=2 · `b'{\n  "marketId" : 6265637,\n  "bars" : [ [ "Wed Dec 03 00:00:00 2025", 102.4 ], [ "Thu Dec 04 00:00:00 2025", 101.05 ], [ "Fri Dec 05 00:00:00 2025", 101.25 ], [ "Mon Dec 08 00:00:00 2025", 101.65 ], [ "Tue Dec 09 00:00:00 2025", 101.05 ], [ '`
- HTTP 404 https://www.ice.com/api/productguide/charting/data/historical?marketId=6890759&historicalSpan=2 · `b'<!DOCTYPE html><html lang="en" data-is-cms-page="true" class="scroll-smooth"><head><meta charset="utf-8"/><meta name="viewport" content="width=device-width, initial-scale=1, minimum-scale=1"/><meta http-equiv="X-UA-Compatible" content="IE=e'`
- HTTP 200 https://www.ice.com/marketdata/api/productguide/charting/data/historical?marketId=6890759&historicalSpan=2 · `b'{\n  "marketId" : 6890759,\n  "bars" : [ [ "Wed Dec 03 00:00:00 2025", 102.95 ], [ "Thu Dec 04 00:00:00 2025", 101.65 ], [ "Fri Dec 05 00:00:00 2025", 101.65 ], [ "Mon Dec 08 00:00:00 2025", 102.1 ], [ "Tue Dec 09 00:00:00 2025", 101.5 ], [ "'`
- HTTP 404 https://www.ice.com/api/productguide/charting/data/historical?marketId=6890760&historicalSpan=2 · `b'<!DOCTYPE html><html lang="en" data-is-cms-page="true" class="scroll-smooth"><head><meta charset="utf-8"/><meta name="viewport" content="width=device-width, initial-scale=1, minimum-scale=1"/><meta http-equiv="X-UA-Compatible" content="IE=e'`
- HTTP 200 https://www.ice.com/marketdata/api/productguide/charting/data/historical?marketId=6890760&historicalSpan=2 · `b'{\n  "marketId" : 6890760,\n  "bars" : [ [ "Wed Dec 03 00:00:00 2025", 103.2 ], [ "Thu Dec 04 00:00:00 2025", 101.8 ], [ "Fri Dec 05 00:00:00 2025", 101.85 ], [ "Mon Dec 08 00:00:00 2025", 102.25 ], [ "Tue Dec 09 00:00:00 2025", 101.75 ], [ "'`

## C. EEX market-data API: is there any coal?
- 8320 products; commodities: {'POWER': 4086, 'FREIGHT': 1302, 'NATGAS': 2711, 'ENVIRONMENTALS': 114, 'HYDROGEN': 1, 'AGRICULTURALS': 70, 'GO': 36}
- rows mentioning coal / API2 / Rotterdam / ARA: 0
