# APAC source check 2026-12-17 21:25 UTC
$ python scripts/checks/lng_sources.py
```
China table (6), Nov 2026, rows: 40
   Unit: CNY 100 Million
   Commodity | QTY Unit | 11 | 1-11 Total | 1-11 Total, 2024 | 1-11 Total Year-On-Year(%)
   Coal and lignite | 10,000 Tons | 4,027.4 | 327.6 | 43,321.7 | 2,806.4 | 43,159.0 | 2,265.3 | 0.4 | 23.9
   Crude petroleum oils | 10,000 Tons | 5,030.6 | 2,878.9 | 45,012.0 | 20,559.0 | 52,171.3 | 19,336.1 | -13.7 | 6.3
   Natural gases | 10,000 Tons | 1,098.3 | 510.9 | 10,990.7 | 3,906.1 | 11,324.8 | 3,611.2 | -3.0 | 8.2
   2. For the scope of  commodities listed in this table, please refer to the Catalog of Key Import Commodities for Customs                 Statistics in the "Statistics" column on China Customs website (www.customs.gov.cn)

JODI Gas: LNG imports (IMPLNG), last 4 months per country, and first month
  CN: 2009-12 to 2018-07 (62 months); units ['KT', 'KTONS', 'M3', 'TJ']
      2018-04 [('KTONS', '3390', '3'), ('M3', '4746', '3'), ('TJ', '200660.88', '3')]
      2018-05 [('KTONS', '4150', '3'), ('M3', '5796', '3'), ('TJ', '245646.8', '3')]
      2018-06 [('KT', '3970', '3'), ('KTONS', '3970', '3'), ('M3', '5558', '3'), ('TJ', '234992.24', '3')]
      2018-07 [('KTONS', '4150', '3'), ('M3', '5810', '3'), ('TJ', '245646.8', '3')]
  JP: 2010-01 to 2018-08 (100 months); units ['M3', 'TJ']
      2018-01 [('M3', '11904', '1'), ('TJ', '467746', '1')]
      2018-06 [('M3', '7991', '1'), ('TJ', '313990', '1')]
      2018-07 [('M3', '9817', '1'), ('TJ', '385738', '1')]
      2018-08 [('M3', '10913', '1'), ('TJ', '428806', '1')]
  KR: 2010-01 to 2018-08 (100 months); units ['M3', 'TJ']
      2018-01 [('M3', '5473', '1'), ('TJ', '228318', '1')]
      2018-06 [('M3', '4365', '1'), ('TJ', '182074', '1')]
      2018-07 [('M3', '3706', '1'), ('TJ', '154627', '1')]
      2018-08 [('M3', '3227', '1'), ('TJ', '134598', '1')]
  flows for JP: ['CLOSTLV', 'EXPLNG', 'EXPPIP', 'IMPLNG', 'IMPPIP', 'INDPROD', 'MAINTOT', 'STATDIFF', 'STOCKCH', 'TOTDEMC', 'TOTDEMO', 'TOTEXPSB', 'TOTIMPSB']

```
exit code 0
