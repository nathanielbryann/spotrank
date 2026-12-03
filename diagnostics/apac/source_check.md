# APAC source check 2026-12-03 15:02 UTC

## Japan: JEPX day-ahead (spot) prices
- spot page https://www.jepx.jp/electricpower/market-data/spot/: HTTP 200, 31256 bytes, 2.4s
  scripts/links: ../../../js/graph-common.js, ../../../js/highstock.js, ../../../js/indicators.js, ../../../js/jquery-3.6.0.min.js, ../../../js/jquery-migrate.js, ../../../js/jquery-ui.min.js, ../../../js/modules/accessibility.js, ../../../js/modules/export-data.js, ../../../js/modules/exporting.js, ../../../js/moment-ja.js, ../../../js/moment.js, ../../../js/script.js, ../../../js/spot_summary.js, /_download.php
  ../../../js/modules/accessibility.js: ,viewTableButton:b.getCSV?this.getDataTableButtonText(u):
  ../../../js/modules/export-data.js: !==typeof k.download)k.href=a,k.download=n,v.body.appendChild(k),k.click(),v.body.removeChild(k);else try{var p=c.open(a, | ).match(/data:([^;]*)(;base64)?,([0-9A-Za-z+/]+)/))&&3<a.length&&c.atob&&c.ArrayBuffer&&c.Uint8Array&&c.Blob&&n.createObjectURL){var p=c.atob(a[3]),q=new c.ArrayBuffer(p.length);q=new c.Uint8Array(q);for(var k=0;k<q.length;++k)q[k]=p.charCodeAt(k);a=new c.Blob([q],{type:a[1]});
return n.createObjectURL(a)}};a=a.downloadURL=function(a,n){var q=c.navigator,k=v.createElement( | );}catch(N){c.location.href=a}}else q.msSaveOrOpenBlob(a,n)};return{dataURLtoBlob:C,downloadURL:a}});n(a, | )})})}
function ha(){this.options&&this.options.exporting&&this.options.exporting.showTable&&!this.options.chart.forExport&&this.viewData()}var S=this&&this.__spreadArray||function(a,c,d){if(d||2===arguments.length)for(var b=0,e=c.length,g;b<e;b++)!g&&b in c||(g||(g=Array.prototype.slice.call(c,0,b)),g[b]=c[b]);return a.concat(g||Array.prototype.slice.call(c))},da=c.doc,w=c.win,ia=v.getOptions,L=v.setOptions,O=U.downloadURL,V=M.series;c=M.seriesTypes;var D=c.arearange,E=c.gantt,F=c.map,G=c.mapbubble,H=c.treemap,
T=p.addEvent,Z=p.defined,R=p.extend,Y=p.find,K=p.fireEvent,W=p.isNumber,x=p.pick,l=[]; | ,
onclick:function(){this.downloadXLS()}},viewData:{textKey: | ,A)),b[r]=h;b.length=d.length?d[0].length:0;a+=b.join(g);f<d.length-1&&(a+=c)});return a}function C(b){var a=this.hasParallelCoordinates,d=this.time,f=this.options.exporting&&this.options.exporting.csv||{},c=this.xAxis,g={},u=[],n=[],I=[],h=this.options.lang.exportData,l=h.categoryHeader,p=h.categoryDatetimeHeader,q=function(a,d,g){if(f.columnHeaderFormatter){var m=f.columnHeaderFormatter(a,d,g);if(!1!==m)return m}return a?a instanceof V?b?{columnTitle:1<g?d:a.name,topLevelColumnTitle:a.name}:
a.name+(1<g? | ,d=this.getDataRows(),f=this.options.exporting.csv,A=x(f.decimalPoint, | ,downloadXLS: | ,ha),a=a.prototype,a.downloadCSV=e,a.downloadXLS=q,a.getCSV=k,a.getDataRows=C,a.getTable=N,a.getTableAST=aa,a.hideData=ba,a.toggleDataTable=ca,a.viewData=ea);if(-1===l.indexOf(L)){l.push(L);if(a=ia().exporting)R(a.menuItemDefinitions,{downloadCSV:{textKey: | ,onclick:function(){this.downloadCSV()}},downloadXLS:{textKey: | .csv | ;return{exporting:{csv:{annotations:{itemDelimiter: | Extensions/DownloadURL.js | ]],function(a,n,c,v,U,M,p){function e(){var b=this.getCSV(!0);O(P(b, | data:text/csv,\ufeff | downloadCSV | downloadXLS | },showTable:!1,useMultiLevelHeaders:!0,useRowspanHeaders:!0},lang:{downloadCSV:
  ../../../js/modules/exporting.js: ,downloadJPEG: | ,downloadPDF: | ,downloadPNG: | ,downloadSVG: | ,onclick:function(){this.exportChart()}},downloadJPEG:{textKey: | ,onclick:function(){this.print()}},separator:{separator:!0},downloadPNG:{textKey: | viewFullscreen printChart separator downloadPNG downloadJPEG downloadPDF downloadSVG | })}},downloadPDF:{textKey: | })}},downloadSVG:{textKey:
  ../../../js/spot_summary.js: )
				{
					getGraphDateStatus = true;
					SetDownload();
				}
			}			
		}
	}
}

