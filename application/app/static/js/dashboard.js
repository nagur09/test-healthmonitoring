
const API = "/api";

const servicesTable = document.getElementById("services-table");
const archivedServicesTable = document.getElementById(
    "archived-services-table"
);
const serviceForm = document.getElementById("service-form");
const modal = document.getElementById("service-modal");
const jobResult = document.getElementById("job-result");

let servicesCache = [];
let archivedServicesCache = [];
let toastTimer;
let editingServiceId = null;

function escapeHTML(value) {
    return String(value ?? "").replace(/[&<>"']/g, character => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;"
    })[character]);
}

async function apiRequest(url, options = {}) {
    const response = await fetch(url, options);
    const data = await response.json();

    if (!response.ok) {
        throw new Error(data.message || data.error || `HTTP ${response.status}`);
    }

    return data;
}

function notify(message) {
    const toast = document.getElementById("toast");
    toast.textContent = message;
    toast.classList.add("show");

    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toast.classList.remove("show"), 3000);
}

function openModal() {
    editingServiceId = null;

    serviceForm.reset();

    document.getElementById("service-modal-title").textContent =
        "Add a new service";

    document.getElementById("add-service-button").textContent =
        "Register Service";

    document.getElementById("service-interval").value = "5";

    document.getElementById("form-message").textContent = "";

    modal.classList.remove("hidden");

    document.getElementById("service-name").focus();
}

function openEditModal(serviceId) {
    const service = servicesCache.find(
        item => item.id === serviceId
    );

    if (!service) {
        notify("Service not found");
        return;
    }

    editingServiceId = service.id;

    document.getElementById("service-name").value = service.name;
    document.getElementById("service-url").value = service.url;

    document.getElementById("service-description").value =
        service.description || "";

    document.getElementById("service-interval").value =
        String(service.check_interval_minutes || 5);

    document.getElementById("service-modal-title").textContent =
        "Edit Service";

    document.getElementById("add-service-button").textContent =
        "Save Changes";

    document.getElementById("form-message").textContent = "";

    modal.classList.remove("hidden");

    document.getElementById("service-name").focus();
}

function closeModal() {
    modal.classList.add("hidden");
    document.getElementById("form-message").textContent = "";
    editingServiceId = null;
}

document.getElementById("open-modal-button")
    .addEventListener("click", openModal);

document.getElementById("close-modal-button")
    .addEventListener("click", closeModal);

document.getElementById("cancel-modal-button")
    .addEventListener("click", closeModal);

modal.addEventListener("click", event => {
    if (event.target.hasAttribute("data-close-modal")) {
        closeModal();
    }
});

document.addEventListener("keydown", event => {
    if (event.key === "Escape") closeModal();
});

document.getElementById("theme-toggle").addEventListener("click", () => {
    document.body.classList.toggle("dark");

    const isDark = document.body.classList.contains("dark");
    document.getElementById("theme-toggle").textContent =
        isDark ? "☀" : "☾";
});

async function checkAPI() {
    const badge = document.getElementById("sidebar-api-status");

    try {
        await apiRequest("/api/status");
        badge.textContent = "API is responding";
    } catch {
        badge.textContent = "API unavailable";
    }
}

