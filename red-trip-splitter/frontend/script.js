const API_BASE = window.RED_API_BASE || "http://127.0.0.1:8000";

const state = {
  trips: [],
  currentTripId: null,
  currentTrip: null,
  currentExpenses: [],
  currentBalances: null,
  currentSettlements: null,
  currentInsights: null,
  currentTab: "overview",
  draftMembers: [],
  categoryFilter: "ALL",
  charts: {
    category: null,
    member: null,
  },
  locks: {
    creatingTrip: false,
    addingExpense: false,
    addingMember: false,
    payingIds: new Set(),
  },
};

/* ---------- Utilities ---------- */
function escapeHtml(str) {
  return String(str ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function formatINR(amount, showSign = false) {
  const num = Number(amount || 0);
  const absFormatted = new Intl.NumberFormat("en-IN", {
    minimumFractionDigits: num % 1 === 0 ? 0 : 2,
    maximumFractionDigits: 2,
  }).format(Math.abs(num));

  if (showSign) {
    if (num > 0) return `+₹${absFormatted}`;
    if (num < 0) return `-₹${absFormatted}`;
  } else if (num < 0) {
    return `-₹${absFormatted}`;
  }
  return `₹${absFormatted}`;
}

function showToast(message, type = "success") {
  const container = document.getElementById("toastContainer");
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = message;
  container.appendChild(el);
  setTimeout(() => {
    el.remove();
  }, 3600);
}

async function apiRequest(path, options = {}) {
  const url = `${API_BASE}${path}`;
  const res = await fetch(url, {
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    },
    ...options,
  });

  let data = null;
  try {
    data = await res.json();
  } catch (_) {
    data = null;
  }

  if (!res.ok) {
    const detail =
      (data && (typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail))) ||
      `Request failed (${res.status})`;
    throw new Error(detail);
  }
  return data;
}

/* ---------- Navigation & Routing ---------- */
function setView(viewName) {
  document.getElementById("viewDashboard").classList.toggle("hidden", viewName !== "dashboard");
  document.getElementById("viewCreateTrip").classList.toggle("hidden", viewName !== "create");
  document.getElementById("viewTripDetail").classList.toggle("hidden", viewName !== "trip");

  document.getElementById("navDashboardBtn").classList.toggle("active", viewName === "dashboard");
  document.getElementById("navCreateBtn").classList.toggle("active", viewName === "create");

  closeMobileSidebar();
}

function navigateTo(hash) {
  if (window.location.hash !== hash) {
    window.location.hash = hash;
  } else {
    handleRouteChange();
  }
}

