
"use strict";

const serviceId = JSON.parse(
    document.getElementById("pulsewatch-service-id").textContent
);

const state = {
    service: null,
    jobs: [],
    analytics: null,
    page: 1,
    perPage: 10,
    totalPages: 1,
    filter: "all",
    analyticsRange: "24h",
    loading: false,
    checkInProgress: false
};

const $ = (id) => document.getElementById(id);

/* Utility functions */

function escapeHTML(value) {
    return String(value ?? "").replace(/[&<>"']/g, (char) => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#039;"
    })[char]);
}

function formatDate(value) {
    if (!value) return "—";

    const date = new Date(value);

    if (Number.isNaN(date.getTime())) return "—";

    return date.toLocaleString();
}

function sleep(milliseconds) {
    return new Promise(resolve => {
        window.setTimeout(resolve, milliseconds);
    });
}

let messageTimer = null;

function showMessage(message, isError = false) {
    const box = $("pageMessage");

    if (messageTimer) {
        window.clearTimeout(messageTimer);
    }

    box.textContent = message;
    box.classList.remove("hidden", "error");

    if (isError) {
        box.classList.add("error");
    }

    messageTimer = window.setTimeout(() => {
        box.classList.add("hidden");
        messageTimer = null;
    }, 5000);
}

async function apiRequest(url, options = {}) {
    const response = await fetch(url, {
        ...options,
        headers: {
            ...(options.body ? {
                "Content-Type": "application/json"
            } : {}),
            ...(options.headers || {})
        }
    });

    const data = await response.json().catch(() => ({}));

    if (!response.ok) {
        throw new Error(
            data.message ||
            data.error ||
            `API request failed with status ${response.status}`
        );
    }

    return data;
}

/* Load service details */

async function loadServiceDetails() {
    const data = await apiRequest(`/api/services/${serviceId}`);

    state.service = data.service;

    renderService(data.service);
}

/* Load service analytics */

async function loadAnalytics() {
    const data = await apiRequest(
        `/api/services/${serviceId}/analytics?range=${state.analyticsRange}`
    );

    state.analytics = data;

    renderAnalytics(data);
}

/* Render analytics summary */

function renderAnalytics(data) {
    const stats = data.summary || {};

    $("totalChecks").textContent = stats.total_checks ?? 0;

    $("successRate").textContent =
        `${Number(stats.success_rate ?? 0).toFixed(1)}%`;

    $("averageResponse").textContent =
        stats.average_response_time_ms == null
            ? "—"
            : `${Number(stats.average_response_time_ms).toFixed(2)} ms`;

    $("failedChecks").textContent = stats.failed ?? 0;

    $("lastUpdated").textContent =
        `Updated ${new Date().toLocaleTimeString()}`;

    renderAnalyticsCharts(data);
}

/* Render analytics charts */

function renderAnalyticsCharts(data) {
    const responseHistory = Array.isArray(data.response_time_history)
        ? data.response_time_history
        : [];

    const httpDistribution = Array.isArray(data.http_distribution)
        ? data.http_distribution
        : [];

    renderAnalyticsResponseChart(responseHistory);
    renderAnalyticsHTTPDistribution(httpDistribution);
}

/* Draw response-time chart using analytics data */

function renderAnalyticsResponseChart(history) {
    const svg = $("responseChart");

    const validHistory = [...history]
        .filter(item => item.response_time_ms != null)
        .sort((a, b) =>
            new Date(a.created_at) - new Date(b.created_at)
        );

    if (validHistory.length === 0) {
        svg.innerHTML = `
            <text x="350" y="110" text-anchor="middle"
                  fill="currentColor">
                No response-time data available for this period
            </text>
        `;
        return;
    }

    const values = validHistory.map(item =>
        Number(item.response_time_ms)
    );

    const left = 42;
    const right = 680;
    const top = 20;
    const bottom = 180;

    const maxValue = Math.max(...values, 1);
    const minValue = Math.min(...values, 0);
    const range = Math.max(maxValue - minValue, 1);

    const points = values.map((value, index) => {
        const x = values.length === 1
            ? (left + right) / 2
            : left + (index / (values.length - 1)) * (right - left);

        const y = bottom -
            ((value - minValue) / range) * (bottom - top);

        return { x, y, value };
    });

    const path = points.map((point, index) =>
        `${index === 0 ? "M" : "L"} ${point.x} ${point.y}`
    ).join(" ");

    const gridLines = [20, 60, 100, 140, 180].map(y => `
        <line x1="${left}" y1="${y}" x2="${right}" y2="${y}"
              stroke="currentColor" opacity=".12"
              stroke-dasharray="4 5"/>
    `).join("");

    const dots = points.map(point => `
        <circle cx="${point.x}" cy="${point.y}" r="4"
                fill="#6758e8" stroke="white" stroke-width="1.5">
            <title>${point.value.toFixed(2)} ms</title>
        </circle>
    `).join("");

    svg.innerHTML = `
        ${gridLines}

        <path d="${path}" fill="none"
              stroke="#6758e8"
              stroke-width="3"
              stroke-linecap="round"
              stroke-linejoin="round"/>

        ${dots}

        <text x="${left}" y="205"
              fill="currentColor" opacity=".65"
              font-size="10">Older</text>

        <text x="${right}" y="205"
              text-anchor="end"
              fill="currentColor" opacity=".65"
              font-size="10">Recent</text>
    `;
}

