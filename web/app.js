const elements = {
  total: document.querySelector("#total-vehicles"),
  due: document.querySelector("#service-due"),
  healthy: document.querySelector("#healthy-vehicles"),
  average: document.querySelector("#average-wear"),
  rows: document.querySelector("#vehicle-rows"),
  count: document.querySelector("#vehicle-count"),
  search: document.querySelector("#vehicle-search"),
  filter: document.querySelector("#status-filter"),
  ring: document.querySelector("#health-ring"),
  score: document.querySelector("#health-score"),
  legendHealthy: document.querySelector("#legend-healthy"),
  legendDue: document.querySelector("#legend-due"),
  legendUnknown: document.querySelector("#legend-unknown"),
  rule: document.querySelector("#maintenance-rule"),
  updated: document.querySelector("#last-updated"),
  refresh: document.querySelector("#refresh-button"),
  toast: document.querySelector("#toast")
};

let fleetVehicles = [];
let toastTimer;

const numberFormat = new Intl.NumberFormat("en-US");
const formatKm = value => value == null ? "—" : `${numberFormat.format(value)} km`;
const escapeHtml = value => String(value).replace(/[&<>"']/g, character => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#039;"
})[character]);

function showToast(message) {
  elements.toast.textContent = message;
  elements.toast.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => elements.toast.classList.remove("show"), 2600);
}

function statusLabel(status) {
  return ({ healthy: "Healthy", due: "Service due", unknown: "Unknown" })[status] || "Unknown";
}

function renderRows() {
  const search = elements.search.value.trim().toLowerCase();
  const filter = elements.filter.value;
  const visible = fleetVehicles.filter(vehicle => {
    const matchesSearch = vehicle.id.toLowerCase().includes(search);
    const matchesFilter = filter === "all" || vehicle.status === filter;
    return matchesSearch && matchesFilter;
  });

  elements.count.textContent = `${visible.length} of ${fleetVehicles.length} vehicles`;
  if (!visible.length) {
    elements.rows.innerHTML = '<tr><td colspan="5" class="empty-state">No vehicles match your filters.</td></tr>';
    return;
  }

  elements.rows.innerHTML = visible.map(vehicle => {
    const wear = vehicle.wear_percent;
    const wearText = wear == null ? "N/A" : `${wear.toFixed(1)}%`;
    const wearWidth = wear == null ? 0 : Math.min(100, Math.max(0, wear));
    const wearClass = wear >= 100 ? "over" : wear >= 80 ? "high" : "";
    return `
      <tr>
        <td><span class="vehicle-id">${escapeHtml(vehicle.id)}</span></td>
        <td><span class="status-pill status-${vehicle.status}">${statusLabel(vehicle.status)}</span></td>
        <td>${formatKm(vehicle.odometer)}</td>
        <td><div class="wear-cell"><span>${wearText}</span><span class="wear-track"><span class="wear-fill ${wearClass}" style="display:block;width:${wearWidth}%"></span></span></div></td>
        <td>${vehicle.remaining_km == null ? "—" : formatKm(vehicle.remaining_km)}</td>
      </tr>`;
  }).join("");
}

function renderDashboard(data) {
  fleetVehicles = data.vehicles || [];
  const total = fleetVehicles.length;
  const due = fleetVehicles.filter(vehicle => vehicle.status === "due").length;
  const healthy = fleetVehicles.filter(vehicle => vehicle.status === "healthy").length;
  const unknown = fleetVehicles.filter(vehicle => vehicle.status === "unknown").length;
  const known = fleetVehicles.filter(vehicle => vehicle.wear_percent != null);
  const average = known.length
    ? known.reduce((sum, vehicle) => sum + vehicle.wear_percent, 0) / known.length
    : 0;
  const healthScore = total ? Math.round((healthy / total) * 100) : 0;

  elements.total.textContent = numberFormat.format(total);
  elements.due.textContent = numberFormat.format(due);
  elements.healthy.textContent = numberFormat.format(healthy);
  elements.average.innerHTML = `${average.toFixed(1)}<small>%</small>`;
  elements.score.textContent = `${healthScore}%`;
  elements.ring.style.background = `conic-gradient(var(--green) ${healthScore * 3.6}deg, #26364b 0deg)`;
  elements.legendHealthy.textContent = healthy;
  elements.legendDue.textContent = due;
  elements.legendUnknown.textContent = unknown;

  const rules = data.rules || {};
  elements.rule.textContent = `Service interval: ${numberFormat.format(rules.service_interval_km || 0)} km · Warning threshold: ${rules.warn_at_percent ?? "—"}%.`;
  renderRows();
  elements.updated.textContent = `Updated ${new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}`;
}

async function loadFleet(showMessage = false) {
  elements.refresh.disabled = true;
  elements.refresh.textContent = "…";
  try {
    const response = await fetch("/api/fleet", { cache: "no-store" });
    if (!response.ok) throw new Error(`API returned ${response.status}`);
    const data = await response.json();
    if (!Array.isArray(data.vehicles)) throw new Error("Unexpected fleet data format");
    renderDashboard(data);
    if (showMessage) showToast("Fleet data refreshed.");
  } catch (error) {
    elements.rows.innerHTML = '<tr><td colspan="5" class="empty-state">Could not load fleet data. Check that the FleetPulse server is running.</td></tr>';
    elements.count.textContent = "API unavailable";
    elements.updated.textContent = "Connection error";
    if (showMessage) showToast("Could not refresh fleet data.");
    console.error("FleetPulse API error:", error);
  } finally {
    elements.refresh.disabled = false;
    elements.refresh.textContent = "↻";
  }
}

elements.refresh.addEventListener("click", () => loadFleet(true));
elements.search.addEventListener("input", renderRows);
elements.filter.addEventListener("change", renderRows);

loadFleet();