async function handleRouteChange() {
  const raw = (window.location.hash || "#/dashboard").replace(/^#\/?/, "");
  const parts = raw.split("/").filter(Boolean);

  if (parts[0] === "create") {
    setView("create");
    initCreateTripDefaults();
    renderSidebarTrips();
    return;
  }

  if (parts[0] === "trip" && parts[1]) {
    const tripId = parts[1];
    const allowedTabs = ["overview", "expenses", "balances", "settlements", "insights"];
    const tab = allowedTabs.includes(parts[2]) ? parts[2] : "overview";
    state.currentTripId = tripId;
    state.currentTab = tab;
    setView("trip");
    await loadAndRenderTrip(tripId, tab);
    return;
  }

  state.currentTripId = null;
  setView("dashboard");
  await loadAndRenderDashboard();
}

function closeMobileSidebar() {
  document.getElementById("sidebar").classList.remove("open");
  document.getElementById("sidebarBackdrop").classList.add("hidden");
}

/* ---------- API Health & Sidebar ---------- */
async function checkBackendHealth() {
  const pill = document.getElementById("apiStatusPill");
  const text = document.getElementById("apiStatusText");
  try {
    await apiRequest("/health");
    pill.classList.add("online");
    pill.classList.remove("offline");
    text.textContent = "Backend API Connected";
  } catch (_) {
    pill.classList.add("offline");
    pill.classList.remove("online");
    text.textContent = "Backend API Offline";
  }
}

function renderSidebarTrips() {
  const container = document.getElementById("sidebarTripsList");
  if (!state.trips.length) {
    container.innerHTML = `<div class="muted-text" style="padding: 6px 12px; color: #64748b; font-size: 0.8rem;">No trips yet</div>`;
    return;
  }

  container.innerHTML = state.trips
    .map((t) => {
      const isActive = state.currentTripId === t.id;
      const dotClass = t.status === "Settled" ? "settled" : "";
      return `
        <button class="sidebar-trip-item ${isActive ? "active" : ""}" data-trip-id="${escapeHtml(t.id)}">
          <span class="sidebar-trip-name">${escapeHtml(t.name)}</span>
          <span class="sidebar-trip-dot ${dotClass}" title="${escapeHtml(t.status)}"></span>
        </button>
      `;
    })
    .join("");

  container.querySelectorAll(".sidebar-trip-item").forEach((btn) => {
    btn.addEventListener("click", () => {
      navigateTo(`#/trip/${btn.dataset.tripId}/overview`);
    });
  });
}

/* ---------- Screen 1: Main Dashboard ---------- */
async function loadAndRenderDashboard() {
  try {
    const data = await apiRequest("/trips");
    state.trips = data.trips || [];

    document.getElementById("kpiTotalTrips").textContent = String(data.total_trips ?? 0);
    document.getElementById("kpiTotalExpenses").textContent = formatINR(data.total_expenses_across_trips ?? 0);
    document.getElementById("kpiActiveTrips").textContent = String(data.active_trips ?? 0);
    document.getElementById("tripsCountLabel").textContent = `${state.trips.length} trip${state.trips.length === 1 ? "" : "s"}`;

    renderSidebarTrips();
    renderTripsGrid();
  } catch (err) {
    showToast(`Failed to load trips: ${err.message}`, "error");
  }
}

function renderTripsGrid() {
  const grid = document.getElementById("tripsGrid");
  if (!state.trips.length) {
    grid.innerHTML = `
      <div class="empty-state" style="grid-column: 1 / -1;">
        No trips found. Click <strong>"+ Create New Trip"</strong> to start tracking group expenses.
      </div>
    `;
    return;
  }

  // Show newest created trips first
  const ordered = [...state.trips].reverse();
  grid.innerHTML = ordered
    .map((t) => {
      const badgeClass = t.status === "Settled" ? "settled" : "active";
      return `
        <article class="trip-card" data-trip-id="${escapeHtml(t.id)}" tabindex="0" role="button">
          <div class="trip-card-top">
            <div>
              <h4 class="trip-card-name">${escapeHtml(t.name)}</h4>
              <p class="trip-card-dest">📍 ${escapeHtml(t.destination)}</p>
            </div>
            <span class="status-badge ${badgeClass}">${escapeHtml(t.status)}</span>
          </div>
          <div class="trip-card-metrics">
            <div>
              <div class="trip-metric-label">Members</div>
              <div class="trip-metric-value">${t.member_count}</div>
            </div>
            <div>
              <div class="trip-metric-label">Total Expenditure</div>
              <div class="trip-metric-value text-accent">${formatINR(t.total_expenditure)}</div>
            </div>
          </div>
          <div class="trip-card-footer">
            <span>${escapeHtml(t.start_date)} → ${escapeHtml(t.end_date)}</span>
            <span>${t.expense_count} expense${t.expense_count === 1 ? "" : "s"}</span>
          </div>
        </article>
      `;
    })
    .join("");

  grid.querySelectorAll(".trip-card").forEach((card) => {
    const open = () => navigateTo(`#/trip/${card.dataset.tripId}/overview`);
    card.addEventListener("click", open);
    card.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        open();
      }
    });
  });
}

/* ---------- Screen 2: Create Trip ---------- */
function initCreateTripDefaults() {
  const startInput = document.getElementById("tripStartDateInput");
  const endInput = document.getElementById("tripEndDateInput");
  if (!startInput.value) {
    const today = new Date().toISOString().slice(0, 10);
    startInput.value = today;
    endInput.value = today;
  }
  renderDraftMemberChips();
}

function addDraftMembersFromInput() {
  const input = document.getElementById("memberNameInput");
  const raw = input.value.trim();
  if (!raw) return;

  const candidates = raw.split(",").map((s) => s.trim()).filter(Boolean);
  let addedCount = 0;
  for (const name of candidates) {
    const exists = state.draftMembers.some((m) => m.toLowerCase() === name.toLowerCase());
    if (!exists) {
      state.draftMembers.push(name);
      addedCount++;
    }
  }
  input.value = "";
  renderDraftMemberChips();
  if (addedCount === 0 && candidates.length > 0) {
    showToast("Member name already added", "error");
  }
}

