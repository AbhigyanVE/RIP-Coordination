"use strict";
const $ = id => document.getElementById(id);
const tokenKey = "client_portal_token";
const nameKey = "client_portal_name";
const page = document.body.dataset.page;
const fields = [
    "client_name",
    "title",
    "description",
    "primary_technology",
    "technology"
];
function message(id, text = "", error = false) {
  const el = $(id);
  el.textContent = text;
  el.classList.toggle("error", error);
}

function logout() {
  sessionStorage.removeItem(tokenKey);
  sessionStorage.removeItem(nameKey);
  location.replace("./");
}

async function api(path, { method = "GET", body, protectedRoute = true } = {}) {
  const headers = { Accept: "application/json" };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (protectedRoute) {
    const token = sessionStorage.getItem(tokenKey);
    if (!token) { logout(); throw new Error("Sign in required."); }
    headers.Authorization = "Bearer " + token;
  }
  const response = await fetch("/api" + path, {
    method, headers, ...(body === undefined ? {} : { body: JSON.stringify(body) })
  });
  let result;
  try { result = await response.json(); } catch { result = {}; }
  if (!response.ok) {
    if (response.status === 401 && protectedRoute) {
      logout();
      throw new Error("Session expired. Please sign in again.");
    }
    const detail = result.detail;
    throw new Error(Array.isArray(detail)
      ? detail.map(item => item.msg).join("; ")
      : (typeof detail === "string" ? detail : "Request failed (" + response.status + ")."));
  }
  return result;
}

function getFields(container) {
  const result = {};
  for (const key of fields) {
    const input = container.querySelector('[name="' + key + '"]');
    if (!input.value.trim()) {
      input.focus();
      throw new Error("Please complete all requirement fields.");
    }
    result[key] = input.value.trim();
  }
  return result;
}

function initAuth() {
  let registering = false;
  const form = $("auth-form");
  function setMode(register) {
    registering = register;
    $("login-tab").classList.toggle("selected", !register);
    $("register-tab").classList.toggle("selected", register);
    $("login-tab").setAttribute("aria-pressed", String(!register));
    $("register-tab").setAttribute("aria-pressed", String(register));
    $("name-field").hidden = !register;
    $("confirm-field").hidden = !register;
    $("password-hint").hidden = !register;
    form.elements.name.required = register;
    form.elements.confirm_password.required = register;
    form.elements.name.disabled = !register;
    form.elements.confirm_password.disabled = !register;
    form.elements.password.minLength = register ? 12 : 1;
    form.elements.password.autocomplete = register ? "new-password" : "current-password";
    $("auth-heading").textContent = register ? "Create an account" : "Welcome back";
    $("auth-subtitle").textContent = register ? "Register to access the client portal." : "Sign in to manage your requirements.";
    $("auth-submit").textContent = register ? "Create account" : "Sign in";
    message("auth-message");
  }
  $("login-tab").onclick = () => setMode(false);
  $("register-tab").onclick = () => setMode(true);
  setMode(false);
  form.addEventListener("submit", async event => {
    event.preventDefault();
    message("auth-message");
    const submit = $("auth-submit");
    submit.disabled = true;
    $("login-tab").disabled = true;
    $("register-tab").disabled = true;
    const email = form.elements.email.value.trim();
    const password = form.elements.password.value;
    try {
      if (registering) {
        const confirm_password = form.elements.confirm_password.value;
        if (password !== confirm_password) throw new Error("Passwords do not match.");
        await api("/register", { method: "POST", protectedRoute: false, body: {
          name: form.elements.name.value.trim(), email, password, confirm_password
        }});
        setMode(false);
        form.elements.password.value = "";
        form.elements.confirm_password.value = "";
        message("auth-message", "Account created. Sign in with your email and password.");
      } else {
        const result = await api("/login", { method: "POST", protectedRoute: false, body: { email, password } });
        sessionStorage.setItem(tokenKey, result.access_token);
        sessionStorage.setItem(nameKey, result.user.name);
        location.replace("requirements.html");
      }
    } catch (err) { message("auth-message", err.message, true); }
    finally { submit.disabled = false; $("login-tab").disabled = false; $("register-tab").disabled = false; }
  });
}