function renderServices() {
    const search = document.getElementById("service-search")
        .value.toLowerCase().trim();

    const filter = document.getElementById("service-filter").value;

    const filtered = servicesCache.filter(service => {
        const matchesSearch =
            service.name.toLowerCase().includes(search) ||
            service.url.toLowerCase().includes(search) ||
            (service.description || "").toLowerCase().includes(search);

        const matchesFilter =
            filter === "all" ||
            (filter === "enabled" && service.enabled) ||
            (filter === "disabled" && !service.enabled);

        return matchesSearch && matchesFilter;
    });

    if (!filtered.length) {
        servicesTable.innerHTML =
            '<tr><td colspan="5" class="empty-cell">No matching services found.</td></tr>';
    } else {
        servicesTable.innerHTML = filtered.map(service => `
            <tr>
                <td>
                    <a class="service-details-link"
                       href="/services/${service.id}">
                        ${escapeHTML(service.name)}
                    </a>
                    <span class="service-id">Service ID: ${service.id}</span>
                </td>
                <td>
                    <a class="endpoint"
                       href="${escapeHTML(service.url)}"
                       target="_blank" rel="noopener noreferrer">
                        ${escapeHTML(service.url)}
                    </a>
                </td>
                <td>${escapeHTML(service.description || "No description")}</td>
                <td>
                    <span class="status-pill ${service.enabled ? "enabled" : "disabled"}">
                        ${service.enabled ? "● Enabled" : "● Disabled"}
                    </span>
                </td>
                <td>
                    <div class="service-actions">
                        <button
                            class="secondary-button"
                            type="button"
                            data-edit-service="${service.id}">
                            Edit
                        </button>

                        <button
                            class="archive-button"
                            type="button"
                            data-archive-service="${service.id}">
                            Archive
                        </button>

                        <button
                            class="toggle-button ${service.enabled ? "disable-action" : "enable-action"}"
                            type="button"
                            data-toggle-service="${service.id}"
                            data-enabled="${service.enabled}">
                            ${service.enabled ? "Disable" : "Enable"}
                        </button>

                        <button
                            class="run-button"
                            type="button"
                            data-service-id="${service.id}"
                            ${service.enabled ? "" : "disabled"}>
                            ▶ Run Check
                        </button>
                    </div>
                </td>
            </tr>
        `).join("");
    }

    document.getElementById("service-count").textContent =
        `${filtered.length} of ${servicesCache.length} services`;

    document.getElementById("table-footer-text").textContent =
        `Showing ${filtered.length} services`;
}

function renderArchivedServices() {
    if (!archivedServicesCache.length) {
        archivedServicesTable.innerHTML = `
            <tr>
                <td colspan="5" class="empty-cell">
                    No archived services found.
                </td>
            </tr>
        `;
    } else {
        archivedServicesTable.innerHTML =
            archivedServicesCache.map(service => `
                <tr>
                    <td>
                        <span class="service-name">
                            ${escapeHTML(service.name)}
                        </span>
                        <span class="service-id">
                            Service ID: ${service.id}
                        </span>
                    </td>

                    <td>
                        <a class="endpoint"
                           href="${escapeHTML(service.url)}"
                           target="_blank"
                           rel="noopener noreferrer">
                            ${escapeHTML(service.url)}
                        </a>
                    </td>

                    <td>
                        ${escapeHTML(service.description || "No description")}
                    </td>

                    <td>
                        <span class="status-pill disabled">
                            Archived
                        </span>
                    </td>

                    <td>
                        <button
                            class="secondary-button"
                            type="button"
                            data-restore-service="${service.id}">
                            Restore
                        </button>
                    </td>
                </tr>
            `).join("");
    }

    document.getElementById("archived-service-count").textContent =
        `${archivedServicesCache.length} archived`;

    document.getElementById("archived-table-footer").textContent =
        `Showing ${archivedServicesCache.length} archived services`;
}

async function loadArchivedServices() {
    archivedServicesTable.innerHTML = `
        <tr>
            <td colspan="5" class="empty-cell">
                Loading archived services...
            </td>
        </tr>
    `;

    try {
        const data = await apiRequest(`${API}/services/archived`);

        archivedServicesCache = data.items || [];

        renderArchivedServices();

    } catch (error) {
        archivedServicesTable.innerHTML = `
            <tr>
                <td colspan="5" class="empty-cell">
                    ${escapeHTML(error.message)}
                </td>
            </tr>
        `;

        notify("Unable to load archived services");
    }
}

