/* Shared helpers: API calls, session, toast, weather, prices, small HTML builders */
const TOKEN_KEY = "agricashew_token";
const ROLE_KEY = "agricashew_role";

const session = {
  save(token, role) { localStorage.setItem(TOKEN_KEY, token); localStorage.setItem(ROLE_KEY, role); },
  clear() { localStorage.removeItem(TOKEN_KEY); localStorage.removeItem(ROLE_KEY); },
  token() { return localStorage.getItem(TOKEN_KEY); },
  role() { return localStorage.getItem(ROLE_KEY); },
};

// escape text before putting it in innerHTML (names, notes, reviews come from users)
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const day = (d) => String(d || "").slice(0, 10);
const inr = (n) => "₹" + Number(n).toLocaleString("en-IN");

async function api(path, method = "GET", body) {
  const headers = { "Content-Type": "application/json" };
  if (session.token()) headers.Authorization = "Bearer " + session.token();
  let res;
  try {
    res = await fetch("/api" + path, { method, headers, body: body ? JSON.stringify(body) : undefined });
  } catch {
    throw new Error("Can't reach the server. Is app.py running?");
  }
  let data = null;
  try { data = await res.json(); } catch { /* not JSON */ }
  if (!res.ok) {
    const err = new Error((data && data.error) || "Something went wrong. Please try again.");
    err.status = res.status;
    throw err;
  }
  return data;
}

let toastTimer;
function toast(msg) {
  const el = document.getElementById("toast");
  if (!el) return;
  el.textContent = msg;
  el.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { el.hidden = true; }, 3500);
}

function guard(role) {           // dashboards call this first
  if (!session.token() || session.role() !== role) {
    location.href = "/" + role.toLowerCase() + "/login";
    return false;
  }
  return true;
}
function logout() { session.clear(); location.href = "/"; }

/* ---------- small HTML builders ---------- */
const stars = (n) => {
  const v = Math.round(Number(n) || 0);
  return `<span class="stars" aria-label="${v} out of 5">${"★".repeat(v)}${"☆".repeat(5 - v)}</span>`;
};
const gradeDot = (g) => `<span class="grade-dot" data-grade="${esc(g)}">${esc(g)}</span>`;
function statusBadge(value) {
  const v = String(value || "").toLowerCase();
  const cls = ["accepted", "approved", "available"].includes(v) ? "accepted"
    : ["rejected", "unavailable"].includes(v) ? "rejected" : "pending";
  return `<span class="status-badge ${cls}">${esc(value)}</span>`;
}
const field = (label, inner) => `<label class="field"><span class="field-label">${label}</span>${inner}</label>`;

/* ---------- live weather (Open-Meteo), with saved-data fallback ---------- */
const WMO = {
  0: "Clear sky", 1: "Mostly clear", 2: "Partly cloudy", 3: "Overcast", 45: "Fog", 48: "Fog",
  51: "Light drizzle", 53: "Drizzle", 55: "Heavy drizzle", 61: "Light rain", 63: "Rain", 65: "Heavy rain",
  80: "Rain showers", 81: "Rain showers", 82: "Violent showers", 95: "Thunderstorm", 96: "Thunderstorm", 99: "Thunderstorm",
};

async function fetchLiveWeather(address) {
  const place = address.split(",")[0].trim();
  const geo = await (await fetch(
    `https://geocoding-api.open-meteo.com/v1/search?name=${encodeURIComponent(place)}&count=1&language=en&format=json`)).json();
  if (!geo.results || !geo.results.length) throw new Error("place not found");
  const { latitude, longitude, name, admin1 } = geo.results[0];
  const w = await (await fetch(
    `https://api.open-meteo.com/v1/forecast?latitude=${latitude}&longitude=${longitude}` +
    `&current=temperature_2m,relative_humidity_2m,wind_speed_10m,precipitation,weather_code&timezone=auto`)).json();
  const c = w.current;
  return { place: [name, admin1].filter(Boolean).join(", "), temp: c.temperature_2m, humidity: c.relative_humidity_2m,
           wind: c.wind_speed_10m, rain: c.precipitation, text: WMO[c.weather_code] || "Current conditions", source: "live" };
}

