# APAC source check 2026-12-03 15:04 UTC

## Singapore round 2: EMC scripts and downloads
- chartsPricing.js: 13476 bytes; endpoints: ['/api/DataSync/TableChart?value=', '/api/PageContent/GetSource?id=']
- chartMaster.js: 44003 bytes; endpoints: ['/api/DataSync/Get?value=']
- marketDataValidation.js: 24338 bytes; endpoints: ['/api/DataSync/GetLastTradingDate?value=', '/api/DataSync/GetMinBusinessDay?numberOfbusinessDay=']
- chartsHome.js: 1168 bytes; endpoints: []
- scripts.min.js: 30402 bytes; endpoints: ['https://maps.googleapis.com/maps/api/js?v=3&key=']
- final USEP, 12 days ago: HTTP 200, text/csv, None, 5034 bytes
    "INFORMATION TYPE","DATE","PERIOD","USEP ($/MWh)","LCP ($/MWh)","DEMAND (MW)","SOLAR(MW)","TCL (MW)","RUSEP ($/MWh)","MAP ($/MWh)","MAPT ($/MWh)","TPC Applied"
    "USEP","21-Nov-2026","1","224.18","0.00","6804.382","0.00","0.000","224.18","248.28","714.90","No"
    "USEP","21-Nov-2026","2","230.78","0.00","6686.335","0.00","0.000","230.78","248.67","714.90","No"
    "USEP","21-Nov-2026","3","238.85","0.00","6612.699","0.00","0.000","238.85","248.79","714.90","No"
    "USEP","21-Nov-2026","4","243.86","0.00","6530.222","0.00","0.000","243.86","248.83","714.90","No"
- final USEP, yesterday: HTTP 204, None, None, 0 bytes
- WEP, 12 days ago: HTTP 204, None, None, 0 bytes
- TPC, 12 days ago: HTTP 200, text/csv, None, 879 bytes
    "INFORMATION TYPE","START DATE","START PERIOD","END DATE","END PERIOD","NAME","VALUE"
    "TPC","16-Nov-2026","1","30-Nov-2026","48","TPC CCGT LRMC","357.45"
    "TPC","16-Nov-2026","1","30-Nov-2026","48","TPC CONTINGENCY RESERVE PRICE","516.32"
    "TPC","16-Nov-2026","1","30-Nov-2026","48","TPC ENERGY PRICE","714.90"
    "TPC","16-Nov-2026","1","30-Nov-2026","48","TPC MINIMUM TRIGGER PERIODS","48.00"
- tab realtime blank: HTTP 200, text/html; charset=utf-8, None, 21316 bytes
    
    
    
    <!DOCTYPE html>
    <html class="no-js" dir="ltr">
- tab realtime RT: HTTP 200, text/html; charset=utf-8, None, 21316 bytes
    
    
    
    <!DOCTYPE html>
    <html class="no-js" dir="ltr">

