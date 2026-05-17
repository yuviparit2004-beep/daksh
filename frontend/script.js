function analyze() {

    let lat = parseFloat(document.getElementById("lat").value);
    let lon = parseFloat(document.getElementById("lon").value);

    if(isNaN(lat) || isNaN(lon)){
        alert("Please enter valid coordinates");
        return;
    }

    fetch('/analyze', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({lat: lat, lon: lon})
    })
    .then(res => {
        if(!res.ok) throw new Error('Server returned ' + res.status);
        return res.json();
    })
    .then(data => {

        // ✅ TEXT RESULT
        document.getElementById("result").innerHTML = `
        📍 ${data.village}, ${data.taluka} <br>
        🌊 Risk: <b>${data.risk}</b>
        `;

        // ✅ MAP MARKER
        if(typeof marker !== "undefined" && marker){
            map.removeLayer(marker);
        }

        marker = L.marker([lat, lon]).addTo(map);

        marker.bindPopup(`
        Village: ${data.village}<br>
        Taluka: ${data.taluka}<br>
        Risk: ${data.risk}
        `).openPopup();

        map.setView([lat, lon], 12);

        // ✅ UPDATE PIE CHART
        if(data.risk=="Low"){
            pieChart.data.datasets[0].data=[1,0,0];
        }
        else if(data.risk=="Medium"){
            pieChart.data.datasets[0].data=[0,1,0];
        }
        else{
            pieChart.data.datasets[0].data=[0,0,1];
        }
        pieChart.update();

        // ✅ UPDATE BAR CHART
        let val = parseFloat(data.value || 0);
        barChart.data.datasets[0].data=[val];
        barChart.update();

    })
    .catch(err => {
        alert("Error connecting to backend: " + err.message);
    });
}
