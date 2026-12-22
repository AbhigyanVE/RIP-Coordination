"use strict";

// =====================================
// CONFIGURATION
// =====================================

console.info("Client Portal script v4 loaded");

const $ = id => document.getElementById(id);

const tokenKey = "client_portal_token";
const nameKey = "client_portal_name";

// Admin hub sign-in (local demo): requirements.html#sso=<token>&name=<name>
(() => {
    const sso = new URLSearchParams(location.hash.slice(1));
    if (sso.get("sso")) {
        sessionStorage.setItem(tokenKey, sso.get("sso"));
        sessionStorage.setItem(nameKey, sso.get("name") || "");
        history.replaceState(null, "", location.pathname);
    }
})();

const page = document.body.dataset.page;

const fields = [
    "client_name",
    "title",
    "description",
    "primary_technology",
    "technology"
];

const allowedTechnologies = [
    "PHP",
    "Java",
    "AI",
    "Python",
    ".NET",
    "React",
    "Mobile",
    "Other"
];


// =====================================
// MESSAGE HANDLER
// =====================================

function message(id, text = "", error = false) {

    const element = $(id);

    if (!element) return;

    element.textContent = text;

    element.classList.toggle("error", error);
}


// =====================================
// LOGOUT
// =====================================

function logout() {

    sessionStorage.removeItem(tokenKey);

    sessionStorage.removeItem(nameKey);

    location.replace("./");
}


// =====================================
// API REQUEST HANDLER
// =====================================

async function api(
    path,
    {
        method = "GET",
        body,
        protectedRoute = true
    } = {}
) {

    const headers = {
        Accept: "application/json"
    };

    if (body !== undefined) {

        headers["Content-Type"] = "application/json";
    }

    if (protectedRoute) {

        const token = sessionStorage.getItem(tokenKey);

        if (!token) {

            logout();

            throw new Error(
                "Please sign in again."
            );
        }

        headers.Authorization = "Bearer " + token;
    }

    const options = {
        method,
        headers
    };

    if (body !== undefined) {

        options.body = JSON.stringify(body);
    }

    const response = await fetch(
        "/api" + path,
        options
    );

    let result;

    try {

        result = await response.json();

    } catch {

        result = {};
    }

    if (!response.ok) {

        if (
            response.status === 401
            && protectedRoute
        ) {

            logout();

            throw new Error(
                "Session expired. Please sign in again."
            );
        }

        const detail = result.detail;

        // DISPLAY FASTAPI VALIDATION ERRORS

        if (Array.isArray(detail)) {

            const errors = detail.map(item => {

                const field = Array.isArray(item.loc)

                    ? item.loc.join(".")

                    : "body";

                return field + ": " + item.msg;
            });

            const errorMessage =
                "HTTP " + response.status
                + "\n"
                + errors.join("\n");

            console.error(errorMessage);

            throw new Error(errorMessage);
        }

        throw new Error(

            typeof detail === "string"

                ? detail

                : "Request failed ("
                    + response.status
                    + ")."
        );
    }

    return result;
}


// =====================================
// COLLECT REQUIREMENT FIELDS
// =====================================

function getFields(container) {

    const result = {};

    for (const key of fields) {

        const input = container.querySelector(
            '[name="' + key + '"]'
        );

        if (!input) {

            throw new Error(
                "Missing form field: " + key
            );
        }

        const value = input.value.trim();

        if (!value) {

            input.focus();

            throw new Error(
                "Please complete: "
                + key.replaceAll("_", " ")
            );
        }

        result[key] = value;
    }

    if (
        !allowedTechnologies.includes(
            result.primary_technology
        )
    ) {

        throw new Error(
            "Please select a valid primary technology."
        );
    }

    return result;
}


// =====================================
// BUILD REQUIREMENT PAYLOAD
// =====================================

function buildCreatePayload(container) {

    const data = Array.from(
        container.children
    ).map(getFields);

    if (
        data.length < 1
        || data.length > 100
    ) {

        throw new Error(
            "Submit between 1 and 100 requirements."
        );
    }

    return data;
}


// =====================================
// LOGIN AND REGISTRATION
// =====================================

