# APAC source check 2026-12-04 16:45 UTC

## Newcastle coal: ICE product pages
- https://www.ice.com/products/251/Newcastle-Coal-Futures/data: HTTP 200, title 'Canola Futures Pricing'
  contract-data: ['https://www.ice.com/marketdata/api/productguide/charting/contract-data?productId=1092&hubId=1051&mode=2']
- https://www.ice.com/products/249/Richards-Bay-Coal-Futures/data: HTTP 404, title 'ICE Futures and Options | Product Guide'
  contract-data: []
- https://www.ice.com/products/Futures-Options/Energy/Coal: HTTP 200, title 'Products - Futures & Options | ICE'
    'Coal' https://www.ice.com/products/Futures-Options/Energy/Coal
    'API2 Rotterdam Coal Futures' https://www.ice.com/products/243/API2-Rotterdam-Coal-Futures
    '' https://www.ice.com/products/243/API2-Rotterdam-Coal-Futures/expiry
    'API4 Richards Bay Coal Futures' https://www.ice.com/products/241/API4-Richards-Bay-Coal-Futures
    '' https://www.ice.com/products/241/API4-Richards-Bay-Coal-Futures/expiry
    'globalCOAL Newcastle Coal Futures' https://www.ice.com/products/1137/globalCOAL-Newcastle-Coal-Futures
    '' https://www.ice.com/products/1137/globalCOAL-Newcastle-Coal-Futures/expiry
    'API2 Rotterdam Coal Average Price Options (Futures Style Margin)' https://www.ice.com/products/71090501/API2-Rotterdam-Coal-Average-Price-Options-Futures-Style-Margin
    '' https://www.ice.com/products/71090501/API2-Rotterdam-Coal-Average-Price-Options-Futures-Style-Margin/expiry
    'API2 Rotterdam Coal Cal 1x Options (Futures Style Margin)' https://www.ice.com/products/64234307/API2-Rotterdam-Coal-Cal-1x-Options-Futures-Style-Margin
    '' https://www.ice.com/products/64234307/API2-Rotterdam-Coal-Cal-1x-Options-Futures-Style-Margin/expiry
    'API2 Rotterdam Coal Options (Futures Style Margin)' https://www.ice.com/products/71090502/API2-Rotterdam-Coal-Options-Futures-Style-Margin
    '' https://www.ice.com/products/71090502/API2-Rotterdam-Coal-Options-Futures-Style-Margin/expiry
    'API2 Rotterdam Coal Qtr 1x Options (Futures Style Margin)' https://www.ice.com/products/64234308/API2-Rotterdam-Coal-Qtr-1x-Options-Futures-Style-Margin
    '' https://www.ice.com/products/64234308/API2-Rotterdam-Coal-Qtr-1x-Options-Futures-Style-Margin/expiry
    'globalCOAL Newcastle Coal Options (Futures Style Margin)' https://www.ice.com/products/71085729/globalCOAL-Newcastle-Coal-Options-Futures-Style-Margin
    '' https://www.ice.com/products/71085729/globalCOAL-Newcastle-Coal-Options-Futures-Style-Margin/expiry
    'globalCOAL Richards Bay Coal Futures' https://www.ice.com/products/63127241/globalCOAL-Richards-Bay-Coal-Futures
    '' https://www.ice.com/products/63127241/globalCOAL-Richards-Bay-Coal-Futures/expiry
    '' https://www.ice.com/products/Futures-Options/Energy/Coal#ai-summary-links
  contract-data: []

