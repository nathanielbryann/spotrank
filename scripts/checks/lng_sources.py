"""Check: Korea Customs trade statistics (tradedata.go.kr), monthly imports of HS 271111 (natural gas, liquefied),
called the way the site's own page calls it; from a GitHub runner, no session."""
import json
import urllib.parse
import urllib.request

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
for fr, to, extra in (("202501", "202612", ""), ("200001", "200003", ""), ("202601", "202611", "country")):
    q = {"tradeKind": "ETS_MNK_1020000A", "priodKind": "MON", "priodFr": fr, "priodTo": to, "statsBase": "acptDd",
         "ttwgTpcd": "1000", "showPagingLine": "100", "sortColumn": "", "sortOrder": "", "hsSgnGrpCol": "HS6_SGN",
         "hsSgnWhrCol": "HS6_SGN", "hsSgn": "271111"}
    req = urllib.request.Request("https://tradedata.go.kr/cts/hmpg/retrieveTrade.do", data=urllib.parse.urlencode(q).encode(),
                                 headers={"User-Agent": UA, "Referer": "https://tradedata.go.kr/cts/index.do",
                                          "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8", "X-Requested-With": "XMLHttpRequest"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            j = json.loads(r.read().decode("utf-8"))
        items = j.get("items") or []
        print(fr, to, j.get("searchresult"), len(items), [(o.get("priodTitle"), str(o.get("impTtwg")).strip(), str(o.get("impUsdAmt")).strip()) for o in items[-4:]])
    except Exception as e:  # noqa
        print(fr, to, type(e).__name__, str(e)[:150])