function initAuth() {

    let registering = false;

    const form = $("auth-form");


    // SWITCH BETWEEN LOGIN AND REGISTER

    function setMode(register) {

        registering = register;

        $("login-tab").classList.toggle(
            "selected",
            !register
        );

        $("register-tab").classList.toggle(
            "selected",
            register
        );

        $("login-tab").setAttribute(
            "aria-pressed",
            String(!register)
        );

        $("register-tab").setAttribute(
            "aria-pressed",
            String(register)
        );

        $("name-field").hidden = !register;

        $("confirm-field").hidden = !register;

        $("password-hint").hidden = !register;

        const nameInput =
            form.elements.namedItem("name");

        const confirmInput =
            form.elements.namedItem("confirm_password");

        const passwordInput =
            form.elements.namedItem("password");

        nameInput.required = register;

        nameInput.disabled = !register;

        confirmInput.required = register;

        confirmInput.disabled = !register;

        passwordInput.minLength =
            register ? 12 : 1;

        passwordInput.autocomplete =
            register
                ? "new-password"
                : "current-password";

        $("auth-heading").textContent =
            register

                ? "Create an account"

                : "Welcome back";

        $("auth-subtitle").textContent =
            register

                ? "Register to access the client portal."

                : "Sign in to manage your requirements.";

        $("auth-submit").textContent =
            register

                ? "Create account"

                : "Sign in";

        message("auth-message");
    }


    $("login-tab").onclick = () => {

        setMode(false);
    };


    $("register-tab").onclick = () => {

        setMode(true);
    };


    setMode(false);


    // =================================
    // LOGIN / REGISTER SUBMISSION
    // =================================

    form.addEventListener(
        "submit",
        async event => {

            event.preventDefault();

            message("auth-message");

            const submit = $("auth-submit");

            submit.disabled = true;

            $("login-tab").disabled = true;

            $("register-tab").disabled = true;

            const email =
                form.elements.namedItem("email")
                    .value.trim();

            const password =
                form.elements.namedItem("password")
                    .value;

            try {

                if (registering) {

                    // REGISTER NEW USER

                    const name =
                        form.elements.namedItem("name")
                            .value.trim();

                    const confirm_password =
                        form.elements.namedItem(
                            "confirm_password"
                        ).value;

                    if (!name) {

                        throw new Error(
                            "Please enter your name."
                        );
                    }

                    if (
                        password !== confirm_password
                    ) {

                        throw new Error(
                            "Passwords do not match."
                        );
                    }

                    await api(
                        "/register",
                        {
                            method: "POST",

                            protectedRoute: false,

                            body: {
                                name,
                                email,
                                password,
                                confirm_password
                            }
                        }
                    );

                    setMode(false);

                    form.elements.namedItem(
                        "password"
                    ).value = "";

                    form.elements.namedItem(
                        "confirm_password"
                    ).value = "";

                    message(
                        "auth-message",
                        "Account created successfully. Please sign in."
                    );

                } else {

                    // LOGIN

                    const result = await api(
                        "/login",
                        {
                            method: "POST",

                            protectedRoute: false,

                            body: {
                                email,
                                password
                            }
                        }
                    );

                    sessionStorage.setItem(
                        tokenKey,
                        result.access_token
                    );

                    sessionStorage.setItem(
                        nameKey,
                        result.user.name
                    );

                    location.replace(
                        "requirements.html"
                    );
                }

            } catch (err) {

                message(
                    "auth-message",
                    err.message,
                    true
                );

            } finally {

                submit.disabled = false;

                $("login-tab").disabled = false;

                $("register-tab").disabled = false;
            }
        }
    );
}


// =====================================
// REQUIREMENTS PAGE
// =====================================