## Western Australia round 2
- datafiles: 77 folders: public-data, assigned-naq, balancing-load-forecast, balancing-summary, capacity-credits-since-market-start, commissioning-test, component-certified-reserve-capacity, current-realtime, dispatch-advisory, distributed-pv, dsp-decrease-price, dsp-dispatched-price, effective-balancing-submission, electric-storage-resource-obligation-intervals, estimated-dpv-csv, extended-load-forecast, facilities, facility-average-performance-level-output, facility-certified-reserve-capacity, facility-scada, facility-scada-csv, facility-scada-eoi-csv, facility-temperature, fcess, fcess-uplift-payments, flexible-reserve-capacity-requirement-outcome, historical-balancing-prices, historical-load-forecast, historical-output, ircr-ratios, lfas-submissions, lfas-summary, load-forecast, load-summary, market-advisory, market-clearing-prices-csv, market-requirements-csv, market-schedule-csv, mt-pasa, naq-entity-summary, naq-model-results, ncess-aemo-procured, ncess-network-operator-procured, ncs-dispatch-information, non-balancing-dispatch-merit-order, operational-demand, operational-demand-withdrawal-csv, operational-measurements, outages, participants, peak-capacity-credit-component, peak-capacity-credit-facility, peak-intervals, peak-reserve-capacity-requirement-outcome, post-facilities, post-market-advisory, post-participants, prereform, rcp-calc, realtime-outages, reference-trading-price-csv, relevant-level-fleet-capacity, relevant-level-inputs, repo-count, reserve-capacity-obligation-quantities, reserve-capacity-prices, st-pasa, stem-bids-and-offers, stem-facility-declarations, stem-participant-activity, stem-summary, symphony, tt30gen, weekly-all-time-records, weekly-market, weekly-summary, wems-records
  dsp-decrease-price/: 12 entries; first 2 ['dsp-decrease-price-2012.csv', 'dsp-decrease-price-2013.csv']; last 4: ['dsp-decrease-price-2020.csv', 'dsp-decrease-price-2021.csv', 'dsp-decrease-price-2022.csv', 'dsp-decrease-price-2023.csv']
    sample dsp-decrease-price-2023.csv (1125775 bytes): Trading Date,Participant Code,Facility Code,Peak Decrease Price ($/MW),Off-Peak Decrease Price ($/MW),Peak Extra Decrease Price ($/MW),Off Peak Extra Decrease Price ($/MW),8-1,8-2,9-1,9-2,10-1,10-2,11-1,11-2,12-1,12-2,13-1,13-2,14-1,14-2,15-1,15-2,16-1,16-2,17-1,17-2,18-1,18-2,19-1,19-2,20-1,20-2,21-1,21-2,22-1,22-2,23-1,23-2,0-1,0-2,1-1,1-2,2-1,2-2,3-1,3-2,4-1,4-2,5-1,5-2,6-1,6-2,7-1,7-2,Extracted At | "2023-01-01","AMENERGY","ADERRTL_DSP_01",,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,"2023-10-03 08:30:00" | "2023-01-02","AMENERGY","ADERRTL_DSP_01",,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,
  dsp-dispatched-price/: 1 entries; first 2 ['dsp-dispatched-price.csv']; last 4: ['dsp-dispatched-price.csv']
    sample dsp-dispatched-price.csv (3047 bytes): Trading Date,Interval Number,Trading Interval,Participant Code,Facility Code,Peak Decrease Price ($/MW),Off-Peak Decrease Price ($/MW),Extracted At | "2014-03-06",15,2014-03-06 15:00:00,"ALINTA","ALINTA_DSP_04",563,563,"2014-12-16 08:45:00" | "2014-03-06",16,2014-03-06 15:30:00,"ALINTA","ALINTA_DSP_04",563,563, | "2014-06-24",18,2014-06-24 16:30:00,"ENERNOC","ALINTA_DSP_05",558,558, | "2014-06-24",19,2014-06-24 17:00:00,"ENERNOC","ALINTA_DSP_05",558,558, | "2014-06-24",20,2014-06-24 17:30:00,"ENERNOC","ALINTA_DSP_05",558,558, | "2014-06-24",21,2014-06-24 18:00:00,"ENERNOC","ALINTA_DSP_05",558,558, | "2014-0
  historical-balancing-prices/: 1 entries; first 2 ['pre-balancing-market-data.csv']; last 4: ['pre-balancing-market-data.csv']
    sample pre-balancing-market-data.csv (4774297 bytes): Trade Date,Delivery Date,Delivery Hour,Delivery Interval,MCAP Price Per MWh,UDAP Price Per MWh,DDAP Price Per MWh,Extracted At | "2006-09-21","2006-09-21",8,1,153.73,76.86,199.85,"2022-01-19 15:15:47" | "2006-09-21","2006-09-21",8,2,153.73,76.86,199.85, | "2006-09-21","2006-09-21",9,1,153.73,76.86,199.85, | "2006-09-21","2006-09-21",9,2,153.73,76.86,199.85, | "2006-09-21","2006-09-21",10,1,153.73,76.86,199.85, | "2006-09-21","2006-09-21",10,2,153.73,76.86,199.85, | "2006-09-21","2006-09-21",11,1,153.73,76.86,199.85, | "2006-09-21","2006-09-21",11,2,153.73,76.86,199.85, | "2006-09-21","2006-09-21",12,1,153.73,76
  market-clearing-prices-csv/: 4 entries; first 2 ['MarketClearingPrices-2023.csv', 'MarketClearingPrices-2024.csv']; last 4: ['MarketClearingPrices-2023.csv', 'MarketClearingPrices-2024.csv', 'MarketClearingPrices-2025.csv', 'MarketClearingPrices-2026.csv']
    sample MarketClearingPrices-2026.csv (5533647 bytes): Dispatch Interval,Energy Clearing Price,Contingency Raise Clearing Price,Contingency Lower Clearing Price,Regulation Raise Clearing Price,Regulation Lower Clearing Price,RoCoF Clearing Price,Failure Reason,Extracted At | "03/12/2026 07:55:00",90.22,0.00,0.00,0.00,0.00,0.00,,"03/12/2026 08:20:52" | "03/12/2026 07:50:00",90.22,0.00,0.00,0.00,0.00,0.00,, | "03/12/2026 07:45:00",88.10,0.00,0.00,0.00,0.00,0.00,, | "03/12/2026 07:40:00",88.10,0.00,0.00,0.00,0.00,0.00,, | "03/12/2026 07:35:00",88.10,0.00,0.00,0.00,0.00,0.00,, | "03/12/2026 07:30:00",85.56,0.00,0.00,0.00,0.00,0.00,, | "03/12/2026 07:25:00",9
  reference-trading-price-csv/: 4 entries; first 2 ['ReferenceTradingPrice-2023.csv', 'ReferenceTradingPrice-2024.csv']; last 4: ['ReferenceTradingPrice-2023.csv', 'ReferenceTradingPrice-2024.csv', 'ReferenceTradingPrice-2025.csv', 'ReferenceTradingPrice-2026.csv']
    sample ReferenceTradingPrice-2026.csv (517754 bytes): Trading Interval,Reference Trading Price,Failure Reason,Extracted At | "03/12/2026 07:30:00",88.38,,"03/12/2026 08:20:41" | "03/12/2026 07:00:00",89.78,, | "03/12/2026 06:30:00",89.20,, | "03/12/2026 06:00:00",88.23,, | "03/12/2026 05:30:00",83.84,, | "03/12/2026 05:00:00",85.94,, | "03/12/2026 04:30:00",82.60,, | "03/12/2026 04:00:00",79.70,, | "03/12/2026 03:30:00",81.35,, | "03/12/2026 03:00:00",85.56,, | "03/12/2026 02:30:00",81.72,, | "03/12/2026 02:00:00",80.90,, | "03/12/2026 01:30:00",83.62,, | "03/12/2026 01:00:00",86.10,, | "03/12/2026 00:30:00",85.28,, | "03/12/2026 00:00:00",86.18,, | "02/12/2026 2
  reserve-capacity-prices/: 8 entries; first 2 ['reserve-capacity-prices-2021.csv', 'reserve-capacity-prices-2022.csv']; last 4: ['reserve-capacity-prices-2025.csv', 'reserve-capacity-prices-2026.csv', 'reserve-capacity-prices-2027.csv', 'reserve-capacity-prices-2028.csv']
    sample reserve-capacity-prices-2028.csv (729 bytes): ﻿Capacity Year,Price Type,Price ($),Capacity Credits (MW),Trans Floor ($),Trans Ceiling ($),Extracted At | 2028,Peak Reserve Capacity,459191.55,2215.943,,,26/11/2026 15:30 | 2028,Transitional Peak,183217.45,4214.792,149191.33,183217.45, | 2028,Fixed Peak - Initiated 2024,217739.86,0,,, | 2028,Fixed Peak - Initiated 2025,272600.62,0,,, | 2028,Fixed Peak - Initiated 2026,227031.21,0,,, | 2028,Fixed Peak - Initiated 2027,369356.8,284.287,,, | 2028,Fixed Peak - Initiated 2028,459191.55,0,,, | 2028,Flexible Reserve Capacity,244250,0,,, | 2028,Floating Annual Flexible Reserve Capacity,0,1678.265,,, | 2028,T