/* Fills `box` with the weather card. editable=true shows an address box; onSave(addr) is called when the address is checked. */
function weatherCard(box, address, { editable = false, onSave } = {}) {
  box.innerHTML = `
    <div class="stat-head">🌤️ Today's weather</div>
    ${editable ? `<form class="weather-form"><input id="wAddr" value="${esc(address)}" placeholder="Farm address, e.g. Srikakulam" aria-label="Farm address"><button class="btn-ghost small" type="submit">Check</button></form>` : ""}
    <div class="w-body"><p class="empty-note">Loading weather...</p></div>`;
  const body = box.querySelector(".w-body");

  async function show(addr) {
    const place = (addr || "").split(",")[0].trim();
    if (!place) { body.innerHTML = `<p class="empty-note">Add your address to see local weather.</p>`; return; }
    body.innerHTML = `<p class="empty-note">Loading weather...</p>`;
    let d = null;
    try { d = await fetchLiveWeather(addr); }
    catch {
      try {
        const row = await api("/weather?location=" + encodeURIComponent(place));
        if (row && row.temperature_c != null)
          d = { place, temp: row.temperature_c, humidity: row.humidity_percent, wind: null, rain: row.rainfall_mm, text: row.condition_text, source: "saved" };
      } catch { /* fall through */ }
    }
    if (!d) { body.innerHTML = `<p class="empty-note">Couldn't find weather for that place. Try just the town name.</p>`; return; }
    body.innerHTML = `<div class="weather-main">${esc(d.temp)}°C <span>${esc(d.text)}</span></div>
      <div class="stat-foot">${esc(d.place)} · humidity ${esc(d.humidity ?? "-")}%${d.wind != null ? ` · wind ${esc(d.wind)} km/h` : ""}${d.rain != null ? ` · rain ${esc(d.rain)} mm` : ""}${d.source === "saved" ? " · from saved data" : ""}</div>`;
  }
  const form = box.querySelector(".weather-form");
  if (form) form.addEventListener("submit", (e) => {
    e.preventDefault();
    const addr = box.querySelector("#wAddr").value.trim();
    show(addr);
    if (onSave) onSave(addr);
  });
  show(address);
}

/* ---------- today's price card (per kg / per ton) ---------- */
async function priceCard(box) {
  box.innerHTML = `<div class="stat-head">💰 Today's cashew price
      <span class="unit-toggle push"><button type="button" data-unit="kg" class="on">per kg</button><button type="button" data-unit="ton">per ton</button></span></div>
    <div class="p-body"><p class="empty-note">Loading prices...</p></div>`;
  const body = box.querySelector(".p-body");
  let rows;
  try { rows = await api("/prices/today"); }
  catch { body.innerHTML = `<p class="empty-note">Prices unavailable right now.</p>`; return; }
  if (!rows.length) { body.innerHTML = `<p class="empty-note">No prices published yet.</p>`; return; }
  let unit = "kg";
  const draw = () => {
    body.innerHTML = `<table class="price-table"><thead><tr><th>Quality</th><th>Price / ${unit}</th></tr></thead><tbody>
      ${rows.map((p) => `<tr><td>${gradeDot(p.quality_grade)} Grade ${esc(p.quality_grade)}</td><td>${inr(unit === "kg" ? p.price_per_kg : p.price_per_ton)}</td></tr>`).join("")}
      </tbody></table><div class="stat-foot">Updated ${esc(day(rows[0].price_date))}</div>`;
    box.querySelectorAll(".unit-toggle button").forEach((b) => b.classList.toggle("on", b.dataset.unit === unit));
  };
  box.querySelectorAll(".unit-toggle button").forEach((b) => b.addEventListener("click", () => { unit = b.dataset.unit; draw(); }));
  draw();
}
