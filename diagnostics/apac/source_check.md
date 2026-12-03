# APAC source check 2026-12-03 18:02 UTC

## NEM unit output: Dispatch SCADA archive and current, sizes
- https://nemweb.com.au/Reports/Archive/Dispatch_SCADA/: 375 zips; first ['/Reports/ARCHIVE/Dispatch_SCADA/PUBLIC_DISPATCHSCADA_20251123.zip']; last ['/Reports/ARCHIVE/Dispatch_SCADA/PUBLIC_DISPATCHSCADA_20261201.zip', '/Reports/ARCHIVE/Dispatch_SCADA/PUBLIC_DISPATCHSCADA_20261202.zip']; sizes of last 3: ['1227652', '1211162', '1228276']
  PUBLIC_DISPATCHSCADA_20261202.zip: 1228276 bytes, 288 members, 1.8s; first member ['PUBLIC_DISPATCHSCADA_202612020005_0000000551668586.zip']
  tables in first member: ['DISPATCH,UNIT_SCADA']
   I,DISPATCH,UNIT_SCADA,1,SETTLEMENTDATE,DUID,SCADAVALUE,LASTCHANGED
   D,DISPATCH,UNIT_SCADA,1,"2026/12/02 00:05:00",BARCSF1,0.10,"2026/12/02 00:00:18"
   D,DISPATCH,UNIT_SCADA,1,"2026/12/02 00:05:00",BUTLERSG,6.40,"2026/12/02 00:00:18"
- https://nemweb.com.au/Reports/Current/Dispatch_SCADA/: 576 zips; first ['/Reports/CURRENT/Dispatch_SCADA/PUBLIC_DISPATCHSCADA_202508211920_0000000477298246.zip']; last ['/Reports/CURRENT/Dispatch_SCADA/PUBLIC_DISPATCHSCADA_202612040400_0000000552052766.zip', '/Reports/CURRENT/Dispatch_SCADA/PUBLIC_DISPATCHSCADA_202612040405_0000000552053403.zip']; sizes of last 3: ['3868', '3889', '3868']
  PUBLIC_DISPATCHSCADA_202612040405_0000000552053403.zip: 3868 bytes, 1 members, 0.8s; first member ['PUBLIC_DISPATCHSCADA_202612040405_0000000552053403.CSV']
  tables in first member: ['DISPATCH,UNIT_SCADA']
   I,DISPATCH,UNIT_SCADA,1,SETTLEMENTDATE,DUID,SCADAVALUE,LASTCHANGED
   D,DISPATCH,UNIT_SCADA,1,"2026/12/04 04:05:00",BARCSF1,0,"2026/12/04 04:00:10"
   D,DISPATCH,UNIT_SCADA,1,"2026/12/04 04:05:00",BUTLERSG,7.30,"2026/12/04 04:00:10"
