// CAM frontend. Every requirement shown here comes from GET /api/requirements, which the
// CAM backend fills live from the Client portal's /api/integration/requirements.

const REFRESH_MS = 30000;

const state = {
  requirements: [],
  filter: "",
  search: "",
  selectedId: null,
};

const $ = (id) => document.getElementById(id);

function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[c]));
}

async function api(path, options = {}) {
  const res = await fetch("/api" + path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  let body = null;
  try { body = await res.json(); } catch { /* empty body */ }
  if (!res.ok) {
    throw new Error((body && body.detail) || `Request failed (${res.status})`);
  }
  return body;
}

function toast(message, isError = false) {
  const el = $("toast");
  el.textContent = message;
  el.className = "toast" + (isError ? " error" : "");
  el.hidden = false;
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => { el.hidden = true; }, 4000);
}

function badge(status) {
  return `<span class="badge badge-${esc(status)}">${esc(status)}</span>`;
}

// ------------------------------------------------------------------ connection banner

async function loadSourceStatus() {
  const banner = $("sourceBanner");
  try {
    const s = await api("/client-portal/status");
    if (s.connected) {
      banner.hidden = true;
      $("syncInfo").textContent =
        `Live from Client portal (${s.client_portal_url}) · synced ${s.last_synced_at}`;
    } else {
      banner.hidden = false;
      banner.className = "banner " + (s.using_cached_data ? "warn" : "error");
      banner.textContent = s.using_cached_data
        ? `${s.last_error} Showing data last synced at ${s.last_synced_at}.`
        : s.last_error;
      $("syncInfo").textContent = "";
    }
  } catch (err) {
    banner.hidden = false;
    banner.className = "banner error";
    banner.textContent = "CAM backend not reachable: " + err.message;
  }
}

// ------------------------------------------------------------------ requirements list

async function loadRequirements() {
  try {
    state.requirements = await api("/requirements");
  } catch (err) {
    state.requirements = [];
    $("reqBody").innerHTML =
      `<tr><td colspan="7" class="empty">Could not load requirements: ${esc(err.message)}</td></tr>`;
    renderCounts();
    return;
  }
  renderCounts();
  renderTable();
  if (state.selectedId) loadDetail(state.selectedId, false);
}

function renderCounts() {
  const count = (s) => state.requirements.filter((r) => r.review_status === s).length;
  $("countAll").textContent = state.requirements.length;
  $("countPending").textContent = count("pending");
  $("countPublished").textContent = count("published");
  $("countRejected").textContent = count("rejected");
}

function visibleRequirements() {
  const q = state.search.toLowerCase();
  return state.requirements
    .filter((r) => !state.filter || r.review_status === state.filter)
    .filter((r) => !q || [r.req_id, r.client_name, r.client_username, r.client_email, r.title, r.technology]
      .some((v) => String(v).toLowerCase().includes(q)))
    .sort((a, b) => String(b.created_at).localeCompare(String(a.created_at)));
}

function renderTable() {
  const rows = visibleRequirements();
  if (!rows.length) {
    const msg = state.requirements.length
      ? "No requirements match this filter."
      : "No requirements have been submitted in the Client portal yet.";
    $("reqBody").innerHTML = `<tr><td colspan="7" class="empty">${msg}</td></tr>`;
    return;
  }
  $("reqBody").innerHTML = rows.map((r) => `
    <tr data-id="${esc(r.req_id)}" class="${r.req_id === state.selectedId ? "selected" : ""}">
      <td class="mono">${esc(r.req_id)}</td>
      <td>${esc(r.client_name)}</td>
      <td>${esc(r.client_username) || "—"}<div class="muted small">${esc(r.client_email)}</div></td>
      <td>${esc(r.title)}</td>
      <td>${esc(r.technology)}</td>
      <td class="nowrap">${esc(r.created_at)}</td>
      <td>${badge(r.review_status)}</td>
    </tr>`).join("");
}

// ------------------------------------------------------------------ detail panel

async function loadDetail(reqId, scroll = true) {
  state.selectedId = reqId;
  renderTable();
  let data;
  try {
    data = await api("/requirements/" + encodeURIComponent(reqId));
  } catch (err) {
    $("detail").innerHTML = `<p class="error-text">${esc(err.message)}</p>`;
    return;
  }
  renderDetail(data);
  if (scroll && window.innerWidth < 1000) $("detail").scrollIntoView({ behavior: "smooth" });
}