## ICE product 1092, hub 1051 (Newcastle-Coal-Futures)
- 7 contracts: Jan27 (last 771.7, vol 30599), Mar27 (last 783.1, vol 30116), May27 (last 790.1, vol 11778), Jul27 (last 790.9, vol 4609), Nov27 (last 764.8, vol 924), Jan28 (last None, vol 13), Mar28 (last None, vol 7)
  Jan27 span 1: 64 bars, first [['Mon Sep 07 00:00:00 2026', 832.7]], last [['Thu Dec 03 00:00:00 2026', 768.2]]
  Jan27 span 2: 258 bars, first [['Fri Dec 05 00:00:00 2025', 657.8]], last [['Thu Dec 03 00:00:00 2026', 768.2]]
  Jan27 span 3: 516 bars, first [['Thu Dec 05 00:00:00 2024', 566.2]], last [['Thu Dec 03 00:00:00 2026', 768.2]]
  Mar27 span 1: 64 bars, first [['Mon Sep 07 00:00:00 2026', 841.4]], last [['Thu Dec 03 00:00:00 2026', 779.6]]
  Mar27 span 2: 258 bars, first [['Fri Dec 05 00:00:00 2025', 659.5]], last [['Thu Dec 03 00:00:00 2026', 779.6]]
  Mar27 span 3: 489 bars, first [['Wed Jan 15 00:00:00 2025', 633.4]], last [['Thu Dec 03 00:00:00 2026', 779.6]]
  May27 span 1: 64 bars, first [['Mon Sep 07 00:00:00 2026', 846.7]], last [['Thu Dec 03 00:00:00 2026', 787.6]]
  May27 span 2: 258 bars, first [['Fri Dec 05 00:00:00 2025', 659.0]], last [['Thu Dec 03 00:00:00 2026', 787.6]]
  May27 span 3: 446 bars, first [['Mon Mar 17 00:00:00 2025', 610.5]], last [['Thu Dec 03 00:00:00 2026', 787.6]]

## World Bank commodity prices (Pink Sheet), monthly
- page HTTP 200; xlsx links: ['https://thedocs.worldbank.org/en/doc/74e8be41ceb20fa0da750cda2f6b9e4e-0050012026/related/CMO-Historical-Data-Annual.xlsx', 'https://thedocs.worldbank.org/en/doc/74e8be41ceb20fa0da750cda2f6b9e4e-0050012026/related/CMO-Historical-Data-Monthly.xlsx']
- https://thedocs.worldbank.org/en/doc/74e8be41ceb20fa0da750cda2f6b9e4e-0050012026/related/CMO-Historical-Data-Monthly.xlsx: HTTP 200, 588632 bytes
- sheets: ['Mismatch Details', 'Monthly Prices', 'Monthly Indices', 'Description', 'Index Weights']
- columns: [(5, 'Coal, Australian'), (6, 'Coal, South African **'), (7, 'Natural gas, US'), (8, 'Natural gas, Europe'), (9, 'Liquefied natural gas, Japan'), (10, 'Natural gas index')]; units row: ['($/mt)', '($/mt)', '($/mmbtu)', '($/mmbtu)', '($/mmbtu)', '(2010=100)']
- months 1960M01 to 2026M11; last 8:
    2026M04  Coal, Australian=130.9, Coal, South African **=94.8, Natural gas, US=2.77, Natural gas, Europe=15.41, Liquefied natural gas, Japan=15.65, Natural gas index=117.4
    2026M05  Coal, Australian=136.9, Coal, South African **=95.6, Natural gas, US=2.93, Natural gas, Europe=16.17, Liquefied natural gas, Japan=12.88, Natural gas index=121.2
    2026M06  Coal, Australian=138.5, Coal, South African **=96.3, Natural gas, US=3.15, Natural gas, Europe=15.17, Liquefied natural gas, Japan=11.79, Natural gas index=118.3
    2026M07  Coal, Australian=131.9, Coal, South African **=96.3, Natural gas, US=2.89, Natural gas, Europe=18.06, Liquefied natural gas, Japan=13.85, Natural gas index=130.3
    2026M08  Coal, Australian=135.2, Coal, South African **=96.8, Natural gas, US=2.77, Natural gas, Europe=21.11, Liquefied natural gas, Japan=15.27, Natural gas index=144.3
    2026M09  Coal, Australian=147.1, Coal, South African **=98.2, Natural gas, US=2.95, Natural gas, Europe=25.42, Liquefied natural gas, Japan=16.26, Natural gas index=167.7
    2026M10  Coal, Australian=152.3, Coal, South African **=100, Natural gas, US=2.96, Natural gas, Europe=28.5, Liquefied natural gas, Japan=16.2, Natural gas index=182.4
    2026M11  Coal, Australian=146.4, Coal, South African **=100.8, Natural gas, US=2.94, Natural gas, Europe=28.37, Liquefied natural gas, Japan=16.66, Natural gas index=181.9