function renderDraftMemberChips() {
  const container = document.getElementById("memberChipsContainer");
  if (!state.draftMembers.length) {
    container.innerHTML = `<span class="muted-text">No members added yet (you can also add members later inside the trip).</span>`;
    return;
  }
  container.innerHTML = state.draftMembers
    .map(
      (name, idx) => `
      <span class="member-chip">
        <span>${escapeHtml(name)}</span>
        <button type="button" class="chip-remove" data-idx="${idx}" aria-label="Remove ${escapeHtml(name)}">×</button>
      </span>
    `
    )
    .join("");

  container.querySelectorAll(".chip-remove").forEach((btn) => {
    btn.addEventListener("click", () => {
      const idx = Number(btn.dataset.idx);
      state.draftMembers.splice(idx, 1);
      renderDraftMemberChips();
    });
  });
}

async function handleCreateTripSubmit(e) {
  e.preventDefault();
  if (state.locks.creatingTrip) return;

  // Also absorb any un-clicked text still sitting in memberNameInput
  if (document.getElementById("memberNameInput").value.trim()) {
    addDraftMembersFromInput();
  }

  const name = document.getElementById("tripNameInput").value.trim();
  const destination = document.getElementById("tripDestinationInput").value.trim();
  const startDate = document.getElementById("tripStartDateInput").value;
  const endDate = document.getElementById("tripEndDateInput").value;

  if (!name || !destination || !startDate || !endDate) {
    showToast("Please fill in trip name, destination, start date, and end date.", "error");
    return;
  }
  if (endDate < startDate) {
    showToast("End date cannot be earlier than start date.", "error");
    return;
  }

  const submitBtn = document.getElementById("submitCreateTripBtn");
  state.locks.creatingTrip = true;
  submitBtn.disabled = true;
  submitBtn.textContent = "Creating...";

  try {
    await apiRequest("/trips", {
      method: "POST",
      body: JSON.stringify({
        name,
        destination,
        start_date: startDate,
        end_date: endDate,
        members: state.draftMembers,
      }),
    });

    document.getElementById("createTripForm").reset();
    state.draftMembers = [];
    renderDraftMemberChips();
    showToast(`Trip "${name}" created successfully!`);
    navigateTo("#/dashboard");
  } catch (err) {
    showToast(err.message, "error");
  } finally {
    state.locks.creatingTrip = false;
    submitBtn.disabled = false;
    submitBtn.textContent = "Create Trip";
  }
}

/* ---------- Screens 3–7: Individual Trip Loading & Tabs ---------- */
async function loadAndRenderTrip(tripId, tab) {
  try {
    // Keep sidebar trip list synced
    if (!state.trips.length) {
      const listRes = await apiRequest("/trips");
      state.trips = listRes.trips || [];
    }

    const [tripData, expensesData, balancesData, settlementsData, insightsData] = await Promise.all([
      apiRequest(`/trips/${tripId}`),
      apiRequest(`/trips/${tripId}/expenses`),
      apiRequest(`/trips/${tripId}/balances`),
      apiRequest(`/trips/${tripId}/settlements`),
      apiRequest(`/trips/${tripId}/insights`),
    ]);

    state.currentTrip = tripData;
    state.currentExpenses = expensesData.expenses || [];
    state.currentBalances = balancesData;
    state.currentSettlements = settlementsData;
    state.currentInsights = insightsData;

    // Refresh summary entry in state.trips so sidebar dot stays accurate
    const listRes = await apiRequest("/trips");
    state.trips = listRes.trips || [];
    renderSidebarTrips();

    renderTripHeader();
    switchTripTab(tab, false);
    renderOverviewTab();
    renderExpensesTab();
    renderBalancesTab();
    renderSettlementsTab();
    renderInsightsTab();
  } catch (err) {
    showToast(`Could not load trip: ${err.message}`, "error");
    navigateTo("#/dashboard");
  }
}

function renderTripHeader() {
  const t = state.currentTrip;
  document.getElementById("tripDetailName").textContent = t.name;
  document.getElementById("tripDetailDestination").textContent = `📍 ${t.destination}`;
  document.getElementById("tripDetailDates").textContent = `${t.start_date} → ${t.end_date}`;
  document.getElementById("tripDetailMemberCount").textContent = `${t.members.length} member${t.members.length === 1 ? "" : "s"}`;

  const statusEl = document.getElementById("tripDetailStatus");
  statusEl.textContent = t.status;
  statusEl.className = `status-badge ${t.status === "Settled" ? "settled" : "active"}`;
}