function initRequirements() {

    if (!sessionStorage.getItem(tokenKey)) {

        logout();

        return;
    }

    $("user-name").textContent =
        sessionStorage.getItem(nameKey)
        || "Signed in";

    $("logout").onclick = logout;

    let requirements = [];

    let editing = null;

    let refreshVersion = 0;

    const rows = $("requirement-fields");

    const dialog = $("edit-dialog");


    // =================================
    // RENUMBER REQUIREMENT FORMS
    // =================================

    function renumber() {

        [...rows.children].forEach(
            (row, index) => {

                row.querySelector(
                    "legend"
                ).textContent =
                    "Requirement " + (index + 1);

                row.querySelector(
                    ".remove-row"
                ).disabled =
                    rows.children.length === 1;
            }
        );

        $("add-row").disabled =
            rows.children.length >= 100;
    }


    // =================================
    // ADD ANOTHER REQUIREMENT
    // =================================

    function addRow() {

        if (rows.children.length >= 100) {

            return;
        }

        const fragment =
            $("requirement-template")
                .content.cloneNode(true);

        const fieldset =
            fragment.querySelector("fieldset");

        fieldset.querySelector(
            ".remove-row"
        ).onclick = () => {

            if (rows.children.length > 1) {

                fieldset.remove();

                renumber();
            }
        };

        rows.append(fragment);

        renumber();
    }


    addRow();

    $("add-row").onclick = addRow;


    // =================================
    // OPEN / CLOSE REQUIREMENT FORM
    // =================================

    $("open-create").onclick = () => {

        $("create-panel").hidden = false;

        rows.querySelector("input").focus();
    };


    $("close-create").onclick = () => {

        $("create-panel").hidden = true;
    };


    // =================================
    // DISPLAY REQUIREMENTS TABLE
    // =================================

    function render() {

        const query =
            $("search").value
                .toLowerCase()
                .trim();

        const filtered = requirements.filter(
            row => Object.values(row).some(
                value => String(value)
                    .toLowerCase()
                    .includes(query)
            )
        );

        const tbody = $("requirements-body");

        tbody.replaceChildren();

        $("result-count").textContent =
            filtered.length
            + " of "
            + requirements.length
            + " requirements";

        $("empty-state").hidden =
            filtered.length > 0;

        $("empty-state").textContent =
            requirements.length

                ? "No matching requirements."

                : "No requirements yet. Add your first requirement.";


        for (const row of filtered) {

            const tr =
                document.createElement("tr");


            function cell(value) {

                const td =
                    document.createElement("td");

                td.textContent = value ?? "";

                tr.append(td);

                return td;
            }


            // REQUIREMENT ID

            cell(row.req_id);


            // CLIENT NAME

            cell(row.client_name);


            // TITLE AND DESCRIPTION

            const titleCell = cell("");

            const heading =
                document.createElement("strong");

            heading.textContent =
                row.title;

            const description =
                document.createElement("p");

            description.className = "desc";

            description.textContent =
                row.description;

            titleCell.append(
                heading,
                description
            );


            // PRIMARY TECHNOLOGY

            const techCell = cell("");

            const primary =
                document.createElement("strong");

            primary.textContent =
                row.primary_technology
                || "Not specified";


            // TECHNOLOGY DETAILS

            const details =
                document.createElement("p");

            details.className = "desc";

            details.textContent =
                row.technology;

            techCell.append(
                primary,
                details
            );


            // CREATED DATE

            cell(row.created_at);


            // ACTION BUTTONS

            const actionCell = cell("");

            const actions =
                document.createElement("div");

            actions.className = "actions";


            // EDIT BUTTON

            const edit =
                document.createElement("button");

            edit.type = "button";

            edit.className = "secondary";

            edit.textContent = "Edit";

            edit.onclick = () => {

                openEdit(row);
            };


            // DELETE BUTTON

            const del =
                document.createElement("button");

            del.type = "button";

            del.className = "text-danger";

            del.textContent = "Delete";

            del.onclick = () => {

                removeRequirement(row, del);
            };


            actions.append(edit, del);

            actionCell.append(actions);

            tbody.append(tr);
        }
    }


    // =================================
    // FETCH USER-SPECIFIC REQUIREMENTS
    // =================================

    async function refresh() {

        const version = ++refreshVersion;

        try {

            const records = await api(
                "/requirements"
            );

            if (version !== refreshVersion) {

                return;
            }

            if (!Array.isArray(records)) {

                throw new Error(
                    "Invalid requirement response."
                );
            }

            requirements = records;

            render();

        } catch (err) {

            if (version === refreshVersion) {

                message(
                    "page-message",
                    err.message,
                    true
                );

                $("result-count").textContent =
                    "Could not load requirements.";
            }
        }
    }


    $("refresh").onclick = () => {

        message("page-message");

        refresh();
    };


    $("search").oninput = render;


    // =================================
    // SUBMIT SINGLE/MULTIPLE REQUIREMENTS
    // =================================

    $("create-form").addEventListener(
        "submit",
        async event => {

            event.preventDefault();

            const submit = $("submit-rows");

            if (submit.disabled) return;

            submit.disabled = true;

            $("add-row").disabled = true;

            message("create-message");

            try {

                // Always submit requirements as an array.

                const payload =
                    buildCreatePayload(rows);

                console.info(
                    "Submitting "
                    + payload.length
                    + " requirement(s).",
                    Object.keys(payload[0])
                );

                for (const row of rows.children) {

                    row.disabled = true;
                }

                const created = await api(
                    "/requirements",
                    {
                        method: "POST",

                        body: payload
                    }
                );


                // RESET AFTER SUCCESSFUL SUBMISSION

                rows.replaceChildren();

                addRow();

                $("create-panel").hidden = true;

                message("create-message");

                const count =
                    Array.isArray(created)

                        ? created.length

                        : payload.length;

                message(
                    "page-message",
                    count
                    + " requirement(s) submitted successfully."
                );

                await refresh();

            } catch (err) {

                message(
                    "create-message",
                    err.message,
                    true
                );

            } finally {

                submit.disabled = false;

                for (const row of rows.children) {

                    row.disabled = false;
                }

                renumber();
            }
        }
    );


    // =================================
    // OPEN EDIT REQUIREMENT
    // =================================

    function openEdit(row) {

        editing = row.req_id;

        $("edit-id").textContent =
            row.req_id;

        const form = $("edit-form");

        for (const key of fields) {

            const input =
                form.elements.namedItem(key);

            if (!input) {

                message(
                    "page-message",
                    "Missing edit field: " + key,
                    true
                );

                return;
            }

            input.value = row[key] ?? "";
        }

        message("edit-message");

        dialog.showModal();
    }


    $("close-edit").onclick = () => {

        if (!$("save-edit").disabled) {

            dialog.close();
        }
    };


    // =================================
    // UPDATE REQUIREMENT
    // =================================

    $("edit-form").addEventListener(
        "submit",
        async event => {

            event.preventDefault();

            const submit = $("save-edit");

            if (submit.disabled) return;

            submit.disabled = true;

            const id = editing;

            message("edit-message");

            try {

                const payload = getFields(
                    $("edit-form")
                );

                await api(
                    "/requirements/"
                    + encodeURIComponent(id),
                    {
                        method: "PUT",

                        body: payload
                    }
                );

                dialog.close();

                message(
                    "page-message",
                    id + " updated successfully."
                );

                await refresh();

            } catch (err) {

                message(
                    "edit-message",
                    err.message,
                    true
                );

            } finally {

                submit.disabled = false;
            }
        }
    );


    // =================================
    // DELETE REQUIREMENT
    // =================================

    async function removeRequirement(
        row,
        button
    ) {

        const confirmed = confirm(
            "Delete "
            + row.req_id
            + " — "
            + row.title
            + "? This cannot be undone."
        );

        if (!confirmed) {

            return;
        }

        button.disabled = true;

        try {

            await api(
                "/requirements/"
                + encodeURIComponent(row.req_id),
                {
                    method: "DELETE"
                }
            );

            message(
                "page-message",
                row.req_id
                + " deleted successfully."
            );

            await refresh();

        } catch (err) {

            message(
                "page-message",
                err.message,
                true
            );

        } finally {

            button.disabled = false;
        }
    }


    // =================================
    // INITIAL PAGE LOAD
    // =================================

    refresh();
}


// =====================================
// INITIALIZE CURRENT PAGE
// =====================================

if (page === "auth") {

    initAuth();
}

if (page === "requirements") {

    initRequirements();
}