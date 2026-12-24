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
  toast: document.querySelector("#toast"),
  dialog: document.querySelector("#vehicle-dialog"),
  dialogClose: document.querySelector("#dialog-close"),
  detailContent: document.querySelector("#vehicle-detail-content")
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
  return ({ healthy: "Healthy", due: "Service due", unknown: "Unknown history" })[status] || "Unknown";
}

function openVehicleDetails(vehicleId) {
  const vehicle = fleetVehicles.find(item => item.id === vehicleId);
  if (!vehicle) return;

  const wear = vehicle.wear_percent;
  const wearText = wear == null ? "Not available" : `${wear.toFixed(1)}%`;
  const wearNote = wear == null
    ? "Service history is not available for this vehicle."
    : `${formatKm(vehicle.distance_since_service)} since last service`;
  const remainingText = vehicle.remaining_km == null
    ? "Not available"
    : vehicle.remaining_km === 0 && wear >= 100
      ? "Service interval reached"
      : formatKm(vehicle.remaining_km);
  const lastServiceText = vehicle.last_service_km == null
    ? "Not recorded"
    : formatKm(vehicle.last_service_km);

  elements.detailContent.innerHTML = `
    <div class="detail-summary">
      <div><span class="detail-label">Vehicle ID</span><strong>${escapeHtml(vehicle.id)}</strong></div>
      <span class="status-pill status-${vehicle.status}">${statusLabel(vehicle.status)}</span>
    </div>
    <div class="detail-grid">
      <div class="detail-item"><span class="detail-label">Odometer</span><strong>${formatKm(vehicle.odometer)}</strong></div>
      <div class="detail-item"><span class="detail-label">Last service reading</span><strong>${lastServiceText}</strong></div>
      <div class="detail-item"><span class="detail-label">Service wear</span><strong>${wearText}</strong><small>${wearNote}</small></div>
      <div class="detail-item"><span class="detail-label">Distance remaining</span><strong>${remainingText}</strong></div>
    </div>
    <p class="detail-note">${vehicle.status === "unknown"
      ? "A last-service odometer reading is missing. Add a verified service reading to calculate maintenance wear."
      : "Maintenance status is calculated from the configured service interval and warning threshold. This record is read-only."}</p>
  `;
  elements.dialog.showModal();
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
        <td><button class="vehicle-link" type="button" data-vehicle-id="${escapeHtml(vehicle.id)}" aria-label="View details for ${escapeHtml(vehicle.id)}">${escapeHtml(vehicle.id)}</button></td>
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
elements.rows.addEventListener("click", event => {
  const button = event.target.closest("[data-vehicle-id]");
  if (button) openVehicleDetails(button.dataset.vehicleId);
});
elements.dialogClose.addEventListener("click", () => elements.dialog.close());
elements.dialog.addEventListener("click", event => {
  if (event.target === elements.dialog) elements.dialog.close();
});

loadFleet();