function switchTripTab(tab, updateHash = true) {
  state.currentTab = tab;
  if (updateHash && state.currentTripId) {
    window.history.replaceState(null, "", `#/trip/${state.currentTripId}/${tab}`);
  }

  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.tab === tab);
  });

  document.getElementById("tabOverview").classList.toggle("hidden", tab !== "overview");
  document.getElementById("tabExpenses").classList.toggle("hidden", tab !== "expenses");
  document.getElementById("tabBalances").classList.toggle("hidden", tab !== "balances");
  document.getElementById("tabSettlements").classList.toggle("hidden", tab !== "settlements");
  document.getElementById("tabInsights").classList.toggle("hidden", tab !== "insights");

  if (tab === "insights") {
    renderInsightsTab();
  }
}

/* ---------- Screen 3: Trip Overview Tab ---------- */
function renderOverviewTab() {
  const t = state.currentTrip;
  const bal = state.currentBalances;
  const stl = state.currentSettlements;

  document.getElementById("ovTotalExpenses").textContent = formatINR(t.total_expenditure);
  document.getElementById("ovExpenseCount").textContent = `${t.expense_count} transaction${t.expense_count === 1 ? "" : "s"}`;
  document.getElementById("ovTotalMembers").textContent = String(t.members.length);
  document.getElementById("ovPendingCount").textContent = String(stl.total_pending_transactions);
  const avg = t.members.length > 0 ? t.total_expenditure / t.members.length : 0;
  document.getElementById("ovAvgShare").textContent = formatINR(avg);

  const membersBox = document.getElementById("overviewMembersList");
  if (!t.members.length) {
    membersBox.innerHTML = `<div class="muted-text">No members yet. Add your first member above.</div>`;
  } else {
    membersBox.innerHTML = t.members
      .map((m) => `<span class="member-pill">${escapeHtml(m)}</span>`)
      .join("");
  }

  const balBox = document.getElementById("overviewBalancesList");
  if (!bal.balances.length) {
    balBox.innerHTML = `<div class="empty-state">Add members to track balances.</div>`;
  } else {
    balBox.innerHTML = bal.balances
      .map((b) => {
        const cls = b.status === "receives" ? "text-green" : b.status === "owes" ? "text-red" : "muted-text";
        const label =
          b.status === "receives"
            ? `Receives ${formatINR(b.net_balance)}`
            : b.status === "owes"
            ? `Owes ${formatINR(Math.abs(b.net_balance))}`
            : "Settled (₹0)";
        return `
          <div class="compact-row">
            <strong>${escapeHtml(b.member)}</strong>
            <span class="${cls}" style="font-weight: 700;">${label}</span>
          </div>
        `;
      })
      .join("");
  }

  const actBox = document.getElementById("overviewActivitiesList");
  const recentExpenses = state.currentExpenses.slice(0, 6);
  if (!recentExpenses.length) {
    actBox.innerHTML = `<div class="empty-state">No expenses recorded yet. Click "+ Quick Add Expense" to begin.</div>`;
  } else {
    actBox.innerHTML = recentExpenses
      .map(
        (exp) => `
        <div class="activity-row">
          <div>
            <div class="activity-title">${escapeHtml(exp.description)}</div>
            <div class="activity-meta">${escapeHtml(exp.category)} • Paid by <strong>${escapeHtml(exp.paid_by)}</strong> • ${exp.participants.length} participant${exp.participants.length === 1 ? "" : "s"}</div>
          </div>
          <div style="font-weight: 700;">${formatINR(exp.amount)}</div>
        </div>
      `
      )
      .join("");
  }
}

async function handleInlineAddMember(e) {
  e.preventDefault();
  if (state.locks.addingMember || !state.currentTripId) return;

  const input = document.getElementById("inlineMemberInput");
  const name = input.value.trim();
  if (!name) {
    showToast("Please enter a member name.", "error");
    return;
  }

  const btn = document.getElementById("inlineAddMemberBtn");
  state.locks.addingMember = true;
  btn.disabled = true;

  try {
    await apiRequest(`/trips/${state.currentTripId}/members`, {
      method: "POST",
      body: JSON.stringify({ name }),
    });
    input.value = "";
    showToast(`Added "${name}" to the trip.`);
    await loadAndRenderTrip(state.currentTripId, state.currentTab);
  } catch (err) {
    showToast(err.message, "error");
  } finally {
    state.locks.addingMember = false;
    btn.disabled = false;
  }
}

/* ---------- Screen 4: Expenses Tab ---------- */
function renderExpensesTab() {
  const t = state.currentTrip;
  const members = t.members || [];

  const paidBySelect = document.getElementById("expPaidBySelect");
  const prevPayer = paidBySelect.value;
  if (!members.length) {
    paidBySelect.innerHTML = `<option value="">Add members first</option>`;
  } else {
    paidBySelect.innerHTML = members
      .map((m) => `<option value="${escapeHtml(m)}">${escapeHtml(m)}</option>`)
      .join("");
    if (members.includes(prevPayer)) {
      paidBySelect.value = prevPayer;
    }
  }

  renderParticipantsChecklist();
  renderExpenseHistory();
}

