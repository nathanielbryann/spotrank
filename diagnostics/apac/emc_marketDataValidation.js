//Start market-data-subscription validation
$(".btn-data-subscription").click(function () {
    if (!$(".subscription-form").valid()) {
        $(".mandatory-fields-error").css("visibility", "visible");
    }
    else {
        $(".mandatory-fields-error").css("visibility", "hidden");
    }

    if (($('.package-1 input[type=radio]:checked').length == 1 && $('.package-1 input[type = date]').val() != '')
        || ($('.package-2 input[type=radio]:checked').length == 1 && $('.package-2 input[type = date]').val() != '')
        || ($('.package-3 input[type=radio]:checked').length == 1 && $('.package-3 input[type = date]').val() != '')
        || ($('.package-4 input[type=checkbox]:checked').length > 0 && $('.package-4 select:eq(0)').val() != '' && $('.package-4 select:eq(0)').val() != '')
    ) {
        SetValue(true, true);
    } else {
        ShowSubsError();
    }
    showHideNemsUploadErrorMsg();
});

if ($(".subscription-form").length > 0) {
    var $form = ".subscription-form";
    var $rdboxes = $('input[type=radio]');
    var $chkboxes = $('input[type=checkbox]');
    var $dates = $('input[type=date]');
    var $years = $(".package-4-year");

    $chkboxes.click(function () {
        checkboxChecker(this);
    });

    $dates.change(function () {
        var currDate = this.value;
        var parent = this.closest('.package');
        var thisClass = "." + parent.className.replace("package ", "");
        var radio = thisClass + " " + 'input[type="radio"]';
        var value = $(thisClass + " " + 'input[type=radio]:checked').length == 1;
        var hasDate = currDate != '';
        Checker(value, radio, this, thisClass, hasDate, currDate);
    });

    $years.change(function () {
        checkboxChecker(this)
    });
}

function checkboxChecker(item) {
    var parent = item.closest('.package');
    var thisClass = "." + parent.className.replace("package ", "");
    var chckBoxes = $(thisClass + " " + 'input[type=checkbox]:checked').length > 0;
    var fromYear = $(thisClass + " select:eq(0)");
    var toYear = $(thisClass + " select:eq(1)");

    var package = chckBoxes ? thisClass : "";
    var chck = thisClass + " " + 'input[type="checkbox"]';

    if ((fromYear.val() == '' && chckBoxes) || toYear.val() == '' && chckBoxes) {
        fromYear.prop('required', true);
        fromYear.addClass("input-validation-error");
        toYear.prop('required', true);
        toYear.addClass("input-validation-error");
        $(chck).prop('required', false);
        $(chck).removeClass("input-validation-error");
        ShowSubsError();
    } else if ((fromYear.val() != '' && !chckBoxes) || (toYear.val() != '' && !chckBoxes)) {
        $(chck).prop('required', true);
        $(chck).addClass("input-validation-error");
        ShowSubsError();
    } else {
        fromYear.prop('required', false);
        toYear.prop('required', false);
        fromYear.removeClass("input-validation-error");
        toYear.removeClass("input-validation-error");
        $(chck).prop('required', false);
        $(chck).removeClass("input-validation-error");
        HideSubsError();
    }

    if (fromYear.val() > toYear.val()) {
        toYear.val(fromYear.val());
        fromYear.prop('required', false);
        toYear.prop('required', false);
        fromYear.removeClass("input-validation-error");
        toYear.removeClass("input-validation-error");
        if (!chckBoxes) {
            ShowSubsError();
        } else {
            HideSubsError();
        }
    }

    SetValue(package, fromYear.val());
}

function ShowSubsError() {
    $(".subscription-error").addClass("d-block");
    $(".subscription-error").addClass("visible");
}

function HideSubsError() {
    $(".subscription-error").removeClass("d-block");
    $(".subscription-error").removeClass("visible");
}

function SetValue(package, date) {
    $(".package-selector").val(package);
    $(".package-date-selector").val(date);
}

function resetValue() {
    $(".package-selector").val("");
}

