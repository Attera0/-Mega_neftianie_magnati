/* Автообновление DOM и индикация связи.
   Главная: список приборов слева, общий журнал статусов справа.
   Страница /events: общий журнал событий с фильтром по прибору.
   Страницы приборов: блок «последние 10 состояний».
   Обновление каждые 2 секунды. */

const STATE_CLASS = {
    normal: "st-normal",
    warning: "st-warning",
    error: "st-error",
    offline: "st-offline",
    unknown: "st-unknown",
    info: "st-info",
};

const DEVICE_PAGES = {
    bkk1: "/bkk1",
    pvt110: "/pvt110",
    pchv: "/pchv",
    mv110: "/io",
};

const RUS_STATE = {
    normal: "Норма",
    warning: "Предупреждение",
    error: "Ошибка",
    offline: "Нет связи",
    unknown: "Нет данных",
    info: "Сведения",
};

/** Аккуратно экранирует текст перед вставкой в DOM. */
function esc(value) {
    const div = document.createElement("div");
    div.textContent = String(value ?? "—");
    return div.innerHTML;
}

function rusState(state) {
    return RUS_STATE[state] || state;
}

/** Строка таблицы журнала: время, прибор (опц.), бейдж состояния, сообщение. */
function journalRow(e, withDevice) {
    const stateClass = STATE_CLASS[e.state] || "st-unknown";
    const deviceCell = withDevice ? `<td>${esc(e.device)}</td>` : "";
    return `<tr>
        <td>${esc(String(e.time || "").slice(0, 19))}</td>
        ${deviceCell}
        <td><span class="state-badge ${stateClass}">${esc(rusState(e.state))}</span></td>
        <td>${esc(e.message)}</td>
    </tr>`;
}

/** Инициализация: какие виджеты есть на странице — такие и запускаем. */
document.addEventListener("DOMContentLoaded", () => {
    if (document.getElementById("device-rows")) initHomePage();
    if (document.getElementById("events-body")) initEventsPage();
    if (document.getElementById("device-journal-body")) initDeviceJournal();
});

/* ================= Главная страница ================= */

function initHomePage() {
    loadDevicesStatus();
    setInterval(loadDevicesStatus, 2000);
}

async function loadDevicesStatus() {
    let data;
    try {
        const resp = await fetch("/api/devices/status");
        if (!resp.ok) throw new Error("HTTP " + resp.status);
        data = await resp.json();
    } catch {
        showConnectionLost();
        return;
    }
    renderDeviceList(data.devices);
    renderGlobalJournal(data.devices);
}

function showConnectionLost() {
    const rows = document.getElementById("device-rows");
    if (rows) rows.innerHTML = '<p class="placeholder st-unknown-text">Нет связи с сервером</p>';
}

/** Список приборов слева: имя, цветовое состояние, последний статус. */
function renderDeviceList(devices) {
    const container = document.getElementById("device-rows");
    if (!container) return;
    container.innerHTML = devices.map((d) => `
        <a class="device-row ${STATE_CLASS[d.state] || "st-unknown"}" href="${DEVICE_PAGES[d.device_id] || "/"}">
            <span class="device-name">${esc(d.title)}</span>
            <span class="device-status">${esc(d.message)}</span>
            <span class="device-state-dot"></span>
        </a>
    `).join("");
}

/** Общий журнал справа: последний статус каждого прибора, свежие сверху.
    Сортировка по времени до 1 с, при равном времени — по имени прибора. */
function renderGlobalJournal(devices) {
    const tbody = document.getElementById("global-journal");
    if (!tbody) return;

    const events = devices.map((d) => ({
        time: (d.updated_at || "").slice(0, 19),
        device: d.title,
        state: d.state,
        message: d.message,
    }));

    events.sort((a, b) => {
        if (a.time !== b.time) return a.time < b.time ? 1 : -1;
        return a.device < b.device ? -1 : a.device > b.device ? 1 : 0;
    });

    tbody.innerHTML = events.length
        ? events.map((e) => journalRow(e, true)).join("")
        : '<tr><td colspan="4" class="placeholder">Событий пока нет</td></tr>';
}

/* ================= Страница /events ================= */

let eventsTimer = null;

function initEventsPage() {
    loadEvents();
    eventsTimer = setInterval(loadEvents, 2000);

    document.getElementById("events-device").addEventListener("change", loadEvents);
    document.getElementById("events-clear").addEventListener("click", async () => {
        await fetch("/api/events/clear", { method: "POST" });
        loadEvents();
    });
}

async function loadEvents() {
    const deviceId = document.getElementById("events-device").value;
    const url = "/api/events" + (deviceId ? `?device=${encodeURIComponent(deviceId)}` : "");
    let events;
    try {
        const resp = await fetch(url);
        if (!resp.ok) throw new Error("HTTP " + resp.status);
        events = (await resp.json()).events;
    } catch {
        document.getElementById("events-body").innerHTML =
            '<tr><td colspan="4" class="placeholder st-unknown-text">Нет связи с сервером</td></tr>';
        return;
    }
    const tbody = document.getElementById("events-body");
    tbody.innerHTML = events.length
        ? events.map((e) => journalRow(e, true)).join("")
        : '<tr><td colspan="4" class="placeholder">Событий пока нет</td></tr>';
}

