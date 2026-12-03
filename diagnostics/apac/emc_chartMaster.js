if ($(".tab-content-1").length > 0 || $(".block-pricing").length > 0) {
    //tooltip words put in here

    //end tooltip words put in here

    var divName = "";
    var chartName = "";
    var divchartRT = "divchartRT";
    var chartRT = "chartRT";

    var stUrl = "/api/DataSync/Get?value=";
    var url = "";
    var runDate = document.getElementById("rundate").value;

    var MarketGeneration = 9;
    var RealTime_EPD_BVP = 10;
    var RealTime_ASP = 11;

    var SevenTwoPeriods_EPD_BVP = 12;
    var Seventwoperiods_ASP = 13;

    var SevenDay_EPD_BVP = 14;
    var SevenDay_ASP = 15;

    var SevenDay_EPD_AvgMinMax = 17;
    var SevenDay_Demand_AvgMinMax = 18;
    var SevenDay_Solar_AvgMinMax = 19;

    var RealTime_EPD_LVP = 20;
    var SevenTwoPeriods_EPD_LVP = 22;
    var SevenDay_EPD_LVP = 24;

    function showCurLast() {
        $("#divcurwithlast").show();
    }
    function hideCurLast() {
        $("#divcurwithlast").hide();
    }

    function makeLastUpdated(lastUpdated) {
        $("#divlastupdated").empty();
        $("#divlastupdated").append("LAST UPDATED: " + lastUpdated);
    }

    function createCurrent(dt, value, label, labelDesc) {
        var textColor = dt.textcolor;

        //var label = arrlabel[idx];//dt.label;
        //if (label.toLowerCase() == "price")
        //    label = "USEP";

        var mdSize = 3;
        var text1 = "text-1";
        if (value == MarketGeneration) {
            mdSize = 3 + " col-xl-2";
            text1 += "-mg text-nowrap";
        }

        if (value == SevenDay_EPD_BVP || value == SevenDay_EPD_LVP) {
            var sevDay = document.getElementById("arrSevD").value.split(',');
            var sevDayDesc = document.getElementById("arrsevDdesc").value.split("|||");

            switch (label) {
                case "USEP":
                    label = sevDay[0];
                    labelDesc = sevDayDesc[0];
                    break;
                case "Demand":
                    label = sevDay[1];
                    labelDesc = sevDayDesc[1];
                    break;
                case "Solar":
                    label = sevDay[2];
                    labelDesc = sevDayDesc[2];
                    break;
                default:
                    break;
            }
        }

        if (value == SevenDay_Solar_AvgMinMax) {
            if (dt.value == "-")
                dt.value = "0.000";
        }

        var html = "<div class='col-6 col-md-" + mdSize + "'>";
        html += "<div class='num'>";
        html += "<div class='" + text1 + "'>";
        html += label;
        html += labelDesc?.length > 0 ? " <button class='btn btn-tooltip' type='button' onclick='togglerTooltip(this)' data-bs-toggle='tooltip' data-bs-title='" + labelDesc + "'><span></span></button>" : " <button class='btn btn-tooltip invisible' type='button' onclick='togglerTooltip(this)' data-bs-toggle='tooltip' data-bs-title='" + labelDesc + "'><span></span></button>";
        html += "</div>";
        html += "<div class='text-2 " + textColor + "'>" + dt.symbol + "<span class='count' animate-num='" + dt.value + "'>" + dt.value + "</span><sub>" + dt.denom + "</sub></div>";
        html += "</div>";
        html += "</div>";

        return html;
    }

    function createPointXY(dt) {
        var lstXY = [];
        for (var i = 1; i <= dt.length; i++) {
            var idx = i - 1;
            var xyModel = {
                x: i,
                y: dt[idx]
            };
            lstXY.push(xyModel);
        }

        return lstXY;
    }

    function createSegmentBorder(context, points, bColor, currentPeriod) {
        //let point = points[context.p1DataIndex];
        //if (point.x > currentPeriod)
        //    return 'gray';
        //else {//other colors depending on point.y
        //    return bColor;
        //}
        return bColor;
    }

    function createSegmentDashed(context, points, currentPeriod, label) {
        let point = points[context.p1DataIndex];
        let pValue = points[context.datasetIndex];
        console.log("pValue: " + pValue);
        if (point.x > currentPeriod && label != "VCP") {
            return [6, 6];
        }
        else {//other colors depending on point.y
            return [0, 0];
        }
    }

    function createSevenDayDataSet(dtset, idx) {
        return {
            label: dtset[idx]?.label,
            data: dtset[idx]?.data,
            //backgroundColor: dtset[idx].backgroundColor,
            backgroundColor: function (context) {
                const chart = context.chart;
                const { ctx, chartArea } = chart;

                if (!chartArea) {
                    // This case happens on initial chart load
                    return;
                }
                return createGradient(ctx, chartArea, dtset[idx]?.backgroundColor);
            },
            fill: 'start',//dtset[idx].fill,
            yAxisID: dtset[idx]?.yAxisID,
            pointHitRadius: dtset[idx]?.pointHitRadius,
            borderColor: dtset[idx]?.borderColor
        };
    }

    function createRTDataSet(dtset, idx, currentPeriod, label) {
        return {
            label: dtset[idx]?.label,
            data: dtset[idx]?.data,
            //backgroundColor: dtset[idx].backgroundColor,
            backgroundColor: function (context) {
                if (label != "VCP") {
                    const chart = context.chart;
                    const { ctx, chartArea } = chart;

                    if (!chartArea) {
                        // This case happens on initial chart load
                        return;
                    }
                    return createGradient(ctx, chartArea, dtset[idx]?.backgroundColor);
                }
                else {
                    //return dtset[idx].backgroundColor;
                    return 'transparent';
                }
            },
            fill: 'start',
            //dtset[idx].fill,
            yAxisID: dtset[idx]?.yAxisID,
            pointHitRadius: dtset[idx]?.pointHitRadius,
            segment: {
                /*backgroundColor: dtset[0].backgroundColor,*/
                //borderColor: ctx => createSegmentBorder(ctx, createPointXY(dtset[idx].data), dtset[idx].borderColor, 30),
                borderColor: dtset[idx]?.borderColor,
                borderDash: ctx => createSegmentDashed(ctx, createPointXY(dtset[idx]?.data), currentPeriod, label),
            }
        };
    }

    function createGradient(ctx, chartArea, bgColor) {
        let width, height, gradient;
        const chartWidth = chartArea.right - chartArea.left;
        const chartHeight = chartArea.bottom - chartArea.top;
        if (!gradient || width !== chartWidth || height !== chartHeight) {
            // Create the gradient because this is either the first render
            // or the size of the chart has changed
            width = chartWidth;
            height = chartHeight;
            gradient = ctx.createLinearGradient(0, chartArea.bottom, 0, chartArea.top);
            gradient?.addColorStop(0, '#ffffff70');
            if (gradient && typeof bgColor === "string" && bgColor.trim() !== "") {
                gradient.addColorStop(1, bgColor);
            }
        }

        return gradient;
    }

    function displayCurrentDatePeriod(value, period) {
        //if (value == RealTime_EPD_BVP || value == RealTime_EPD_LVP) {
        //    $("#divcurrentperiod").show();
        //    $("#divcurrentperiod").empty();
        //    $("#divcurrentperiod").append("CURRENT PERIOD: " + period);
        //    $("#divcurrentdate").hide();
        //}
        //else {
        var today = $("#todaydate").val();
        $("#divcurrentperiod").hide();
        $("#divcurrentdate").empty();
        $("#divcurrentdate").append("CURRENT DATE/TIME: " + today);
        $("#divcurrentdate").show();
        //}
    }

    function displayLegend(value) {
        if (value == SevenDay_EPD_BVP || value == SevenDay_EPD_LVP || value == SevenDay_ASP) {
            return {
                display: false
            };
        }
        else {
            var arrLegendColor = ["#00A8E1", "#696969", "#00A8E1"];
            return {
                labels: {
                    usePointStyle: true,
                    generateLabels: function (chart) {
                        let pointStyle = ['line', 'line', 'dash'];
                        return chart.data.datasets.slice(0, 3).map((dataset, index) => {
                            var label = "Past";
                            var flStyle = arrLegendColor[index];//dataset.backgroundColor;
                            var skStyle = arrLegendColor[index];//dataset.borderColor;
                            var pStyle = pointStyle[index];
                            var lineDash = [0, 0]

                            if (index == 1)
                                label = "Current";
                            if (index == 2) {
                                label = "Future";
                                lineDash = [1, 2];
                            }
                            return {
                                text: label,
                                fillStyle: flStyle,
                                strokeStyle: skStyle,
                                pointStyle: 'line',
                                boxWidth: 100,
                                lineWidth: 3,
                                lineDash: lineDash

                            };
                        });
                    }
                },
                display: true,
                position: 'bottom'
            };
        }
    }

    //real-time energy prices and demand
    function chartRealTime(value) {

        $.get(url, function (obj) {
            if (obj.data.message.startsWith("error")) {
                console.log(obj.data.message);
            }
            else {
                var dt = obj.data.data[0];

                var xValues = dt.labels;//[100, 200, 300, 400, 500, 600, 700, 800, 900, 1000];
                var dtset = dt.datasets;

                var currentData = dt.current;
                $("#divlabelRT").empty();
                var html = "";
                var maxPrice = 0;
                var maxDemand = 0;
                var minPrice = 0;
                var minDemand = 0;

                var arrlabel;
                var arrdesc;
                if (value == RealTime_EPD_BVP || value == RealTime_EPD_LVP || value == SevenTwoPeriods_EPD_BVP || value == SevenTwoPeriods_EPD_LVP || value == SevenDay_EPD_BVP || value == SevenDay_EPD_LVP) {
                    arrlabel = document.getElementById("arrRT").value.split(',');
                    arrdesc = document.getElementById("arrRTDesc").value.split("|||");
                }
                if (value == RealTime_ASP || value == Seventwoperiods_ASP) {
                    arrlabel = document.getElementById("arrANC").value.split(',');
                    arrdesc = document.getElementById("arrANCdesc").value.split("|||");
                }
                if (value == SevenDay_ASP) {
                    arrlabel = document.getElementById("arrANC7").value.split(',');
                    arrdesc = document.getElementById("arrANC7desc").value.split("|||");
                }

                for (var i = 0; i < currentData.length; i++) {
                    html += createCurrent(currentData[i], value, arrlabel[i], arrdesc[i]);
                }
                $("#divlabelRT").append(html);

                maxPrice = dt.maxprice;
                maxDemand = dt.maxdemand;
                minPrice = dt.minprice;
                minDemand = dt.mindemand;

                $("#todaydate").val(dt.currentdate);

                var period = 0;
                try {
                    period = dt.forecast.split(",")[0];
                    displayCurrentDatePeriod(value, period);
                } catch (e) {
                    displayCurrentDatePeriod(value, 0);
                }

                makeLastUpdated(dt.lastupdate);

                if (value == SevenDay_EPD_BVP || value == SevenDay_EPD_LVP || value == SevenDay_ASP) {
                    hideCurLast();
                }
                else {
                    showCurLast();
                }

                const canvas = document.getElementById(chartRT);
                const ctx = canvas.getContext("2d");

                //var stepIndex = 0;
                var arrIndexSevenLabel = [0, 48, 96, 144, 192, 240, 288];//[47, 95, 143, 191, 239, 287, 335];

                var getXLabel = function (label, index) {
                    return label.substr(0, 6);
                }
                var newDtSet = dtset;
                if (value == SevenDay_EPD_BVP || value == SevenDay_EPD_LVP || value == SevenDay_ASP) {
                    newDtSet = [
                        createSevenDayDataSet(dtset, 0),
                        createSevenDayDataSet(dtset, 1),
                        createSevenDayDataSet(dtset, 2),
                        createSevenDayDataSet(dtset, 3)
                    ];
                }
                else {//realtime and 72 periods
                    newDtSet = [
                        createRTDataSet(dtset, 0, period, dtset[0]?.label),
                        createRTDataSet(dtset, 1, period, dtset[1]?.label),
                        createRTDataSet(dtset, 2, period, dtset[2]?.label),
                        createRTDataSet(dtset, 3, period, dtset[3]?.label)
                    ];

                    if (value == RealTime_EPD_BVP || value == RealTime_EPD_LVP || value == RealTime_ASP) {
                        arrIndexSevenLabel = [0, 6, 12, 18, 24, 30, 36, 42, 47];
                        getXLabel = function (label, index) {
                            var lblSub = label.substr(7, 5);
                            if (lblSub == "23:30")
                                lblSub = "";//lblSub = "00:00";
                            return lblSub;
                        }
                    }
                    else {
                        arrIndexSevenLabel = [0, 6, 12, 18, 24, 30, 36, 42, 48, 54, 60, 66, 71];
                        getXLabel = function (label, index) {
                            var lblSub = "";
                            if (index == 0 || index == 4) {
                                lblSub = label.substr(0, 6) + ", " + label.substr(7, 5);
                            }
                            else {
                                lblSub = label.substr(7, 5);
                                if (lblSub == "23:30")
                                    lblSub = "";//lblSub = "00:00";
                            }

                            return lblSub;
                        }
                    }
                }

                var dropDownValue = value;
                var xScales = {
                    grid:
                    {
                        display: false
                    },
                    display: true,
                    ticks: {
                        callback: function (val, index) {
                            //1st label will be at 47 index
                            var findIdx = arrIndexSevenLabel.indexOf(index);
                            if (findIdx >= 0) {
                                return getXLabel(this.getLabelForValue(val), findIdx);
                            }
                            else {
                                return null;
                            }
                        },
                        maxRotation: 0,
                        minRotation: 0,
                        ////original one
                        //// font: {
                        ////    //size: 10//6.5
                        ////    //weight: '700't idx: " + index);
                        ////    }
                        //// }
                        //2023-06-21 new request, 1st with bold then no bold just splitted by comma
                        //2023-06-22 new request, their boss said make it bold splitted by comma
                        font: function (value) {
                            if (dropDownValue == SevenTwoPeriods_EPD_BVP || dropDownValue == SevenTwoPeriods_EPD_LVP || dropDownValue == Seventwoperiods_ASP) {
                                if (value.tick.value === 0 || value.tick.value === 24)
                                    return { weight: '700' };
                            }
                        }
                    }
                };

                var yText = 'Price ($/MWh)'

                var y1Title = {
                    display: true,
                    text: 'Demand (MW)',
                    font: {
                        weight: '700',
                        size: 12
                    }
                };
                var labelYvalue = maxDemand * 0.975;//0.99;
                var pointYvalue = maxDemand * 0.96;//0.96;
                if (value == RealTime_ASP || value == Seventwoperiods_ASP || value == SevenDay_ASP) {
                    yText = 'Reserve Price ($/MWh)'
                    labelYvalue = maxDemand * 0.98;
                    pointYvalue = maxDemand * 0.93;//0.97;
                    //if (value == Seventwoperiods_ASP) {
                    //    labelYvalue = maxPrice * 4 - .5;
                    //    pointYvalue = maxPrice * 4 - 1.5;
                    //}
                    //if (value == SevenDay_ASP) {
                    //    labelYvalue = maxPrice * 7 - .5;
                    //    pointYvalue = maxPrice * 7 - 1.5;
                    //}
                    y1Title = {
                        display: true,
                        text: 'Regulation Price ($/MWh)',
                        font: {
                            weight: '700',
                            size: 12
                        }
                    };
                }
                var forecastLineX = dt.forecast != null ? dt.forecast.split(',')[1] : null; // set the x-axis value for the vertical line
                var forecastCurrentPosition = dt.forecast != null ? dt.forecast.split(',')[0] : null;

                // handle forecast label for the last few positions
                var forecastXPosition = forecastLineX;
                if (dt?.labels?.length == Number(forecastCurrentPosition) || dt?.labels?.length - 1 == Number(forecastCurrentPosition)) {
                    forecastXPosition = dt?.labels[Number(forecastCurrentPosition) - 3]
                    labelYvalue = pointYvalue;
                    if (value == SevenTwoPeriods_EPD_BVP || value == Seventwoperiods_ASP || value == SevenTwoPeriods_EPD_LVP) {
                        forecastXPosition = dt?.labels[Number(forecastCurrentPosition) - 4]
                    }
                }
                // handle forecast label for the first few positions
                if (Number(forecastCurrentPosition) == 2 || Number(forecastCurrentPosition) == 1) {
                    forecastXPosition = dt?.labels[Number(forecastCurrentPosition) + 1]
                    labelYvalue = pointYvalue;
                    if (value == SevenTwoPeriods_EPD_BVP || value == Seventwoperiods_ASP || value == SevenTwoPeriods_EPD_LVP) {
                        forecastXPosition = dt?.labels[Number(forecastCurrentPosition) + 2]
                    }
                }

                var forecastLineAnnotationV2 = {
                    //label1: {
                    //    type: 'label',
                    //    xValue: forecastXPosition,
                    //    yValue: labelYvalue,
                    //    content: ['Forecast \u2192'],
                    //    color: '#215eab',
                    //    font: {
                    //        size: 13,
                    //        Weight: 'bold'
                    //    },
                    //    yScaleID: 'y1'
                    //},
                    line1: {
                        type: 'line',
                        xMin: forecastLineX,
                        xMax: forecastLineX,
                        yMax: pointYvalue,
                        borderColor: 'rgba(105, 105, 105,0.5)',//'#696969'
                        borderWidth: 5,
                        yScaleID: 'y1'
                    }
                    //,
                    //point1: {
                    //    type: 'point',
                    //    xValue: forecastLineX,
                    //    yValue: pointYvalue,
                    //    backgroundColor: '#215eab',//'#696969'
                    //    borderColor: '#215eab',//'#696969'
                    //    radius: 5,
                    //    yScaleID: 'y1'
                    //}
                }

                var arrLabelColor = dt.labelcolors.split(',');//["#004E7170", "#00A8E170", "#8D9DBD70"];

                if (value == SevenDay_ASP || value == SevenDay_EPD_BVP || value == SevenDay_EPD_LVP) {
                    forecastLineAnnotationV2 = {};
                }
                $("canvas#" + chartName).remove();
                //$("#divchartRT").append('<canvas id="chartrealtime" class="animated fadeIn" height="150"></canvas>');
                $("#" + divName).append("<canvas id='" + chartName + "' width='1323' height='500'></canvas>");
                new Chart(chartName, {
                    type: "line",
                    data: {
                        labels: xValues,
                        datasets: newDtSet//dtset
                    },
                    options: {
                        spanGaps: false,
                        maintainAspectRatio: false,
                        plugins: {
                            //tooltip: {
                            //    labelColor: [dtset[0].backgroundColor, dtset[1].backgroundColor, "#1DD436"]
                            //},
                            tooltip: {
                                callbacks: {
                                    labelColor: function (context) {
                                        const index = context.datasetIndex;
                                        return { backgroundColor: arrLabelColor[index] };
                                    },
                                    //footer: function (tooltipItem) {
                                    //    let solarValue = tooltipItem[3]?.raw - tooltipItem[1]?.raw
                                    //},
                                    label: function (context) {
                                        if (context.dataset.label === "Solar") {
                                            // Current dataset’s value
                                            const value = context.raw;

                                            // Access chart instance
                                            const chart = context.chart;

                                            // Get the other dataset’s value at the same dataIndex
                                            const otherValue = chart.data.datasets[1].data[context.dataIndex];

                                            // update them
                                            const diff = value - otherValue;
                                            const rounded = Math.round(diff);
                                            const final = rounded <= 0 ? "0" : rounded.toLocaleString();

                                            return `${context.dataset.label}: ${final}`;
                                        }
                                        return context.dataset.label + ": " + context.formattedValue;
                                    }
                                }
                            },
                            legend: displayLegend(value),
                            annotation: {
                                annotations: forecastLineAnnotationV2
                            }
                        },
                        scales: {
                            x: xScales,
                            y: {
                                suggestedMin: minPrice,
                                suggestedMax: maxPrice,
                                //min: minPrice,
                                //max: 160,
                                //ticks: {
                                //    color: 'red',
                                //    font: {
                                //        style: 'bold'
                                //    }
                                //},
                                grid:
                                {
                                    display: false
                                },
                                position: 'left',
                                title: {
                                    display: true,
                                    text: yText,
                                    font: {
                                        weight: '700',
                                        size: 12
                                    }
                                }
                            },
                            y1: {
                                suggestedMin: minDemand,
                                suggestedMax: maxDemand,
                                //max: 160,
                                grid:
                                {
                                    display: false
                                },
                                position: 'right',
                                title: y1Title
                            }
                        },
                        responsive: true,
                        interaction: {
                            intersect: false,
                            mode: 'nearest',
                            axis: 'x'
                        },
                        elements: {
                            point: {
                                radius: 0
                            }
                        }
                    }
                });
            }
        });
    }


    //7 day-average min max for prices, demand and solar
    function chartSevenDailyAvgMinMax(value) {
        $.get(url, function (obj) {
            if (obj.data.message.startsWith("error")) {
                console.log(obj.data.message);
            }
            else {
                var dt = obj.data.data[0];
                var xValues = dt.labels;
                var dtset = dt.datasets;

                var arrlabel;
                var arrdesc;
                if (value == SevenDay_Demand_AvgMinMax || value == SevenDay_EPD_AvgMinMax) {
                    arrlabel = document.getElementById("arrSevD").value.split(',');
                    arrdesc = document.getElementById("arrsevDdesc").value.split("|||");
                }
                if (value == SevenDay_Solar_AvgMinMax) {
                    arrlabel = document.getElementById("arrSevDSolar").value.split(',');
                    arrdesc = document.getElementById("arrsevDSolardesc").value.split(',');
                }

                var currentData = dt.current;
                $("#divlabelRT").empty();
                var html = "";
                for (var i = 0; i < currentData.length; i++) {
                    html += createCurrent(currentData[i], value, arrlabel[i], arrdesc[i]);
                }
                $("#divlabelRT").append(html);
                $("#todaydate").val(dt.currentdate);
                displayCurrentDatePeriod(value, 0);
                makeLastUpdated(dt.lastupdate);

                hideCurLast();

                var yTitle = "Demand (MW)";
                if (value == SevenDay_EPD_AvgMinMax)
                    yTitle = "Price ($/MWh)";

                if (value == SevenDay_Solar_AvgMinMax)
                    yTitle = "Solar Forecast (MW)"

                var scaleSevenDaily = {
                    x: {
                        grid:
                        {
                            display: false
                        }
                    },
                    y: {
                        suggestedMin: 4000,
                        grid:
                        {
                            display: false
                        },
                        position: 'left',
                        title: {
                            display: true,
                            text: yTitle,
                            font: {
                                weight: '700',
                                size: 12
                            }
                        }
                    }
                };

                var legendLabels = [];
                for (var i = 0; i < dtset.length; i++) {
                    if (i >= 0)
                        legendLabels.push(dtset[i].label);
                }

                var arrLabelColor = dt.labelcolors.split(',');//["#004E7170", "#00A8E170", "#8D9DBD70"];

                var tooltipCallBackSolar = $("canvas#" + chartName).remove();
                //$("#divchartRT").append('<canvas id="chartrealtime" class="animated fadeIn" height="150"></canvas>');
                $("#" + divName).append("<canvas id='" + chartName + "' width='1323' height='500'></canvas>");
                new Chart(chartName, {
                    type: 'line',
                    data: {
                        labels: xValues,//[1, 2, 3, 4],
                        // the order of the dataset determines the hover, as well as the legend. 
                        // changing the order will require updating the legend order as well.
                        datasets: [
                            {
                                label: dtset[2].label,//"Average",
                                backgroundColor: dtset[2].backgroundColor,//'rgba(55, 173, 221, 0.6)',
                                borderColor: dtset[2].borderColor,//'rgba(55, 173, 221, 1.0)',
                                fill: dtset[2].fill,//'-1', //fill until previous dataset
                                data: dtset[2].data,//[8, 7, 6, 5]
                            },
                            {
                                label: dtset[0].label,//"Min",
                                backgroundColor: dtset[0].backgroundColor,//'rgba(55, 173, 221,  0.6)',
                                borderColor: dtset[0].borderColor,//'rgba(55, 173, 221, 1.0)',
                                fill: dtset[0].fill,//false,  //no fill here
                                data: dtset[0].data,//[5, 5, 3, 2
                                pointRadius: 0,
                            },
                            {
                                label: dtset[1].label,//"Max",
                                backgroundColor: dtset[1].backgroundColor,//'rgba(55, 173, 221, 0.6)',
                                borderColor: dtset[1].borderColor,//'rgba(55, 173, 221, 1.0)',
                                fill: dtset[1].fill,//'-1', //fill until previous dataset
                                data: dtset[1].data,//[8, 7, 6, 5]
                                pointRadius: 0,
                            }]
                    },
                    options: {
                        maintainAspectRatio: false,
                        spanGaps: false,
                        elements: {
                            line: {
                                tension: 0.000001
                            }
                        },
                        plugins: {
                            tooltip: {
                                //labelColor: [dtset[0].backgroundColor, dtset[1].backgroundColor, dtset[2].backgroundColor]
                                labelColor: function (context) {
                                    const index = context.datasetIndex;
                                    return { backgroundColor: arrLabelColor[index] };
                                },
                                callbacks: {
                                    label: function (context) {
                                        let label = context.dataset.label || '';

                                        if (label) {
                                            label += ': ';
                                        }
                                        if (context.parsed.y !== null) {
                                            //label += new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' }).format(context.parsed.y);
                                            var yValue = parseFloat(context.parsed.y).toFixed(2);
                                            if (value == SevenDay_Solar_AvgMinMax) {
                                                yValue = parseFloat(context.parsed.y).toFixed(3);
                                            }
                                            if (value == SevenDay_Demand_AvgMinMax) {
                                                yValue = parseFloat(context.parsed.y).toLocaleString();
                                            }
                                            label += yValue;
                                        }
                                        return label;
                                    }
                                }
                            },
                            filler: {
                                propagate: false
                            },
                            legend: {
                                labels: {
                                    //filter: function (item) {
                                    //    return !item.text.includes('Min Range');
                                    //},
                                    ////boxWidth: 10,
                                    ////usePointStyle: true,
                                    ////pointStyle: 'triangle'
                                    //usePointStyle: true,
                                    //generateLabels: (chart) => {
                                    //    let pointStyle = ['rect', 'rect', 'line'];
                                    //    return chart.data.datasets.map(
                                    //        (dataset, index) => ({
                                    //            text: dataset.label,
                                    //            fillStyle: dataset.backgroundColor,
                                    //            strokeStyle: dataset.borderColor,
                                    //            pointStyle: pointStyle[index]
                                    //        })
                                    //    )
                                    //}
                                    usePointStyle: true,
                                    generateLabels: function (chart) {
                                        let pointStyle = ['line','rect','rect'];
                                        return chart.data.datasets.map((dataset, index) => {
                                            //console.log("index: " + index);
                                            var label = dataset.label;
                                            var flStyle = dataset.backgroundColor;
                                            var skStyle = dataset.borderColor;
                                            var pStyle = pointStyle[index];
                                            // changing this to line at the end because the hover needs to be min,max,avg
                                            if (index == 2) {
                                                label = "";
                                                flStyle = "transparent";
                                                skStyle = "transparent";
                                                pStyle = pointStyle[index];
                                            }
                                            else {
                                                if (label == "Min")
                                                    label = label + "/Max";
                                            }

                                            return {
                                                text: label,
                                                fillStyle: flStyle,
                                                strokeStyle: skStyle,
                                                pointStyle: pStyle,
                                                //boxWidth: 100,
                                                lineWidth: 4

                                            };
                                        });
                                    }
                                },
                                display: true,//false,
                                position: 'bottom'
                            }
                        },
                        scales: scaleSevenDaily,
                        interaction: {
                            mode: 'index',
                            axis: 'y'
                        }
                    }
                });
                //myChart.destroy();
            }
        });
    }

    function chartMarketGeneration(value) {
        $.get(url, function (obj) {
            if (obj.data.message.startsWith("error")) {
                console.log(obj.data.message);
            }
            else {
                var dt = obj.data.data[0];

                var xValues = dt.labels;//[100, 200, 300, 400, 500, 600, 700, 800, 900, 1000];
                var dtset = dt.datasets;

                var arrlabel = document.getElementById("arrMG").value.split(',');
                var arrdesc = document.getElementById("arrMGdesc").value.split("|||");

                let min = Infinity;
                let max = 100;
                dtset.forEach(item => {
                    item.data.forEach(val => {
                        const num = parseFloat(val);
                        if (!isNaN(num) && num < min) {
                            min = num;
                        }
                        if(!isNaN(num) && num > max){
                            max = num;
                        }
                    });
                });
                let minValue = 0;
                if (min < 0 && min > -10) {
                    minValue = -10;
                } else if (min <= -10) {
                    minValue = -20;
                }

                let maxValue = 100
                if(max > 100 && max <110)
                {
                    maxValue = 110;
                } else if (max >= 110)
                {
                    maxValue = 120;
                }


                var currentData = dt.current;
                $("#divlabelRT").empty();
                var html = "";
                for (var i = 0; i < currentData.length; i++) {
                    html += createCurrent(currentData[i], value, arrlabel[i], arrdesc[i]);
                }
                $("#divlabelRT").append(html);
                $("#todaydate").val(dt.currentdate);
                displayCurrentDatePeriod(value, 0);
                makeLastUpdated(dt.lastupdate);

                hideCurLast();

                $("canvas#" + chartName).remove();
                $("#" + divName).append("<canvas id='" + chartName + "' width='1323' height='400'></canvas>");
                new Chart(chartName, {
                    type: "bar",
                    data: {
                        labels: xValues,
                        datasets: dtset
                    },
                    options: {
                        maintainAspectRatio: false,
                        plugins: {
                            legend: {
                                display: false,
                                //position: 'bottom'
                            }
                        },
                        scales: {
                            x: {
                                stacked: true,
                                grid:
                                {
                                    display: false
                                }
                            },
                            y: {
                                stacked: true,
                                min: minValue,
                                max: maxValue,
                                grid:
                                {
                                    display: false
                                },
                                position: 'left',
                                title: {
                                    display: true,
                                    text: "Market Generation (%)",
                                    font: {
                                        weight: '700',
                                        size: 12
                                    }
                                }
                            }
                        },
                        interaction: {
                            mode: 'index',
                            axis: 'y'
                        }
                    }
                });
            }
        });
    }

    //const counters = document.querySelectorAll('.count');
    ////const speed = 200;

    ////counters.forEach((counter) => {
    ////    const updateCount = () => {
    ////        const target = parseInt(counter.getAttribute('data-target'));
    ////        const count = parseInt(counter.innerText);
    ////        const increment = Math.trunc(target / speed);

    ////        if (count < target) {
    ////            counter.innerText = count + increment;
    ////            setTimeout(updateCount, 1);
    ////        } else {
    ////            counter.innerText = target;
    ////        }
    ////    };
    ////    updateCount();
    ////});

    //counters.forEach(function () {
    //    var t = $(this);
    //    var n = t.attr('animate-num'); //

    //    gsap.to(t, {
    //        y: 0,
    //        autoAlpha: 1,
    //        innerText: n,
    //        snap: {
    //            innerText: 0.01
    //        },
    //        duration: 2//,
    //        //scrollTrigger: {
    //        //    trigger: t,
    //        //    start: 'top 80%'
    //        //}
    //    });
    //}); //
    function togglerTooltip(element) {
        var tooltip = document.querySelector('.btn-tooltip-toggler');
        const currentClass = element.className;
        if (tooltip != null) {
            tooltip.classList.remove('btn-tooltip-toggler');
            tooltip.classList.remove('active');
        }
        if (currentClass == 'btn btn-tooltip') {
            element.classList.toggle('btn-tooltip-toggler');
            element.classList.toggle('active');
        }
    }
}