let chaos = false;
let currentRoutesData = null;
let selectedRouteId = null;
let charts = {};

eel.expose(update_progress);
function update_progress(n) {
    const bar = document.getElementById('progress-bar');
    const txt = document.getElementById('progress-text');
    if (bar) bar.style.width = n + '%';
    if (txt) txt.innerText = n + '%';
}

// --- UI LOGIC ---
function toggleSidebar() {
    document.getElementById('sidebar').classList.toggle('collapsed');
}

function switchView(v) {
    document.querySelectorAll('.vs-btn').forEach(b => b.classList.remove('active'));
    document.getElementById('vs-' + v).classList.add('active');

    document.getElementById('view-map').style.display = v === 'map' ? 'block' : 'none';
    document.getElementById('view-dashboard').style.display = v === 'dash' ? 'block' : 'none';

    if (v === 'dash') {
        updateHistory();
        if (currentRoutesData) updateDashboard();
    }
}

// --- GLOBAL EXPORTS ---
window.selectAirport = function (c, t) {
    const el = document.getElementById(t === 'origin' ? 'origin' : 'dest');
    el.value = c;
    el.style.borderColor = 'var(--primary)';
    setTimeout(() => el.style.borderColor = 'var(--border)', 500);

    // If sidebar is collapsed, open it to show the input
    const sb = document.getElementById('sidebar');
    if (sb.classList.contains('collapsed')) sb.classList.remove('collapsed');

    if (document.getElementById('origin').value && document.getElementById('dest').value) runRoute();
};

// --- LOGIN ---
document.addEventListener('DOMContentLoaded', () => {
    const pInput = document.getElementById('p');
    if (pInput) {
        pInput.addEventListener('keypress', e => { if (e.key === 'Enter') login(); });
    }
});

async function login() {
    const u = document.getElementById('u').value;
    const p = document.getElementById('p').value;
    if (await eel.check_login(u, p)()) {
        document.getElementById('login-screen').style.display = 'none';
        document.getElementById('app-container').style.display = 'flex';
        document.getElementById('user-display').innerText = u.toUpperCase();
        document.getElementById('map-frame').src = (await eel.init_map()()) + "?t=" + Date.now();
        updateHistory();
    } else {
        document.getElementById('login-msg').innerText = "ACCESS DENIED";
    }
}

// --- ROUTE LOGIC ---
async function runRoute() {
    const o = document.getElementById('origin').value;
    const d = document.getElementById('dest').value;
    if (!o || !d) return;

    document.getElementById('loading').style.display = 'flex';
    const res = await eel.request_route(o, d, chaos)();

    if (res.status === 'success') {
        currentRoutesData = res.routes;
        selectedRouteId = null;
        renderRouteList(res.routes);

        // Auto switch to map if needed, but keep sidebar list
        if (document.getElementById('view-dashboard').style.display === 'block') {
            switchView('map');
        }

        // Update map layers - Show ALL by default
        const m = true;
        const a = true;
        document.getElementById('map-frame').src = (await eel.update_layers(m, a, null)()) + "?t=" + Date.now();
    } else {
        alert(res.msg);
    }
    document.getElementById('loading').style.display = 'none';
}

function renderRouteList(routes) {
    const container = document.getElementById('route-list-container');
    const content = document.getElementById('route-list-content');
    container.style.display = 'block';
    content.innerHTML = '';

    routes.forEach((r, i) => {
        const isBest = i === 0;
        content.innerHTML += `
        <div id="card-${r.id}" class="route-card ${isBest ? 'best' : ''}" onclick="selectRoute('${r.id}')">
            <div class="rc-top">
                <span style="color:${isBest ? 'var(--primary)' : 'white'}">${r.Route_Type}</span>
                <span>${r.Total_Time_fmt}</span>
            </div>
            <div class="rc-mid">${r.Route_IATA}</div>
            <div class="rc-bot">
                <span>${r.Total_Distance_km} km</span>
                <span>#${r.Route_Rank}</span>
            </div>
        </div>`;
    });
}

function selectRoute(id) {
    selectedRouteId = id;
    document.querySelectorAll('.route-card').forEach(c => c.classList.remove('active'));
    const card = document.getElementById('card-' + id);
    if (card) card.classList.add('active');

    if (document.getElementById('view-dashboard').style.display === 'block') {
        updateDashboard();
    } else {
        // In Map View: Highlight the route on the map without switching
        updateMapHighlight(id);
    }
}

async function updateMapHighlight(id) {
    // Show main and aux, but highlight specific ID
    const url = await eel.update_layers(true, true, id)();
    document.getElementById('map-frame').src = url + "?t=" + Date.now();
}

function toggleChaos() {
    chaos = !chaos;
    const btn = document.getElementById('btn-chaos');
    if (chaos) {
        btn.classList.add('active');
        btn.innerText = "CHAOS ACTIVE";
    } else {
        btn.classList.remove('active');
        btn.innerText = "CHAOS MODE";
    }

    // Auto-calculate if inputs are present
    if (document.getElementById('origin').value && document.getElementById('dest').value) {
        runRoute();
    }
}

