# APAC source check 2026-12-11 19:40 UTC
## https://www.dianchacha.cn/home/: TimeoutError Page.goto: Timeout 60000ms exceeded.
Call log:
  - navigating to "https://www.dianchacha.cn/home/", waiting until "networkidle"

## https://www.dianchacha.cn/: HTTP 200
text near 广东: '辽宁省\n\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\n\n吉林省\n\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\n\n黑龙江省\n\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\n\n上海市\n\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\n\n江苏省\n\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\n\n浙江省\n\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\n\n安徽省\n\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\n\n福建省\n\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\n\n江西省\n\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\n\n山东省\n\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\n\n河南省\n\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\n\n湖北省\n\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\n\n湖南省\n\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\n\n广东省\n\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\n\n广西壮族自治区\n\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\n\n海南省\n\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\n\n重庆市\n\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\n\n四川省\n\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\n\n贵州省\n\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\n\n云南省\n\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\n\n西藏自治区\n\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\n\n陕西省\n\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\n\n甘肃省\n\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\n\n青海省\n\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\n\n宁夏回族自治区\n\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\n\n新疆维吾尔自治区\n\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t\t'
- GET 200 https://www.dianchacha.cn/electric/api/v2/visitor/types :: '{"data":"O/mSrLyiQrr/Mnu/J6qIWKEPUKU7K/Ui8OLyEdYscU97cvv62ZBNrdMOCdjMSxQ2vXcDlfjgOARpxzgEc63CtLBDgk0aWg4wljkFIfWqD9r31JEWVynh/h1ON2mxhszlzOlq8SpsdiMrPwml5Q4Ywr4VtaXXDFgOIyHMl0/yswSjcL5cvskHfnB34AWPmq7uC5QLkJnrLlK6D4zhKIl9zRmHkGIyDWpuuBuIsWGSPL/76FapdMXF5QHBuLtUPjQFIzNtCv3nZYS36VO7N7w1hR2fyAP6E/Ua4IR'
- GET 200 https://www.dianchacha.cn/electric/api/v2/visitor/data?dataTypeId=131&timeDimension=YEAR&regionIds= :: '{"data":"j4/TJ9H0VSxY7Ay5uynrsNG9lqEsfKNNiDti8FVxMh+gI6+8nME9uugjnPufVxX9xK0bVR5HjzygVvPdVMrLP5fs2cBEMYnM1NkqG4YQA6SJj/YG+MxhlFucG6xGrwgWjjbvg1DZzu4GPU18a75LGYGrA+LBoaC9TDIYKhOS/0Yrl1lAGpi9SHf815JDi7owvqRBpXHXlgilqXnBpJOlZw1bEREoqVpG92sMBWYfTCGLKTGSoJNXPrOqv393KS/gAGM1HKGQRUZ0+dFyBifUCbYRU4V/YL3C4rZ'
click 广东: TimeoutError Locator.click: Timeout 10000ms exceeded.
Call log:
  - waiting for get_by_text("广东", exact=True).first

robots.txt: HTTP 200 '# robots.txt for dianchacha.cn\n# 允许所有搜索引擎爬虫访问\n\nUser-agent: *\nAllow: /\n\n# 禁止访问的路径\nDisallow: /login\nDisallow: /forgetpassword\nDisallow: /registed\nDisallow: /person\nDisallow: /vip\nDisallow: /chongzhi\nDisallow: /person-pay\nDisallow: /grade\n\n# 允许访问的主要页面\nAllow: /home\nAllow: /data\nAllow: /policy\nAllow: /transaction\nAllow: /article\nAllow /AISecretary\n\n# 网站地图位置\nSitemap: https://www.dianchacha.cn/sitemap.xm'
