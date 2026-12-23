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

/* ================= Страницы приборов: последние 10 состояний ================= */

function initDeviceJournal() {
    const body = document.getElementById("device-journal-body");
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
        // журнал приходит от свежего к старому (deque справа растёт) — разворачиваем
        const fresh = [...events].reverse();
        body.innerHTML = fresh.length
            ? fresh.map((e) => journalRow(e, false)).join("")
            : '<tr><td colspan="3" class="placeholder">Состояний пока нет</td></tr>';
    };
    load();
    setInterval(load, 2000);
}