- https://nemweb.com.au/Reports/Archive/DispatchIS_Reports/: 375 zips; first ['/Reports/ARCHIVE/DispatchIS_Reports/PUBLIC_DISPATCHIS_20251123.zip']; last ['/Reports/ARCHIVE/DispatchIS_Reports/PUBLIC_DISPATCHIS_20261201.zip', '/Reports/ARCHIVE/DispatchIS_Reports/PUBLIC_DISPATCHIS_20261202.zip']; sizes of last 3: ['5851434', '5942336', '6078509']
  PUBLIC_DISPATCHIS_20261202.zip: 6078509 bytes, 288 members, 2.4s; first member ['PUBLIC_DISPATCHIS_202612020005_0000000551668581.zip']
  tables in first member: ['DISPATCH,CASE_SOLUTION', 'DISPATCH,CONSTRAINT', 'DISPATCH,INTERCONNECTION', 'DISPATCH,INTERCONNECTORRES', 'DISPATCH,PRICE', 'DISPATCH,REGIONSUM']
   I,DISPATCH,CASE_SOLUTION,2,SETTLEMENTDATE,RUNNO,INTERVENTION,CASESUBTYPE,SOLUTIONSTATUS,SPDVERSION,NONPHYSICALLOSSES,TOTALOBJECTIVE,TOTALAREAGENVIOLATION,TOTALINTERCONNECTORVIOLATION,TOTALGENERICVIOLATION,TOTALRAMPRATEVIOLATION,TOTALUNITMWCAPACITYVIO
   I,DISPATCH,PRICE,5,SETTLEMENTDATE,RUNNO,REGIONID,DISPATCHINTERVAL,INTERVENTION,RRP,EEP,ROP,APCFLAG,MARKETSUSPENDEDFLAG,LASTCHANGED,RAISE6SECRRP,RAISE6SECROP,RAISE6SECAPCFLAG,RAISE60SECRRP,RAISE60SECROP,RAISE60SECAPCFLAG,RAISE5MINRRP,RAISE5MINROP,RAIS
   D,DISPATCH,CASE_SOLUTION,2,"2026/12/02 00:05:00",1,0,,1,,0,-46550897.8660,0,0,0,0,0.1,,,,,0,0,0,"2026/12/02 00:00:09",1,1,
   D,DISPATCH,PRICE,5,"2026/12/02 00:05:00",1,NSW1,20261201241,0,97.1,0,97.1,0,0,"2026/12/02 00:00:09",0.1,0.1,0,0.09,0.09,0,0.05,0.05,0,4.69,4.69,0,0.01,0.01,0,0.01,0.01,0,0.01,0.01,0,3.99,3.99,0,FIRM,97.1,0.1,0.09,0.05,4.69,0.01,0.01,0.01,3.99,0.04,0.
- https://nemweb.com.au/Reports/Current/Daily_Reports/: 60 zips; first ['/Reports/CURRENT/Daily_Reports/PUBLIC_DAILY_202610040000_20261005040503.zip']; last ['/Reports/CURRENT/Daily_Reports/PUBLIC_DAILY_202612010000_20261202040507.zip', '/Reports/CURRENT/Daily_Reports/PUBLIC_DAILY_202612020000_20261203040507.zip']; sizes of last 3: ['6464083', '6441235', '6493145']
  PUBLIC_DAILY_202612020000_20261203040507.zip: 6493145 bytes, 1 members, 2.3s; first member ['PUBLIC_DAILY_202612020000_20261203040507.CSV']
  tables in first member: ['DISPATCH,CASESOLUTION', 'DISPATCH,REGIONFCASREQUIREMENT', 'DREGION,', 'DUNIT,']
   I,DISPATCH,CASESOLUTION,1,SETTLEMENTDATE,RUNNO,INTERVENTION,CASESUBTYPE,SOLUTIONSTATUS,SPDVERSION,NONPHYSICALLOSSES,TOTALOBJECTIVE,TOTALAREAGENVIOLATION,TOTALINTERCONNECTORVIOLATION,TOTALGENERICVIOLATION,TOTALRAMPRATEVIOLATION,TOTALUNITMWCAPACITYVIOL
   I,DREGION,,2,SETTLEMENTDATE,RUNNO,REGIONID,INTERVENTION,RRP,EEP,ROP,APCFLAG,MARKETSUSPENDEDFLAG,TOTALDEMAND,DEMANDFORECAST,DISPATCHABLEGENERATION,DISPATCHABLELOAD,NETINTERCHANGE,EXCESSGENERATION,LOWER5MINDISPATCH,LOWER5MINIMPORT,LOWER5MINLOCALDISPATC
   D,DISPATCH,CASESOLUTION,1,"2026/12/02 04:05:00",1,0,,1,,0,-62830011.6470,0,0,0,0,0.177,,,,,0,0,0,"2026/12/02 04:00:02"
   D,DISPATCH,CASESOLUTION,1,"2026/12/02 04:10:00",1,0,,1,,0,-44267213.91,0,0,0,0,0.727,,,,,0,0,0,"2026/12/02 04:05:03"
