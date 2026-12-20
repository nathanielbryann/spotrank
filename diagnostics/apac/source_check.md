# APAC source check 2026-12-20 17:46 UTC
$ python scripts/checks/market_probe.py
```

## China candidates
- https://mevr.com.cn/: 200 63287 B title=MEVR 微源虚境｜新能源电力 AI 平台、政策、数据与合作
  links: ['/', '/_next/static/chunks/57474627748529a5.css', '/_next/static/chunks/f1b4d49aa9e249c5.js', '/consulting/', '/cooperation/', '/en/', '/favicon.ico?favicon.4b55ea17.ico', '/forum/', '/gd', '/logo.svg', '/media/', '/media/orangebook/', '/platform/', '/policies/', '/tools/', '/tools/grid-agent-price', '/tools/grid-transmission-tariff', '/tools/national-energy-data', '/topics/', '/topics/smart-microgrid/', '/topics/virtual-power-plant/', 'https://beian.miit.gov.cn/', 'https://mevr.com.cn/', 'https://mevr.com.cn/en/', 'https://www.beian.gov.cn/img/new/gongan.png', 'https://www.beian.gov.cn/portal/registerSystemInfo?recordcode=51019002008868']
  words: ['代理购电价格', '全国输配电价', '广东现货日报', '广东电力现货']
- https://mevr.com.cn/sx/: FAILED HTTPError HTTP Error 404: Not Found
- https://mevr.com.cn/sd/: FAILED HTTPError HTTP Error 404: Not Found
- https://mevr.com.cn/gs/: FAILED HTTPError HTTP Error 404: Not Found
- https://mevr.com.cn/zj/: FAILED HTTPError HTTP Error 404: Not Found
- https://mevr.com.cn/ah/: FAILED HTTPError HTTP Error 404: Not Found
- https://mevr.com.cn/hb/: FAILED HTTPError HTTP Error 404: Not Found
- https://mevr.com.cn/nm/: FAILED HTTPError HTTP Error 404: Not Found
- https://mevr.com.cn/mx/: FAILED HTTPError HTTP Error 404: Not Found
- https://mevr.com.cn/sc/: FAILED HTTPError HTTP Error 404: Not Found
- https://mevr.com.cn/js/: FAILED HTTPError HTTP Error 404: Not Found
- https://mevr.com.cn/gx/: FAILED HTTPError HTTP Error 404: Not Found
- https://mevr.com.cn/yn/: FAILED HTTPError HTTP Error 404: Not Found
- https://mevr.com.cn/hn/: FAILED HTTPError HTTP Error 404: Not Found
- https://mevr.com.cn/gz/: FAILED HTTPError HTTP Error 404: Not Found

### https://www.iexindia.com/market-data/day-ahead-market/area-prices
title: IEX | Indian Energy Exchange
selects: []
choose failed: TimeoutError Locator.click: Timeout 30000ms exceeded.
Call log:
  - waiting for locator(".MuiSelect-select").nth(1)


### https://www.iexindia.com/market-data/real-time-market/market-snapshot
title: IEX | Indian Energy Exchange
selects: ['15-Min-Block', 'Today']
period options: ['Yesterday', 'Today', 'Tomorrow', 'Last 8 Days', 'Last 31 Days', '-Select Range-']
table 0: 96 rows; head ['Date', 'Hour', 'Session ID', 'Time Block', 'Purchase Bid (MW)', 'Sell Bid (MW)', 'MCV (MW)', 'Final Scheduled Volume (MW)', 'MCP (Rs/MWh) *']
    ['19-12-2026', '1', '1', '00:00-00:15', '7134.30', '7095.50', '3817.70', '3817.70', '4650.79']
    ['00:15-00:30', '6910.10', '8186.80', '3782.60', '3782.60', '3968.78']
    ['2', '00:30-00:45', '6789.70', '7868.00', '3734.60', '3734.60', '3760.26']
table 1: 4 rows; head ['Date', 'Summary', 'Purchase Bid', 'Sell Bid', 'MCV', 'Final Scheduled Volume', 'MCP (Rs/MWh) *']
    ['19-12-2026', 'Total (MWh)', '659860.48', '210742.18', '140488.15', '140488.15', '-']
    ['19-12-2026', 'Max (MW)', '98848.70', '21811.90', '11107.30', '11107.30', '10000.00']
    ['19-12-2026', 'Min (MW)', '6602.80', '1402.70', '1402.70', '1402.70', '1706.38']

### https://www.iexindia.com/market-data/real-time-market/area-prices
title: IEX | Indian Energy Exchange
selects: []
choose failed: TimeoutError Locator.click: Timeout 30000ms exceeded.
Call log:
  - waiting for locator(".MuiSelect-select").nth(1)


### https://www.iexindia.com/market-data/green-day-ahead-market/market-snapshot
title: IEX | Indian Energy Exchange
selects: ['15-Min-Block', 'Today']
period options: ['Yesterday', 'Today', 'Tomorrow', 'Last 8 Days', 'Last 31 Days', '-Select Range-']
table 0: 96 rows; head ['Date', 'Hour', 'Time Block', 'Purchase Bid (MW)', 'Sell Bid (MW)', 'MCV (MW)', 'Final Scheduled Volume (MW)', 'MCP (Rs/MWh)', 'Total (MW)', 'Hydro (MW)', 'Wind (MW)', 'Other RE (MW)', 'DRE (MW)', 'Total (MW)', 'Hydro (MW)', 'Wind (MW)', 'Other RE (MW)', 'DRE (MW)', 'Total (MW)', 'Hydro (MW)', 'Wind (MW)', 'Other-RE (MW)', 'DRE (MW)']
    ['19-12-2026', '1', '00:00 - 00:15', '3668.5', '356.3', '4.5', '77.8', '247.2', '26.8', '356.3', '4.5', '77.8', '247.2', '26.8', '356.3', '4.5', '77.8', '247.2', '26.8', '10000']
    ['00:15 - 00:30', '3558.6', '360.3', '4.5', '79.7', '249.4', '26.7', '346.5', '4.5', '65.9', '249.4', '26.7', '346.5', '4.5', '65.9', '249.4', '26.7', '4970.42']
    ['00:30 - 00:45', '3536.2', '362.3', '4.5', '80.7', '250.4', '26.7', '347.9', '4.5', '66.3', '250.4', '26.7', '347.9', '4.5', '66.3', '250.4', '26.7', '4970.39']
table 1: 4 rows; head ['Date', 'Summary', 'Purchase Bid', 'Sell Bid', 'MCV', 'Final Scheduled Volume', 'MCP (Rs/MWh)', 'Total', 'Hydro', 'Wind', 'Other RE', 'DRE', 'Total', 'Hydro', 'Wind', 'Other RE', 'DRE', 'Total', 'Hydro', 'Wind', 'Other RE', 'DRE']
    ['19-12-2026', 'Total (MWh)', '226538.30', '21094.90', '108.00', '887.05', '18850.93', '1248.93', '18764.12', '108.00', '830.05', '16577.15', '1248.93', '18764.12', '108.00', '830.05', '16577.15', '1248.93', '-']
    ['19-12-2026', 'Max (MW)', '41473.20', '2417.30', '4.50', '81.80', '2267.20', '108.00', '2008.70', '4.50', '81.10', '1869.30', '108.00', '2008.70', '4.50', '81.10', '1869.30', '108.00', '10000.00']
    ['19-12-2026', 'Min (MW)', '3529.20', '260.90', '4.50', '3.80', '190.00', '26.60', '260.90', '4.50', '3.80', '190.00', '26.60', '260.90', '4.50', '3.80', '190.00', '26.60', '2600.23']

```
exit code 0
