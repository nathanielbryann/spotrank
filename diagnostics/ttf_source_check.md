# TTF source check · 2026-12-02 20:24 UTC

## 1. EEX spot page in headless Chrome
- clicked cookie button 'Accept all'
- frames on the page: ['https://www.eex.com/en/market-data/market-data-hub']
- data-like responses captured: 19
  - 200 GET script application/javascript · https://eds.eex-group.com/widgets/pub/lib/v1/jquery/jquery-3.6.4.min.js · 89795 chars
  - 200 GET fetch text/html · https://eds.eex-group.com/widgets/pub/ee7aff9c-287d-4d4d-a509-ec628bd35ea5/metadata.html · 21687 chars
  - 200 POST fetch text/html; charset=UTF-8 · https://www.eex.com/en/?type=99910 · 2757 chars
  - 200 GET fetch text/html · https://eds.eex-group.com/widgets/pub/lib/v1/templates/customized-solution/marketDataHubTemplate.html · 200000 chars · mentions TTF
  - 200 GET script application/javascript · https://eds.eex-group.com/widgets/pub/lib/v1/bootstrap/jquery.tablednd-0.9.1.js · 28114 chars
  - 200 GET script application/javascript · https://eds.eex-group.com/widgets/pub/lib/v1/highstock/world-highres.topo.json.js · 185070 chars
  - 200 GET script application/javascript · https://eds.eex-group.com/widgets/pub/lib/v1/highstock/eex-norway.geojson.js · 62966 chars
  - 200 GET script application/javascript · https://eds.eex-group.com/widgets/pub/lib/v1/highstock/eex-sweden.geojson.js · 55073 chars
  - 200 GET script application/javascript · https://eds.eex-group.com/widgets/pub/lib/v1/highstock/eex-france.geojson.js · 27765 chars
  - 200 GET script application/javascript · https://eds.eex-group.com/widgets/pub/lib/v1/highstock/eex-greatBritain.geojson.js · 80022 chars
  - 200 GET script application/javascript · https://eds.eex-group.com/widgets/pub/lib/v1/highstock/eex-spain.geojson.js · 23456 chars
  - 200 GET script application/javascript · https://eds.eex-group.com/widgets/pub/lib/v1/highstock/dk-all.topo.json.js · 59857 chars
  - 200 GET script application/javascript · https://eds.eex-group.com/widgets/pub/lib/v1/highstock/jp-all.topo.json.js · 133760 chars
  - 201 POST xhr application/json; charset=utf- · https://api.eex-group.com/pub/customise-widget/filter-data-with-scope?data=W3siY29tbW9kaXR5IjoiQWxsIiwicHJpY2luZyI6IkFsbCIsImFyZWEiOiJBbGwiLCJwcm9kdWN0IjoiQWxsIiwicHJvZHVjdFNwZWNpZmljIjoiQWxsIiwibWF0dXJpdHlUeXBlIjoiQWxsI · 200000 chars · mentions TTF
  - 201 POST xhr application/json; charset=utf- · https://api.eex-group.com/pub/customise-widget/map-with-scope?data=eyJjb21tb2RpdHkiOiJQT1dFUiIsInByaWNpbmciOiJGIiwicHJvZHVjdCI6IkJhc2UiLCJtYXR1cml0eSI6IlllYXIiLCJkZWxpdmVyeSI6IjIwMjcwMSIsInRyYWRlRGF0ZSI6IjIwMjYtMTItMDEiL · 2063 chars
  - 200 GET xhr application/json; charset=utf- · https://api.eex-group.com/pub/market-data/price-ticker/more-details?commodity=POWER&pricing=F&area=DE&product=Base · 678 chars
  - 200 GET xhr application/json; charset=utf- · https://api.eex-group.com/pub/market-data/price-ticker?shortCode=DEBY&area=DE&product=Base&commodity=POWER&pricing=F&maturity=202701 · 379 chars
  - 200 GET xhr application/json; charset=utf- · https://api.eex-group.com/pub/market-data/table-data?shortCode=DEBY&commodity=POWER&pricing=F&area=DE&product=Base&maturity=202701&startDate=2026-11-30&endDate=2026-12-04&maturityType=Year&isRolling=true · 388 chars
  - 200 POST xhr text/html; charset=utf-8 · https://www.eex.com/en/market-data/market-data-hub?tx_uocookie_cookie%5Baction%5D=save&tx_uocookie_cookie%5Bcontroller%5D=Cookie&type=497562&cHash=baaedef412b5726a586afecdd79eae3a · 543 chars

## 2. Replaying the data requests with plain HTTP (no browser)
- plain: 200 text/html 460985 chars · https://eds.eex-group.com/widgets/pub/lib/v1/templates/customized-solution/marketDataHubTemplate.html
  - starts: `<!DOCTYPE HTML PUBLIC "-//W3C//DTD HTML 4.01//EN" "http://www.w3.org/TR/html4/strict.dtd"> <meta http-equiv='content-type' content='text/html; charset=UTF-8'>  `
- with EEX Origin/Referer: 200 text/html 460985 chars · https://eds.eex-group.com/widgets/pub/lib/v1/templates/customized-solution/marketDataHubTemplate.html
  - starts: `<!DOCTYPE HTML PUBLIC "-//W3C//DTD HTML 4.01//EN" "http://www.w3.org/TR/html4/strict.dtd"> <meta http-equiv='content-type' content='text/html; charset=UTF-8'>  `