/* ================= Страницы приборов: журнал, формы, панель ================= */

function initDeviceJournal() {
    const body = document.getElementById("device-journal-body");
    if (!body) return;
    const deviceId = body.dataset.device;
    const load = async () => {
        let events;
        try {
            const resp = await fetch(`/api/devices/${encodeURIComponent(deviceId)}/journal`);
            if (!resp.ok) throw new Error("HTTP " + resp.status);
            events = (await resp.json()).journal;
        } catch {
            body.innerHTML =
                '<tr><td colspan="3" class="placeholder st-unknown-text">Нет связи с сервером</td></tr>';
            return;
        }
        // журнал приходит от старого к свежему (deque справа растёт) — разворачиваем
        const fresh = [...events].reverse();
        body.innerHTML = fresh.length
            ? fresh.map((e) => journalRow(e, false)).join("")
            : '<tr><td colspan="3" class="placeholder">Состояний пока нет</td></tr>';
    };
    load();
    setInterval(load, 2000);
}

/** Единый вызов действия: POST /api/devices/{id}/actions/{action}. */
async function doAction(deviceId, action, params, resultEl) {
    if (resultEl) resultEl.textContent = "Выполняется…";
    resultEl?.classList.remove("form-error");
    let resp;
    try {
        resp = await fetch(`/api/devices/${encodeURIComponent(deviceId)}/actions/${action}`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(params ? { params } : {}),
        });
    } catch {
        if (resultEl) {
            resultEl.textContent = "Нет связи с сервером";
            resultEl.classList.add("form-error");
        }
        return false;
    }
    if (resultEl) {
        if (resp.ok) {
            resultEl.textContent = "Готово";
        } else {
            let detail = `Ошибка HTTP ${resp.status}`;
            try { detail = (await resp.json()).detail || detail; } catch { /* факт: нет JSON */ }
            resultEl.textContent = detail;
            resultEl.classList.add("form-error");
        }
    }
    return resp.ok;
}

function numOrNull(value) {
    return value === "" || value === null ? null : Number(value);
}

/** Обновление панели статуса прибора справа + общая индикация. */
function renderDevicePanel(device) {
    const badge = document.getElementById("device-state-badge");
    const msg = document.getElementById("device-state-msg");
    if (badge && msg) {
        badge.className = `state-badge ${STATE_CLASS[device.state] || "st-unknown"}`;
        badge.textContent = rusState(device.state);
        msg.textContent = device.message || "—";
    }
    const link = document.getElementById("device-doc-link");
    if (link && device.doc_url) {
        link.href = device.doc_url;
        link.target = "_blank";
        link.rel = "noopener";
    }
}

/** Индикация конкретного прибора (значения из values). */
function renderDeviceIndication(device) {
    const v = device.values || {};
    const set = (id, text) => {
        const el = document.getElementById(id);
        if (el) el.textContent = text;
    };
    switch (device.device_id) {
        case "bkk1":
            set("bkk-product", v.product_ok === null ? "—" : (v.product_ok ? "В норме" : "Вне нормы"));
            set("bkk-pump", v.pump_on === null ? "—" : (v.pump_on ? "Включен" : "Остановлен"));
            set("bkk-level", v.level === null ? "—" : `${v.level} %`);
            break;
        case "pvt110": {
            set("pvt-humidity", v.humidity === null ? "—" : `${v.humidity} %ОВ`);
            set("pvt-temperature", v.temperature === null ? "—" : `${v.temperature} °C`);
            set("pvt-sensor", v.sensor_ok === null ? "—" : (v.sensor_ok ? "Есть" : "Нет (обрыв)"));
            const lim = v.limits || {};
            set("pvt-limits",
                lim.low === null || lim.low === undefined || lim.high === null || lim.high === undefined
                    ? "не заданы"
                    : `${lim.low} … ${lim.high} %ОВ`);
            break;
        }
        case "pchv":
            set("pchv-freq", v.freq === null || v.freq === undefined ? "—" : `${v.freq} Гц`);
            set("pchv-ai1", v.ai1 === null || v.ai1 === undefined ? "—" : String(v.ai1));
            set("pchv-ttl", v.ttl === null || v.ttl === undefined ? "—" : String(v.ttl));
            break;
        case "mv110": {
            const inputs = v.inputs || [];
            const closed = inputs.filter(Boolean).length;
            set("io-closed", device.has_data ? `${closed} из ${inputs.length}` : "—");
            const body = document.getElementById("io-counters-body");
            if (body) {
                const counters = v.counters || [];
                body.innerHTML = counters.length
                    ? counters.map((c, i) =>
                        `<tr><td>In${i + 1}${inputs[i] ? " ●" : ""}</td><td>${c}</td></tr>`).join("")
                    : '<tr><td colspan="2" class="placeholder">Нет данных</td></tr>';
            }
            break;
        }
        default:
            break;
    }
}