function initRequirements() {
  if (!sessionStorage.getItem(tokenKey)) { logout(); return; }
  $("user-name").textContent = sessionStorage.getItem(nameKey) || "Signed in";
  $("logout").onclick = logout;
  let requirements = [];
  let editing = null;
  let refreshVersion = 0;
  const rows = $("requirement-fields");
  const dialog = $("edit-dialog");

  function renumber() {
    [...rows.children].forEach((row, i) => {
      row.querySelector("legend").textContent = "Requirement " + (i + 1);
      row.querySelector(".remove-row").disabled = rows.children.length === 1;
    });
    $("add-row").disabled = rows.children.length >= 100;
  }
  function addRow() {
    if (rows.children.length >= 100) return;
    const fragment = $("requirement-template").content.cloneNode(true);
    const fieldset = fragment.querySelector("fieldset");
    fieldset.querySelector(".remove-row").onclick = () => {
      if (rows.children.length > 1) { fieldset.remove(); renumber(); }
    };
    rows.append(fragment);
    renumber();
  }
  addRow();
  $("add-row").onclick = addRow;
  $("open-create").onclick = () => {
    $("create-panel").hidden = false;
    rows.querySelector("input").focus();
  };
  $("close-create").onclick = () => { $("create-panel").hidden = true; };

  function render() {
    const query = $("search").value.toLowerCase().trim();
    const filtered = requirements.filter(row =>
      Object.values(row).some(value => String(value).toLowerCase().includes(query))
    );
    const tbody = $("requirements-body");
    tbody.replaceChildren();
    $("result-count").textContent = filtered.length + " of " + requirements.length + " requirements";
    $("empty-state").hidden = filtered.length > 0;
    $("empty-state").textContent = requirements.length ? "No matching requirements." : "No requirements yet. Add your first requirement.";
    for (const row of filtered) {
      const tr = document.createElement("tr");
      function cell(value) {
        const td = document.createElement("td");
        td.textContent = value;
        tr.append(td);
        return td;
      }
      cell(row.req_id);
      cell(row.client_name);
      const titleCell = cell("");
      const heading = document.createElement("strong");
      heading.textContent = row.title;
      const desc = document.createElement("p");
      desc.className = "desc";
      desc.textContent = row.description;
      titleCell.append(heading, desc);
      cell(
    row.primary_technology + " — " + row.technology
);
      cell(row.created_at);
      const actionCell = cell("");
      const actions = document.createElement("div");
      actions.className = "actions";
      const edit = document.createElement("button");
      edit.type = "button"; edit.className = "secondary"; edit.textContent = "Edit";
      edit.onclick = () => openEdit(row);
      const del = document.createElement("button");
      del.type = "button"; del.className = "text-danger"; del.textContent = "Delete";
      del.onclick = () => removeRequirement(row, del);
      actions.append(edit, del);
      actionCell.append(actions);
      tbody.append(tr);
    }
  }
  async function refresh() {
    const version = ++refreshVersion;
    try {
      const records = await api("/requirements");
      if (version !== refreshVersion) return;
      requirements = records;
      render();
    } catch (err) {
      if (version === refreshVersion) {
        message("page-message", err.message, true);
        $("result-count").textContent = "Could not load requirements.";
      }
    }
  }
  $("refresh").onclick = () => { message("page-message"); refresh(); };
  $("search").oninput = render;

  $("create-form").addEventListener("submit", async event => {
    event.preventDefault();
    const submit = $("submit-rows");
    submit.disabled = true;
    rows.disabled = true;
    $("add-row").disabled = true;
    try {
      const data = [...rows.children].map(getFields);
      for (const row of rows.children) row.disabled = true;
      const created = await api("/requirements", { method: "POST", body: data.length === 1 ? data[0] : data });
      rows.replaceChildren();
      addRow();
      message("create-message", "");
      $("create-panel").hidden = true;
      message("page-message", created.length + " requirement(s) submitted successfully.");
      await refresh();
    } catch (err) { message("create-message", err.message, true); }
    finally {
      submit.disabled = false;
      for (const row of rows.children) row.disabled = false;
      renumber();
    }
  });

  function openEdit(row) {
    editing = row.req_id;
    $("edit-id").textContent = row.req_id;
    for (const key of fields) $("edit-form").elements[key].value = row[key];
    message("edit-message");
    dialog.showModal();
  }
  $("close-edit").onclick = () => dialog.close();
  $("edit-form").addEventListener("submit", async event => {
    event.preventDefault();
    const submit = $("save-edit");
    submit.disabled = true;
    const id = editing;
    try {
      await api("/requirements/" + encodeURIComponent(id), { method: "PUT", body: getFields($("edit-form")) });
      dialog.close();
      message("page-message", id + " updated successfully.");
      await refresh();
    } catch (err) { message("edit-message", err.message, true); }
    finally { submit.disabled = false; }
  });
  async function removeRequirement(row, button) {
    if (!confirm("Delete " + row.req_id + " — " + row.title + "? This cannot be undone.")) return;
    button.disabled = true;
    try {
      await api("/requirements/" + encodeURIComponent(row.req_id), { method: "DELETE" });
      message("page-message", row.req_id + " deleted successfully.");
      await refresh();
    } catch (err) { message("page-message", err.message, true); }
    finally { button.disabled = false; }
  }
  refresh();
}

if (page === "auth") initAuth();
if (page === "requirements") initRequirements();
