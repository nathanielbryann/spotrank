# APAC source check 2026-12-20 18:07 UTC
$ python scripts/checks/jp_tariff_probe.py https://www.tepco.co.jp/ep/notice/pressrelease/2026/pdf/26x3202.pdf 28000 https://www.tepco.co.jp/ep/corporate/adjust2/pdf/202612tanka.pdf 20000 https://www.tepco.co.jp/ep/corporate/adjust2/pdf/202604tanka.pdf 3000 https://www.tepco.co.jp/ep/corporate/adjust/backnumber/index-j.html 5000 https://www.tepco.co.jp/ep/corporate/adjust2/new/index-j.html 3000
```

######## https://www.tepco.co.jp/ep/notice/pressrelease/2026/pdf/26x3202.pdf
FAILED HTTPError HTTP Error 403: Forbidden

######## https://www.tepco.co.jp/ep/corporate/adjust2/pdf/202612tanka.pdf
FAILED HTTPError HTTP Error 403: Forbidden

######## https://www.tepco.co.jp/ep/corporate/adjust2/pdf/202604tanka.pdf
FAILED HTTPError HTTP Error 403: Forbidden

######## https://www.tepco.co.jp/ep/corporate/adjust/backnumber/index-j.html
FAILED HTTPError HTTP Error 403: Forbidden

######## https://www.tepco.co.jp/ep/corporate/adjust2/new/index-j.html
FAILED HTTPError HTTP Error 403: Forbidden

```
exit code 0