/** Периодическая загрузка статуса прибора и его панель/индикация. */
function startDevicePolling(deviceId) {
    const load = async () => {
        let device;
        try {
            const resp = await fetch(`/api/devices/${encodeURIComponent(deviceId)}`);
            if (!resp.ok) throw new Error("HTTP " + resp.status);
            device = await resp.json();
        } catch {
            const badge = document.getElementById("device-state-badge");
            if (badge) {
                badge.className = "state-badge st-unknown";
                badge.textContent = "Нет связи";
            }
            return;
        }
        renderDevicePanel(device);
        renderDeviceIndication(device);
    };
    load();
    setInterval(load, 2000);
}

/** Инициализация страницы прибора: формы + панель/индикация + журнал. */
function initDevicePage(deviceId) {
    startDevicePolling(deviceId);
    initDeviceJournal();

    const result = (id) => document.getElementById(id);

    if (deviceId === "bkk1") {
        const form = document.getElementById("bkk-form");
        form?.addEventListener("submit", async (ev) => {
            ev.preventDefault();
            const f = new FormData(form);
            const ok = await doAction("bkk1", "set_product", { product_ok: f.get("product_ok") === "true" }, result("bkk-result"));
            if (ok) await doAction("bkk1", "set_pump", { pump_on: f.get("pump_on") === "true" }, null);
            const level = numOrNull(f.get("level"));
            if (ok && level !== null) await doAction("bkk1", "set_level", { level }, null);
        });
    }

    if (deviceId === "pvt110") {
        document.getElementById("pvt-limits-form")?.addEventListener("submit", async (ev) => {
            ev.preventDefault();
            const f = new FormData(ev.target);
            await doAction("pvt110", "set_limits",
                { low: Number(f.get("low")), high: Number(f.get("high")) }, result("pvt-limits-result"));
        });
        document.getElementById("pvt-measure-form")?.addEventListener("submit", async (ev) => {
            ev.preventDefault();
            const f = new FormData(ev.target);
            const params = {};
            const humidity = numOrNull(f.get("humidity"));
            const temperature = numOrNull(f.get("temperature"));
            if (humidity !== null) params.humidity = humidity;
            if (temperature !== null) params.temperature = temperature;
            if (f.get("sensor_ok")) params.sensor_ok = f.get("sensor_ok") === "true";
            if (f.get("temp_over_limit")) params.temp_over_limit = f.get("temp_over_limit") === "true";
            await doAction("pvt110", "set_measurement", params, result("pvt-measure-result"));
        });
        document.getElementById("pvt-reboot-form")?.addEventListener("submit", async (ev) => {
            ev.preventDefault();
            await doAction("pvt110", "reboot", {}, result("pvt-reboot-result"));
        });
    }

    if (deviceId === "pchv") {
        document.getElementById("pchv-freq-form")?.addEventListener("submit", async (ev) => {
            ev.preventDefault();
            const f = new FormData(ev.target);
            await doAction("pchv", "set_frequency", { frequency: Number(f.get("frequency")) }, result("pchv-freq-result"));
        });
        const bindRun = (id, action) => {
            document.getElementById(id)?.addEventListener("click", async (ev) => {
                ev.preventDefault();
                await doAction("pchv", action, {}, result("pchv-run-result"));
            });
        };
        bindRun("pchv-start", "start");
        bindRun("pchv-stop", "stop");
    }

    if (deviceId === "mv110") {
        // 32 переключателя входов
        const toggles = document.getElementById("io-toggles");
        if (toggles) {
            toggles.innerHTML = Array.from({ length: 32 }, (_, i) => `
                <label class="io-toggle">
                    <input type="checkbox" data-bit="${i + 1}">
                    <span>In${i + 1}</span>
                </label>`).join("");
        }
        document.getElementById("io-form")?.addEventListener("submit", async (ev) => {
            ev.preventDefault();
            let mask = 0;
            document.querySelectorAll("#io-toggles input:checked").forEach((cb) => {
                mask |= 1 << (Number(cb.dataset.bit) - 1);
            });
            if (await doAction("mv110", "set_inputs", { mask }, result("io-result"))) {
                // отметить реальное состояние после записи
                document.querySelectorAll("#io-toggles input").forEach((cb) => {
                    cb.checked = Boolean((mask >> (Number(cb.dataset.bit) - 1)) & 1);
                });
            }
        });
        document.getElementById("io-reset-form")?.addEventListener("submit", async (ev) => {
            ev.preventDefault();
            const f = new FormData(ev.target);
            await doAction("mv110", "reset_counter", { input: Number(f.get("input")) }, result("io-reset-result"));
        });
    }
}

/* ================= Инициализация ================= */

document.addEventListener("DOMContentLoaded", () => {
    if (document.getElementById("device-rows")) initHomePage();
    if (document.getElementById("events-body")) initEventsPage();
    const panelDevice = document.querySelector("#device-state-box")?.dataset.device;
    if (panelDevice) initDevicePage(panelDevice);
});

