# APAC source check 2026-12-03 17:54 UTC

## JKM: ICE JKM LNG (Platts) Future, product 6753280
- page: HTTP 200
- captured 7 requests; contract-data: ['https://www.ice.com/marketdata/api/productguide/charting/contract-data?productId=4172&hubId=7903&mode=2']
  200 https://www.ice.com/marketdata/api/productguide/charting/contract-data?productId=4172&hubId=7903&mode=2
  200 https://www.ice.com/marketdata/api/productguide/charting/data/current-day?mode=2&marketId=6616471
- contract list: 4; first 4: Feb27 id 6616471 last 26.1 settle ; Mar27 id 6637194 last 24.74 settle ; Apr27 id 6660974 last None settle ; May27 id 6681817 last None settle 
  Feb27: 515 bars, first [['Wed Dec 04 00:00:00 2024', 11.589]], last [['Tue Dec 01 00:00:00 2026', 25.883], ['Wed Dec 02 00:00:00 2026', 27.056]]
  Mar27: 515 bars, first [['Wed Dec 04 00:00:00 2024', 11.106]], last [['Tue Dec 01 00:00:00 2026', 24.676], ['Wed Dec 02 00:00:00 2026', 25.779]]

## NEM generation: next-day actual generation, registration list, rooftop PV
- https://nemweb.com.au/Reports/Current/Next_Day_Actual_Gen/: 61 zips; first ['/Reports/CURRENT/Next_Day_Actual_Gen/PUBLIC_NEXT_DAY_ACTUAL_GEN_20261004_0000000541211910.zip']; last ['/Reports/CURRENT/Next_Day_Actual_Gen/PUBLIC_NEXT_DAY_ACTUAL_GEN_20261201_0000000551698843.zip', '/Reports/CURRENT/Next_Day_Actual_Gen/PUBLIC_NEXT_DAY_ACTUAL_GEN_20261202_0000000551880274.zip']
  PUBLIC_NEXT_DAY_ACTUAL_GEN_20261202_0000000551880274.CSV: 53792 bytes zipped, 10070 rows
   I,METER_DATA,GEN_DUID,1,INTERVAL_DATETIME,DUID,MWH_READING,LASTCHANGED
   D,METER_DATA,GEN_DUID,1,"2026/12/02 04:05:00",BARCSF1,0.10,"2026/12/02 04:00:02"
   D,METER_DATA,GEN_DUID,1,"2026/12/02 04:05:00",BUTLERSG,6.40,"2026/12/02 04:00:02"
   D,METER_DATA,GEN_DUID,1,"2026/12/02 04:05:00",BWTR1,-0.457280,"2026/12/02 04:00:02"
  distinct values in column 6: 35
- https://nemweb.com.au/Reports/Archive/Next_Day_Actual_Gen/: 13 zips; first ['/Reports/ARCHIVE/Next_Day_Actual_Gen/NEXT_DAY_ACTUAL_GEN_20251001.zip']; last ['/Reports/ARCHIVE/Next_Day_Actual_Gen/NEXT_DAY_ACTUAL_GEN_20260901.zip', '/Reports/ARCHIVE/Next_Day_Actual_Gen/NEXT_DAY_ACTUAL_GEN_20261001.zip']
- https://nemweb.com.au/Reports/Current/ROOFTOP_PV/ACTUAL/: 1344 zips; first ['/Reports/CURRENT/ROOFTOP_PV/ACTUAL/PUBLIC_ROOFTOP_PV_ACTUAL_MEASUREMENT_20261120040000_0000000549536806.zip']; last ['/Reports/CURRENT/ROOFTOP_PV/ACTUAL/PUBLIC_ROOFTOP_PV_ACTUAL_SATELLITE_20261204030000_0000000552046245.zip', '/Reports/CURRENT/ROOFTOP_PV/ACTUAL/PUBLIC_ROOFTOP_PV_ACTUAL_SATELLITE_20261204033000_0000000552049842.zip']
  PUBLIC_ROOFTOP_PV_ACTUAL_SATELLITE_20261204033000_0000000552049842.csv: 444 bytes zipped, 8 rows
   I,ROOFTOP,ACTUAL,2,INTERVAL_DATETIME,REGIONID,POWER,QI,TYPE,LASTCHANGED
   D,ROOFTOP,ACTUAL,2,"2026/12/04 03:00:00",NSW1,0,0.6,SATELLITE,"2026/12/04 03:20:25"
   D,ROOFTOP,ACTUAL,2,"2026/12/04 03:00:00",QLD1,0,0.6,SATELLITE,"2026/12/04 03:20:25"
   D,ROOFTOP,ACTUAL,2,"2026/12/04 03:00:00",SA1,0,0.6,SATELLITE,"2026/12/04 03:20:25"
  distinct values in column 6: 5
