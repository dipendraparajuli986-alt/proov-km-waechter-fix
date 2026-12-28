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
  connection: document.querySelector("#connection-status"),
  systemHealth: document.querySelector("#system-health-label"),
  refresh: document.querySelector("#refresh-button"),
  toast: document.querySelector("#toast"),
  dialog: document.querySelector("#vehicle-dialog"),
  dialogClose: document.querySelector("#dialog-close"),
  detailContent: document.querySelector("#vehicle-detail-content")
};

let fleetVehicles = [];
let toastTimer;
let sortState = { key: "wear_percent", direction: "desc" };
let quickFilter = "all";
let warnThreshold = 80;
let isLoading = false;
let hasLoadedData = false;
const REFRESH_INTERVAL_MS = 30_000;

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

function getVisibleVehicles() {
  const search = elements.search.value.trim().toLowerCase();
  const filter = elements.filter.value;
  const statusOrder = { due: 0, healthy: 1, unknown: 2 };

  return fleetVehicles
    .filter(vehicle => {
      const matchesSearch = vehicle.id.toLowerCase().includes(search);
      const matchesFilter = filter === "all" || vehicle.status === filter;
      const matchesQuick = quickFilter === "attention"
        ? vehicle.wear_percent != null && vehicle.wear_percent >= warnThreshold
        : quickFilter === "all" || vehicle.status === quickFilter;
      return matchesSearch && matchesFilter && matchesQuick;
    })
    .sort((a, b) => {
      const left = a[sortState.key];
      const right = b[sortState.key];
      if (left == null && right == null) return 0;
      if (left == null) return 1;
      if (right == null) return -1;

      let comparison;
      if (sortState.key === "status") {
        comparison = statusOrder[left] - statusOrder[right];
      } else if (typeof left === "string") {
        comparison = left.localeCompare(right);
      } else {
        comparison = left - right;
      }
      return comparison * (sortState.direction === "asc" ? 1 : -1);
    });
}

function updateSortIndicators() {
  document.querySelectorAll(".sort-button").forEach(button => {
    const active = button.dataset.sort === sortState.key;
    button.querySelector("span").textContent = active
      ? sortState.direction === "asc" ? "↑" : "↓"
      : "";
    button.setAttribute("aria-label", `Sort by ${button.textContent.trim()}`);
    button.closest("th").setAttribute(
      "aria-sort",
      active ? sortState.direction === "asc" ? "ascending" : "descending" : "none"
    );
  });
}

function renderQuickViews() {
  const counts = {
    all: fleetVehicles.length,
    due: fleetVehicles.filter(vehicle => vehicle.status === "due").length,
    attention: fleetVehicles.filter(vehicle => vehicle.wear_percent != null && vehicle.wear_percent >= warnThreshold).length,
    unknown: fleetVehicles.filter(vehicle => vehicle.status === "unknown").length,
    healthy: fleetVehicles.filter(vehicle => vehicle.status === "healthy").length
  };
  document.querySelectorAll("[data-quick-filter]").forEach(button => {
    const active = button.dataset.quickFilter === quickFilter;
    button.setAttribute("aria-pressed", String(active));
    const count = button.querySelector("[data-filter-count]");
    if (count) count.textContent = numberFormat.format(counts[button.dataset.quickFilter] ?? 0);
  });
}