function renderDetail({ requirement: r, lead, hand_raises: raises }) {
  let actions = "";
  if (r.review_status === "pending") {
    actions = `
      <div class="actions">
        <button class="btn primary" id="publishBtn">Publish as lead</button>
        <div class="reject-box">
          <textarea id="rejectNote" maxlength="1000"
            placeholder="Reason for rejecting (sent back as the review note)"></textarea>
          <button class="btn danger" id="rejectBtn">Reject</button>
        </div>
      </div>`;
  } else if (r.review_status === "rejected") {
    actions = `<p class="note"><strong>Review note:</strong> ${esc(r.review_note) || "—"}</p>`;
  }

  let leadHtml = "";
  if (lead) {
    leadHtml = `
      <h3>Lead ${esc(lead.lead_id)}</h3>
      <dl>
        <dt>Status</dt><dd>${badge(lead.status)}</dd>
        <dt>Published by</dt><dd>${esc(lead.cam_name)} · ${esc(lead.posted_at)}</dd>
        <dt>Assigned to</dt><dd>${esc(lead.assigned_to) || "—"}</dd>
        <dt>Progress</dt><dd>${esc(lead.communication_status)}</dd>
      </dl>
      <h3>Hand raises (${raises.length})</h3>
      ${raises.length ? `<ul class="raises">${raises.map((h) =>
        `<li><span class="mono">${esc(h.bdm_id)}</span> <span class="muted">${esc(h.raised_at)}</span> ${badge(h.status)}</li>`
      ).join("")}</ul>` : `<p class="muted">No BDM has raised a hand yet.</p>`}`;
  }

  $("detail").innerHTML = `
    <div class="detail-head">
      <span class="mono">${esc(r.req_id)}</span> ${badge(r.review_status)}
    </div>
    <h2>${esc(r.title)}</h2>
    <dl>
      <dt>Client</dt><dd>${esc(r.client_name)}</dd>
      <dt>Username</dt><dd>${esc(r.client_username) || "—"}</dd>
      <dt>Email</dt><dd>${r.client_email
        ? `<a href="mailto:${esc(r.client_email)}">${esc(r.client_email)}</a>` : "—"}</dd>
      <dt>Technology</dt><dd>${esc(r.technology)}</dd>
      <dt>Submitted</dt><dd>${esc(r.created_at)}</dd>
    </dl>
    <h3>Description</h3>
    <p class="description">${esc(r.description)}</p>
    ${actions}
    ${leadHtml}`;

  const publishBtn = $("publishBtn");
  if (publishBtn) publishBtn.onclick = () => review(r.req_id, "publish");
  const rejectBtn = $("rejectBtn");
  if (rejectBtn) rejectBtn.onclick = () => review(r.req_id, "reject");
}

async function review(reqId, action) {
  const camName = $("camName").value.trim();
  if (!camName) {
    toast("Enter your CAM name at the top first.", true);
    $("camName").focus();
    return;
  }
  const body = { cam_name: camName };
  if (action === "reject") body.review_note = ($("rejectNote").value || "").trim();
  try {
    const result = await api(`/requirements/${encodeURIComponent(reqId)}/${action}`, {
      method: "POST",
      body: JSON.stringify(body),
    });
    toast(result.message);
    await loadRequirements();
  } catch (err) {
    toast(err.message, true);
  }
}

// ------------------------------------------------------------------ wiring

async function refresh() {
  await loadSourceStatus();
  await loadRequirements();
}

function init() {
  const nameInput = $("camName");
  nameInput.value = localStorage.getItem("cam_name") || "";
  nameInput.addEventListener("change", () =>
    localStorage.setItem("cam_name", nameInput.value.trim()));

  document.querySelectorAll(".tile").forEach((tile) => {
    tile.addEventListener("click", () => {
      document.querySelectorAll(".tile").forEach((t) => t.classList.remove("active"));
      tile.classList.add("active");
      state.filter = tile.dataset.filter;
      renderTable();
    });
  });

  $("search").addEventListener("input", (e) => {
    state.search = e.target.value.trim();
    renderTable();
  });

  $("reqBody").addEventListener("click", (e) => {
    const row = e.target.closest("tr[data-id]");
    if (row) loadDetail(row.dataset.id);
  });

  $("refreshBtn").addEventListener("click", refresh);

  refresh();
  setInterval(refresh, REFRESH_MS);
}

init();