function renderParticipantsChecklist() {
  const members = state.currentTrip?.members || [];
  const splitType = document.getElementById("expSplitTypeSelect").value;
  const listEl = document.getElementById("expParticipantsList");
  const quickBtns = document.getElementById("participantQuickBtns");

  if (!members.length) {
    listEl.innerHTML = `<div class="muted-text" style="grid-column: 1 / -1;">No members in this trip yet.</div>`;
    quickBtns.classList.add("hidden");
    updateSplitPreview();
    return;
  }

  const isAll = splitType === "equal_all";
  quickBtns.classList.toggle("hidden", isAll);

  listEl.innerHTML = members
    .map(
      (m) => `
      <label class="participant-option">
        <input
          type="checkbox"
          class="participant-checkbox"
          value="${escapeHtml(m)}"
          checked
          ${isAll ? "disabled" : ""}
        />
        <span>${escapeHtml(m)}</span>
      </label>
    `
    )
    .join("");

  listEl.querySelectorAll(".participant-checkbox").forEach((cb) => {
    cb.addEventListener("change", updateSplitPreview);
  });
  updateSplitPreview();
}

function getSelectedParticipants() {
  return Array.from(document.querySelectorAll(".participant-checkbox:checked")).map((cb) => cb.value);
}

function updateSplitPreview() {
  const preview = document.getElementById("splitPreviewText");
  const amount = parseFloat(document.getElementById("expAmountInput").value);
  const selected = getSelectedParticipants();

  if (!selected.length) {
    preview.textContent = "Select at least 1 participant.";
    return;
  }
  if (!amount || amount <= 0) {
    preview.textContent = `Splitting equally among ${selected.length} participant${selected.length === 1 ? "" : "s"}.`;
    return;
  }
  const perPerson = amount / selected.length;
  preview.textContent = `${formatINR(amount)} ÷ ${selected.length} = ${formatINR(perPerson)} per person`;
}

function renderExpenseHistory() {
  const filter = document.getElementById("filterCategorySelect").value;
  const list =
    filter === "ALL"
      ? state.currentExpenses
      : state.currentExpenses.filter((e) => e.category === filter);

  const totalShown = list.reduce((sum, e) => sum + Number(e.amount || 0), 0);
  document.getElementById("expenseHistorySummary").textContent = `${list.length} expense${list.length === 1 ? "" : "s"} • ${formatINR(totalShown)} shown`;

  const container = document.getElementById("expenseHistoryList");
  if (!list.length) {
    container.innerHTML = `<div class="empty-state">No expenses match this view yet.</div>`;
    return;
  }

  container.innerHTML = list
    .map((exp) => {
      const splitLabel =
        exp.split_type === "equal_all"
          ? `Equal (All ${exp.participants.length})`
          : `Selected (${exp.participants.join(", ")})`;
      return `
        <div class="expense-item">
          <div>
            <div>
              <span class="expense-cat-badge">${escapeHtml(exp.category)}</span>
              <span class="expense-desc">${escapeHtml(exp.description)}</span>
            </div>
            <div class="expense-sub">
              Paid by <strong>${escapeHtml(exp.paid_by)}</strong> • ${escapeHtml(splitLabel)} • ${escapeHtml(exp.date || "")}
            </div>
          </div>
          <div class="expense-amount">${formatINR(exp.amount)}</div>
        </div>
      `;
    })
    .join("");
}