function renderRows() {
  const visible = getVisibleVehicles();
  renderQuickViews();
  elements.count.textContent = `${visible.length} of ${fleetVehicles.length} vehicles`;
  updateSortIndicators();

  if (!visible.length) {
    elements.rows.innerHTML = '<tr><td colspan="5" class="empty-state">No vehicles match your filters. <button class="empty-reset" type="button" data-clear-empty>Clear filters</button></td></tr>';
    return;
  }

  elements.rows.innerHTML = visible.map(vehicle => {
    const wear = vehicle.wear_percent;
    const wearText = wear == null ? "N/A" : `${wear.toFixed(1)}%`;
    const wearWidth = wear == null ? 0 : Math.min(100, Math.max(0, wear));
    const wearClass = wear >= 100 ? "over" : wear >= warnThreshold ? "high" : "";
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

function csvCell(value) {
  let text = value == null ? "" : String(value);
  if (/^[=+@-]/.test(text)) text = `'${text}`;
  return `"${text.replace(/"/g, '""')}"`;
}

function exportVisibleVehicles() {
  const visible = getVisibleVehicles();
  if (!visible.length) {
    showToast("There are no vehicles to export.");
    return;
  }

  const columns = [
    ["Vehicle ID", "id"],
    ["Status", "status"],
    ["Odometer (km)", "odometer"],
    ["Last service (km)", "last_service_km"],
    ["Distance since service (km)", "distance_since_service"],
    ["Service wear (%)", "wear_percent"],
    ["Remaining (km)", "remaining_km"]
  ];
  const lines = [
    columns.map(([label]) => csvCell(label)).join(","),
    ...visible.map(vehicle =>
      columns.map(([, key]) => csvCell(vehicle[key])).join(",")
    )
  ];
  const blob = new Blob(["\uFEFF", lines.join("\r\n")], {
    type: "text/csv;charset=utf-8;"
  });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `fleetpulse-vehicles-${new Date().toISOString().slice(0, 10)}.csv`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  showToast(`Exported ${visible.length} vehicle records.`);
}

function renderOperations(data) {
  const vehicleSelect = document.querySelector("#maintenance-vehicle");
  const selected = vehicleSelect.value;
  vehicleSelect.innerHTML = '<option value="">Select vehicle</option>' + fleetVehicles
    .slice().sort((a, b) => a.id.localeCompare(b.id))
    .map(vehicle => `<option value="${escapeHtml(vehicle.id)}">${escapeHtml(vehicle.id)}</option>`).join("");
  if (fleetVehicles.some(vehicle => vehicle.id === selected)) vehicleSelect.value = selected;

  const history = (data.history || []).slice().reverse();
  document.querySelector("#history-count").textContent = `${history.length} record${history.length === 1 ? "" : "s"}`;
  document.querySelector("#maintenance-history").innerHTML = history.length
    ? history.slice(0, 8).map(event => `<tr><td>${escapeHtml(event.date)}</td><td>${escapeHtml(event.vehicle_id)}</td><td>${formatKm(event.odometer_km)}</td><td>${escapeHtml(event.note || "Maintenance completed")}</td></tr>`).join("")
    : '<tr><td colspan="4" class="empty-state">No maintenance events recorded yet.</td></tr>';
}

async function submitOperation(url, payload) {
  const response = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload)
  });
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || "Operation failed");
  await loadFleet();
  return result;
}

async function loadAnalytics() {
  const rows = document.querySelector("#analytics-rows");
  try {
    const response = await fetch("/api/analytics", { cache: "no-store" });
    if (!response.ok) throw new Error(`Analytics API returned ${response.status}`);
    const data = await response.json();
    document.querySelector("#analytics-sample").textContent =
      `${numberFormat.format(data.sample_size)} historical vehicles · ${numberFormat.format(data.historical_breakdowns)} breakdowns`;
    document.querySelector("#analytics-method").textContent = data.method;
    document.querySelector("#analytics-disclaimer").textContent = data.interpretation;
    rows.innerHTML = data.highest_risk.map((item, index) => `<tr>
      <td>${index + 1}</td><td><strong>${escapeHtml(item.vehicle_id)}</strong></td>
      <td><div class="risk-score"><span>${item.risk_score.toFixed(1)}</span><span class="risk-track"><span style="width:${Math.min(100, item.risk_score)}%"></span></span></div></td>
      <td>${numberFormat.format(item.km_since_service)} km</td><td>${numberFormat.format(item.avg_daily_km)}</td>
      <td>${Math.round(item.load_factor * 100)}%</td><td>${item.historical_breakdown ? "Yes" : "No"}</td>
    </tr>`).join("");
  } catch (error) {
    document.querySelector("#analytics-sample").textContent = "Analysis unavailable";
    rows.innerHTML = '<tr><td colspan="7" class="empty-state">Historical analysis could not be loaded.</td></tr>';
    console.error("FleetPulse analytics error:", error);
  }
}

function renderDashboard(data) {
  fleetVehicles = data.vehicles || [];\n  renderOperations(data);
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
  warnThreshold = Number(rules.warn_at_percent ?? 80);
  elements.rule.textContent = `Service interval: ${numberFormat.format(rules.service_interval_km || 0)} km · Warning threshold: ${rules.warn_at_percent ?? "—"}%.`;
  renderRows();
  elements.updated.textContent = `Updated ${new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}`;
}

function setConnectionState(state, message) {
  elements.connection.classList.remove("is-connecting", "is-online", "is-stale");
  elements.connection.classList.add(`is-${state}`);
  elements.connection.lastChild.textContent = ` ${message}`;
  elements.systemHealth.textContent = ({
    connecting: "Connecting to API",
    online: "System operational",
    stale: "API connection issue"
  })[state] || "API status unknown";
  const dot = document.querySelector(".status-dot");
  dot.classList.remove("is-connecting", "is-online", "is-stale");
  dot.classList.add(`is-${state}`);
}

