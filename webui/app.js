(() => {
  const $ = (id) => document.getElementById(id);
  const form = $("config-form");
  const logView = $("log-view");
  const errorsEl = $("form-errors");
  const badge = $("status-badge");
  const detail = $("status-detail");
  const llPreview = $("ll-preview");
  let lastSeq = 0;
  let filling = false;

  function showErrors(errors) {
    if (!errors || !errors.length) {
      errorsEl.hidden = true;
      errorsEl.textContent = "";
      return;
    }
    errorsEl.hidden = false;
    errorsEl.textContent = errors.join("\n");
  }

  function setStatus(status) {
    if (!status) return;
    const state = status.state || "stopped";
    badge.className = "badge " + state;
    badge.textContent = state.replace("_", " ");
    const bits = [];
    if (status.pid) bits.push("pid " + status.pid);
    if (status.last_exit_code !== null && status.last_exit_code !== undefined) {
      bits.push("last exit " + status.last_exit_code);
    }
    if (status.last_error) bits.push(status.last_error);
    detail.textContent = bits.join(" · ");
  }

  function fillSelect(select, values, current) {
    const items = [...values];
    if (current && !items.includes(current)) items.unshift(current);
    select.innerHTML = "";
    for (const value of items) {
      const opt = document.createElement("option");
      opt.value = value;
      opt.textContent = value;
      select.appendChild(opt);
    }
    if (current) select.value = current;
  }

  function readForm() {
    return {
      IFACE: $("iface").value.trim(),
      TARGET_IP: $("target-ip").value.trim(),
      FIRMWARE: $("firmware").value.trim(),
      PAYLOAD: $("payload").value.trim(),
      PS5_MAC: $("ps5-mac").value.trim(),
      PS5_LL: $("ps5-ll").value.trim(),
      RETRY_DELAY: $("retry-delay").value.trim(),
      KASLR_SETTLE_US: $("kaslr-settle").value.trim(),
      PAYLOAD_DELAY: $("payload-delay").value.trim(),
      ELFLDR_PORT: $("elfldr-port").value.trim(),
      AUTO_START: $("auto-start").checked ? "1" : "0",
    };
  }

  function applyConfig(meta) {
    filling = true;
    const cfg = meta.config || {};
    fillSelect($("iface"), meta.interfaces || [], cfg.IFACE || meta.preferred_iface);
    fillSelect($("firmware"), meta.firmware || [], cfg.FIRMWARE);
    $("target-ip").value = cfg.TARGET_IP || "";
    $("payload").value = cfg.PAYLOAD || "relapse";
    $("ps5-mac").value = cfg.PS5_MAC || "";
    $("ps5-ll").value = cfg.PS5_LL || meta.derived_ps5_ll || "";
    $("retry-delay").value = cfg.RETRY_DELAY || "";
    $("kaslr-settle").value = cfg.KASLR_SETTLE_US || "";
    $("payload-delay").value = cfg.PAYLOAD_DELAY || "";
    $("elfldr-port").value = cfg.ELFLDR_PORT || "";
    $("auto-start").checked = cfg.AUTO_START === "1" || cfg.AUTO_START === true;
    filling = false;
    updatePreview();
    setStatus(meta.status);
  }

  async function api(path, options) {
    const res = await fetch(path, options);
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      const errors = data.errors || (data.error ? [data.error] : ["request failed"]);
      const err = new Error(errors.join("; "));
      err.errors = errors;
      err.data = data;
      throw err;
    }
    return data;
  }

  async function loadMeta() {
    const meta = await api("/api/config");
    applyConfig(meta);
  }

  async function updatePreview() {
    const mac = $("ps5-mac").value.trim();
    if (!mac) {
      llPreview.textContent = "Link-local preview: —";
      return;
    }
    try {
      const data = await api("/api/mac-preview?mac=" + encodeURIComponent(mac));
      llPreview.textContent = data.ps5_ll
        ? "Link-local preview: " + data.ps5_ll
        : "Link-local preview: invalid MAC";
    } catch (err) {
      llPreview.textContent = "Link-local preview: unavailable";
    }
  }

  function appendLogs(entries) {
    if (!entries || !entries.length) return;
    const auto = $("auto-scroll").checked;
    const atBottom = logView.scrollTop + logView.clientHeight >= logView.scrollHeight - 24;
    for (const item of entries) {
      if (item.seq && item.seq <= lastSeq) continue;
      if (item.seq) lastSeq = item.seq;
      logView.textContent += (logView.textContent ? "\n" : "") + item.line;
    }
    if (auto || atBottom) logView.scrollTop = logView.scrollHeight;
  }

  function connectLogs() {
    const src = new EventSource("/api/logs/stream");
    src.addEventListener("snapshot", (ev) => {
      const data = JSON.parse(ev.data);
      logView.textContent = "";
      lastSeq = 0;
      appendLogs(data.logs || []);
      setStatus(data.status);
    });
    src.addEventListener("log", (ev) => {
      appendLogs([JSON.parse(ev.data)]);
    });
    src.addEventListener("status", (ev) => {
      const data = JSON.parse(ev.data);
      setStatus(data.status);
    });
    src.onerror = () => {
      detail.textContent = "log stream reconnecting…";
    };
  }

  async function postAction(path, withConfig) {
    showErrors([]);
    try {
      const body = withConfig ? { config: readForm() } : {};
      const data = await api(path, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      if (data.status) setStatus(data.status);
      return data;
    } catch (err) {
      showErrors(err.errors || [err.message]);
      if (err.data && err.data.status) setStatus(err.data.status);
      throw err;
    }
  }

  $("ps5-mac").addEventListener("input", () => {
    if (!filling) updatePreview();
  });

  $("btn-save").addEventListener("click", async () => {
    try {
      await postAction("/api/config", true);
    } catch (_) {}
  });
  $("btn-start").addEventListener("click", async () => {
    try { await postAction("/api/start", true); } catch (_) {}
  });
  $("btn-stop").addEventListener("click", async () => {
    try { await postAction("/api/stop", false); } catch (_) {}
  });
  $("btn-restart").addEventListener("click", async () => {
    try { await postAction("/api/restart", true); } catch (_) {}
  });
  $("btn-save-restart").addEventListener("click", async () => {
    try { await postAction("/api/save-restart", true); } catch (_) {}
  });
  $("btn-dry-run").addEventListener("click", async () => {
    showErrors([]);
    try {
      const data = await api("/api/dry-run", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ config: readForm() }),
      });
      $("dry-text").textContent = data.output || "(no output)";
      $("dry-dialog").showModal();
    } catch (err) {
      const output = (err.data && err.data.output) || "";
      showErrors(err.errors || [err.message]);
      $("dry-text").textContent = output || (err.errors || [err.message]).join("\n");
      $("dry-dialog").showModal();
    }
  });
  $("btn-diag").addEventListener("click", async () => {
    showErrors([]);
    $("diag-text").value = "Collecting anonymized diagnostic report… this can take a few seconds.";
    $("diag-dialog").showModal();
    try {
      const data = await api("/api/diagnostics", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: "{}",
      });
      $("diag-text").value = data.report || "";
    } catch (err) {
      $("diag-text").value = (err.errors || [err.message]).join("\n");
    }
  });
  $("btn-copy-diag").addEventListener("click", async () => {
    const text = $("diag-text").value;
    try {
      await navigator.clipboard.writeText(text);
    } catch (_) {
      $("diag-text").select();
      document.execCommand("copy");
    }
  });
  $("btn-clear-logs").addEventListener("click", async () => {
    await api("/api/logs/clear", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: "{}",
    });
    logView.textContent = "";
    lastSeq = 0;
  });

  loadMeta().catch((err) => showErrors([err.message]));
  connectLogs();
  setInterval(() => {
    api("/api/status").then(setStatus).catch(() => {});
  }, 4000);

  // ── DNS rules ──────────────────────────────────────────────────
  let dnsData = { blocked: [], exceptions: [], upstreams: [] };
  let dnsRaw = "";
  let dnsOriginal = "";

  async function loadDNS() {
    try {
      const d = await api("/api/dns/config");
      dnsData = d.structured || { blocked: [], exceptions: [], upstreams: [] };
      dnsRaw = d.raw || "";
      dnsOriginal = JSON.stringify(dnsData);
      renderDNS();
    } catch (_) {}
  }

  function getDomain(entry) {
    return typeof entry === "object" ? entry.domain : entry;
  }
  function getDesc(entry) {
    return typeof entry === "object" ? (entry.desc || "") : "";
  }

  function renderDNS() {
    for (const key of ["blocked", "exceptions"]) {
      const ul = $(key === "blocked" ? "dns-blocked" : "dns-exceptions");
      if (!ul) continue;
      ul.innerHTML = "";
      const opposite = key === "blocked" ? "exceptions" : "blocked";
      const moveLabel = key === "blocked" ? "→ Allow" : "→ Block";
      for (const [i, entry] of (dnsData[key] || []).entries()) {
        const li = document.createElement("li");
        const info = document.createElement("span");
        info.style.flex = "1";
        const domain = document.createElement("strong");
        domain.textContent = getDomain(entry);
        info.appendChild(domain);
        const desc = getDesc(entry);
        if (desc) {
          const sub = document.createElement("small");
          sub.textContent = " — " + desc;
          sub.style.color = "var(--muted)";
          info.appendChild(sub);
        }
        const actions = document.createElement("span");
        actions.style.display = "flex";
        actions.style.gap = "8px";
        actions.style.alignItems = "center";
        const mv = document.createElement("span");
        mv.className = "rm";
        mv.textContent = moveLabel;
        mv.style.color = key === "blocked" ? "var(--accent, #2468d6)" : "var(--bad, #e5385a)";
        mv.addEventListener("click", () => {
          const item = dnsData[key].splice(i, 1)[0];
          if (!dnsData[opposite]) dnsData[opposite] = [];
          dnsData[opposite].push(item);
          renderDNS();
        });
        const rm = document.createElement("span");
        rm.className = "rm";
        rm.innerHTML = "✕";
        rm.title = "Delete";
        rm.addEventListener("click", () => { dnsData[key].splice(i, 1); renderDNS(); });
        actions.appendChild(mv);
        actions.appendChild(rm);
        li.appendChild(info);
        li.appendChild(actions);
        ul.appendChild(li);
      }
    }
    // Upstreams (simpler, no move)
    const ulUp = $("dns-upstreams");
    if (ulUp) {
      ulUp.innerHTML = "";
      for (const [i, v] of (dnsData.upstreams || []).entries()) {
        const li = document.createElement("li");
        const span = document.createElement("span");
        span.textContent = v;
        const rm = document.createElement("span");
        rm.className = "rm";
        rm.innerHTML = "✕";
        rm.title = "Delete";
        rm.addEventListener("click", () => { dnsData.upstreams.splice(i, 1); renderDNS(); });
        li.appendChild(span);
        li.appendChild(rm);
        ulUp.appendChild(li);
      }
    }
    const bc = $("blocked-count");
    if (bc) bc.textContent = "(" + (dnsData.blocked || []).length + ")";
    const ec = $("exc-count");
    if (ec) ec.textContent = "(" + (dnsData.exceptions || []).length + ")";
    const foot = $("dns-foot");
    if (foot) {
      const dirty = JSON.stringify(dnsData) !== dnsOriginal;
      foot.textContent = dirty ? "You have unsaved changes." : "No unsaved changes.";
    }
  }

  function dnsAdd(key) {
    const ids = { blocked: "dns-new-block", exceptions: "dns-new-exc", upstreams: "dns-new-upstream" };
    const input = $(ids[key]);
    if (!input) return;
    const v = input.value.trim();
    if (!v) return;
    if (!dnsData[key]) dnsData[key] = [];
    if (key === "upstreams") {
      dnsData[key].push(v);
    } else {
      dnsData[key].push({ domain: v, desc: "" });
    }
    input.value = "";
    renderDNS();
  }

  // Wire up DNS add buttons
  for (const [key, btnId] of [["blocked","dns-btn-block"],["exceptions","dns-btn-allow"],["upstreams","dns-btn-upstream"]]) {
    const btn = $(btnId);
    if (btn) btn.addEventListener("click", () => dnsAdd(key));
  }

  // DNS preset
  const preset = $("dns-preset");
  if (preset) {
    preset.addEventListener("change", () => {
      if (preset.value) {
        const inp = $("dns-new-upstream");
        if (inp) inp.value = preset.value;
        preset.value = "";
      }
    });
  }

  // DNS view toggle
  function setDnsView(view) {
    const sr = $("dns-structured");
    const rr = $("dns-raw");
    const bs = $("dns-view-rules");
    const br = $("dns-view-raw");
    if (sr) sr.style.display = view === "rules" ? "block" : "none";
    if (rr) rr.style.display = view === "raw" ? "block" : "none";
    if (bs) bs.classList.toggle("active", view === "rules");
    if (br) br.classList.toggle("active", view === "raw");
    if (view === "raw") {
      const ta = $("dns-raw-text");
      if (ta) ta.value = dnsRaw;
    }
  }
  const vr = $("dns-view-rules");
  if (vr) vr.addEventListener("click", () => setDnsView("rules"));
  const vw = $("dns-view-raw");
  if (vw) vw.addEventListener("click", () => setDnsView("raw"));

  // DNS save
  const dnsBtn = $("dns-save");
  if (dnsBtn) dnsBtn.addEventListener("click", async () => {
    const rawEl = $("dns-raw");
    const isRaw = rawEl && rawEl.style.display !== "none";
    let body;
    if (isRaw) {
      body = { mode: "raw", raw: $("dns-raw-text").value };
    } else {
      body = { mode: "structured", structured: dnsData };
    }
    await api("/api/dns/config", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    loadDNS();
  });

  const dnsDiscard = $("dns-discard");
  if (dnsDiscard) dnsDiscard.addEventListener("click", () => {
    dnsData = JSON.parse(dnsOriginal);
    renderDNS();
  });

  // Load DNS on tab switch
  const dnsTab = $("tab-dns");
  if (dnsTab) dnsTab.addEventListener("click", loadDNS);

  // Initial DNS load
  loadDNS();
})();