async function handleAddExpenseSubmit(e) {
  e.preventDefault();
  if (state.locks.addingExpense || !state.currentTripId) return;

  const description = document.getElementById("expDescInput").value.trim();
  const amount = parseFloat(document.getElementById("expAmountInput").value);
  const paidBy = document.getElementById("expPaidBySelect").value;
  const category = document.getElementById("expCategorySelect").value;
  const splitType = document.getElementById("expSplitTypeSelect").value;
  const participants = splitType === "equal_all" ? state.currentTrip.members : getSelectedParticipants();

  if (!state.currentTrip.members.length) {
    showToast("Add at least one member to the trip before adding expenses.", "error");
    return;
  }
  if (!description) {
    showToast("Please enter an expense description.", "error");
    return;
  }
  if (Number.isNaN(amount) || amount <= 0) {
    showToast("Please enter a valid positive amount in INR.", "error");
    return;
  }
  if (!paidBy) {
    showToast("Please select who paid for this expense.", "error");
    return;
  }
  if (splitType === "equal_selected" && participants.length === 0) {
    showToast("Please select at least one participant.", "error");
    return;
  }

  const saveBtn = document.getElementById("saveExpenseBtn");
  state.locks.addingExpense = true;
  saveBtn.disabled = true;
  saveBtn.textContent = "Saving...";

  try {
    await apiRequest(`/trips/${state.currentTripId}/expenses`, {
      method: "POST",
      body: JSON.stringify({
        description,
        amount,
        paid_by: paidBy,
        category,
        split_type: splitType,
        participants,
      }),
    });

    document.getElementById("expDescInput").value = "";
    document.getElementById("expAmountInput").value = "";
    showToast(`Saved "${description}" (${formatINR(amount)})`);
    await loadAndRenderTrip(state.currentTripId, "expenses");
  } catch (err) {
    showToast(err.message, "error");
  } finally {
    state.locks.addingExpense = false;
    saveBtn.disabled = false;
    saveBtn.textContent = "Save Expense";
  }
}

/* ---------- Screen 5: Balances Tab ---------- */
function renderBalancesTab() {
  const bal = state.currentBalances;
  document.getElementById("balanceSumCheckPill").textContent = `Sum of Balances: ${formatINR(bal.balance_sum)}`;

  const listEl = document.getElementById("balancesDetailedList");
  if (!bal.balances.length) {
    listEl.innerHTML = `<div class="empty-state">No members in this trip yet.</div>`;
    return;
  }

  const maxAbs = Math.max(
    1,
    ...bal.balances.map((b) => Math.abs(Number(b.net_balance || 0)))
  );

  listEl.innerHTML = bal.balances
    .map((b) => {
      const pct = Math.round((Math.abs(b.net_balance) / maxAbs) * 100);
      const initials = b.member.slice(0, 2).toUpperCase();
      const statusText =
        b.status === "receives"
          ? `Receives ${formatINR(b.net_balance, true)}`
          : b.status === "owes"
          ? `Owes ${formatINR(Math.abs(b.net_balance))} (${formatINR(b.net_balance, true)})`
          : "Settled (₹0)";
      const settledInfo =
        b.settled_paid > 0 || b.settled_received > 0
          ? `<div class="activity-meta">Settled Paid: ${formatINR(b.settled_paid)} • Received: ${formatINR(b.settled_received)}</div>`
          : "";

      return `
        <div class="balance-row-card">
          <div class="member-avatar-row">
            <div class="avatar-circle">${escapeHtml(initials)}</div>
            <div>
              <div style="font-weight: 700;">${escapeHtml(b.member)}</div>
              ${settledInfo}
            </div>
          </div>
          <div>
            <div class="bal-col-label">Total Paid</div>
            <div class="bal-col-val">${formatINR(b.total_paid)}</div>
          </div>
          <div>
            <div class="bal-col-label">Personal Share</div>
            <div class="bal-col-val">${formatINR(b.total_share)}</div>
          </div>
          <div class="bal-net-box">
            <span class="bal-net-pill ${b.status}">${statusText}</span>
            <div class="bal-bar-track">
              <div class="bal-bar-fill ${b.status}" style="width: ${b.status === "settled" ? 0 : pct}%"></div>
            </div>
          </div>
        </div>
      `;
    })
    .join("");
}

/* ---------- Screen 6: Optimized Settlements Tab ---------- */
function renderSettlementsTab() {
  const stl = state.currentSettlements;
  document.getElementById("pendingSettlementCount").textContent = String(stl.total_pending_transactions);

  const pendingEl = document.getElementById("pendingSettlementsList");
  if (!stl.pending.length) {
    const msg =
      state.currentTrip.expense_count > 0
        ? "All settled! Every member's outstanding balance is ₹0."
        : "No pending settlements yet. Add expenses to calculate optimal transfers.";
    pendingEl.innerHTML = `<div class="empty-state">${msg}</div>`;
  } else {
    pendingEl.innerHTML = stl.pending
      .map(
        (s) => `
        <div class="settlement-card">
          <div>
            <div class="settlement-flow">
              <span class="payer-tag">${escapeHtml(s.from_member)}</span>
              <span class="arrow-tag">pays →</span>
              <span class="receiver-tag">${escapeHtml(s.to_member)}</span>
            </div>
            <div class="settlement-amt">${formatINR(s.amount)}</div>
          </div>
          <button class="btn btn-success btn-sm mark-paid-btn" data-stl-id="${escapeHtml(s.id)}">
            ✓ Mark as Paid
          </button>
        </div>
      `
      )
      .join("");

    pendingEl.querySelectorAll(".mark-paid-btn").forEach((btn) => {
      btn.addEventListener("click", () => handleMarkPaid(btn.dataset.stlId, btn));
    });
  }

  const completedEl = document.getElementById("completedSettlementsList");
  if (!stl.completed.length) {
    completedEl.innerHTML = `<div class="empty-state">No settlement payments marked as paid yet.</div>`;
  } else {
    completedEl.innerHTML = stl.completed
      .map(
        (c) => `
        <div class="settlement-card">
          <div>
            <div class="settlement-flow">
              <span>${escapeHtml(c.from_member)}</span>
              <span class="arrow-tag">paid →</span>
              <span>${escapeHtml(c.to_member)}</span>
            </div>
            <div class="activity-meta">Recorded ${escapeHtml(new Date(c.paid_at).toLocaleString())}</div>
          </div>
          <div style="text-align: right;">
            <div style="font-weight: 800;">${formatINR(c.amount)}</div>
            <span class="status-badge settled">Paid</span>
          </div>
        </div>
      `
      )
      .join("");
  }
}