// --- DASHBOARD ---
function updateDashboard() {
    if (!currentRoutesData) return;

    let target = currentRoutesData[0];
    if (selectedRouteId) {
        const found = currentRoutesData.find(r => r.id === selectedRouteId);
        if (found) target = found;
    }

    // KPIs
    const dist = target.Total_Distance_km;
    const fuel = Math.round(dist * 12);
    document.getElementById('k-dist').innerHTML = dist.toLocaleString() + ' <span style="font-size:1rem; color:#666">km</span>';
    document.getElementById('k-fuel').innerHTML = fuel.toLocaleString() + ' <span style="font-size:1rem; color:#666">L</span>';
    document.getElementById('k-type').innerText = target.Route_Type;

    // Money Logic
    const mainRoute = currentRoutesData[0];
    const worst = currentRoutesData.reduce((p, c) => p.Total_Distance_km > c.Total_Distance_km ? p : c);
    const cm = document.getElementById('card-money');

    if (target.Route_Rank === 1) {
        const saved = Math.round((worst.Total_Distance_km - dist) * 12 * 0.85);
        document.getElementById('title-money').innerText = "Savings";
        document.getElementById('k-money').innerText = "$ " + saved.toLocaleString();
        document.getElementById('sub-money').innerText = "vs Worst Option";
        cm.style.borderColor = 'var(--success)';
        document.getElementById('k-money').style.color = 'var(--success)';
    } else {
        const lost = Math.round((dist - mainRoute.Total_Distance_km) * 12 * 0.85);
        document.getElementById('title-money').innerText = "Extra Cost";
        document.getElementById('k-money').innerText = "$ " + lost.toLocaleString();
        document.getElementById('sub-money').innerText = "vs Main Route";
        cm.style.borderColor = 'var(--danger)';
        document.getElementById('k-money').style.color = 'var(--danger)';
    }

    renderCharts(target);
}

function renderCharts(target) {
    // 1. Bar Chart (Distances)
    const ctxBar = document.getElementById('barChart').getContext('2d');
    if (charts.bar) charts.bar.destroy();
    charts.bar = new Chart(ctxBar, {
        type: 'bar',
        data: {
            labels: currentRoutesData.map(r => r.Route_Type.replace("Rota Principal", "Main").replace("Alternativa", "Alt")),
            datasets: [{
                label: 'Distance',
                data: currentRoutesData.map(r => r.Total_Distance_km),
                backgroundColor: currentRoutesData.map(r => r.id === target.id ? '#00f3ff' : '#333'),
                borderRadius: 4
            }]
        },
        options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false } }, scales: { x: { grid: { display: false }, ticks: { color: '#888' } }, y: { grid: { color: '#222' }, ticks: { color: '#888' } } } }
    });

    // 2. Doughnut (Cost Breakdown - Simulated)
    const ctxDon = document.getElementById('doughnutChart').getContext('2d');
    if (charts.don) charts.don.destroy();
    const fuelCost = Math.round(target.Total_Distance_km * 12 * 0.85);
    const crewCost = Math.round(fuelCost * 0.4);
    const fees = Math.round(fuelCost * 0.2);
    charts.don = new Chart(ctxDon, {
        type: 'doughnut',
        data: {
            labels: ['Fuel', 'Crew', 'Fees'],
            datasets: [{
                data: [fuelCost, crewCost, fees],
                backgroundColor: ['#00f3ff', '#ffa502', '#ff4757'],
                borderWidth: 0
            }]
        },
        options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { position: 'right', labels: { color: '#ccc' } } } }
    });

    // 3. Line Chart (Flight Profile - Simulated)
    const ctxLine = document.getElementById('lineChart').getContext('2d');
    if (charts.line) charts.line.destroy();
    // Generate fake profile data
    const points = 10;
    const profile = Array.from({ length: points }, (_, i) => {
        if (i === 0 || i === points - 1) return 0;
        return 30000 + Math.random() * 5000;
    });
    charts.line = new Chart(ctxLine, {
        type: 'line',
        data: {
            labels: Array.from({ length: points }, (_, i) => i * 10 + '%'),
            datasets: [{
                label: 'Altitude (ft)',
                data: profile,
                borderColor: '#00ff9d',
                backgroundColor: 'rgba(0, 255, 157, 0.1)',
                fill: true,
                tension: 0.4
            }]
        },
        options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false } }, scales: { x: { grid: { display: false }, ticks: { color: '#888' } }, y: { grid: { color: '#222' }, ticks: { color: '#888' } } } }
    });
}

async function updateHistory() {
    try {
        const d = await eel.get_dashboard_data()();
        const tb = document.getElementById('history-table-body');
        tb.innerHTML = '';
        d.recent_trips.forEach(t => {
            tb.innerHTML += `<tr><td>${t.Date.split(' ')[1]}</td><td>${t.Origin}</td><td>${t.Dest}</td><td>${t.Total_Dist}</td><td style="color:${t.Savings_km > 0 ? 'var(--success)' : '#666'}">${t.Savings_km > 0 ? 'SAVED' : 'STD'}</td></tr>`;
        });
    } catch (e) { }
}