async function loadServices() {
    servicesTable.innerHTML =
        '<tr><td colspan="5" class="empty-cell">Loading services...</td></tr>';

    try {
        const data = await apiRequest(`${API}/services`);
        servicesCache = data.items || [];

        const enabled = servicesCache.filter(item => item.enabled).length;
        const disabled = servicesCache.length - enabled;

        document.getElementById("total-services").textContent =
            servicesCache.length;

        document.getElementById("enabled-services").textContent = enabled;
        document.getElementById("disabled-services").textContent = disabled;

        renderServices();

    } catch (error) {
        servicesTable.innerHTML =
            `<tr><td colspan="5" class="empty-cell">${escapeHTML(error.message)}</td></tr>`;
        notify("Unable to load services");
    }
}

document.getElementById("service-search")
    .addEventListener("input", renderServices);

document.getElementById("service-filter")
    .addEventListener("change", renderServices);

serviceForm.addEventListener("submit", async event => {
    event.preventDefault();

    const button = document.getElementById("add-service-button");
    const message = document.getElementById("form-message");

    const isEditing = editingServiceId !== null;

    const payload = {
        name: document.getElementById("service-name").value.trim(),
        url: document.getElementById("service-url").value.trim(),
        description:
            document.getElementById("service-description").value.trim(),
        check_interval_minutes: Number(
            document.getElementById("service-interval").value
        )
    };

    button.disabled = true;
    button.textContent = isEditing ? "Saving..." : "Registering...";

    try {
        const url = isEditing
            ? `${API}/services/${editingServiceId}`
            : `${API}/services`;

        await apiRequest(url, {
            method: isEditing ? "PUT" : "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });

        serviceForm.reset();

        closeModal();

        await loadServices();
        await loadArchivedServices();
        await loadHistory();

        notify(
            isEditing
                ? "Service updated successfully"
                : "Service registered successfully"
        );

    } catch (error) {
        message.textContent = error.message;
    } finally {
        button.disabled = false;
        button.textContent = isEditing
            ? "Save Changes"
            : "Register Service";
    }
});

servicesTable.addEventListener("click", async event => {

    // Edit service
    const editButton = event.target.closest("[data-edit-service]");

    if (editButton) {
        const serviceId = Number(editButton.dataset.editService);
        openEditModal(serviceId);
        return;
    }

    // Archive service
    const archiveButton = event.target.closest("[data-archive-service]");

    if (archiveButton) {
        const serviceId = Number(archiveButton.dataset.archiveService);

        const service = servicesCache.find(
            item => item.id === serviceId
        );

        if (!service) {
            notify("Service not found");
            return;
        }

        const confirmed = window.confirm(
            `Are you sure you want to archive "${service.name}"?\n\n` +
            "Automatic monitoring will stop. Existing monitoring history will be preserved."
        );

        if (!confirmed) {
            return;
        }

        archiveButton.disabled = true;
        archiveButton.textContent = "Archiving...";

        try {
            await apiRequest(`${API}/services/${serviceId}`, {
                method: "DELETE"
            });

            await loadServices();
            await loadArchivedServices();
            await loadHistory();

            notify("Service archived successfully");

        } catch (error) {
            notify(`Unable to archive service: ${error.message}`);
            await loadServices();
        }

        return;
    }

    // Enable / Disable service
    const toggleButton = event.target.closest("[data-toggle-service]");

    if (toggleButton) {
        const serviceId = Number(toggleButton.dataset.toggleService);
        const currentlyEnabled = toggleButton.dataset.enabled === "true";
        const newEnabledState = !currentlyEnabled;

        toggleButton.disabled = true;
        toggleButton.textContent = "Updating...";

        try {
            await apiRequest(`${API}/services/${serviceId}`, {
                method: "PATCH",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    enabled: newEnabledState
                })
            });

            await loadServices();

            notify(
                newEnabledState
                    ? "Service enabled successfully"
                    : "Service disabled successfully"
            );

        } catch (error) {
            notify(`Unable to update service: ${error.message}`);
            await loadServices();
        }

        return;
    }

    // Run health check
    const button = event.target.closest(".run-button");

    if (!button || button.disabled) return;

    const serviceId = Number(button.dataset.serviceId);
    const originalText = button.textContent;

    button.disabled = true;
    button.textContent = "Submitting...";

    try {
        const job = await apiRequest(`${API}/jobs`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                service_id: serviceId
            })
        });

        notify("Health check submitted");
        await showJobResult(job.id);

    } catch (error) {
        notify(`Health check failed: ${error.message}`);
    } finally {
        button.disabled = false;
        button.textContent = originalText;
    }
});