async function handleMarkPaid(settlementId, buttonEl) {
  if (state.locks.payingIds.has(settlementId) || !state.currentTripId) return;

  state.locks.payingIds.add(settlementId);
  buttonEl.disabled = true;
  buttonEl.textContent = "Recording...";

  try {
    const res = await apiRequest(`/trips/${state.currentTripId}/settlements/${settlementId}/pay`, {
      method: "POST",
    });
    const p = res.payment;
    showToast(`Marked paid: ${p.from_member} → ${p.to_member} (${formatINR(p.amount)})`);
    await loadAndRenderTrip(state.currentTripId, "settlements");
  } catch (err) {
    showToast(err.message, "error");
    buttonEl.disabled = false;
    buttonEl.textContent = "✓ Mark as Paid";
  } finally {
    state.locks.payingIds.delete(settlementId);
  }
}

/* ---------- Screen 7: Spending Insights Tab (Chart.js) ---------- */
function renderInsightsTab() {
  const ins = state.currentInsights;
  if (!ins) return;

  document.getElementById("insTotalExp").textContent = formatINR(ins.total_expenditure);
  document.getElementById("insExpCount").textContent = `${ins.expense_count} expense${ins.expense_count === 1 ? "" : "s"} recorded`;

  if (ins.highest_individual_expense) {
    document.getElementById("insHighestExpAmt").textContent = formatINR(ins.highest_individual_expense.amount);
    document.getElementById("insHighestExpMeta").textContent = `${ins.highest_individual_expense.description} (${ins.highest_individual_expense.paid_by})`;
  } else {
    document.getElementById("insHighestExpAmt").textContent = "—";
    document.getElementById("insHighestExpMeta").textContent = "No expenses yet";
  }

  if (ins.highest_spending_member) {
    document.getElementById("insTopSpenderName").textContent = ins.highest_spending_member.member;
    document.getElementById("insTopSpenderAmt").textContent = `Paid total: ${formatINR(ins.highest_spending_member.amount)}`;
  } else {
    document.getElementById("insTopSpenderName").textContent = "—";
    document.getElementById("insTopSpenderAmt").textContent = "Paid total: ₹0";
  }

  if (ins.most_frequent_payer) {
    document.getElementById("insFreqPayerName").textContent = ins.most_frequent_payer.member;
    document.getElementById("insFreqPayerCount").textContent = `${ins.most_frequent_payer.count} payment${ins.most_frequent_payer.count === 1 ? "" : "s"}`;
  } else {
    document.getElementById("insFreqPayerName").textContent = "—";
    document.getElementById("insFreqPayerCount").textContent = "0 payments";
  }

  renderCharts(ins);
}