function filterLock()
{
	$( | )
				{
					let xAxisMax = delivery_date_time;
					let jsonArray = new Array();
					if(selectYear < csvDateArr[ | )
				{
		    	dateArrAll.push(line[0]);
				}
				else
				{
					dateArrAll.push(line[0]);
					dateArr[fileDate].push(line[0]);
				}
				if(fileDate == csvDateArr[ | )
	    {
			
		    if(spotSummaryAllData[cellArray[0]] == undefined)
		    {
		      spotSummaryAllData[cellArray[0]] = new Object;
		    }
		    spotSummaryAllData[cellArray[0]][cellArray[1]] = new Array();
		    let date = new Date(cellArray[0]);
		    //console.log(date);
		    //console.log(cellArray);
		    let csv_date_unixtime = date.getTime() + ((Number(cellArray[1]) - 1)*1800*1000);
		    //console.log(new Date(csv_date_unixtime));
		    line[0] = csv_date_unixtime;
				if(period ==  | )
	  {
	 		csv2json(req.responseText,fileType,1,fileDate,file,xAxisMax,dataStatus,selectDate);    
	  }
  }
}

function csv2json(csvArray,fileType,period,fileDate,file,xAxisMax,dataStatus,selectDate){
	let jsonArray = [];
	let jsonData;
	let RowArray = csvArray.split( | ) == false)
	{
		return false;
	}
	else
	{
		return true;
	}
}

function setTableCell(cellData)
{
	if(Number(cellData))
	{
		cellData = Number(cellData).toLocaleString()		
	}
	return cellData;
}

function setNumberCheck(number)
{
	if(Number(number))
	{
		number = Number(number);	
	}
	else
	{
		number = null;
	}
	return number;
}

function SetDownload(dlFile)
{
	//DLデータセット
	let selectHtmlArr = new Object;
	selectHtmlArr[ | ));
				if(selectYear == csvDateArr[ | );
						let csv_next_unixtime = spotSummaryAllData[selectDate][i][0][0] + (1800*1000);
						let spotNextTime = moment(csv_next_unixtime/1000, | );
				let csv_next_unixtime = spotSummaryAllData[selectDateVal][i][0][0] + (1800*1000);
				let spotNextTime = moment(csv_next_unixtime/1000, | );
			csvDateArr[dir][ | );
	for (let year = csvDateArr[ | );
	req.send(null); // HTTPリクエストの発行
	
	// レスポンスが返ってきたらconvertCSVtoArray()を呼ぶ
	req.onload = function(){
	  if(fileType ==  | );
  }
}
*/

/* インデックス */
/*
function setIndex()
{
	//最新のインデックスデータ
	getCSV( | );
}


//csvの日付設定

function getCSV(file,fileDate,fileType,xAxisMax,dataStatus,selectDate){
	let fileName =  | );
}
*/

/*
function init()
{
	//最新のspotデータ
	dateArr[csvDateArr[ | );//最新のcsvデータ表示
  if(!getGraphDateStatus)
  {
	  getGraphDate( | +d.getDate();
}

function graphSetCheck(file)
{
	setGraph = true;
	for (let year = csvDateArr[file][ | ,
    downloadJPEG:  | ,
    downloadPDF:  | ,
    downloadPNG: 
- POST /_download.php: HTTP 200, application/octet-stream; name=spot_summary_2026.csv, 1565019 bytes, 1.2s
  decoded as shift_jis; first lines:
    受渡日,時刻コード,売り入札量(kWh),買い入札量(kWh),約定総量(kWh),システムプライス(円/kWh),エリアプライス北海道(円/kWh),エリアプライス東北(円/kWh),エリアプライス東京(円/kWh),エリアプライス中部(円/kWh),エリアプライス北陸(円/kWh),エリアプライス関西(円/kWh),エリアプライス中国(円/kWh),エリアプライス四国(円/kWh),エリアプライス九州(円/kWh),売りブロック入札総量(kWh),売りブロック約定総量(kWh),買いブロック入札総量(kWh),買いブロック約定総量(kWh)
    2026/04/01,1,27474550,22189150,17741050,17.75,17.75,20.15,20.15,20.61,9.47,9.47,9.47,9.47,8.78,8938850,3146000,1198550,823850
    2026/04/01,2,28671000,21485150,18046400,14.83,17.45,19.44,19.44,20.57,8.58,8.58,8.58,8.58,8.58,11120400,4151950,1179050,821800
  last line: 2026/12/04,48,33449150,25176200,20815450,25.00,26.39,26.39,26.39,26.39,16.92,16.92,16.92,16.92,16.92,12246050,2578150,689550,558550
- GET /js/csv_read.php: HTTP 200, text/html; charset=UTF-8, 1565181 bytes, 1.8s
  decoded as utf-8; first lines:
    受渡日,時刻コード,売り入札量(kWh),買い入札量(kWh),約定総量(kWh),システムプライス(円/kWh),エリアプライス北海道(円/kWh),エリアプライス東北(円/kWh),エリアプライス東京(円/kWh),エリアプライス中部(円/kWh),エリアプライス北陸(円/kWh),エリアプライス関西(円/kWh),エリアプライス中国(円/kWh),エリアプライス四国(円/kWh),エリアプライス九州(円/kWh),売りブロック入札総量(kWh),売りブロック約定総量(kWh),買いブロック入札総量(kWh),買いブロック約定総量(kWh)
    2026/04/01,1,27474550,22189150,17741050,17.75,17.75,20.15,20.15,20.61,9.47,9.47,9.47,9.47,8.78,8938850,3146000,1198550,823850
    2026/04/01,2,28671000,21485150,18046400,14.83,17.45,19.44,19.44,20.57,8.58,8.58,8.58,8.58,8.58,11120400,4151950,1179050,821800
  last line: 2026/12/04,48,33449150,25176200,20815450,25.00,26.39,26.39,26.39,26.39,16.92,16.92,16.92,16.92,16.92,12246050,2578150,689550,558550
- GET /market/excel: HTTP 200, text/csv, 3103860 bytes, 1.8s
  decoded as shift_jis; first lines:
    年月日,時刻コード,売り入札量(kWh),買い入札量(kWh),約定総量(kWh),システムプライス(円/kWh),エリアプライス北海道(円/kWh),エリアプライス東北(円/kWh),エリアプライス東京(円/kWh),エリアプライス中部(円/kWh),エリアプライス北陸(円/kWh),エリアプライス関西(円/kWh),エリアプライス中国(円/kWh),エリアプライス四国(円/kWh),エリアプライス九州(円/kWh),,スポット・時間前平均価格(円/kWh),α上限値×スポット・時間前平均価格(円/kWh),α下限値×スポット・時間前平均価格(円/kWh),α速報値×スポット・時間前平均価格(円/kWh),α確報値×スポット・時間前平均価格(円/kWh),,回避可能原価全国値(円/kWh),回避可能原価北海道(円/kWh),回避可能原価東北(円/kWh),回避可能原価東京(円/kWh),
    2026/04/01,1,27474550,22189150,17741050,17.75,17.75,20.15,20.15,20.61,9.47,9.47,9.47,9.47,8.78,,17.73,,,,,,17.73,17.73,20.12,20.15,20.60,9.47,9.47,9.46,9.47,8.78,,8938850,3146000,1198550,823850,,17.73,17.73,20.15,20.15,20.54,9.47,9.46,9.47,9.47,8.78
    2026/04/01,2,28671000,21485150,18046400,14.83,17.45,19.44,19.44,20.57,8.58,8.58,8.58,8.58,8.58,,14.87,,,,,,14.87,17.46,19.44,19.45,20.55,8.58,8.58,8.57,8.58,8.58,,11120400,4151950,1179050,821800,,14.87,17.45,19.45,19.45,20.51,8.58,8.57,8.58,8.58,8.58
  last line: 2026/12/04,48,33449150,25176200,20815450,25.00,26.39,26.39,26.39,26.39,16.92,16.92,16.92,16.92,16.92,,,,,,,,,,,,,,,,,,,12246050,2578150,689550,558550,,,,,,,,,,,

## Australia: AEMO NEM regional prices
- aggregated CSV PRICE_AND_DEMAND_202611_NSW1.csv: HTTP 200, 398899 bytes, 3.0s
    REGION,SETTLEMENTDATE,TOTALDEMAND,RRP,PERIODTYPE
    NSW1,2026/11/01 00:05:00,6829.48,88.71,TRADE
    NSW1,2026/11/01 00:10:00,6995.36,97.10,TRADE
    NSW1,2026/11/01 00:15:00,6977.21,96.97,TRADE
    last: NSW1,2026/12/01 00:00:00,7148.66,99.38,TRADE
- aggregated CSV PRICE_AND_DEMAND_202612_NSW1.csv: HTTP 200, 39967 bytes, 2.3s
    REGION,SETTLEMENTDATE,TOTALDEMAND,RRP,PERIODTYPE
    NSW1,2026/12/01 00:05:00,7116.7,99.38,TRADE
    NSW1,2026/12/01 00:10:00,7115.73,113.93,TRADE
    NSW1,2026/12/01 00:15:00,6978.26,118.02,TRADE
    last: NSW1,2026/12/04 00:00:00,8566.93,101.89,TRADE
- NEMweb Public_Prices listing: HTTP 200, 60 zip files; last 3: ['/Reports/CURRENT/Public_Prices/PUBLIC_PRICES_202611300000_20261201040501.zip', '/Reports/CURRENT/Public_Prices/PUBLIC_PRICES_202612010000_20261202040505.zip', '/Reports/CURRENT/Public_Prices/PUBLIC_PRICES_202612020000_20261203040506.zip']
  PUBLIC_PRICES_202612020000_20261203040506.CSV: 257296 bytes, 2884 rows, tables: ['DREGION,']
- NEMweb Public_Prices archive: HTTP 200, 13 files; first/last: ['/Reports/ARCHIVE/Public_Prices/PUBLIC_PRICES_20251001.zip', '/Reports/ARCHIVE/Public_Prices/PUBLIC_PRICES_20251101.zip'] ['/Reports/ARCHIVE/Public_Prices/PUBLIC_PRICES_20260901.zip', '/Reports/ARCHIVE/Public_Prices/PUBLIC_PRICES_20261001.zip']

## Western Australia: AEMO WEM
- datafiles listing: HTTP 200, 0 folders
  
- https://data.wa.aemo.com.au/public/public-data/datafiles/reference-trading-price/: HTTPError HTTP Error 404: Not Found
- https://data.wa.aemo.com.au/public/market-data/wemde/referenceTradingPrice/: HTTP 200, 0 links; last 5: []

## New Zealand: Electricity Authority final/interim energy prices
- blob listing: 729 files
  first: Datasets/Wholesale/DispatchAndPricing/FinalEnergyPrices/20251202_FinalEnergyPrices.csv, Datasets/Wholesale/DispatchAndPricing/FinalEnergyPrices/20251203_FinalEnergyPrices.csv, Datasets/Wholesale/DispatchAndPricing/FinalEnergyPrices/20251204_FinalEnergyPrices.csv
  last: Datasets/Wholesale/DispatchAndPricing/FinalEnergyPrices/ByMonth/202605_FinalEnergyPrices.csv, Datasets/Wholesale/DispatchAndPricing/FinalEnergyPrices/ByMonth/202606_FinalEnergyPrices.csv, Datasets/Wholesale/DispatchAndPricing/FinalEnergyPrices/ByMonth/202607_FinalEnergyPrices.csv, Datasets/Wholesale/DispatchAndPricing/FinalEnergyPrices/ByMonth/202608_FinalEnergyPrices.csv, Datasets/Wholesale/DispatchAndPricing/FinalEnergyPrices/ByMonth/202609_FinalEnergyPrices.csv, Datasets/Wholesale/DispatchAndPricing/FinalEnergyPrices/ByMonth/202610_FinalEnergyPrices.csv
  ByMonth: 361 files, first ['Datasets/Wholesale/DispatchAndPricing/FinalEnergyPrices/ByMonth/199610_FinalEnergyPrices.csv'], last ['Datasets/Wholesale/DispatchAndPricing/FinalEnergyPrices/ByMonth/202609_FinalEnergyPrices.csv', 'Datasets/Wholesale/DispatchAndPricing/FinalEnergyPrices/ByMonth/202610_FinalEnergyPrices.csv']
  daily files: 368, earliest ['Datasets/Wholesale/DispatchAndPricing/FinalEnergyPrices/20251202_FinalEnergyPrices.csv']
  20261202_FinalEnergyPrices_I.csv: 325106 bytes, 11809 lines, 1.3s
    TradingDate,TradingPeriod,PointOfConnection,DollarsPerMegawattHour
    2026-12-02,1,ABY0111,17.00
    2026-12-02,2,ABY0111,16.41
  246 nodes; OTA2201 in: True, BEN2201 in: True, HAY2201 in: True
- EA Data & insights page: HTTP 200, 514790 bytes; csv links: ['/static/icon-sprite.b861c201824ffe42bdbe.svg#file--csv', 'https://emidatasets.blob.core.windows.net/publicdata/Datasets/Wholesale/DispatchAndPricing/FinalEnergyPrices/20251202_FinalEnergyPrices.csv', 'https://emidatasets.blob.core.windows.net/publicdata/Datasets/Wholesale/DispatchAndPricing/FinalEnergyPrices/20251203_FinalEnergyPrices.csv', 'https://emidatasets.blob.core.windows.net/publicdata/Datasets/Wholesale/DispatchAndPricing/FinalEnergyPrices/20251204_FinalEnergyPrices.csv', 'https://emidatasets.blob.core.windows.net/publicdata/Datasets/Wholesale/DispatchAndPricing/FinalEnergyPrices/20251205_FinalEnergyPrices.csv', 'https://emidatasets.blob.core.windows.net/publicdata/Datasets/Wholesale/DispatchAndPricing/FinalEnergyPrices/20251206_FinalEnergyPrices.csv']

## Singapore: EMC USEP
- https://www.emcsg.com/marketdata/priceinformation: FAILED URLError: <urlopen error [SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: unable to get local issuer certificate (_ssl.c:1011)>
- https://www.nems.emcsg.com/nems-prices: HTTP 200, 72661 bytes, 0.9s, final URL cookies 2
  download/csv/api links: #ancillary-service-prices | #price-chart-5 | #price-chart-acs-1 | #price-table-5 | #price-table-acs-1 | #real-time-prices-demand | /Guide-To-Prices | /api/sitecore/DataSync/DataDownload | /api/sitecore/Search/MonthlyPDFDownload | /nems-prices | [This reflects the USEP for the current period. Refer to &quot;Guide To Prices&quot; for explanation. 
|||This reflects the forecasted demand for the current period. Refer to &quot;Guide To Prices&quot; for explanation.|||This reflects the forecasted solar for the current period. Refer to &quot;Guide to Prices&quot; for explanation.|||This reflects the vesting contract price for the current tariff quarter. Refer to &quot;Guide To Prices&quot; for explanation. ] | [This reflects the average CCGT/Cogen/Trigen scheduled generation for the past seven days. Refer to &quot;Guide To Prices&quot; for explanation. |||This reflects the average ST scheduled generation for the past seven days. Refer to &quot;Guide To Prices&quot; for explanation. |||This reflects the average GT scheduled generation for the past seven days. Refer to &quot;Guide To Prices&quot; for explanation. |||This reflects the average Import scheduled generation for the past seven days. Refer to &quot;Guide To Prices&quot; for explanation. |||This reflects the average ESS scheduled generation for the past seven days. Refer to &quot;Guide To Prices&quot; for explanation. ] | [This reflects the primary reserve price for the current period. Refer to &quot;Guide To Prices&quot; for explanation. |||This reflects the contingency reserve price for the current period. Refer to &quot;Guide To Prices&quot; for explanation. |||This reflects the regulation price for the current period. Refer to &quot;Guide To Prices&quot; for explanation. ] | https://www.nems.emcsg.com/nems-prices
  forms: <form class="d-flex form-search" action="https://www.home.emcsg.com/search" data-form-search> | <form action="/api/sitecore/DataSync/DataDownload" class="download-form" method="get"> | <form action="/api/sitecore/DataSync/DataDownload" class="download-form" method="get"> | <form action="/api/sitecore/DataSync/DataDownload" class="download-form" method="get" onsubmit="return OnSubmitDataDownloadForm()"> | <form action="/api/sitecore/Search/MonthlyPDFDownload" class="pdf-download-form" id="monthly-pdf" method="get">
  scripts: /Themes/Project/EMC/js/addClassActiveByURL.js?rel=109, /Themes/Project/EMC/js/addClassOnScroll.js?rel=109, /Themes/Project/EMC/js/alertBanner.js?rel=109, /Themes/Project/EMC/js/backRefresh.js?rel=109, /Themes/Project/EMC/js/chartMaster.js?rel=109, /Themes/Project/EMC/js/chartsHome.js?rel=109, /Themes/Project/EMC/js/chartsPricing.js?rel=109, /Themes/Project/EMC/js/marketDataValidation.js?rel=109, /Themes/Project/EMC/js/scripts.min.js?rel=109, /Themes/Project/EMC/js/toggleBox.js?rel=109, /cdn-cgi/scripts/5c5dd728/cloudflare-static/email-decode.min.js, https://cdnjs.cloudflare.com/ajax/libs/Chart.js/3.7.1/chart.min.js, https://cdnjs.cloudflare.com/ajax/libs/bootstrap/5.2.3/js/bootstrap.min.js, https://cdnjs.cloudflare.com/ajax/libs/chartjs-plugin-annotation/2.1.2/chartjs-plugin-annotation.min.js, https://cdnjs.cloudflare.com/ajax/libs/detectizr/2.2.0/detectizr.min.js, https://cdnjs.cloudflare.com/ajax/libs/es6-promise/4.1.1/es6-promise.auto.js, https://cdnjs.cloudflare.com/ajax/libs/gsap/3.10.4/ScrollTrigger.min.js, https://cdnjs.cloudflare.com/ajax/libs/gsap/3.10.4/gsap.min.js, https://cdnjs.cloudflare.com/ajax/libs/jquery/3.6.4/jquery.min.js, https://cdnjs.cloudflare.com/ajax/libs/modernizr/2.8.3/modernizr.min.js, https://cdnjs.cloudflare.com/ajax/libs/picturefill/3.0.3/picturefill.min.js, https://cdnjs.cloudflare.com/ajax/libs/popper.js/2.11.6/umd/popper.min.js, https://cdnjs.cloudflare.com/ajax/libs/slick-carousel/1.9.0/slick.min.js
  USEP mentions: USEP,Demand,Solar,VCP" id="arrRT" />
     || USEP for the current period. Refer to &quot;Guide To Prices&quot; for explanation.  || USEP,7-day Average Demand,7-day Average Solar" id="arrSevD" />
     || USEP for the past seven days. Refer to &quot;Guide To Prices&quot; for explanation.  || USEP,Demand,Solar,VCP]" data-tooltip="[This reflects the USEP for the current period
- https://www.emcsg.com/marketdata/priceinformation?force_isolation=true: FAILED URLError: <urlopen error [SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: unable to get local issuer certificate (_ssl.c:1011)>

## ECB euro reference rates
- HTTP 200, 30 rows
    AUD 2026-11-26 1.654
    AUD 2026-11-27 1.6431
    AUD 2026-11-30 1.6479
    AUD 2026-12-01 1.6403
    AUD 2026-12-02 1.6386
    AUD 2026-12-03 1.6363
    INR 2026-11-26 101.464
    INR 2026-11-27 101.904
    INR 2026-11-30 100.5595
    INR 2026-12-01 100.8933
    INR 2026-12-02 100.949
    INR 2026-12-03 100.6625
    JPY 2026-11-26 174.79
    JPY 2026-11-27 174.81
    JPY 2026-11-30 173.91
    JPY 2026-12-01 174.37
    JPY 2026-12-02 175.17
    JPY 2026-12-03 173.61
    NZD 2026-11-26 2.0033
    NZD 2026-11-27 1.999
    NZD 2026-11-30 2.007
    NZD 2026-12-01 2.0037
    NZD 2026-12-02 2.0022
    NZD 2026-12-03 2.0041
    SGD 2026-11-26 1.4163
    SGD 2026-11-27 1.4132
    SGD 2026-11-30 1.4071
    SGD 2026-12-01 1.4085
    SGD 2026-12-02 1.4055
    SGD 2026-12-03 1.4007
