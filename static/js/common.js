console.log("COMMON.JS LOADED");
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
  const query = address.trim();

  if (!query) {
    throw new Error("Please enter a location.");
  }

  const geoResponse = await fetch(
    `https://geocoding-api.open-meteo.com/v1/search?name=${encodeURIComponent(query)}&count=5&language=en&format=json`
  );

  if (!geoResponse.ok) {
    throw new Error("Unable to search location.");
  }

  const geo = await geoResponse.json();

  if (!geo.results || !geo.results.length) {
    throw new Error("Location not found.");
  }

  // Select the best matching location
  const location = geo.results.find(
    (item) => item.name.toLowerCase() === query.toLowerCase()
  ) || geo.results[0];

  const {
    latitude,
    longitude,
    name,
    admin1,
    country
  } = location;

  const weatherResponse = await fetch(
    `https://api.open-meteo.com/v1/forecast?latitude=${latitude}&longitude=${longitude}` +
    `&current=temperature_2m,relative_humidity_2m,wind_speed_10m,precipitation,weather_code` +
    `&timezone=auto`
  );

  if (!weatherResponse.ok) {
    throw new Error("Unable to fetch weather.");
  }

  const weather = await weatherResponse.json();
  const c = weather.current;

  return {
    place: [name, admin1, country].filter(Boolean).join(", "),
    temp: c.temperature_2m,
    humidity: c.relative_humidity_2m,
    wind: c.wind_speed_10m,
    rain: c.precipitation,
    text: WMO[c.weather_code] || "Current conditions",
    source: "live",
    time: c.time
  };
}

/* Get weather using the browser's current location */
async function fetchNearbyWeather() {

  if (!navigator.geolocation) {
    throw new Error("Location access is not supported.");
  }

  const position = await new Promise((resolve, reject) => {
    navigator.geolocation.getCurrentPosition(
      resolve,
      reject,
      {
        enableHighAccuracy: false,
        timeout: 10000,
        maximumAge: 300000
      }
    );
  });

  const latitude = position.coords.latitude;
  const longitude = position.coords.longitude;

  const response = await fetch(
    `https://api.open-meteo.com/v1/forecast?latitude=${latitude}&longitude=${longitude}` +
    `&current=temperature_2m,relative_humidity_2m,wind_speed_10m,precipitation,weather_code` +
    `&timezone=auto`
  );

  if (!response.ok) {
    throw new Error("Unable to fetch nearby weather.");
  }

  const data = await response.json();
  const c = data.current;

  return {
    place: "Your nearby location",
    temp: c.temperature_2m,
    humidity: c.relative_humidity_2m,
    wind: c.wind_speed_10m,
    rain: c.precipitation,
    text: WMO[c.weather_code] || "Current conditions",
    source: "live"
  };
}


/* Fills `box` with the weather card. editable=true shows an address box; onSave(addr) is called when the address is checked. */


function weatherCard(box, address) {
  box.innerHTML = `
    <div class="stat-head">🌤️ Today's weather</div>

    <form class="weather-form">
      <input
        type="text"
        class="weather-search"
        placeholder="Search city, village or location..."
        value="${esc(address || "")}"
        aria-label="Search weather location"
        required
      >
      <button type="submit" class="btn-primary small">Search</button>
    </form>

    <div class="w-body">
      <p class="empty-note">Checking your nearby weather...</p>
    </div>
  `;

  const body = box.querySelector(".w-body");
  const form = box.querySelector(".weather-form");
  const input = box.querySelector(".weather-search");
  const button = form.querySelector("button");

  let requestId = 0;

  function displayWeather(data) {
    body.innerHTML = `
      <div class="weather-main">
        ${esc(data.temp)}°C
        <span>${esc(data.text)}</span>
      </div>
      <div class="stat-foot">
        📍 ${esc(data.place)}
        <br>💧 Humidity: ${esc(data.humidity)}%
        <br>💨 Wind: ${esc(data.wind)} km/h
        <br>🌧️ Rainfall: ${esc(data.rain)} mm
      </div>
    `;
  }

  async function loadWeather(fetchFunction) {
    const currentId = ++requestId;

    button.disabled = true;
    button.textContent = "Loading...";
    body.innerHTML = `<p class="empty-note">Loading weather...</p>`;

    try {
      const data = await fetchFunction();

      if (currentId !== requestId) return;

      displayWeather(data);
    } catch (error) {
      if (currentId !== requestId) return;

      body.innerHTML = `
        <p class="empty-note">
          ${esc(error.message || "Weather unavailable.")}
        </p>
      `;
    } finally {
      if (currentId === requestId) {
        button.disabled = false;
        button.textContent = "Search";
      }
    }
  }

  // Search weather for another location
  form.addEventListener("submit", (event) => {
    event.preventDefault();

    const location = input.value.trim();

    if (!location) {
      toast("Please enter a location.");
      return;
    }

    loadWeather(() => fetchLiveWeather(location));
  });

  // Automatically get nearby weather.
  // If location access fails, use the saved address.


  async function loadInitialWeather() {
    const currentId = ++requestId;

    button.disabled = true;
    button.textContent = "Loading...";
    body.innerHTML = `<p class="empty-note">Finding your nearby weather...</p>`;

    try {
      const data = await fetchNearbyWeather();

      if (currentId !== requestId) return;
      displayWeather(data);
    } catch (error) {
      if (currentId !== requestId) return;

      if (address && address.trim()) {
        try {
          body.innerHTML = `<p class="empty-note">Loading saved address weather...</p>`;
          const data = await fetchLiveWeather(address.trim());

          if (currentId !== requestId) return;
          displayWeather(data);
        } catch (fallbackError) {
          if (currentId !== requestId) return;
          body.innerHTML = `
            <p class="empty-note">
              Nearby weather unavailable. Please search for a location.
            </p>
          `;
        }
      } else {
        body.innerHTML = `
          <p class="empty-note">
            Allow location access or search for a city or village.
          </p>
        `;
      }
    } finally {
      if (currentId === requestId) {
        button.disabled = false;
        button.textContent = "Search";
      }
    }
  }

  loadInitialWeather();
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