function renderCharts(ins) {
  if (state.charts.category) {
    state.charts.category.destroy();
    state.charts.category = null;
  }
  if (state.charts.member) {
    state.charts.member.destroy();
    state.charts.member = null;
  }

  const catCanvas = document.getElementById("categoryDoughnutChart");
  const catEmpty = document.getElementById("categoryChartEmpty");
  const memCanvas = document.getElementById("memberBarChart");
  const memEmpty = document.getElementById("memberChartEmpty");

  const hasExpenses = ins.expense_count > 0 && typeof Chart !== "undefined";

  catCanvas.classList.toggle("hidden", !hasExpenses);
  catEmpty.classList.toggle("hidden", hasExpenses);
  memCanvas.classList.toggle("hidden", !hasExpenses);
  memEmpty.classList.toggle("hidden", hasExpenses);

  if (!hasExpenses) return;

  const catEntries = Object.entries(ins.category_breakdown || {}).filter(([, val]) => val > 0);
  state.charts.category = new Chart(catCanvas, {
    type: "doughnut",
    data: {
      labels: catEntries.map(([k]) => k),
      datasets: [
        {
          data: catEntries.map(([, v]) => v),
          backgroundColor: ["#dc2626", "#0f172a", "#16a34a", "#f59e0b", "#2563eb", "#7c3aed"],
          borderWidth: 2,
          borderColor: "#ffffff",
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      cutout: "62%",
      plugins: {
        legend: {
          position: "bottom",
          labels: { boxWidth: 12, padding: 14 },
        },
      },
    },
  });

  const members = Object.keys(ins.member_spending || {});
  const paidValues = members.map((m) => ins.member_spending[m] || 0);
  const shareValues = members.map((m) => (ins.member_personal_share || {})[m] || 0);

  state.charts.member = new Chart(memCanvas, {
    type: "bar",
    data: {
      labels: members,
      datasets: [
        {
          label: "Total Paid (INR)",
          data: paidValues,
          backgroundColor: "#dc2626",
          borderRadius: 6,
        },
        {
          label: "Personal Share (INR)",
          data: shareValues,
          backgroundColor: "#0f172a",
          borderRadius: 6,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { position: "bottom" },
      },
      scales: {
        y: {
          beginAtZero: true,
          ticks: {
            callback: (val) => `₹${val}`,
          },
        },
      },
    },
  });
}

/* ---------- Event Wiring & Boot ---------- */
function bindEvents() {
  document.getElementById("navDashboardBtn").addEventListener("click", () => navigateTo("#/dashboard"));
  document.getElementById("navCreateBtn").addEventListener("click", () => navigateTo("#/create"));
  document.getElementById("dashCreateTripBtn").addEventListener("click", () => navigateTo("#/create"));
  document.getElementById("mobileCreateBtn").addEventListener("click", () => navigateTo("#/create"));
  document.getElementById("backFromCreateBtn").addEventListener("click", () => navigateTo("#/dashboard"));
  document.getElementById("cancelCreateTripBtn").addEventListener("click", () => navigateTo("#/dashboard"));
  document.getElementById("backToDashBtn").addEventListener("click", () => navigateTo("#/dashboard"));

  document.getElementById("mobileMenuBtn").addEventListener("click", () => {
    document.getElementById("sidebar").classList.add("open");
    document.getElementById("sidebarBackdrop").classList.remove("hidden");
  });
  document.getElementById("sidebarBackdrop").addEventListener("click", closeMobileSidebar);

  document.getElementById("addMemberChipBtn").addEventListener("click", addDraftMembersFromInput);
  document.getElementById("memberNameInput").addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      addDraftMembersFromInput();
    }
  });
  document.getElementById("createTripForm").addEventListener("submit", handleCreateTripSubmit);

  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => switchTripTab(btn.dataset.tab));
  });

  document.getElementById("quickAddExpenseBtn").addEventListener("click", () => {
    switchTripTab("expenses");
    document.getElementById("expDescInput").focus();
  });

  document.getElementById("ovViewBalancesBtn").addEventListener("click", () => switchTripTab("balances"));
  document.getElementById("ovViewExpensesBtn").addEventListener("click", () => switchTripTab("expenses"));

  document.getElementById("inlineAddMemberForm").addEventListener("submit", handleInlineAddMember);
  document.getElementById("addExpenseForm").addEventListener("submit", handleAddExpenseSubmit);
  document.getElementById("expSplitTypeSelect").addEventListener("change", renderParticipantsChecklist);
  document.getElementById("expAmountInput").addEventListener("input", updateSplitPreview);

  document.getElementById("selectAllParticipantsBtn").addEventListener("click", () => {
    document.querySelectorAll(".participant-checkbox").forEach((cb) => (cb.checked = true));
    updateSplitPreview();
  });
  document.getElementById("clearParticipantsBtn").addEventListener("click", () => {
    document.querySelectorAll(".participant-checkbox").forEach((cb) => (cb.checked = false));
    updateSplitPreview();
  });

  document.getElementById("filterCategorySelect").addEventListener("change", renderExpenseHistory);

  window.addEventListener("hashchange", handleRouteChange);
}

document.addEventListener("DOMContentLoaded", async () => {
  bindEvents();
  checkBackendHealth();
  await handleRouteChange();
});
