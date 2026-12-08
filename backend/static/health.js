(() => {
  const tokenKey = "vitalis_access_token";
  const themeKey = "vitalis_theme";
  const categoryInfo = {
    "heart-rate": { label: "Heart rate", unit: "BPM", fields: [{ name: "bpm", label: "Heart rate", unit: "BPM", step: "1" }] },
    "blood-pressure": { label: "Blood pressure", unit: "mmHg", fields: [{ name: "systolic", label: "Systolic", unit: "mmHg", step: "1" }, { name: "diastolic", label: "Diastolic", unit: "mmHg", step: "1" }] },
    temperature: { label: "Body temperature", unit: "°C", fields: [{ name: "celsius", label: "Temperature", unit: "°C", step: "0.1" }] },
    oxygen: { label: "Blood oxygen (SpO₂)", unit: "%", fields: [{ name: "spo2", label: "Oxygen saturation", unit: "%", step: "0.1" }] },
    glucose: { label: "Blood glucose", unit: "", fields: [{ name: "value", label: "Glucose level", unit: "", step: "0.1" }] },
  };
  const $ = (selector) => document.querySelector(selector);
  const notice = $("#notice");
  let noticeTimer;

  function applyTheme(theme, persist = true) {
    const selected = theme === "dark" ? "dark" : "light";
    document.documentElement.dataset.theme = selected;
    const isDark = selected === "dark";
    $("#themeToggle").setAttribute("aria-pressed", String(isDark));
    $("#themeToggle").setAttribute("aria-label", `Switch to ${isDark ? "light" : "dark"} mode`);
    $("#themeIcon").textContent = isDark ? "☀" : "☾";
    $("#themeLabel").textContent = isDark ? "Light mode" : "Dark mode";
    document.querySelector('meta[name="theme-color"]').content = isDark ? "#111a28" : "#f5f7fb";
    if (persist) localStorage.setItem(themeKey, selected);
  }

  const preferredTheme = localStorage.getItem(themeKey)
    || (window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
  applyTheme(preferredTheme, false);

  function showNotice(message, type = "") {
    window.clearTimeout(noticeTimer);
    notice.textContent = message;
    notice.className = `notice ${type}`.trim();
    notice.hidden = false;
    noticeTimer = window.setTimeout(() => { notice.hidden = true; }, 5000);
  }

  async function api(url, options = {}) {
    const headers = new Headers(options.headers || {});
    headers.set("Accept", "application/json");
    const token = sessionStorage.getItem(tokenKey);
    if (token) headers.set("Authorization", `Bearer ${token}`);
    if (options.body) headers.set("Content-Type", "application/json");
    const response = await fetch(url, { ...options, headers });
    const payload = await response.json().catch(() => ({}));
    if (!response.ok || payload.success === false) {
      if (response.status === 401 && token) {
        sessionStorage.removeItem(tokenKey);
        showAuth();
      }
      const details = payload.errors && Object.values(payload.errors).join(" ");
      throw new Error(details || payload.message || `Request failed (${response.status}).`);
    }
    return payload.data;
  }

  function showAuth(mode = "login") {
    $("#authView").hidden = false;
    $("#appView").hidden = true;
    $("#accountArea").hidden = true;
    setAuthMode(mode);
  }

  function showApp(userName) {
    $("#authView").hidden = true;
    $("#appView").hidden = false;
    $("#accountArea").hidden = false;
    $("#accountName").textContent = userName || "Your account";
  }

  function setAuthMode(mode) {
    const registering = mode === "register";
    $("#loginForm").hidden = registering;
    $("#registerForm").hidden = !registering;
    $("#authTitle").textContent = registering ? "Create your account" : "Good to see you";
    $("#authSubtitle").textContent = registering
      ? "Set up a private space for your health measurements."
      : "Sign in to continue to your health dashboard.";
    $("#authSwitchText").textContent = registering ? "Already have an account?" : "New to Vitalis?";
    $("#authSwitchButton").textContent = registering ? "Sign in" : "Create an account";
  }

  function escapeText(value) {
    return String(value ?? "");
  }

  function formatDate(value) {
    if (!value) return "—";
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? value : date.toLocaleString([], { dateStyle: "medium", timeStyle: "short" });
  }

  function measurementValue(item) {
    return `${item.display ?? "—"}${item.unit ? ` ${item.unit}` : ""}`;
  }

  function tableRow(item) {
    const row = document.createElement("tr");
    const values = [
      { text: item.label || categoryInfo[item.category]?.label || item.category, className: "" },
      { text: measurementValue(item), className: "value-cell" },
      { text: item.source === "device" ? `Device${item.device_name ? ` · ${item.device_name}` : ""}` : "Manual", className: "" },
      { text: formatDate(item.measured_at), className: "" },
    ];
    for (const value of values) {
      const cell = document.createElement("td");
      cell.textContent = escapeText(value.text);
      if (value.className) cell.className = value.className;
      row.append(cell);
    }
    return row;
  }

  function renderLatest(latest = {}) {
    const grid = $("#latestGrid");
    grid.replaceChildren();
    for (const [category, info] of Object.entries(categoryInfo)) {
      const item = latest[category];
      const card = document.createElement("article");
      card.className = "latest-card";
      const label = document.createElement("span");
      label.textContent = info.label;
      const value = document.createElement("strong");
      value.textContent = item ? measurementValue(item) : "No data";
      const date = document.createElement("small");
      date.textContent = item ? formatDate(item.measured_at) : "Record a reading to begin";
      card.append(label, value, date);
      grid.append(card);
    }
    $("#trackedCategories").textContent = String(Object.values(latest).filter(Boolean).length);
  }

  async function loadOverview() {
    const data = await api("/api/dashboard/");
    showApp(data.user?.full_name);
    $("#welcomeHeading").textContent = `Hello, ${data.user?.full_name?.split(" ")[0] || "there"}`;
    $("#totalMeasurements").textContent = String(data.total_measurements ?? 0);
    $("#unreadCount").textContent = String(data.unread_notifications ?? 0);
    const unread = Number(data.unread_notifications || 0);
    $("#navUnread").textContent = String(unread);
    $("#navUnread").hidden = unread === 0;
    renderLatest(data.latest || {});
    const rows = $("#recentRows");
    rows.replaceChildren();
    for (const item of data.recent_activity || []) rows.append(tableRow(item));
    $("#recentEmpty").hidden = Boolean(data.recent_activity?.length);
  }

  async function loadHistory() {
    const data = await api("/api/health/history?per_page=100");
    const rows = $("#historyRows");
    rows.replaceChildren();
    for (const item of data.items || []) rows.append(tableRow(item));
    $("#historyCount").textContent = `${data.pagination?.total ?? 0} records`;
    $("#historyEmpty").hidden = Boolean(data.items?.length);
  }

  async function loadNotifications() {
    const data = await api("/api/notifications/?per_page=100");
    const list = $("#notificationList");
    list.replaceChildren();
    for (const item of data.items || []) {
      const card = document.createElement("article");
      card.className = `notification-card${item.is_read ? "" : " unread"}`;
      const icon = document.createElement("span");
      icon.className = `notification-icon${item.severity === "warning" ? " warning" : ""}`;
      icon.textContent = item.severity === "warning" ? "!" : "i";
      const copy = document.createElement("div");
      copy.className = "notification-copy";
      const title = document.createElement("h3");
      title.textContent = item.title;
      const message = document.createElement("p");
      message.textContent = item.message;
      const time = document.createElement("time");
      time.textContent = formatDate(item.created_at);
      copy.append(title, message, time);
      card.append(icon, copy);
      if (!item.is_read) {
        const button = document.createElement("button");
        button.type = "button";
        button.textContent = "Mark read";
        button.addEventListener("click", async () => {
          try {
            await api(`/api/notifications/${item.id}/read`, { method: "PUT" });
            await loadNotifications();
            await loadOverview();
          } catch (error) {
            showNotice(error.message, "error");
          }
        });
        card.append(button);
      }
      list.append(card);
    }
    $("#notificationsEmpty").hidden = Boolean(data.items?.length);
  }

  function showView(name) {
    document.querySelectorAll(".content-view").forEach((view) => {
      view.hidden = view.id !== `view-${name}`;
    });
    document.querySelectorAll(".nav-link").forEach((link) => {
      link.classList.toggle("active", link.dataset.view === name);
    });
    if (name === "overview") loadOverview().catch((error) => showNotice(error.message, "error"));
    if (name === "history") loadHistory().catch((error) => showNotice(error.message, "error"));
    if (name === "alerts") loadNotifications().catch((error) => showNotice(error.message, "error"));
  }

  function renderMeasurementFields() {
    const category = $("#measurementCategory").value;
    const info = categoryInfo[category];
    const container = $("#measurementFields");
    container.replaceChildren();
    for (const field of info.fields) {
      const label = document.createElement("label");
      label.textContent = field.unit ? `${field.label} (${field.unit})` : field.label;
      const input = document.createElement("input");
      input.name = field.name;
      input.type = "number";
      input.step = field.step;
      input.required = true;
      input.inputMode = "decimal";
      label.append(input);
      container.append(label);
    }
    if (category === "glucose") {
      const label = document.createElement("label");
      label.textContent = "Unit";
      const select = document.createElement("select");
      select.name = "unit";
      select.innerHTML = '<option value="mg/dL">mg/dL</option><option value="mmol/L">mmol/L</option>';
      label.append(select);
      container.append(label);
    }
  }

  $("#authSwitchButton").addEventListener("click", () => {
    setAuthMode($("#registerForm").hidden ? "register" : "login");
  });
  $("#themeToggle").addEventListener("click", () => {
    applyTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark");
  });

  $("#loginForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    try {
      const data = await api("/api/auth/login", {
        method: "POST",
        body: JSON.stringify({ email: form.get("email"), password: form.get("password") }),
      });
      sessionStorage.setItem(tokenKey, data.access_token);
      await loadOverview();
      showNotice("You’re signed in.", "success");
    } catch (error) {
      showNotice(error.message, "error");
    }
  });

  $("#registerForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const payload = Object.fromEntries(form.entries());
    if (!payload.gender) delete payload.gender;
    try {
      const data = await api("/api/auth/register", { method: "POST", body: JSON.stringify(payload) });
      $("#loginForm [name=email]").value = payload.email;
      event.currentTarget.reset();
      setAuthMode("login");
      showNotice(data.message || "Account created. Sign in to continue.", "success");
    } catch (error) {
      showNotice(error.message, "error");
    }
  });

  $("#logoutButton").addEventListener("click", async () => {
    try {
      await api("/api/auth/logout", { method: "POST" });
    } catch (error) {
      if (sessionStorage.getItem(tokenKey)) showNotice(error.message, "error");
    } finally {
      sessionStorage.removeItem(tokenKey);
      showAuth();
    }
  });

  document.querySelectorAll(".nav-link").forEach((button) => {
    button.addEventListener("click", () => showView(button.dataset.view));
  });
  document.querySelectorAll("[data-go]").forEach((button) => {
    button.addEventListener("click", () => showView(button.dataset.go));
  });

  $("#measurementCategory").addEventListener("change", renderMeasurementFields);
  $("#readingSource").addEventListener("change", (event) => {
    $("#deviceNameField").hidden = event.target.value !== "device";
    $("#deviceNameField input").required = event.target.value === "device";
  });
  $("#measurementForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const category = form.get("category");
    const payload = { source: form.get("source") };
    for (const field of categoryInfo[category].fields) payload[field.name] = Number(form.get(field.name));
    if (category === "glucose") payload.unit = form.get("unit");
    if (payload.source === "device") payload.device_name = form.get("device_name");
    try {
      const data = await api(`/api/health/${category}`, { method: "POST", body: JSON.stringify(payload) });
      event.currentTarget.reset();
      renderMeasurementFields();
      $("#deviceNameField").hidden = true;
      $("#deviceNameField input").required = false;
      showNotice(data.alerts?.length ? "Measurement saved. A threshold notification was created." : "Measurement saved.", "success");
      showView("overview");
    } catch (error) {
      showNotice(error.message, "error");
    }
  });

  $("#markAllReadButton").addEventListener("click", async () => {
    try {
      await api("/api/notifications/read-all", { method: "PUT" });
      await loadNotifications();
      await loadOverview();
      showNotice("Notifications marked as read.", "success");
    } catch (error) {
      showNotice(error.message, "error");
    }
  });

  document.querySelectorAll("[data-export]").forEach((button) => {
    button.addEventListener("click", async () => {
      const format = button.dataset.export;
      const token = sessionStorage.getItem(tokenKey);
      try {
        const response = await fetch(`/api/health/export?format=${format}`, {
          headers: { Authorization: `Bearer ${token}` },
        });
        if (!response.ok) {
          const error = await response.json().catch(() => ({}));
          throw new Error(error.message || `Export failed (${response.status}).`);
        }
        const blob = await response.blob();
        const url = URL.createObjectURL(blob);
        const link = document.createElement("a");
        link.href = url;
        link.download = `health_report.${format}`;
        link.click();
        URL.revokeObjectURL(url);
      } catch (error) {
        showNotice(error.message, "error");
      }
    });
  });

  renderMeasurementFields();
  const token = sessionStorage.getItem(tokenKey);
  if (token) {
    loadOverview().catch(() => {
      sessionStorage.removeItem(tokenKey);
      showAuth();
    });
  } else {
    showAuth();
  }
})();
