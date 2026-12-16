console.log("BUYER.JS LOADED");
console.log("weatherCard type:", typeof weatherCard);
/* Buyer dashboard */
(function () {
  if (!guard("BUYER")) return;
  const $ = (id) => document.getElementById(id);

  const S = { me: null, farmers: [], contacts: { received: [], sent: [] }, notes: {}, rate: {} };
 let editing = false, weatherInitialized = false, priceDrawn = false;

  async function load() {
    try {
      S.me = await api("/buyers/me");
      [S.farmers, S.contacts] = await Promise.all([api("/farmers"), api("/contacts")]);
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

  function profileHTML() {
    const m = S.me;
    if (!editing) return `<div class="stat-head">✏️ My details <button type="button" class="btn-ghost small push" data-act="edit-profile">Edit</button></div>
      <div class="profile-view">
        <div><span>Buyer ID</span><strong>${esc(m.buyer_code)}</strong></div>
        <div><span>Contact</span><strong>${esc(m.phone)}</strong></div>
        <div><span>Address</span><strong>${esc(m.address)}</strong></div>
        <div><span>Experience</span><strong>${esc(m.experience_years)} years</strong></div>
        ${m.avg_rating ? `<div><span>Farmer rating</span><strong>${esc(m.avg_rating)} / 5 (${esc(m.rating_count)})</strong></div>` : ""}
      </div>`;
    return `<div class="stat-head">✏️ My details</div><form class="inline-form" data-form="profile">
      ${field("Name", `<input name="full_name" required value="${esc(m.full_name)}">`)}
      ${field("Contact number", `<input name="phone" required value="${esc(m.phone)}">`)}
      ${field("Address", `<input name="address" required value="${esc(m.address)}">`)}
      ${field("Experience (years)", `<input name="experience_years" type="number" min="0" value="${esc(m.experience_years ?? 0)}">`)}
      <div class="row-actions"><button type="button" class="btn-ghost small" data-act="cancel-profile">Cancel</button>
        <button type="submit" class="btn-primary small">Save</button></div></form>`;
  }

  function farmersHTML() {
    const sentTo = (uid) => S.contacts.sent.find((c) => c.receiver_user_id === uid);
    return `<div class="card-head"><div>🌾 Farmers and their harvest</div></div><ul class="mini-list roomy">` +
      (S.farmers.map((f) => {
        const c = sentTo(f.user_id), r = S.rate[f.farmer_id];
        return `<li class="contact-row stack"><div class="row-top"><div>
            <strong>${esc(f.full_name)}</strong> <span class="muted">(${esc(f.farmer_code)})</span>
            ${f.avg_rating ? `<span class="rate-chip">★ ${esc(f.avg_rating)}</span>` : ""}
            <p class="muted">📍 ${esc(f.address)} · ${esc(f.experience_years)} yrs farming</p>
            ${f.latest_quantity_kg != null
              ? `<p class="muted">Latest harvest: ${gradeDot(f.latest_grade)} <strong>${Number(f.latest_quantity_kg).toLocaleString("en-IN")} kg</strong> on ${esc(day(f.latest_harvest_date))} · total logged ${Number(f.total_quantity_kg).toLocaleString("en-IN")} kg</p>`
              : `<p class="muted">No harvest logged yet.</p>`}
            ${c && c.status === "ACCEPTED" ? `<p class="muted">📞 ${esc(f.phone)}</p>` : ""}
          </div>
          <div class="row-actions column">${c ? statusBadge(c.status) : `
            <input class="mini-input" data-note="${f.user_id}" placeholder="Short note (optional)" value="${esc(S.notes[f.user_id] || "")}">
            <button type="button" class="btn-primary small" data-act="contact-farmer" data-user="${f.user_id}" data-name="${esc(f.full_name)}">📞 Contact farmer</button>`}
            <button type="button" class="btn-linklike" data-act="toggle-rate" data-id="${f.farmer_id}">Rate this farmer</button>
          </div></div>
          ${r && r.open ? `<form class="inline-form rate-form" data-form="rate" data-id="${f.farmer_id}"><div class="field-row">
            ${field("Rating", `<select name="rating">${[5, 4, 3, 2, 1].map((n) => `<option value="${n}">${n} - ${"★".repeat(n)}</option>`).join("")}</select>`)}
            ${field("Review (optional)", `<input name="review" placeholder="How was the cashew quality?">`)}
            <button type="submit" class="btn-primary small">Submit</button></div></form>` : ""}
        </li>`;
      }).join("") || `<p class="empty-note">No farmers registered yet.</p>`) + `</ul>`;
  }

  function inboxHTML() {
    return `<div class="card-head"><div>📞 Messages from farmers</div></div><ul class="mini-list roomy">` +
      (S.contacts.received.map((c) => `<li class="contact-row"><div>
          <strong>${esc(c.sender_name)}</strong> ${statusBadge(c.status)}
          <p class="muted">${esc(c.message)}</p>
          ${c.status === "ACCEPTED" ? `<p class="muted">📞 ${esc(c.sender_phone)}</p>` : ""}</div>
          ${c.status === "PENDING" ? `<div class="row-actions">
            <button type="button" class="btn-ghost small" data-act="respond-contact" data-id="${c.contact_id}" data-status="REJECTED">Decline</button>
            <button type="button" class="btn-primary small" data-act="respond-contact" data-id="${c.contact_id}" data-status="ACCEPTED">Accept</button></div>` : ""}
        </li>`).join("") || `<p class="empty-note">No messages yet.</p>`) + `</ul>`;
  }

  function render() {
    $("whoName").textContent = S.me.full_name;
    $("whoSub").textContent = `${S.me.buyer_code} · ${S.me.address || ""}`;
  // Initialize weather only once
    if (!weatherInitialized) {
      weatherInitialized = true;
      weatherCard($("weatherCard"), S.me.address || "");
    }
    if (!priceDrawn) { priceDrawn = true; priceCard($("priceCard")); }
    $("profileCard").innerHTML = profileHTML();
    $("farmersCard").innerHTML = farmersHTML();
    $("inboxCard").innerHTML = inboxHTML();
  }

  document.addEventListener("input", (e) => { if (e.target.dataset.note) S.notes[e.target.dataset.note] = e.target.value; });

  document.addEventListener("click", (e) => {
    const b = e.target.closest("[data-act]");
    if (!b) return;
    const id = b.dataset.id, status = b.dataset.status;
    switch (b.dataset.act) {
      case "edit-profile": editing = true; render(); break;
      case "cancel-profile": editing = false; render(); break;
      case "toggle-rate": S.rate[id] = { open: !(S.rate[id] && S.rate[id].open) }; render(); break;
      case "contact-farmer": run(() => api("/contacts", "POST", { receiver_user_id: Number(b.dataset.user),
          message: S.notes[b.dataset.user] || `Hello ${b.dataset.name}, I'm interested in your cashews.` }), "Message sent to farmer."); break;
      case "respond-contact": run(() => api("/contacts/" + id, "PUT", { status }), status === "ACCEPTED" ? "Accepted." : "Declined."); break;
    }
  });

  document.addEventListener("submit", (e) => {
    const form = e.target.closest("[data-form]");
    if (!form) return;
    e.preventDefault();
    const d = Object.fromEntries(new FormData(form).entries());
    if (form.dataset.form === "profile") {
      run(async () => { await api("/buyers/me", "PUT", { full_name: d.full_name.trim(), phone: d.phone.trim(), address: d.address.trim(),
        experience_years: Number(d.experience_years) || 0 }); editing = false; }, "Details updated.");
    } else if (form.dataset.form === "rate") {
      const fid = form.dataset.id;
      run(async () => { await api("/ratings/of-farmer/" + fid, "POST", { rating: Number(d.rating), review: d.review }); S.rate[fid] = { open: false }; }, "Thanks for your rating.");
    }
  });

  $("logoutBtn").addEventListener("click", logout);
  load();
})();