//End market-data-subscription validation
if ($("#daily-data-download-btn").length > 0) {
    var radioBtn = document.getElementById('NEP_dateTypeDateRange');
    var RadioBtns = document.querySelectorAll("input[name='NEP_dateType']");
    var byYearRadioBtn = document.getElementById('NEP_dateTypeYear');
    var networkNodeDropDown = document.getElementById("subdatadownload-1");
    var reserveGroupDropDown = document.getElementById("subdatadownload-2");
    var fromDateInput = document.getElementById('calendar-1');
    var toDateInput = document.getElementById('calendar-2');
    var downloadBtn = document.getElementById('daily-data-download-btn');
    var showErrorMsg = document.getElementById('errorMsg');
    var monthlyCal = document.getElementById('calendar-monthly');
    var errorMsgMonthlyCal = document.getElementById('errorMsgForMonthCal');
    var btnMonthlyCal = document.getElementById('Month-Cal-download-btn');
    var isToDateTouch = false;
    const dataDownloadDropdown = document.getElementById("datadownload");
    var selectedValue = dataDownloadDropdown.value;

    var tpcValue = document.getElementById("tpcValue").value;

    setIntialDate(selectedValue);
    dataDownloadDropdown.addEventListener("change", function () {
        selectedValue = dataDownloadDropdown.value;
        setIntialDate(selectedValue);
        showErrorMsg.innerHTML = "";
        downloadBtn.disabled = false;
    });
    networkNodeDropDown.disabled = false;
    reserveGroupDropDown.disabled = false;
    for (const inputBox of RadioBtns) {
        inputBox.addEventListener("change", () => {
            downloadBtn.value = 'Download'
            if (byYearRadioBtn.checked) {
                networkNodeDropDown.disabled = true;
                reserveGroupDropDown.disabled = true;
                networkNodeDropDown.value = "All";
                reserveGroupDropDown.value = "All";
                showErrorMsg.innerHTML = "";
                downloadBtn.disabled = false;
            } else {
                networkNodeDropDown.disabled = false;
                reserveGroupDropDown.disabled = false;
                isValidDateRange(false)
            }
        });
    }

    var minDate = new Date();
    minDate.setFullYear(minDate.getFullYear() - 5);
    minDate.setMonth(0);
    minDate.setDate(1);

    fromDateInput.setAttribute('min', minDate.toISOString().split('T')[0]);
    toDateInput.setAttribute('min', minDate.toISOString().split('T')[0]);
    monthlyCal.setAttribute('min', minDate.getFullYear() + "-01");
    if (radioBtn.checked) {
        function isValidDateRange(isClickDownloadBtn) {
            var appendQueryString = "";

            //   Nodal Energy Prices
            if (selectedValue == "2" && networkNodeDropDown.value !== "All") {
                appendQueryString += `&seriesName=${networkNodeDropDown.value}`;
            } else if (selectedValue == "3" && reserveGroupDropDown.value !== "All") { //Reserve Prices   
                appendQueryString += `&seriesName=${reserveGroupDropDown.value}`;
            }
            showErrorMsg.innerHTML = "";
            //downloadBtn.disabled = false;
            if (radioBtn.checked) {
                var fromDate = new Date(fromDateInput.value);
                var toDate = new Date(toDateInput.value);
                var maxDate = new Date(fromDate.getTime() + 30 * 24 * 60 * 60 * 1000);
                if (!isNaN(fromDate) && !isNaN(toDate)) {
                    //toDateInput.setAttribute('max', maxDate.toISOString().split('T')[0]);
                    if (toDate > maxDate) {
                        showErrorMsg.innerHTML = '<div class="mb-2">' +
                            '<span>Your selected date range cannot be greater than 31 days. Please reduce your date range.</span>' +
                            '</div>';
                        showErrorMsg.style.color = "red";
                        //toDateInput.value = maxDate.toISOString().split('T')[0];
                        downloadBtn.disabled = true;
                        return false;
                    }
                    else if (toDate < fromDate) {
                        //<a href="javascript:void(0);" onclick="continueButton()" style="text-decoration: none;cursor: pointer;"> Continue? </a>
                        showErrorMsg.innerHTML = '<div class="mb-2">' +
                            '<span>The start date was greater than the end date. Please provide valid date range.</span>' +
                            '</div>';
                        showErrorMsg.style.color = "red";
                        downloadBtn.disabled = true;
                        return false;
                    }
                    else {
                        if (isClickDownloadBtn) {
                            const fromDateString = encodeURIComponent(fromDateInput.value);
                            const toDateString = encodeURIComponent(toDateInput.value);
                            const url = `/api/sitecore/DataSync/DataDownload?value=${selectedValue}&fromDate=${fromDateString}&toDate=${toDateString}${appendQueryString}&tpcValue=${tpcValue}`;
                            // window.location.href = url;
                            let filename = '';

                            fetch(url)
                                .then(resp => {
                                    if (resp.status === 204) { //No content, file is empty
                                        showErrorMsg.innerHTML = '<div class="mb-2">' +
                                            '<span>No data was found your selected date. Please select a new date.</span>' +
                                            '</div>';
                                        showErrorMsg.style.color = "red";
                                        downloadBtn.value = 'Download';
                                        downloadBtn.disabled = false;
                                    } else if (resp.status !== 200) {
                                        showErrorMsg.innerHTML = '<div class="mb-2">' +
                                            '<span>An error occurred whilst downloading the data. Please try again.</span>' +
                                            '</div>';
                                        showErrorMsg.style.color = "red";
                                        downloadBtn.value = 'Download';
                                        downloadBtn.disabled = false;
                                    } else {
                                        const header = resp.headers.get('Content-Disposition');
                                        const parts = header !== null ? header.split(';') : [];
                                        filename = parts[1].split('=')[1]; //Get filename from the headers
                                        return resp.blob()
                                    }
                                })
                                .then(blob => {
                                    const url = window.URL.createObjectURL(blob);
                                    const a = document.createElement('a');
                                    a.style.display = 'none';
                                    a.href = url;
                                    // the filename you want
                                    a.download = filename;
                                    document.body.appendChild(a);
                                    a.click();
                                    window.URL.revokeObjectURL(url);
                                    downloadBtn.disabled = false;
                                    downloadBtn.value = 'Download';
                                });

                        }
                        else {
                            downloadBtn.disabled = false;
                            downloadBtn.value = 'Download';
                        }

                        return false;
                    }

                }
                else {
                    showErrorMsg.innerHTML = '<div class="mb-2">' +
                        '<span>Invalid date. Please enter a valid date.</span>' +
                        '</div>';
                    showErrorMsg.style.color = "red";
                    downloadBtn.disabled = true;
                    return false;
                }

            }
            else if (byYearRadioBtn.checked) {
                console.log('year radio download');
                const yearString = $("#yearfield").val();
                const currentYear = new Date().getFullYear();
                const selectedYear = parseInt(yearString, 10);

                if (isNaN(selectedYear) || selectedYear < 1900 || selectedYear > currentYear) {
                    showErrorMsg.innerHTML = '<div class="mb-2">' +
                        '<span>Invalid year. Please enter a valid year between 1900 and ' + currentYear + '.</span>' +
                        '</div>';
                    showErrorMsg.style.color = "red";
                    downloadBtn.disabled = true;
                    return false;
                } else {
                    if (isClickDownloadBtn) {
                        const url = `/api/sitecore/DataSync/DataDownloadByYear?value=${selectedValue}&year=${yearString}&tpcValue=${tpcValue}`;
                        downloadBtn.value = 'Downloading...';
                        downloadBtn.disabled = true;
                        let filename = '';
                        fetch(url, { mode: 'no-cors' })
                            .then(resp => {
                                if (resp.type === 'opaque') {
                                    // Create a download link directly from the URL
                                    const a = document.createElement('a');
                                    a.style.display = 'none';
                                    a.href = url;
                                    a.download = filename || 'download.zip';
                                    document.body.appendChild(a);
                                    a.click();
                                    window.URL.revokeObjectURL(url);
                                    downloadBtn.disabled = false;
                                    downloadBtn.value = 'Download';
                                    return;  // Exit after handling opaque response
                                }

                                if (resp.status === 204) {
                                    throw new Error('No data was found for your selected year. Please select a different year.');
                                } else if (resp.status !== 200) {
                                    throw new Error('An error occurred whilst downloading the data. Please try again.');
                                } else {
                                    // Process normal CORS response
                                    const header = resp.headers.get('Content-Disposition');
                                    const parts = header ? header.split(';') : [];
                                    filename = parts[1] ? parts[1].split('=')[1].replace(/"/g, '') : 'download.zip';
                                    return resp.blob();
                                }
                            })
                            .then(blob => {
                                if (blob) {
                                    const downloadUrl = window.URL.createObjectURL(blob);
                                    const a = document.createElement('a');
                                    a.style.display = 'none';
                                    a.href = downloadUrl;
                                    a.download = filename;
                                    document.body.appendChild(a);
                                    a.click();
                                    window.URL.revokeObjectURL(downloadUrl);
                                }
                                downloadBtn.disabled = false;
                                downloadBtn.value = 'Download';
                            })
                            .catch(error => {
                                showErrorMsg.innerHTML = '<div class="mb-2">' +
                                    '<span>' + error.message + '</span>' +
                                    '</div>';
                                showErrorMsg.style.color = "red";
                                downloadBtn.disabled = false;
                                downloadBtn.value = 'Download';
                            })
                            .finally(() => {
                                downloadBtn.value = 'Download';
                                downloadBtn.disabled = false;
                            });
                    } else {
                        downloadBtn.disabled = false;
                        downloadBtn.value = 'Download';
                    }
                    return false;
                }

            }
        }
        fromDateInput.addEventListener('input', () => {
            isValidDateRange(false);
        });
        toDateInput.addEventListener('input', () => {
            isValidDateRange(false);
            isToDateTouch = true;
        });

        networkNodeDropDown.addEventListener('change', () => {
            isValidDateRange(false);
        });
        reserveGroupDropDown.addEventListener('change', () => {
            isValidDateRange(false);
        });

        monthlyCal.addEventListener('input', () => {
            const dateStr = monthlyCal.value;
            const dateObj = new Date(`${dateStr}-01`);
            const isValid = !isNaN(dateObj.getTime()) && dateObj.toISOString().slice(0, 7) === dateStr;

            if (!isValid) {
                errorMsgMonthlyCal.innerHTML = '<div class="mb-2">' +
                    '<span>Invalid input. Please enter a valid input.</span>' +
                    '</div>';
                errorMsgMonthlyCal.style.color = "red";
                btnMonthlyCal.disabled = true;
                return false;
            }
            else {
                errorMsgMonthlyCal.innerHTML = " "
                btnMonthlyCal.disabled = false;
            }
        });
        function continueButton() {
            showErrorMsg.innerHTML = "";
            downloadBtn.disabled = false;
            var tempDate = toDateInput.value;
            toDateInput.value = fromDateInput.value;
            fromDateInput.value = tempDate;
            maxDate = new Date(new Date(tempDate).getTime() + 30 * 24 * 60 * 60 * 1000);
            if (new Date(toDateInput.value) > maxDate) {
                showErrorMsg.innerHTML = showErrorMsg.innerHTML = '<div class="mb-2">' +
                    '<span>Your selected date range cannot be greater than 31 days. Please reduce your date range.</span>' +
                    '</div>';
                showErrorMsg.style.color = "red";
                //toDateInput.value = maxDate.toISOString().split('T')[0];
                downloadBtn.disabled = true;
                return false;
            }
            else {
                //const fromDateString = encodeURIComponent(fromDateInput.value);
                //const toDateString = encodeURIComponent(toDateInput.value);
                //const url = `/api/sitecore/DataSync/DataDownload?value=${selectedValue}&fromDate=${fromDateString}&toDate=${toDateString}`;
                //window.location.href = url;
                return false;
            }

        }
        function OnSubmitDataDownloadForm() {
            if (radioBtn.checked) {
                downloadBtn.disabled = true;
                downloadBtn.value = 'Processing....'
            }
            return isValidDateRange(true);
        }
    }

    function isBusinessDay(date) {
        const dayOfWeek = date.getDay();
        const isWeekend = (dayOfWeek === 6) || (dayOfWeek === 0); // Saturday or Sunday
        // Add additional logic to check if it's a holiday or not
        return !isWeekend;
    }

    function getBeforeDateFromToday(numberOfbusinessDay) {
        const today = new Date();
        let businessDaysFound = 0;
        let currentDate = new Date(today);

        while (businessDaysFound <= numberOfbusinessDay) {
            if (isBusinessDay(currentDate)) {
                businessDaysFound++;
            }
            currentDate.setDate(currentDate.getDate() - 1);
        }
        return currentDate;
    }

    function oldsetIntialDate(value) {
        var currentDate = new Date();
        var numberOfDays = 1;
        var url = "/api/DataSync/GetMinBusinessDay?numberOfbusinessDay=";

        if (value == '1' || value == '2' || value == '3' || value == '4') {
            numberOfDays = 7;
        }
        else if (value == '8') {
            numberOfDays = 1;
        }
        else {
            numberOfDays = 11;
        }
        $.get(url + numberOfDays, function (obj) {
            currentDate = new Date(obj)
            toDateInput.value = getFormattedDate(currentDate);
            var previousDate = new Date(currentDate.getTime() - 30 * 24 * 60 * 60 * 1000);
            var maxDate = new Date(currentDate.getTime() + 1 * 24 * 60 * 60 * 1000);
            fromDateInput.value = getFormattedDate(previousDate);
            toDateInput.setAttribute('max', maxDate.toISOString().split('T')[0]);
            fromDateInput.setAttribute('max', maxDate.toISOString().split('T')[0]);
        });

    }

    function setIntialDate(value) {
        var currentDate = new Date();
        var url = "/api/DataSync/GetLastTradingDate?value=";

        $.get(url + value, function (obj) {

            currentDate = new Date(obj);
            currentDate.setHours(0, 0, 0, 0);

            if (value == 25) { //select the value of TPC parameters from EMA
                var defaultFrom = new Date(currentDate);
                defaultFrom.setDate(defaultFrom.getDate() - 30);
                fromDateInput.value = getFormattedDate(defaultFrom);
                toDateInput.value = getFormattedDate(currentDate);
                var maxSelectableDate = new Date(currentDate);
                maxSelectableDate.setDate(maxSelectableDate.getDate() + 90);
                fromDateInput.setAttribute('max', getFormattedDate(maxSelectableDate));
                toDateInput.setAttribute('max', getFormattedDate(maxSelectableDate));
            }
            else {
                toDateInput.value = getFormattedDate(currentDate);
                var previousDate = new Date(currentDate.getTime() - 30 * 24 * 60 * 60 * 1000);
                var maxDate = getFormattedDate(currentDate);
                fromDateInput.value = getFormattedDate(previousDate);
                toDateInput.setAttribute('max', maxDate);
                fromDateInput.setAttribute('max', maxDate);
            }
        });
    }


    function getFormattedDate(date) {
        const year = date.getFullYear();
        const month = String(date.getMonth() + 1).padStart(2, "0");
        const day = String(date.getDate()).padStart(2, "0");
        return `${year}-${month}-${day}`;
    }
}

$(document).ready(function () {
    //If URL for nems-pricing page has #meuc, update the dropdown of market data downloads
    var hashValue = $(location).attr('hash');
    if (hashValue === "#meuc") {
        const targetElement = document.getElementById('market-data-download');
        const chartHeight = $(".tab-content.tab-content-1").outerHeight();
        if (targetElement != null) {
            targetElement.scrollIntoView({
                behavior: 'smooth',
                top: targetElement.offsetTop - (chartHeight + 200)
            });
        }
        $('#datadownload').val("7").change();
    }
});