# APAC source check 2026-12-17 21:26 UTC
$ python scripts/checks/lng_sources.py
```
China table (6), Nov 2026, rows: 40
   Unit: CNY 100 Million
   Commodity | QTY Unit | 11 | 1-11 Total | 1-11 Total, 2024 | 1-11 Total Year-On-Year(%)
   Coal and lignite | 10,000 Tons | 4,027.4 | 327.6 | 43,321.7 | 2,806.4 | 43,159.0 | 2,265.3 | 0.4 | 23.9
   Crude petroleum oils | 10,000 Tons | 5,030.6 | 2,878.9 | 45,012.0 | 20,559.0 | 52,171.3 | 19,336.1 | -13.7 | 6.3
   Natural gases | 10,000 Tons | 1,098.3 | 510.9 | 10,990.7 | 3,906.1 | 11,324.8 | 3,611.2 | -3.0 | 8.2
   2. For the scope of  commodities listed in this table, please refer to the Catalog of Key Import Commodities for Customs                 Statistics in the "Statistics" column on China Customs website (www.customs.gov.cn)
files: [('STAGING_world_NewFormat.csv', 13068217)]
header: REF_AREA,TIME_PERIOD,ENERGY_PRODUCT,FLOW_BREAKDOWN,UNIT_MEASURE,OBS_VALUE,ASSESSMENT_CODE

JODI Gas: LNG imports (IMPLNG), last 4 months per country, and first month
  CN: 2009-12 to 2026-08 (161 months); units ['KTONS', 'M3', 'TJ']
      2026-05 [('M3', '6803.0000', '3'), ('KTONS', '4859.0000', '3'), ('TJ', '287637.0000', '3')]
      2026-06 [('M3', '7947.0000', '3'), ('KTONS', '5676.0000', '3'), ('TJ', '336001.0000', '3')]
      2026-07 [('M3', '7696.0000', '3'), ('KTONS', '5497.0000', '3'), ('TJ', '325405.0000', '3')]
      2026-08 [('M3', '7224.0000', '3'), ('KTONS', '5160.0000', '3'), ('TJ', '305455.0000', '3')]
  JP: 2010-01 to 2026-09 (201 months); units ['M3', 'TJ']
      2026-06 [('TJ', '258006.0000', '1'), ('M3', '6329.0000', '1')]
      2026-07 [('M3', '6726.0000', '1'), ('TJ', '274197.0000', '1')]
      2026-08 [('TJ', '272914.0000', '1'), ('M3', '6695.0000', '1')]
      2026-09 [('M3', '6411.0000', '1'), ('TJ', '261357.0000', '1')]
  KR: 2010-01 to 2026-08 (200 months); units ['M3', 'TJ']
      2026-05 [('M3', '4484.0000', '1'), ('TJ', '181791.0000', '1')]
      2026-06 [('TJ', '171020.0000', '1'), ('M3', '4218.0000', '1')]
      2026-07 [('M3', '4775.0000', '1'), ('TJ', '193604.0000', '1')]
      2026-08 [('TJ', '201474.0000', '1'), ('M3', '4969.0000', '1')]
  flows for JP: ['CLOSTLV', 'EXPLNG', 'EXPPIP', 'IMPLNG', 'IMPPIP', 'INDPROD', 'MAINTOT', 'OSOURCES', 'STATDIFF', 'STOCKCH', 'TOTDEMC', 'TOTDEMO', 'TOTEXPSB', 'TOTIMPSB']

```
exit code 0