archivedServicesTable.addEventListener("click", async event => {
    const button = event.target.closest("[data-restore-service]");

    if (!button) return;

    const serviceId = Number(button.dataset.restoreService);

    const confirmed = window.confirm(
        "Restore this service? Monitoring will be enabled again."
    );

    if (!confirmed) return;

    button.disabled = true;
    button.textContent = "Restoring...";

    try {
        await apiRequest(
            `${API}/services/${serviceId}/restore`,
            {
                method: "POST"
            }
        );

        notify("Service restored successfully");

        await loadServices();
        await loadArchivedServices();

    } catch (error) {
        notify(`Unable to restore service: ${error.message}`);
        button.disabled = false;
        button.textContent = "Restore";
    }
});

async function showJobResult(jobId) {
    jobResult.className = "";
    jobResult.innerHTML =
        '<div class="result-empty">Checking service... Please wait.</div>';

    document.getElementById("latest-status").textContent = "Queued";
    document.getElementById("latest-service").textContent = "Check submitted";

    for (let attempt = 0; attempt < 30; attempt++) {
        try {
            const job = await apiRequest(
                `${API}/jobs/${encodeURIComponent(jobId)}`
            );

            const status = job.status || "unknown";

            document.getElementById("latest-status").textContent =
                status.charAt(0).toUpperCase() + status.slice(1);

            document.getElementById("latest-service").textContent =
                job.service_name || "Service";

            jobResult.innerHTML = `
                <div class="result-grid">
                    <div class="result-item">
                        <small>Service</small>
                        <strong>${escapeHTML(job.service_name)}</strong>
                    </div>
                    <div class="result-item">
                        <small>Job Status</small>
                        <span class="status-pill ${escapeHTML(status)}">
                            ${escapeHTML(status.toUpperCase())}
                        </span>
                    </div>
                    <div class="result-item">
                        <small>HTTP Status</small>
                        <strong>${escapeHTML(job.http_status ?? "Pending")}</strong>
                    </div>
                    <div class="result-item">
                        <small>Response Time</small>
                        <strong>${job.response_time_ms == null
                            ? "Pending"
                            : escapeHTML(job.response_time_ms) + " ms"}</strong>
                    </div>
                    <div class="result-item">
                        <small>Job ID</small>
                        <strong>${escapeHTML(job.id)}</strong>
                    </div>
                    <div class="result-item">
                        <small>Created At</small>
                        <strong>${escapeHTML(job.created_at)}</strong>
                    </div>
                </div>
                ${job.error_message
                    ? `<div class="result-error"><strong>Error:</strong> ${escapeHTML(job.error_message)}</div>`
                    : ""}
            `;

            if (["succeeded", "failed"].includes(status)) {
                notify(`Health check ${status}`);
                await loadHistory();
                return;
            }

        } catch (error) {
            jobResult.textContent = error.message;
            return;
        }

        await new Promise(resolve => setTimeout(resolve, 1000));
    }

    notify("Check is taking longer than expected");
}

document.getElementById("refresh-button").addEventListener("click", async () => {
    await checkAPI();
    await loadServices();
    await loadArchivedServices();
    await loadHistory();

    notify("Dashboard refreshed");
});

async function initializeDashboard() {
    await checkAPI();
    await loadServices();
    await loadArchivedServices();
    await loadHistory();
}

// ------------------------------
// Monitoring History
// ------------------------------

