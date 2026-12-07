/* Signup + login pages */
(function () {
  const signup = document.getElementById("signupForm");
  const login = document.getElementById("loginForm");
  const errBox = document.getElementById("formError");
  const btn = document.getElementById("submitBtn");
  const $ = (id) => document.getElementById(id);

  const showError = (m) => { errBox.textContent = m; errBox.hidden = false; };
  const clearError = () => { errBox.hidden = true; };

  if (signup) {
    const role = signup.dataset.role;           // FARMER or BUYER
    $("usePhone").addEventListener("click", () => { $("userId").value = $("phone").value.trim(); });

    signup.addEventListener("submit", async (e) => {
      e.preventDefault(); clearError();
      const f = { name: $("name").value.trim(), phone: $("phone").value.trim(), address: $("address").value.trim(),
                  experience: Number($("experience").value) || 0, userId: $("userId").value.trim(),
                  password: $("password").value, confirm: $("confirm").value };
      if (!f.name || !f.address || !f.userId) return showError("Please fill in every field.");
      if (!/^[0-9]{10}$/.test(f.phone)) return showError("Enter a valid 10-digit mobile number.");
      if (f.userId.length < 4) return showError("User ID must be at least 4 characters.");
      if (f.password.length < 6) return showError("Password must be at least 6 characters.");
      if (f.password !== f.confirm) return showError("Passwords don't match.");
      btn.disabled = true; btn.textContent = "Creating...";
      try {
        await api("/auth/signup", "POST", { role, name: f.name, phone: f.phone, address: f.address,
                                            experience: f.experience, userId: f.userId, password: f.password });
        location.href = `/${role.toLowerCase()}/login?created=1&user=${encodeURIComponent(f.userId)}`;
      } catch (err) {
        showError(err.message);
        btn.disabled = false; btn.textContent = "Create account";
      }
    });
  }

  if (login) {
    const role = login.dataset.role;
    const q = new URLSearchParams(location.search);
    if (q.get("user")) { $("userId").value = q.get("user"); $("password").focus(); }
    if (q.get("created")) $("loginNote").textContent = "Account created. Please log in with your user ID and password.";

    login.addEventListener("submit", async (e) => {
      e.preventDefault(); clearError();
      btn.disabled = true; btn.textContent = "Logging in...";
      try {
        const res = await api("/auth/login", "POST", { role, userId: $("userId").value.trim(), password: $("password").value });
        session.save(res.token, res.role);
        location.href = `/${role.toLowerCase()}/dashboard`;
      } catch (err) {
        showError(err.message);
        btn.disabled = false; btn.textContent = "Log in";
      }
    });
  }
})();