/* HTTP status distribution from analytics */

function renderAnalyticsHTTPDistribution(entries) {
    const container = $("httpDistribution");

    if (!entries.length) {
        container.innerHTML =
            '<p class="muted">No HTTP status data available.</p>';
        return;
    }

    const total = entries.reduce(
        (sum, item) => sum + item.count,
        0
    );

    container.innerHTML = entries.map(item => {
        const code = String(item.http_status);
        const count = Number(item.count);
        const percentage = total
            ? (count / total) * 100
            : 0;

        const number = Number(code);

        let category = "other";

        if (number >= 200 && number < 300) {
            category = "success";
        } else if (number >= 300 && number < 400) {
            category = "redirect";
        } else if (number >= 400 && number < 500) {
            category = "client-error";
        } else if (number >= 500) {
            category = "server-error";
        }

        return `
            <div class="http-row">
                <div class="http-label">
                    <span>HTTP ${escapeHTML(code)}</span>
                    <strong>${count} (${percentage.toFixed(0)}%)</strong>
                </div>

                <div class="http-track">
                    <div class="http-fill ${category}"
                         style="width:${percentage}%"></div>
                </div>
            </div>
        `;
    }).join("");
}

/* Display service information */

function renderService(service) {
    $("serviceName").textContent = service.name;

    const url = $("serviceUrl");
    url.textContent = service.url;
    url.href = service.url;

    $("serviceDescription").textContent =
        service.description || "No description provided.";

    $("createdAt").textContent =
        `Registered: ${formatDate(service.created_at)}`;

    const status = $("serviceStatus");

    status.textContent = service.enabled ? "Enabled" : "Disabled";
    status.className =
        `status-badge ${service.enabled ? "enabled" : "disabled"}`;

    $("toggleService").textContent =
        service.enabled ? "Disable monitoring" : "Enable monitoring";

    $("toggleService").disabled = false;
}

/* Load individual health-check records */

async function loadJobs() {
    const query = new URLSearchParams({
        page: state.page,
        per_page: state.perPage
    });

    const data = await apiRequest(
        `/api/services/${serviceId}/jobs?${query}`
    );

    state.jobs = data.items || [];

    state.totalPages = Math.max(
        1,
        data.pagination.pages || 1
    );

    renderHistory();
    renderPagination(data.pagination);
}

/* Render the history table */

function renderHistory() {
    const tbody = $("historyBody");

    const filteredJobs = state.filter === "all"
        ? state.jobs
        : state.jobs.filter(job => job.status === state.filter);

    if (filteredJobs.length === 0) {
        tbody.innerHTML = `
            <tr>
                <td colspan="6" class="empty-cell">
                    No health checks found for this filter.
                </td>
            </tr>
        `;
        return;
    }

    tbody.innerHTML = filteredJobs.map(job => `
        <tr>
            <td class="job-id" title="${escapeHTML(job.id)}">
                ${escapeHTML(job.id.slice(0, 8))}...
            </td>
            <td>${escapeHTML(formatDate(job.created_at))}</td>
            <td>
                <span class="table-status ${escapeHTML(job.status)}">
                    ${escapeHTML(job.status)}
                </span>
            </td>
            <td>${job.http_status ?? "—"}</td>
            <td>
                ${job.response_time_ms == null
                    ? "—"
                    : `${Number(job.response_time_ms).toFixed(2)} ms`}
            </td>
            <td title="${escapeHTML(job.error_message || "")}">
                ${escapeHTML(job.error_message || "—")}
            </td>
        </tr>
    `).join("");
}

/* Render pagination */

function renderPagination(pagination) {
    $("paginationInfo").textContent =
        `Page ${pagination.page} of ${Math.max(1, pagination.pages)} · ${pagination.total} checks`;

    $("previousPage").disabled = !pagination.has_previous;
    $("nextPage").disabled = !pagination.has_next;
}

/* Enable or disable service */