- plain: 403 text/plain 101 chars · https://api.eex-group.com/pub/market-data/price-ticker/more-details?commodity=POWER&pricing=F&area=DE&product=Base
  - starts: `403 Forbidden: Access denied. User does not possess the required permissions to access this resource.`
- with EEX Origin/Referer: 200 application/json; charset=utf- 678 chars · https://api.eex-group.com/pub/market-data/price-ticker/more-details?commodity=POWER&pricing=F&area=DE&product=Base
  - starts: `{"details":"<p>To know more about EEX Power Futures, visit <a href='https://www.eex.com/en/markets/power/power-futures' target='_blank'>this page</a>.<br>EEX Tr`
- plain: 403 text/plain 101 chars · https://api.eex-group.com/pub/market-data/price-ticker?shortCode=DEBY&area=DE&product=Base&commodity=POWER&pricing=F&maturity=202701
  - starts: `403 Forbidden: Access denied. User does not possess the required permissions to access this resource.`
- with EEX Origin/Referer: 200 application/json; charset=utf- 379 chars · https://api.eex-group.com/pub/market-data/price-ticker?shortCode=DEBY&area=DE&product=Base&commodity=POWER&pricing=F&maturity=202701
  - starts: `{"header":["lastUpdatedAt","settlPx","currency","shortCode","longName","diffSettlPx","noPreviousValueFound","totVolTrdd","uOM"],"data":[["2026-12-02T20:20:00.00`
- plain: 403 text/plain 101 chars · https://api.eex-group.com/pub/market-data/table-data?shortCode=DEBY&commodity=POWER&pricing=F&area=DE&product=Base&maturity=202701&startDate=2026-11-30&endDate=
  - starts: `403 Forbidden: Access denied. User does not possess the required permissions to access this resource.`
- with EEX Origin/Referer: 200 application/json; charset=utf- 388 chars · https://api.eex-group.com/pub/market-data/table-data?shortCode=DEBY&commodity=POWER&pricing=F&area=DE&product=Base&maturity=202701&startDate=2026-11-30&endDate=
  - starts: `{"header":["shortCode","maturityDate","tradeDate","totVolTrdd","grossOpenInt","grossOpenIntSz","netOpenInt","netOpenIntSz","settlPx"],"data":[["DEBY",202701,"20`

## 3. EEX NGP TTF CSV files (public downloads)
- NGP TTF 60 days: 200 text/csv 3901 chars
```
﻿Index name;Delivery date;Index Value (€/MWh);Index Volume (MWh);Number of trades;
TTF Neutral Gas Price 2026-12-01;2026-12-01;85.393;3915665;3503
TTF Neutral Gas Price 2026-11-30;2026-11-30;86.338;421935;596
TTF Neutral Gas Price 2026-11-29;2026-11-29;83.861;3430911;3070
TTF Neutral Gas Price 2026-11-28;2026-11-28;83.853;3470246;3131
TTF Neutral Gas Price 2026-11-27;2026-11-27;88.699;4121020;3700
TTF Neutral Gas Price 2026-11-26;2026-11-26;88.618;4446082;3937
TTF Neutral Gas Price 2026-11-25;2026-11-25;91.62;3944900;3546
...
TTF Neutral Gas Price 2026-10-06;2026-10-06;74.097;4650929;3735
TTF Neutral Gas Price 2026-10-05;2026-10-05;75.039;313639;410
TTF Neutral Gas Price 2026-10-04;2026-10-04;74.019;4072388;3197
TTF Neutral Gas Price 2026-10-03;2026-10-03;74.037;4140425;3261
```
- NGP TTF 15 min: 200 text/csv 283 chars
```
﻿Gasday;IndexValue (€/MWh);IndexVolume (MWh);Status;Timestamp Let
01/12/2026;85.393;3915665;Final NGP;02/12/2026 21:15
02/12/2026;84.544;3500802;Temporary NGP;02/12/2026 21:15
03/12/2026;86.486;4102200;Temporary NGP;02/12/2026 21:15
04/12/2026;0.000;0;Temporary NGP;02/12/2026 21:15
...
01/12/2026;85.393;3915665;Final NGP;02/12/2026 21:15
02/12/2026;84.544;3500802;Temporary NGP;02/12/2026 21:15
03/12/2026;86.486;4102200;Temporary NGP;02/12/2026 21:15
04/12/2026;0.000;0;Temporary NGP;02/12/2026 21:15
```

## 4. Yahoo Finance TTF=F
- chart endpoint (query1): 429 19 chars
  - could not parse: Expecting value: line 1 column 1 (char 0)
- chart endpoint (query2): 429 19 chars
  - could not parse: Expecting value: line 1 column 1 (char 0)
- yfinance: 22 rows
```
                               Close
Date                                
2026-11-20 00:00:00-05:00  88.450996
2026-11-23 00:00:00-05:00  89.736000
2026-11-24 00:00:00-05:00  91.668999
2026-11-25 00:00:00-05:00  87.303001
2026-11-27 00:00:00-05:00  83.195999
2026-11-30 00:00:00-05:00  85.831001
2026-12-01 00:00:00-05:00  83.737000
2026-12-02 00:00:00-05:00  87.440002
```