async function loadFleet(showMessage = false) {
  if (isLoading) return;
  isLoading = true;
  elements.refresh.disabled = true;
  elements.refresh.textContent = "…";

  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 8000);

  try {
    const response = await fetch("/api/fleet", {
      cache: "no-store",
      signal: controller.signal
    });
    if (!response.ok) throw new Error(`API returned ${response.status}`);
    const data = await response.json();
    if (!Array.isArray(data.vehicles) || !data.rules) {
      throw new Error("Unexpected fleet data format");
    }

    renderDashboard(data);
    hasLoadedData = true;
    setConnectionState("online", "CONNECTED");
    if (showMessage) showToast("Fleet data refreshed.");
  } catch (error) {
    setConnectionState("stale", "CONNECTION ISSUE");
    if (!hasLoadedData) {
      elements.rows.innerHTML = '<tr><td colspan="5" class="empty-state">Could not load fleet data. Check that the FleetPulse server is running.</td></tr>';
      elements.count.textContent = "API unavailable";
      elements.updated.textContent = "Connection error";
    } else {
      elements.updated.textContent = "Refresh failed · showing last successful data";
    }
    if (showMessage) showToast("Refresh failed. Showing the last available data.");
    console.error("FleetPulse API error:", error);
  } finally {
    clearTimeout(timeout);
    isLoading = false;
    elements.refresh.disabled = false;
    elements.refresh.textContent = "↻";
  }
}

document.querySelector("#add-vehicle-form").addEventListener("submit", async event => {
  event.preventDefault();
  const form = event.currentTarget;
  const values = new FormData(form);
  const payload = {
    id: values.get("id"),
    odometer: Number(values.get("odometer")),
    last_service_km: values.get("last_service_km") === "" ? null : Number(values.get("last_service_km"))
  };
  try {
    await submitOperation("/api/vehicles", payload);
    form.reset();
    showToast("Vehicle added to the fleet.");
  } catch (error) {
    showToast(error.message);
  }
});

document.querySelector("#maintenance-form").addEventListener("submit", async event => {
  event.preventDefault();
  const form = event.currentTarget;
  const values = new FormData(form);
  const vehicleId = values.get("vehicle_id");
  if (!vehicleId) return;
  try {
    await submitOperation(`/api/vehicles/${encodeURIComponent(vehicleId)}/maintenance`, {
      note: values.get("note")
    });
    form.reset();
    showToast("Maintenance recorded.");
  } catch (error) {
    showToast(error.message);
  }
});

elements.refresh.addEventListener("click", () => loadFleet(true));
document.querySelector("#export-button").addEventListener("click", exportVisibleVehicles);
document.querySelector("#print-button").addEventListener("click", () => window.print());
document.querySelector("thead").addEventListener("click", event => {
  const button = event.target.closest("[data-sort]");
  if (!button) return;
  const key = button.dataset.sort;
  sortState = {
    key,
    direction: sortState.key === key && sortState.direction === "asc" ? "desc" : "asc"
  };
  renderRows();
});
elements.search.addEventListener("input", renderRows);
elements.filter.addEventListener("change", () => {
  quickFilter = elements.filter.value;
  renderRows();
});
document.querySelector(".metrics-grid").addEventListener("click", event => {
  const card = event.target.closest("[data-metric-filter]");
  if (!card) return;
  quickFilter = card.dataset.metricFilter;
  elements.filter.value = quickFilter;
  elements.search.value = "";
  renderRows();
  document.querySelector("#vehicles").scrollIntoView({ behavior: "smooth", block: "start" });
});

document.querySelector(".quick-views").addEventListener("click", event => {
  const button = event.target.closest("[data-quick-filter]");
  if (!button) return;
  quickFilter = button.dataset.quickFilter;
  elements.filter.value = quickFilter === "attention" ? "all" : quickFilter;
  renderRows();
});
document.querySelector("#clear-filters").addEventListener("click", () => {
  elements.search.value = "";
  elements.filter.value = "all";
  quickFilter = "all";
  renderRows();
  elements.search.focus();
});
elements.rows.addEventListener("click", event => {
  if (event.target.closest("[data-clear-empty]")) {
    elements.search.value = "";
    elements.filter.value = "all";
    quickFilter = "all";
    renderRows();
    elements.search.focus();
    return;
  }
  const button = event.target.closest("[data-vehicle-id]");
  if (button) openVehicleDetails(button.dataset.vehicleId);
});
elements.dialogClose.addEventListener("click", () => elements.dialog.close());
elements.dialog.addEventListener("click", event => {
  if (event.target === elements.dialog) elements.dialog.close();
});

loadFleet();
setInterval(() => {
  if (!document.hidden) loadFleet();
}, REFRESH_INTERVAL_MS);

document.addEventListener("keydown", event => {
  const target = event.target;
  const isTyping = target instanceof HTMLElement && (
    target.isContentEditable || ["INPUT", "SELECT", "TEXTAREA"].includes(target.tagName)
  );
  if (isTyping || event.altKey || event.ctrlKey || event.metaKey) return;

  if (event.key === "/") {
    event.preventDefault();
    elements.search.focus();
  } else if (event.key.toLowerCase() === "r") {
    loadFleet(true);
  } else if (event.key.toLowerCase() === "e") {
    exportVisibleVehicles();
  }
});

document.addEventListener("visibilitychange", () => {
  if (!document.hidden) loadFleet();
});
