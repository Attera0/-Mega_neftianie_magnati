/* Автообновление DOM и индикация связи.
   Главная страница: список приборов слева, общий журнал статусов справа.
   Обновление каждые 2 секунды через /api/devices/status. */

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

/** Аккуратно экранирует текст перед вставкой в DOM. */
function esc(value) {
    const div = document.createElement("div");
    div.textContent = String(value ?? "—");
    return div.innerHTML;
}

/** Инициализация: если на странице есть наши виджеты — запускаем обновление. */
document.addEventListener("DOMContentLoaded", () => {
    if (document.getElementById("device-rows")) initHomePage();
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

/** Общий журнал справа: все события всех приборов, свежие сверху.
    Сортировка по времени до 1 с, при равном времени — по имени прибора. */
function renderGlobalJournal(devices) {
    const tbody = document.getElementById("global-journal");
    if (!tbody) return;

    // Собираем события из journal каждого прибора + сам последний статус.
    const events = [];
    for (const d of devices) {
        events.push({
            time: (d.updated_at || "").slice(0, 19), // до секунд
            device: d.title,
            state: d.state,
            message: d.message,
        });
    }

    // Сортировка: время убыв. (свежие сверху), при равном времени — имя возр.
    events.sort((a, b) => {
        if (a.time !== b.time) return a.time < b.time ? 1 : -1;
        return a.device < b.device ? -1 : a.device > b.device ? 1 : 0;
    });

    tbody.innerHTML = events.length
        ? events.map((e) => `
            <tr>
                <td>${esc(e.time)}</td>
                <td>${esc(e.device)}</td>
                <td><span class="state-badge ${STATE_CLASS[e.state] || "st-unknown"}">${esc(rusState(e.state))}</span></td>
                <td>${esc(e.message)}</td>
            </tr>
          `).join("")
        : '<tr><td colspan="4" class="placeholder">Событий пока нет</td></tr>';
}

function rusState(state) {
    return {
        normal: "Норма",
        warning: "Предупреждение",
        error: "Ошибка",
        offline: "Нет связи",
        unknown: "Нет данных",
        info: "Сведения",
    }[state] || state;
}