- https://nemweb.com.au/Reports/Archive/ROOFTOP_PV/ACTUAL/: 108 zips; first ['/Reports/ARCHIVE/ROOFTOP_PV/ACTUAL/PUBLIC_ROOFTOP_PV_ACTUAL_MEASUREMENT_20251113.zip']; last ['/Reports/ARCHIVE/ROOFTOP_PV/ACTUAL/PUBLIC_ROOFTOP_PV_ACTUAL_SATELLITE_20261112.zip', '/Reports/ARCHIVE/ROOFTOP_PV/ACTUAL/PUBLIC_ROOFTOP_PV_ACTUAL_SATELLITE_20261119.zip']
- registration list nem-registration-and-exemption-list.xlsx: HTTP 200, application/vnd.openxmlformats-officedocument.spreadsheetml.sheet, 787294 bytes
  sheets: Overview, Registered Participants, Applications Received , Ceasing Registration, Suspended Participants, PU and Scheduled Loads, Exemption - Intermediary, Exemption - small gen or IRS, Exemption - Central Dispatch, Ancillary Services, Wholesale Demand Response Units, Metering Coordinators, Dedicated Connection Asset
- registration list NEM-Registration-and-Exemption-List.xls: HTTP 200, application/vnd.openxmlformats-officedocument.spreadsheetml.sheet, 786356 bytes
  sheets: Overview, Registered Participants, Applications Received , Ceasing Registration, Suspended Participants, PU and Scheduled Loads, Exemption - Intermediary, Exemption - small gen or IRS, Exemption - Central Dispatch, Ancillary Services, Wholesale Demand Response Units, Metering Coordinators, Dedicated Connection Asset
- registration list nem-registration-and-exemption-list.xlsx: HTTP 200, application/vnd.openxmlformats-officedocument.spreadsheetml.sheet, 787294 bytes
  sheets: Overview, Registered Participants, Applications Received , Ceasing Registration, Suspended Participants, PU and Scheduled Loads, Exemption - Intermediary, Exemption - small gen or IRS, Exemption - Central Dispatch, Ancillary Services, Wholesale Demand Response Units, Metering Coordinators, Dedicated Connection Asset

## WEM generation: facility SCADA and facilities
- facility-scada-csv/: 39 entries; first ['FacilityScada-2023-10.csv', 'FacilityScada-2023-11.csv']; last ['FacilityScada-2026-10.csv', 'FacilityScada-2026-11.csv', 'FacilityScada-2026-12.csv']
  sample FacilityScada-2026-12.csv (2107228 bytes, 44930 lines):
   Dispatch Interval,Facility Code,Average MWh,Extracted At
   "03/12/2026 07:55:00","ALBANY_WF1",0.295,"03/12/2026 08:22:38"
   "03/12/2026 07:55:00","ALCOA_WGP",0.287,
   "03/12/2026 07:55:00","ALINTA_PNJ_U1",0.000,
- facilities/: 1 entries; first ['facilities.csv']; last ['facilities.csv']
  sample facilities.csv (13350 bytes, 115 lines):
   Participant Code,Participant Name,Facility Code,Facility Type,Balancing Status,Capacity Credits (MW),Maximum Capacity (MW),Registered From,Extracted At
   "ALCOA","Alcoa of Australia Limited","ALCOA_KW_IL","Non-Dispatchable Load","Non-Active",,,2008-11-01 00:00:00,"2023-09-28 06:30:00"
   "ALCOA","Alcoa of Australia Limited","ALCOA_PNJ_IL","Non-Dispatchable Load","Non-Active",,,2008-11-01 00:00:00,
   "ALCOA","Alcoa of Australia Limited","ALCOA_WGP","Scheduled Generator","Active",16,16,2008-11-01 00:00:00,