- registration list 'PU and Scheduled Loads': 591 rows; header: ('Participant', 'Station Name', 'Region', 'Dispatch Type', 'Category', 'Classification', 'Fuel Source - Primary', 'Fuel Source - Descriptor', 'Technology Type - Primary', 'Technology Type - Descriptor', 'Units', 'Aggregation', 'DUID', 'Reg Cap generation (MW)', 'Max Cap generation (MW)', 'Max ROC/Min generation', 'Reg Cap consumption (MW)', 'Max Cap consumption (MW)', 'Max ROC/Min consumption', 'Maximum storage capacity ', 'Comments')
   ('South Australian Water Corporation', 'Adelaide Desalination Plant', 'SA1', 'Bidirectional Unit', 'Market', 'Scheduled ', 'Battery Storage', 'Grid', 'Storage', 'Battery and Inverter', '1,2-3', 'Y', 'ADPBA1', 7.76, 6.15, 4, 7, 6, 4, 6, None)
   ('South Australian Water Corporation', 'Adelaide Desalination Plant', 'SA1', 'Generating Unit', 'Market', 'Non-Scheduled', 'Hydro', 'Water', 'Renewable', 'Run of River', '1-2', 'Y', 'ADPMH1', 1.44, 1, '-', None, None, None, None, None)
   ('South Australian Water Corporation', 'Adelaide Desalination Plant', 'SA1', 'Generating Unit', 'Market', 'Semi-Scheduled', 'Solar', 'Solar', 'Renewable', 'Photovoltaic Tracking Flat panel', '1-4, 5-9', 'Y', 'ADPPV1', 24.75, 19, 4, None, None, None, None, None)
  Fuel Source - Primary: [('Fossil', 160), ('Solar', 135), ('Wind', 111), ('Battery Storage', 75), ('Hydro', 70), ('Renewable/ Biomass / Waste', 33), ('-', 3), (None, 1), ('DC-Coupled Battery Storage and Solar', 1), ('Renewable/ Biomass / Waste and Fossil', 1)]
  Fuel Source - Descriptor: [('Solar', 135), ('Wind', 112), ('Grid', 72), ('Water', 70), ('Natural Gas', 66), ('Black Coal', 35), ('Diesel', 18), ('Landfill Methane / Landfill Gas', 18), ('Bagasse', 11), ('Coal Seam Methane', 10), ('Brown Coal', 10), ('Waste Coal Mine Gas', 9), ('Sewerage / Waste Water', 3), ('Ethane', 3), ('Kerosene', 3), ('-', 3), ('Natural Gas / Fuel Oil', 3), ('Solar ', 2), ('Natrual Gas/ Diesel', 2), ('Biogas - sludge', 1), ('Natural Gas / Diesel', 1), ('', 1), ('solar', 1), ('Bagasse and Diesel', 1)]
  Technology Type - Primary: [('Renewable', 317), ('Combustion', 193), ('Storage', 76), ('-', 3), ('', 1)]
  Technology Type - Descriptor: [('Wind - Onshore', 111), ('Photovoltaic Tracking Flat panel', 84), ('Open Cycle Gas turbines (OCGT)', 72), ('Battery and Inverter', 62), ('Hydro - Gravity', 55), ('Steam Sub-Critical', 51), ('Spark Ignition Reciprocating Engine', 24), ('Compression Reciprocating Engine', 21), ('Photovoltaic Flat panel', 19), ('Photovoltaic Tracking Flat Panel', 19), ('Battery', 13), ('Run of River', 12), ('Photovoltaic Flat Panel', 12), ('Combined Cycle Gas Turbine (CCGT)', 10), ('Steam Super Critical', 9), ('Pump Storage', 4), ('OCGT', 4), ('-', 3), ('Photovoltalic Tracking Flat Panel', 1), ('', 1), ('DC-Coupled Battery and Inverter, Photovoltaic Tracking Flat Panel', 1), ('Open Cycle Gas Turbine (OCGT)', 1), ('Steam Super Critical and Compression Reciprocating Engine', 1)]
  Dispatch Type: [('Generating Unit', 512), ('Bidirectional Unit', 73), ('Load', 5)]
  Region: [('NSW1', 157), ('QLD1', 151), ('VIC1', 146), ('SA1', 102), ('TAS1', 34)]