let historyPage = 1;
const historyPerPage = 10;
let historyPages = 0;
let historyCache = [];

function formatDate(value) {
    if (!value) return "-";

    const date = new Date(value);

    if (Number.isNaN(date.getTime())) return "-";

    return date.toLocaleString();
}

async function loadHistory() {
    const table = document.getElementById("history-table");

    table.innerHTML = `
        <tr>
            <td colspan="6" class="empty-cell">
                Loading monitoring history...
            </td>
        </tr>
    `;

    try {
        const data = await apiRequest(
            `${API}/jobs?page=${historyPage}&per_page=${historyPerPage}`
        );

        historyCache = data.items || [];
        historyPages = data.pagination?.pages || 0;

        renderHistory();

        document.getElementById("history-count").textContent =
            `${data.pagination?.total || 0} total health checks`;

        document.getElementById("history-page").textContent =
            `Page ${historyPage} of ${Math.max(historyPages, 1)}`;

        document.getElementById("history-prev").disabled =
            !data.pagination?.has_previous;

        document.getElementById("history-next").disabled =
            !data.pagination?.has_next;

    } catch (error) {
        table.innerHTML = `
            <tr>
                <td colspan="6" class="empty-cell">
                    ${escapeHTML(error.message)}
                </td>
            </tr>
        `;

        document.getElementById("history-count").textContent =
            "Unable to load history";

        document.getElementById("history-prev").disabled = true;
        document.getElementById("history-next").disabled = true;

        notify("Could not load monitoring history");
    }
}

function renderHistory() {
    const search = document.getElementById("history-search")
        .value.toLowerCase().trim();

    const filter = document.getElementById("history-filter").value;

    const filtered = historyCache.filter(job => {
        const matchesSearch =
            (job.service_name || "").toLowerCase().includes(search) ||
            (job.id || "").toLowerCase().includes(search);

        const matchesFilter =
            filter === "all" || job.status === filter;

        return matchesSearch && matchesFilter;
    });

    const table = document.getElementById("history-table");

    if (!filtered.length) {
        table.innerHTML = `
            <tr>
                <td colspan="6" class="empty-cell">
                    No matching monitoring records found.
                </td>
            </tr>
        `;
        return;
    }

    table.innerHTML = filtered.map(job => {
        const status = ["succeeded", "failed", "queued", "running"]
            .includes(job.status) ? job.status : "unknown";

        return `
            <tr>
                <td>
                    <span class="service-name">
                        ${escapeHTML(job.service_name || "Unknown service")}
                    </span>
                    <span class="service-id">
                        Service ID: ${escapeHTML(job.service_id)}
                    </span>
                </td>

                <td>
                    <span class="history-job-id"
                          title="${escapeHTML(job.id)}">
                        ${escapeHTML(job.id)}
                    </span>
                </td>

                <td>
                    <span class="status-pill ${status}">
                        ● ${escapeHTML(status.toUpperCase())}
                    </span>
                </td>

                <td>${escapeHTML(job.http_status ?? "-")}</td>

                <td>
                    ${job.response_time_ms == null
                        ? "-"
                        : escapeHTML(job.response_time_ms) + " ms"}
                </td>

                <td>
                    <span class="history-time">
                        ${escapeHTML(formatDate(job.created_at))}
                    </span>
                </td>
            </tr>
        `;
    }).join("");
}

document.getElementById("history-search")
    .addEventListener("input", renderHistory);

document.getElementById("history-filter")
    .addEventListener("change", renderHistory);

document.getElementById("history-refresh")
    .addEventListener("click", () => {
        loadHistory();
        notify("Monitoring history refreshed");
    });

document.getElementById("history-prev")
    .addEventListener("click", () => {
        if (historyPage > 1) {
            historyPage--;
            loadHistory();
        }
    });

document.getElementById("history-next")
    .addEventListener("click", () => {
        if (historyPage < historyPages) {
            historyPage++;
            loadHistory();
        }
    });

initializeDashboard();