async function toggleService() {
    if (!state.service) return;

    const button = $("toggleService");
    const newEnabledState = !state.service.enabled;

    button.disabled = true;
    button.textContent = "Updating...";

    try {
        const data = await apiRequest(`/api/services/${serviceId}`, {
            method: "PATCH",
            body: JSON.stringify({
                enabled: newEnabledState
            })
        });

        state.service = data.service;

        renderService(data.service);

        showMessage(
            newEnabledState
                ? "Monitoring enabled successfully."
                : "Monitoring disabled successfully."
        );
    } catch (error) {
        button.disabled = false;
        renderService(state.service);
        showMessage(error.message, true);
    }
}

/* Poll the existing job API until the check completes */

async function pollJobStatus(jobId) {
    const maximumWait = 30000;
    const pollingInterval = 1000;
    const startTime = Date.now();

    while (Date.now() - startTime < maximumWait) {

        const data = await apiRequest(`/api/jobs/${jobId}`);

        // Support either a direct job response or {"job": {...}}.
        const job = data.job || data;

        if (!job.status) {
            throw new Error("Job response does not contain a status.");
        }

        const status = String(job.status).toLowerCase();

        if (status === "succeeded" || status === "failed") {
            return job;
        }

        await sleep(pollingInterval);
    }

    return null;
}

/* Run a new health check */

async function runCheck() {
    const button = $("runCheck");

    // Prevent multiple health checks from being queued simultaneously.
    if (state.checkInProgress) return;

    if (!state.service || !state.service.enabled) {
        showMessage("Enable this service before running a check.", true);
        return;
    }

    state.checkInProgress = true;

    button.disabled = true;
    button.textContent = "Queuing...";

    try {
        // Step 1: Create a new monitoring job.
        const response = await apiRequest("/api/jobs", {
            method: "POST",
            body: JSON.stringify({
                service_id: Number(serviceId)
            })
        });

        const jobId = response.id || response.job?.id;

        if (!jobId) {
            throw new Error("Job was created but its ID was not returned.");
        }

        showMessage(`Health check queued: ${jobId}`);

        button.textContent = "Checking...";

        // Step 2: Poll the job status every second.
        const completedJob = await pollJobStatus(jobId);

        // Step 3: Handle timeout.
        if (!completedJob) {
            showMessage(
                "Health check is still processing. Refresh the page shortly.",
                true
            );
            return;
        }

        // Step 4: Display the actual result.
        if (completedJob.status === "succeeded") {
            showMessage(
                `Health check completed successfully. HTTP ${completedJob.http_status ?? "—"}`
            );
        } else {
            showMessage(
                `Health check failed: ${completedJob.error_message || "Unknown error"}`,
                true
            );
        }

        // Step 5: Refresh statistics, charts and history.
        state.page = 1;

        await refreshPageData();

    } catch (error) {
        showMessage(error.message, true);

        // Refresh existing information even if polling encountered an error.
        await refreshPageData().catch(() => {});
    } finally {
        state.checkInProgress = false;
        button.disabled = false;
        button.textContent = "↻ Run Check";
    }
}

/* Refresh page data */

async function refreshPageData() {
    try {
        await loadServiceDetails();
        await loadAnalytics();
        await loadJobs();
    } catch (error) {
        showMessage(error.message, true);
        throw error;
    }
}

/* Event listeners */

$("toggleService").addEventListener("click", toggleService);
$("runCheck").addEventListener("click", runCheck);

$("previousPage").addEventListener("click", async () => {
    if (state.page > 1) {
        state.page--;
        await loadJobs();
    }
});

$("nextPage").addEventListener("click", async () => {
    if (state.page < state.totalPages) {
        state.page++;
        await loadJobs();
    }
});

$("statusFilter").addEventListener("change", event => {
    state.filter = event.target.value;
    renderHistory();
});

$("analyticsRange").addEventListener("change", async event => {
    state.analyticsRange = event.target.value;

    try {
        await loadAnalytics();
    } catch (error) {
        showMessage(error.message, true);
    }
});

const savedTheme = localStorage.getItem("pulsewatch-theme");

if (savedTheme === "dark") {
    document.body.classList.add("dark");
}

$("themeToggle").addEventListener("click", () => {
    document.body.classList.toggle("dark");

    const theme = document.body.classList.contains("dark")
        ? "dark"
        : "light";

    localStorage.setItem("pulsewatch-theme", theme);
});

/* Initial page load */

async function initializePage() {
    if (!Number.isInteger(Number(serviceId)) || Number(serviceId) < 1) {
        showMessage("Invalid service ID.", true);
        return;
    }

    try {
        await loadServiceDetails();
        await loadAnalytics();
        await loadJobs();
    } catch (error) {
        showMessage(error.message, true);
    }
}

initializePage();
