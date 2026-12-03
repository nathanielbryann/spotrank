if ($(".tab-content-1").length > 0) {
    var clickedElement = '';
    document.addEventListener('click', function (event) {
        clickedElement = event.target;
        if (event?.target?.offsetParent?.classList[1] != "btn-tooltip") {
            removeTooltip();
        }
        if (clickedElement.className == 'nav-link active') {
            if (clickedElement.innerText == 'Energy Prices and Demand') {
                toggleChartRT()
            }
            else if (clickedElement.innerText == 'Ancillary Service Prices') {
                toggleChartANC()
            }
            else if (clickedElement.innerText == 'Market Generation') {
                toggleChartMG()
            }
            else {
                return;
            }
        }
        else {
            return;
        }
    });

    var rtValue = document.getElementById("ddlPeriodRT").value;
    var ancValue = document.getElementById("ddlPeriodANC").value;
    //console.log("rtValue: " + rtValue);
    //console.log("ancValue: " + ancValue);

    //toggleChartRT();
    showDivChart();
    $("#tabvalue").val(rtValue);
    $("#anctabvalue").val(ancValue);

    function showDivChart() {
        document.getElementById("divlastupdated").style.paddingRight = "76px";
        document.getElementById("divlastupdated").style.paddingTop = "0px";
        $("#divchart").show();
        $("#divtable").hide();
    }
    function hideDivChart() {
        $("#divcurrentperiod").empty();
        $("#divcurrentdate").empty();
        $("#divchart").hide();
        document.getElementById("divlastupdated").style.paddingRight = "76px";
        document.getElementById("divlastupdated").style.paddingTop = "22px";
        $("#divtable").show();
    }

    function validateValue(selectElement) {
        var selectedOption = selectElement.options[selectElement.selectedIndex];
        var selectedAttribute = selectedOption.getAttribute("data-prop");
        var selectedVal = selectElement.value;
        var valChck = "/api/PageContent/GetSource?id=" + selectedAttribute + "&value=" + selectedVal;
        $.ajax({
            url: valChck,
            method: 'POST',
            dataType: 'json',
            success: function (data) {
                if (data.success) {
                    if (selectElement.id == "ddlPeriodRT") {
                        toggleChartRT()
                    } else if (selectElement.id == "ddlPeriodANC") {
                        toggleChartANC()
                    }
                }
            }
        });
    }

    function toggleChartRT() {
        var element = document.getElementById('real-time-prices-demand');
        var chart = document.getElementById('rt-chart-btn');
        var table = document.getElementById('rt-table-btn');
        var classes = element.className;
        if ((classes.indexOf('tab-pane') >= 0 && classes.indexOf('active') >= 0) || clickedElement.innerText == 'Energy Prices and Demand') {
            var value = document.getElementById("ddlPeriodRT").value;
            $("#tabvalue").val(value);
            if (table.className.indexOf('active') >= 0) {
                chart.classList.add("active")
                table.classList.remove("active")
            }
            if (value == RealTime_EPD_BVP || value == RealTime_EPD_LVP || value == SevenTwoPeriods_EPD_BVP || value == SevenTwoPeriods_EPD_LVP) {
                $("#divbuttonRT").show();
            }
            else {
                $("#divbuttonRT").hide();
            }
            setTimeout(function () {
                var selectElement = document.getElementById("ddlPeriodRT");
                var option = selectElement.querySelector("option[value='" + value + "']");
                if (option) {
                    option.selected = true;
                }
            }, 100);
            showChartRT(value);
        }
        else {
            return;
        }

    }

    function toggleChartANC() {
        var element = document.getElementById('ancillary-service-prices');
        var chart = document.getElementById('anc-chart-btn');
        var table = document.getElementById('anc-table-btn');
        var classes = element.className;
        if ((classes.indexOf('tab-pane') >= 0 && classes.indexOf('active') >= 0) || clickedElement.innerText == 'Ancillary Service Prices') {
            var value = document.getElementById("ddlPeriodANC").value;
            $("#anctabvalue").val(value);

            if (table.className.indexOf('active') >= 0) {
                chart.classList.add("active")
                table.classList.remove("active")
            }
            if (value == RealTime_ASP || value == Seventwoperiods_ASP) {
                $("#divbuttonANC").show();
            }
            else {
                $("#divbuttonANC").hide();
            }
            setTimeout(function () {
                var selectElement = document.getElementById("ddlPeriodANC");
                var option = selectElement.querySelector("option[value='" + value + "']");
                if (option) {
                    option.selected = true;
                }
            }, 100);
            showChartRT(value);
        }
        else {
            return
        }

    }

    function toggleChartMG() {
        var element = document.getElementById('market-generation');
        var classes = element.className;
        if ((classes.indexOf('tab-pane') >= 0 && classes.indexOf('active') >= 0)) {
            var value = MarketGeneration;
            showChartRT(value);
        }
        else {
            return
        }

    }

    function showChartRT(value) {
        divName = divchartRT;
        chartName = chartRT;

        showDivChart();
        //runDate is empty to allow sending date as date now as get method controller already cover it.
        //This to cover the issue switching chart between 23.50 to 00.00
        runDate = "";

        if (value == SevenDay_EPD_AvgMinMax || value == SevenDay_Demand_AvgMinMax || value == SevenDay_Solar_AvgMinMax) {
            //runDate = "2023-02-18";

            //if (value == SevenDay_EPD_AvgMinMax) {
            //    runDate = "2023-02-17";
            //}

            url = stUrl + value + "&fromDate=" + runDate + "&toDate=" + runDate;
            chartSevenDailyAvgMinMax(value);
        }

        if (value == RealTime_EPD_BVP || value == RealTime_EPD_LVP || value == SevenTwoPeriods_EPD_BVP || value == SevenTwoPeriods_EPD_LVP || value == SevenDay_EPD_BVP || value == SevenDay_EPD_LVP || value == RealTime_ASP || value == Seventwoperiods_ASP || value == SevenDay_ASP) {
            //runDate = "2023-02-16";

            //if (value == SevenDay_EPD)
            //    runDate = "2023-02-18";

            ////if (value == RealTime_EPD_BVP)
            ////    value = RealTime_EPD_LVP;

            url = stUrl + value + "&fromDate=" + runDate + "&toDate=" + runDate;
            chartRealTime(value);

            //    if (value == SevenDay_EPD_BVP || value == SevenDay_EPD_LVP || value == SevenDay_ASP) {
            //        chartRealTime(value);
            //    }
            //    else {
            //        chartRealTimeWithDash(value);
            //    }
        }

        if (value == MarketGeneration) {
            url = stUrl + value + "&fromDate=" + runDate + "&toDate=" + runDate;
            chartMarketGeneration(value);
        }
    }

    function toggleTableRT() {
        var value = document.getElementById("ddlPeriodRT").value;
        showTable(value);
    }
    function toggleTableANC() {
        var value = document.getElementById("ddlPeriodANC").value;
        showTable(value);
    }
    function toggleTableMG() {
        var value = MarketGeneration;
        showTable(value);
    }

    function showTable(value) {
        ////value = RealTime_EPD_LVP;
        hideDivChart();

        //tpcValue 1 for using 4 new columns TPC. 0 without using it.
        var tpcValue = document.getElementById("tpcValue").value;
        var url = "/api/DataSync/TableChart?value=" + value + "&fromDate=" + runDate + "&toDate=" + runDate + "&tpcValue=" + tpcValue;
        $.get(url, function (obj) {
            var dt = obj.data.data[0];
            var xValues = dt.labels;
            var dtset = dt.datasets;

            $('#tableRT').find('thead').empty();
            var thead = "<tr>";

            var idx = 0;
            if (value != MarketGeneration) {
                for (var i = 0; i < xValues.length; i++) {
                    if (idx <= 1) {
                        thead += "<td style='text-align:center'>" + xValues[i] + "</td>";
                    }
                    else {
                        thead += "<td style='text-align:center'>" + xValues[i] + "</td>";
                    }

                    idx += 1;
                }
            }
            else {
                for (var i = 0; i < xValues.length; i++) {
                    if (idx == 0) {
                        thead += "<td style='text-align:center'>" + xValues[i] + "</td>";
                    }
                    else {
                        if (idx == 2) {
                            thead += "<td style='text-align:center'>" + xValues[i] + "</td>";
                        }
                        else {
                            thead += "<td style='text-align:left'>" + xValues[i] + "</td>";
                        }
                    }

                    idx += 1;
                }
            }

            thead += "<tr>";
            $('#tableRT').find('thead').append(thead);

            $('#tableRT').find('tbody').empty();
            var html = '';
            var idxCurrent = 0;
            for (var i = 0; i < dtset.length; i++) {
                idx = 0;
                html += "<tr class='" + dtset[i].tag + "'>";
                if (dtset[i].tag == "current")
                    idxCurrent = i;

                var col = dtset[i].columns;
                for (var key = 0; key < col.length; key++) {
                    if (value != MarketGeneration) {
                        if (idx <= 1) {
                            html += "<td style='text-align:center'>" + col[key] + "</td>";
                        }
                        else {
                            html += "<td style='text-align:center'>" + col[key] + "</td>";
                        }
                    }
                    else {
                        if (idx == 0) {
                            html += "<td style='text-align:center'>" + col[key] + "</td>";
                        }
                        if (idx == 1) {
                            html += "<td style='text-align:left'>" + col[key] + "</td>";
                        }
                        if (idx == 2) {
                            html += "<td style='text-align:center'>" + col[key] + "</td>";
                        }
                    }


                    idx += 1;
                }
                html += "</tr>";
            }
            $('#tableRT').find('tbody').append(html);
            //scrollToCurrentPeriod(value);
            scrollToCurrent(idxCurrent);
        });
    }

    function scrollToCurrent(idx) {
        //console.log(idx);
        if (idx > 5)//to get 5 rows past data to be displayed in the scroll
        {
            idx = idx - 5;
        }
        else {
            idx = 0;//scroll is not in a good view for idx 1 is solved here
        }

        var rows = document.querySelectorAll('#tableRT tr');
        rows[idx].scrollIntoView({
            behavior: 'smooth'//,
            //block: 'center'
        });
        const targetTable = document.getElementById('divlabelRT');
        setTimeout(function () {
            window.scrollTo({
                behavior: 'smooth',
                top: targetTable.offsetTop - 100,
            })
        }, 1000);
    }

    //found an issue that it is fail to match scroll at 12 am or 12 pm (for 2 top row)
    //so change this function with scrollToCurrent. The function is at above.
    function scrollToCurrentPeriod(value) {
        const targetTable = document.getElementById('divlabelRT');
        var targetRow = null;
        //document.querySelector('#tableRT .current');
        var rows = document.querySelectorAll('#tableRT .past');
        if (rows.length > 6) {
            targetRow = rows[rows.length - 7]
        }
        else {
            targetRow = rows[0]
        }

        if (targetRow != null) {
            targetRow.scrollIntoView({
                behavior: 'smooth'
            });
            setTimeout(function () {
                window.scrollTo({
                    behavior: 'smooth',
                    top: targetTable.offsetTop - 100,
                })
            }, 1000);
        }
        //else {
        //    showTable(value);
        //}

    }
    function removeTooltip() {
        var tooltip = document.querySelector('.btn-tooltip-toggler');
        if (tooltip != null) {
            tooltip.classList.remove('btn-tooltip-toggler');
            tooltip.classList.remove('active');
        }
    }
}