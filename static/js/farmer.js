/* Farmer dashboard */
(function () {
  if (!guard("FARMER")) return;
  const $ = (id) => document.getElementById(id);
  // local date (not UTC), so a farmer in India near midnight gets the right day
  const today = () => { const d = new Date(); return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10); };

  const S = { me: null, harvests: [], buyers: [], contacts: { received: [], sent: [] }, farmers: [],
              connections: [], equipment: [], incomingEq: [], myEq: [], ratings: [], notes: {} };
  let editing = false, weatherAddr = null, priceDrawn = false;

  async function load() {
    try {
      S.me = await api("/farmers/me");
      [S.harvests, S.buyers, S.contacts, S.farmers, S.connections, S.equipment, S.incomingEq, S.myEq, S.ratings] =
        await Promise.all([
          api("/harvests/mine"), api("/buyers"), api("/contacts"), api("/farmers/nearby"), api("/connections"),
          api("/equipment"), api("/equipment/requests/incoming"), api("/equipment/requests/mine"),
          api("/ratings/of-farmer/" + S.me.farmer_id),
        ]);
    } catch (err) {
      if (err.status === 401) return logout();
      $("loading").textContent = err.message;
      return;
    }
    $("loading").hidden = true;
    $("grid").hidden = false;
    render();
  }

  async function run(fn, okMsg) {
    try { await fn(); if (okMsg) toast(okMsg); await load(); }
    catch (err) { if (err.status === 401) return logout(); toast(err.message); }
  }

  /* ---------------- sections ---------------- */
  function ratingsHTML() {
    const n = S.ratings.length;
    const avg = n ? (S.ratings.reduce((s, r) => s + r.rating, 0) / n).toFixed(1) : null;
    return `<div class="stat-head">⭐ Your rating from buyers</div>` + (avg
      ? `<div class="weather-main">${avg} <span>average · ${n} review${n > 1 ? "s" : ""}</span></div>
         <ul class="mini-list">${S.ratings.map((r) => `<li>${stars(r.rating)} <strong>${esc(r.buyer_name)}</strong> - ${esc(r.review)}</li>`).join("")}</ul>`
      : `<p class="empty-note">No reviews yet. They appear once buyers rate your cashews.</p>`);
  }

  function profileHTML() {
    const m = S.me;
    const head = (btn) => `<div class="card-head"><div>✏️ My details</div>${btn}</div>`;
    if (!editing) return head(`<button type="button" class="btn-ghost small" data-act="edit-profile">Edit</button>`) + `
      <div class="profile-view">
        <div><span>Farmer ID</span><strong>${esc(m.farmer_code)}</strong></div>
        <div><span>Contact</span><strong>${esc(m.phone)}</strong></div>
        <div><span>Address</span><strong>${esc(m.address)}</strong></div>
        <div><span>Experience</span><strong>${esc(m.experience_years)} years</strong></div>
        <div><span>Total harvest logged</span><strong>${Number(m.total_quantity_kg).toLocaleString("en-IN")} kg</strong></div>
      </div>`;
    return head("") + `<form class="inline-form" data-form="profile">
      <div class="field-row">${field("Full name", `<input name="full_name" required value="${esc(m.full_name)}">`)}
        ${field("Contact number", `<input name="phone" required value="${esc(m.phone)}">`)}</div>
      <div class="field-row">${field("Address", `<input name="address" required value="${esc(m.address)}">`)}
        ${field("Experience (years)", `<input name="experience_years" type="number" min="0" value="${esc(m.experience_years ?? 0)}">`)}</div>
      <div class="row-actions"><button type="button" class="btn-ghost small" data-act="cancel-profile">Cancel</button>
        <button type="submit" class="btn-primary small">Save</button></div></form>`;
  }

  function harvestHTML() {
    return `<div class="card-head"><div>🌾 Update today's harvest</div></div>
      <form class="inline-form" data-form="harvest">
        <div class="field-row">
          ${field("Date", `<input name="harvest_date" type="date" required max="${today()}" value="${today()}">`)}
          ${field("Quantity (kg)", `<input name="quantity_kg" type="number" required min="0.1" step="0.1" placeholder="e.g. 200">`)}
          ${field("Quality", `<select name="quality_grade"><option value="A">Grade A</option><option value="B">Grade B</option><option value="C">Grade C</option></select>`)}
          ${field("Notes (optional)", `<input name="notes" placeholder="e.g. dried, ready for pickup">`)}
        </div>
        <div class="row-actions"><button type="submit" class="btn-primary small">Save harvest</button></div>
      </form>
      <table class="harvest-table"><thead><tr><th>Date</th><th>Quantity</th><th>Quality</th><th>Notes</th></tr></thead><tbody>
        ${S.harvests.map((h) => `<tr><td>${esc(day(h.harvest_date))}</td><td>${Number(h.quantity_kg)} kg</td><td>${gradeDot(h.quality_grade)}</td><td class="muted">${esc(h.notes)}</td></tr>`).join("")
          || `<tr><td colspan="4" class="empty-note">No harvest logged yet.</td></tr>`}
      </tbody></table>`;
  }

  function buyersHTML() {
    const sentTo = (uid) => S.contacts.sent.find((c) => c.receiver_user_id === uid);
    return `<div class="card-head"><div>🛒 Buyers</div></div><ul class="mini-list roomy">` + (S.buyers.map((b) => {
      const c = sentTo(b.user_id);
      return `<li class="contact-row"><div>
          <strong>${esc(b.full_name)}</strong>
          ${b.avg_rating ? `<span class="rate-chip">★ ${esc(b.avg_rating)} <span class="muted">(${esc(b.rating_count)})</span></span>` : ""}
          <p class="muted">📍 ${esc(b.address)} · ${esc(b.experience_years)} yrs in trade</p>
          ${c && c.status === "ACCEPTED" ? `<p class="muted">📞 ${esc(b.phone)}</p>` : ""}
        </div>
        <div class="row-actions column">${c ? statusBadge(c.status) : `
          <input class="mini-input" data-note="${b.user_id}" placeholder="Short note (optional)" value="${esc(S.notes[b.user_id] || "")}">
          <button type="button" class="btn-primary small" data-act="contact-buyer" data-user="${b.user_id}" data-name="${esc(b.full_name)}">📞 Contact buyer</button>`}
        </div></li>`;
    }).join("") || `<p class="empty-note">No buyers registered yet.</p>`) + `</ul>`;
  }

  const respondBtns = (act, id, yes) => `<div class="row-actions">
      <button type="button" class="btn-ghost small" data-act="${act}" data-id="${id}" data-status="REJECTED">Decline</button>
      <button type="button" class="btn-primary small" data-act="${act}" data-id="${id}" data-status="${yes}">${yes === "APPROVED" ? "Approve" : "Accept"}</button></div>`;

  function inboxHTML() {
    return `<div class="card-head"><div>📞 Messages received</div></div><ul class="mini-list roomy">` +
      (S.contacts.received.map((c) => `<li class="contact-row"><div>
          <strong>${esc(c.sender_name)}</strong> ${statusBadge(c.status)}
          <p class="muted">${esc(c.message)}</p>
          ${c.status === "ACCEPTED" ? `<p class="muted">📞 ${esc(c.sender_phone)}</p>` : ""}</div>
          ${c.status === "PENDING" ? respondBtns("respond-contact", c.contact_id, "ACCEPTED") : ""}</li>`).join("")
        || `<p class="empty-note">No messages yet.</p>`) + `</ul>`;
  }

  function nearbyHTML() {
    const me = S.me.farmer_id;
    const conn = (fid) => S.connections.find((c) => (c.farmer_id === me && c.connected_farmer_id === fid) || (c.farmer_id === fid && c.connected_farmer_id === me));
    return `<div class="card-head"><div>👥 Nearby farmers - connect for farming advice</div></div><ul class="mini-list roomy">` +
      (S.farmers.map((f) => {
        const c = conn(f.farmer_id);
        const incoming = c && c.status === "PENDING" && c.connected_farmer_id === me;
        return `<li class="contact-row"><div>
            <strong>${esc(f.full_name)}</strong> <span class="muted">· ${esc(f.experience_years)} yrs experience</span>
            <p class="muted">📍 ${esc(f.address)}${f.distance_km != null ? ` · ${esc(f.distance_km)} km away` : ""}</p>
            ${c && c.status === "ACCEPTED" ? `<p class="muted">📞 ${esc(f.phone)}</p>` : ""}</div>
            ${!c ? `<button type="button" class="btn-ghost small" data-act="connect" data-id="${f.farmer_id}">Connect</button>`
              : incoming ? respondBtns("respond-conn", c.connection_id, "ACCEPTED") : statusBadge(c.status)}</li>`;
      }).join("") || `<p class="empty-note">No other farmers yet.</p>`) + `</ul>`;
  }

  function equipmentHTML() {
    const me = S.me.farmer_id;
    const others = S.equipment.filter((x) => x.farmer_id !== me);
    const mine = S.equipment.filter((x) => x.farmer_id === me);
    const req = (id) => S.myEq.find((r) => r.equipment_id === id);
    return `<div class="card-head"><div>🚜 Equipment sharing</div></div>
      <p class="form-sub">Available to borrow</p><ul class="mini-list roomy">` +
      (others.map((x) => { const r = req(x.equipment_id);
        return `<li class="contact-row"><div>
          <strong>${esc(x.equipment_name)}</strong> ${statusBadge(x.availability_status)}
          <p class="muted">${esc(x.description)} · ${esc(x.owner_name)}, ${esc(x.location)}</p>
          ${r && r.status === "APPROVED" ? `<p class="muted">📞 ${esc(x.owner_phone)}</p>` : ""}</div>
          ${r ? statusBadge(r.status) : `<button type="button" class="btn-ghost small" data-act="req-eq" data-id="${x.equipment_id}" ${x.availability_status !== "AVAILABLE" ? "disabled" : ""}>Request</button>`}</li>`;
      }).join("") || `<p class="empty-note">No equipment listed by others yet.</p>`) + `</ul>` +
      (S.incomingEq.length ? `<div class="divider"></div><p class="form-sub">Requests for your equipment</p><ul class="mini-list roomy">` +
        S.incomingEq.map((r) => `<li class="contact-row"><div><strong>${esc(r.requester_name)}</strong> wants <strong>${esc(r.equipment_name)}</strong> ${statusBadge(r.status)}
          <p class="muted">📞 ${esc(r.requester_phone)}</p></div>
          ${r.status === "PENDING" ? respondBtns("respond-eq", r.request_id, "APPROVED") : ""}
          ${r.status === "APPROVED" ? `<button type="button" class="btn-ghost small" data-act="respond-eq" data-id="${r.request_id}" data-status="RETURNED">Mark returned</button>` : ""}</li>`).join("") + `</ul>` : "") +
      `<div class="divider"></div><p class="form-sub">List your own equipment</p>
      <form class="inline-form" data-form="equipment"><div class="field-row">
        ${field("Equipment", `<input name="equipment_name" required placeholder="e.g. Cashew harvester">`)}
        ${field("Description", `<input name="description" placeholder="Short description">`)}
        <button type="submit" class="btn-ghost small">+ Add</button></div></form>` +
      (mine.length ? `<ul class="mini-list">${mine.map((x) => `<li><strong>${esc(x.equipment_name)}</strong> ${statusBadge(x.availability_status)}</li>`).join("")}</ul>` : "");
  }

  function render() {
    $("whoName").textContent = S.me.full_name;
    $("whoSub").textContent = `${S.me.farmer_code} · ${S.me.address || ""}`;
    if (weatherAddr !== S.me.address) {
      weatherAddr = S.me.address;
      weatherCard($("weatherCard"), S.me.address || "", { editable: true, onSave: (addr) => {
        if (addr && addr !== S.me.address) {
          weatherAddr = addr;
          run(() => api("/farmers/me", "PUT", { full_name: S.me.full_name, address: addr, experience_years: S.me.experience_years, phone: S.me.phone }), "Farm address updated.");
        }
      } });
    }
    if (!priceDrawn) { priceDrawn = true; priceCard($("priceCard")); }
    $("ratingsCard").innerHTML = ratingsHTML();
    $("profileCard").innerHTML = profileHTML();
    $("harvestCard").innerHTML = harvestHTML();
    $("buyersCard").innerHTML = buyersHTML();
    $("inboxCard").innerHTML = inboxHTML();
    $("nearbyCard").innerHTML = nearbyHTML();
    $("equipmentCard").innerHTML = equipmentHTML();
  }

  /* ---------------- events (delegated, so re-rendering is safe) ---------------- */
  document.addEventListener("input", (e) => { if (e.target.dataset.note) S.notes[e.target.dataset.note] = e.target.value; });

  document.addEventListener("click", (e) => {
    const b = e.target.closest("[data-act]");
    if (!b) return;
    const id = b.dataset.id, status = b.dataset.status;
    switch (b.dataset.act) {
      case "edit-profile": editing = true; render(); break;
      case "cancel-profile": editing = false; render(); break;
      case "contact-buyer": run(() => api("/contacts", "POST", { receiver_user_id: Number(b.dataset.user),
          message: S.notes[b.dataset.user] || `Hello ${b.dataset.name}, I have cashews available.` }), "Message sent to buyer."); break;
      case "respond-contact": run(() => api("/contacts/" + id, "PUT", { status }), status === "ACCEPTED" ? "Accepted." : "Declined."); break;
      case "connect": run(() => api("/connections", "POST", { connected_farmer_id: Number(id) }), "Connection request sent."); break;
      case "respond-conn": run(() => api("/connections/" + id, "PUT", { status }), status === "ACCEPTED" ? "Connected." : "Declined."); break;
      case "req-eq": run(() => api(`/equipment/${id}/requests`, "POST", {}), "Borrow request sent."); break;
      case "respond-eq": run(() => api("/equipment/requests/" + id, "PUT", { status }), "Updated."); break;
    }
  });

  document.addEventListener("submit", (e) => {
    const form = e.target.closest("[data-form]");
    if (!form) return;
    e.preventDefault();
    const d = Object.fromEntries(new FormData(form).entries());
    if (form.dataset.form === "profile") {
      run(async () => { await api("/farmers/me", "PUT", { full_name: d.full_name.trim(), phone: d.phone.trim(), address: d.address.trim(),
        experience_years: Number(d.experience_years) || 0 }); editing = false; }, "Details updated.");
    } else if (form.dataset.form === "harvest") {
      run(() => api("/harvests", "POST", { harvest_date: d.harvest_date, quantity_kg: Number(d.quantity_kg), quality_grade: d.quality_grade, notes: d.notes }), "Harvest saved.");
    } else if (form.dataset.form === "equipment") {
      run(() => api("/equipment", "POST", { equipment_name: d.equipment_name.trim(), description: d.description.trim() }), "Equipment listed.");
    }
  });

  $("logoutBtn").addEventListener("click", logout);
  load();
})();