- post-facilities/: 1 entries; first ['facilities.csv']; last ['facilities.csv']
  sample facilities.csv (14403 bytes, 179 lines):
   Participant Code,Participant Name,Facility Code,Facility Class,System Size (MW),Remaining capacity from embedded generator (MW),Extracted At
   "ALCOA","Alcoa of Australia Limited","ALCOA_KW_IL","Non-Dispatchable Load",,66,"2026-12-03 06:30:16"
   "ALCOA","Alcoa of Australia Limited","ALCOA_PNJ_IL","Non-Dispatchable Load",,,
   "ALCOA","Alcoa of Australia Limited","ALCOA_WGP","Scheduled Facility",26,,

## NZ generation: Electricity Authority generation output by plant
- Datasets/Wholesale/Generation/: 394 files; folders: ['Datasets/Wholesale/Generation/GenerationFleet', 'Datasets/Wholesale/Generation/Generation_MD']
  Generation_MD: 352 files; first ['Datasets/Wholesale/Generation/Generation_MD']; last ['Datasets/Wholesale/Generation/Generation_MD/202608_Generation_MD.csv', 'Datasets/Wholesale/Generation/Generation_MD/202609_Generation_MD.csv', 'Datasets/Wholesale/Generation/Generation_MD/202610_Generation_MD.csv']
  202610_Generation_MD.csv: 838930 bytes, 3105 lines
   Site_Code,POC_Code,Nwk_Code,Gen_Code,Fuel_Code,Tech_Code,Trading_Date,TP1,TP2,TP3,TP4,TP5,TP6,TP7,TP8,TP9,TP10,TP11,TP12,TP13,TP14,TP15,TP16,TP17,TP18,TP19,TP20,TP21,TP22,TP23,TP24,TP25,TP26,TP27,TP28,TP29,TP30,TP31,TP32,TP33,TP34,TP35,TP36,TP37,TP38,TP39,TP40,TP41,TP42,TP43,TP44,TP45,TP46,TP47,TP48,TP49,TP50
   ARA,ARA2201,MRPL,aratiatia,Hydro,Hydro,2026-10-01,8270,7840,7810,7830,7840,7850,7850,7850,7850,7820,7860,7850,7850,7790,7780,7800,7760,7780,7810,7890,7970,8070,8050,8000,8170,8060,7970,8090,8200,8070,8060,8890,9840,9800,9770,9860,8750,8340,8310,8320,8320,8310,8350,8250,8350,8340,8360,8340,,
   ARA,ARA2201,MRPL,aratiatia,Hydro,Hydro,2026-10-02,8350,8350,8330,8280,8310,8310,8390,8400,8350,8370,8390,8350,8320,8300,7930,7780,7760,7770,7790,7820,7740,7830,7790,7830,7790,7760,7790,7780,7780,7780,7830,7790,7800,7820,7780,8890,8200,7810,7770,7680,7800,7790,8180,8290,8330,8340,8330,8330,,
  fuel codes (column 5): ['Coal', 'Diesel', 'ELE', 'GEO', 'Gas', 'Geo', 'HYD', 'Hydro', 'SOL', 'Solar', 'WIN', 'Wind', 'Wood']

## Singapore generation: EMC metered generation by facility type (value 16)
- Nov 2026 range: HTTP 200, text/csv, 328532 bytes, 6385 lines
   "INFORMATION TYPE","DATE","PERIOD","FACILITY TYPE","GROSS INJECTION (MWh)","NET INJECTION (MWh)"
   "MG","01-Nov-2026","1","CCGT/COGEN/TRIGEN","3304.534","3066.745"
   "MG","01-Nov-2026","1","ESS","-0.312","-0.312"
   "MG","01-Nov-2026","1","GT","-1.115","-1.115"
   ...
   "MG","19-Nov-2026","48","OTHERS","-0.001","0.000"
   "MG","19-Nov-2026","48","ST","85.787","76.073"
- Oct 2026 range: HTTP 200, text/csv, 535081 bytes, 10417 lines
   "INFORMATION TYPE","DATE","PERIOD","FACILITY TYPE","GROSS INJECTION (MWh)","NET INJECTION (MWh)"
   "MG","01-Oct-2026","1","CCGT/COGEN/TRIGEN","3207.571","3025.349"
   "MG","01-Oct-2026","1","ESS","2.604","2.604"
   "MG","01-Oct-2026","1","GT","-1.170","-1.170"
   ...
   "MG","31-Oct-2026","48","OTHERS","-0.002","0.000"
   "MG","31-Oct-2026","48","ST","76.759","66.654"
- year 2025: HTTP 200, text/html; charset=utf-8, 21316 bytes, 334 lines
