if ($(".block-pricing").length > 0) {
    var value = document.getElementById("chartValue").value;
    url = stUrl + value + "&fromDate=" + runDate + "&toDate=" + runDate;

    divName = divchartRT;
    chartName = chartRT;
    chartRealTime(value);
}
function updateElements() {
    const element1 = document.getElementById('divcurrentdate');
    //write code for update chart here

    scheduleNextUpdate();
}

function scheduleNextUpdate() {
    const currentDate = new Date();
    const currentHour = currentDate.getHours();
    const currentMinute = currentDate.getMinutes();

    let targetHour, targetMinute;

    if (currentMinute < 2) {
        targetHour = currentHour;
        targetMinute = 2;
    } else if (currentMinute < 32) {
        targetHour = currentHour;
        targetMinute = 32;
    } else {
        targetHour = (currentHour + 1) % 24;
        targetMinute = 2;
    }

    const nextUpdate = new Date();
    nextUpdate.setHours(targetHour, targetMinute, 0, 0);

    const delay = nextUpdate - currentDate;
    setTimeout(updateElements, delay);
}

// Schedule the first update
scheduleNextUpdate();