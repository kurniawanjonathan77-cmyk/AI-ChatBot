(() => {
  const sessionId = `web-${Math.random().toString(36).slice(2, 10)}`;

  const els = {
    navLinks: document.querySelectorAll(".nav-link"),
    tabSections: document.querySelectorAll(".tab-section"),
    messages: document.getElementById("messages"),
    chatForm: document.getElementById("chat-form"),
    chatInput: document.getElementById("chat-input"),
    chatSendBtn: document.getElementById("chat-send-btn"),
    resetBtn: document.getElementById("reset-chat-btn"),
    statusBadge: document.getElementById("status-badge"),
    sliderTHigh: document.getElementById("slider-thigh"),
    sliderTLow: document.getElementById("slider-tlow"),
    sliderMargin: document.getElementById("slider-margin"),
    lblTHigh: document.getElementById("lbl-thigh"),
    lblTLow: document.getElementById("lbl-tlow"),
    lblMargin: document.getElementById("lbl-margin"),
    thresholdMsg: document.getElementById("threshold-msg"),
    analisisInput: document.getElementById("analisis-input"),
    hasilAnalisis: document.getElementById("hasil-analisis"),
    evalSummary: document.getElementById("eval-summary"),
    evalTableWrap: document.getElementById("eval-table-wrap"),
    runEvalBtn: document.getElementById("run-eval-btn"),
  };

  function escapeHtml(value) {
    return String(value ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  async function apiRequest(url, options = {}) {
    const res = await fetch(url, {
      headers: { "Content-Type": "application/json" },
      ...options,
    });
    const data = await res.json();
    if (!res.ok) {
      throw new Error(data.error || data.pesan || `HTTP ${res.status}`);
    }
    return data;
  }

  window.showTab = function showTab(tabId) {
    els.tabSections.forEach((sec) => {
      const active = sec.id === tabId;
      sec.style.display = active ? "block" : "none";
      sec.classList.toggle("active", active);
    });
    els.navLinks.forEach((link) => {
      link.classList.toggle("active", link.dataset.tab === tabId);
    });
    if (tabId === "pengujian" && !els.evalSummary.innerHTML.trim()) {
      window.jalankanEvaluasi();
    }
  };

  window.scrollToChat = function scrollToChat() {
    window.showTab("chat");
    if (els.chatInput) {
      els.chatInput.focus();
    }
  };

  function appendUserMessage(text) {
    const div = document.createElement("div");
    div.className = "message user";
    div.innerHTML = `<div class="message-text">${escapeHtml(text)}</div>`;
    els.messages.appendChild(div);
    els.messages.scrollTop = els.messages.scrollHeight;
  }

  function formatListBlock(title, items, ordered = false) {
    if (!items || !items.length) return "";
    const tag = ordered ? "ol" : "ul";
    const lis = items.map((x) => `<li>${escapeHtml(x)}</li>`).join("");
    return `<div class="bot-detail-block"><h4>${escapeHtml(title)}</h4><${tag}>${lis}</${tag}></div>`;
  }

  function appendBotMessage(resp) {
    const div = document.createElement("div");
    div.className = "message bot";

    const jenis = resp.jenis || "jawab";
    const topScore = resp.skor_top3 && resp.skor_top3.length ? resp.skor_top3[0][1] : null;
    const scoreBadge =
      topScore !== null ? `<span class="muted-text">skor: ${Number(topScore).toFixed(3)}</span>` : "";
    const intentBadge = resp.intent_nama
      ? `<strong>${escapeHtml(resp.intent_nama)}</strong>`
      : resp.intent
        ? `<strong>${escapeHtml(resp.intent)}</strong>`
        : "";

    let html = `
      <div class="message-text">
        <div class="bot-meta">
          <span class="badge-jenis ${escapeHtml(jenis)}">${escapeHtml(jenis.replace(/_/g, " "))}</span>
          ${intentBadge}
          ${scoreBadge}
        </div>
        <p>${escapeHtml(resp.pesan).replace(/\n/g, "<br>")}</p>
    `;

    if (resp.penjelasan) {
      html += `<div class="bot-detail-block"><h4>Penjelasan Lengkap</h4><p>${escapeHtml(resp.penjelasan)}</p></div>`;
    }
    html += formatListBlock("Tanda Bahaya", resp.tanda_bahaya, false);
    html += formatListBlock("Pencegahan", resp.pencegahan, false);
    html += formatListBlock("Langkah Praktis", resp.langkah, true);

    if (resp.contoh_kasus_generik) {
      html += `<div class="bot-detail-block"><h4>Contoh Kasus</h4><p>${escapeHtml(resp.contoh_kasus_generik)}</p></div>`;
    }

    if (resp.pilihan_klarifikasi && resp.pilihan_klarifikasi.length) {
      const btns = resp.pilihan_klarifikasi
        .map(
          (p) =>
            `<button type="button" class="chip" data-select-intent="${escapeHtml(p.intent_id)}" data-label="${escapeHtml(p.nama)}">${escapeHtml(p.nama)} (${Number(p.skor).toFixed(3)})</button>`
        )
        .join("");
      html += `<div class="quick-prompts" style="margin-top:0.65rem;">${btns}</div>`;
    }

    if (resp.sumber && resp.sumber.length) {
      const links = resp.sumber
        .map((s) => {
          if (typeof s === "string") {
            return `<span class="source-chip">[${escapeHtml(s)}]</span>`;
          }
          return `<a class="source-chip" href="${escapeHtml(s.url)}" target="_blank" rel="noopener noreferrer">[${escapeHtml(s.id)}] ${escapeHtml(s.judul)}</a>`;
        })
        .join("");
      html += `<div class="sources-list">${links}</div>`;
    }

    if (resp.intent && jenis !== "konteks_lanjutan" && jenis !== "peringatan_sensitif") {
      const followups = [
        `<button type="button" class="chip" data-followup="contoh">Lihat Contoh</button>`,
        `<button type="button" class="chip" data-followup="langkah">Lihat Langkah</button>`,
        `<button type="button" class="chip" data-followup="sumber">Lihat Sumber</button>`,
      ];
      if (resp.tindak_lanjut && resp.tindak_lanjut.length) {
        resp.tindak_lanjut.forEach((tl) => {
          followups.push(
            `<button type="button" class="chip" data-select-intent="${escapeHtml(tl.intent_id)}" data-label="${escapeHtml(tl.nama)}">Topik: ${escapeHtml(tl.nama)}</button>`
          );
        });
      }
      html += `<div class="quick-prompts" style="margin-top:0.7rem;">${followups.join("")}</div>`;
    }

    const jejak = resp.jejak_preprocessing || resp.jejak || {};
    const top3Text = (resp.skor_top3 || [])
      .map(([iid, sc]) => `${iid}: ${Number(sc).toFixed(4)}`)
      .join(" | ");

    html += `
      <details class="jejak-panel">
        <summary>Mengapa bot menjawab begini?</summary>
        <div class="jejak-code">
          <div><strong>Top-3 Skor TF-IDF:</strong> ${escapeHtml(top3Text || "-")}</div>
          <div><strong>Awal:</strong> ${escapeHtml(jejak.awal || "-")}</div>
          <div><strong>Normalisasi &amp; Slang:</strong> ${escapeHtml(jejak.setelah_lower || "-")}</div>
          <div><strong>Hapus Stopword:</strong> ${escapeHtml(jejak.setelah_stop || "-")}</div>
          <div><strong>Stemming Akhir:</strong> ${escapeHtml(jejak.setelah_stem || "-")}</div>
        </div>
      </details>
    `;

    html += `</div>`;
    div.innerHTML = html;
    els.messages.appendChild(div);
    els.messages.scrollTop = els.messages.scrollHeight;
  }

  async function sendChat({ pesan, selectedIntent = null, followupSlot = null, displayLabel = null }) {
    const shown = displayLabel || pesan;
    if (shown) appendUserMessage(shown);
    els.chatSendBtn.disabled = true;
    try {
      const resp = await apiRequest("/api/chat", {
        method: "POST",
        body: JSON.stringify({
          pesan: pesan || "",
          session_id: sessionId,
          selected_intent: selectedIntent,
          followup_slot: followupSlot,
        }),
      });
      appendBotMessage(resp);
    } catch (err) {
      appendBotMessage({
        jenis: "error",
        pesan: `Gagal menghubungi backend: ${err.message}`,
        skor_top3: [],
        jejak_preprocessing: {},
      });
    } finally {
      els.chatSendBtn.disabled = false;
      els.chatInput.focus();
    }
  }

  window.analisisKalimat = async function analisisKalimat() {
    const text = els.analisisInput.value.trim();
    if (!text) {
      els.hasilAnalisis.innerHTML = `<p class="muted-text">Masukkan kalimat terlebih dahulu.</p>`;
      return;
    }
    try {
      const data = await apiRequest("/api/analyze", {
        method: "POST",
        body: JSON.stringify({ pesan: text }),
      });

      const colorMap = {
        TINGGI: "var(--danger)",
        SEDANG: "var(--warning)",
        RENDAH: "var(--accent)",
      };
      const barColor = colorMap[data.tingkat] || "var(--accent)";
      const inds = (data.indikator || [])
        .map((i) => `<li><strong>${escapeHtml(i.kategori)}:</strong> ${escapeHtml(i.penjelasan)}</li>`)
        .join("");

      const top3 = (data.skor_top3 || [])
        .map(([iid, sc]) => `${escapeHtml(iid)} (${Number(sc).toFixed(3)})`)
        .join(", ");

      els.hasilAnalisis.innerHTML = `
        <div class="risk-card">
          <div class="bot-meta">
            <span class="badge-jenis" style="color:${barColor};">${escapeHtml(data.tingkat)}</span>
            <strong>Skor Risiko: ${escapeHtml(data.skor_risiko)} / 100</strong>
            ${data.intent_terdekat ? `<span class="muted-text">| Kategori terdekat: ${escapeHtml(data.intent_terdekat)}</span>` : ""}
          </div>
          <div class="risk-meter">
            <div class="risk-meter-fill" style="width:${Number(data.skor_risiko)}%; background:${barColor};"></div>
          </div>
          <p>${escapeHtml(data.saran)}</p>
          ${data.data_sensitif ? `<div class="disclaimer-box"><strong>Peringatan Data Sensitif:</strong> ${escapeHtml(data.pesan_sensor)}</div>` : ""}
          ${inds ? `<div class="bot-detail-block"><h4>Indikator Terdeteksi</h4><ul>${inds}</ul></div>` : ""}
          ${top3 ? `<p class="muted-text" style="margin-top:0.6rem;"><strong>Skor Top-3 TF-IDF:</strong> ${top3}</p>` : ""}
        </div>
      `;
    } catch (err) {
      els.hasilAnalisis.innerHTML = `<p style="color:var(--danger);">Gagal menganalisis: ${escapeHtml(err.message)}</p>`;
    }
  };

  window.jalankanEvaluasi = async function jalankanEvaluasi() {
    els.runEvalBtn.disabled = true;
    els.runEvalBtn.textContent = "Menguji...";
    try {
      const data = await apiRequest(`/api/evaluate?session_id=${encodeURIComponent(sessionId)}`);
      if (data.error) {
        els.evalSummary.innerHTML = `<p style="color:var(--danger);">${escapeHtml(data.error)}</p>`;
        return;
      }
      els.evalSummary.innerHTML = `
        <div class="eval-kpi"><span>Akurasi In-Domain</span><strong>${(data.in_domain.akurasi * 100).toFixed(1)}%</strong><small>${data.in_domain.benar}/${data.in_domain.total} benar</small></div>
        <div class="eval-kpi"><span>Akurasi Fallback (OOD)</span><strong>${(data.ood.akurasi * 100).toFixed(1)}%</strong><small>${data.ood.benar}/${data.ood.total} ditolak aman</small></div>
        <div class="eval-kpi"><span>Akurasi Kasus Ambigu</span><strong>${(data.ambigu.akurasi * 100).toFixed(1)}%</strong><small>${data.ambigu.benar}/${data.ambigu.total} relevan</small></div>
        <div class="eval-kpi"><span>Ambang Aktif</span><strong>${data.thresholds.t_high} / ${data.thresholds.t_low}</strong><small>Margin: ${data.thresholds.margin}</small></div>
      `;
      const rowsHtml = (data.details || [])
        .map(
          (d) => `
          <tr>
            <td>${escapeHtml(d.kalimat)}</td>
            <td>${escapeHtml(d.kategori)}</td>
            <td>${escapeHtml(d.intent_benar)}</td>
            <td>${escapeHtml(d.prediksi)}</td>
            <td>${escapeHtml(d.jenis_keputusan)}</td>
            <td>${Number(d.skor).toFixed(3)}</td>
            <td>${d.lulus ? "LULUS" : "GAGAL"}</td>
          </tr>
        `
        )
        .join("");
      els.evalTableWrap.innerHTML = `
        <table>
          <thead>
            <tr>
              <th>Kalimat Uji</th>
              <th>Kategori</th>
              <th>Target</th>
              <th>Prediksi</th>
              <th>Keputusan</th>
              <th>Skor</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>${rowsHtml}</tbody>
        </table>
      `;
    } catch (err) {
      els.evalSummary.innerHTML = `<p style="color:var(--danger);">${escapeHtml(err.message)}</p>`;
    } finally {
      els.runEvalBtn.disabled = false;
      els.runEvalBtn.textContent = "Jalankan Pengujian";
    }
  };

  let cfgTimer = null;
  function updateConfigFromSliders() {
    const tHigh = parseFloat(els.sliderTHigh.value);
    const tLow = parseFloat(els.sliderTLow.value);
    const margin = parseFloat(els.sliderMargin.value);
    els.lblTHigh.textContent = tHigh.toFixed(2);
    els.lblTLow.textContent = tLow.toFixed(2);
    els.lblMargin.textContent = margin.toFixed(2);

    if (tLow > tHigh) {
      els.thresholdMsg.textContent = "T_LOW tidak boleh lebih besar dari T_HIGH.";
      els.thresholdMsg.style.color = "var(--danger)";
      return;
    }

    clearTimeout(cfgTimer);
    cfgTimer = setTimeout(async () => {
      try {
        await apiRequest("/api/config", {
          method: "POST",
          body: JSON.stringify({
            session_id: sessionId,
            t_high: tHigh,
            t_low: tLow,
            margin,
          }),
        });
        els.thresholdMsg.textContent = `Ambang aktif: T_HIGH=${tHigh.toFixed(2)}, T_LOW=${tLow.toFixed(2)}, MARGIN=${margin.toFixed(2)}.`;
        els.thresholdMsg.style.color = "var(--accent)";
      } catch (err) {
        els.thresholdMsg.textContent = err.message;
        els.thresholdMsg.style.color = "var(--danger)";
      }
    }, 120);
  }

  // Event bindings
  els.navLinks.forEach((link) => {
    link.addEventListener("click", (ev) => {
      ev.preventDefault();
      window.showTab(link.dataset.tab);
    });
  });

  document.querySelector(".logo").addEventListener("click", (ev) => {
    ev.preventDefault();
    window.showTab("beranda");
  });

  els.chatForm.addEventListener("submit", (ev) => {
    ev.preventDefault();
    const text = els.chatInput.value.trim();
    if (!text) return;
    els.chatInput.value = "";
    sendChat({ pesan: text });
  });

  els.resetBtn.addEventListener("click", async () => {
    await apiRequest("/api/reset", {
      method: "POST",
      body: JSON.stringify({ session_id: sessionId }),
    });
    els.messages.innerHTML = `
      <div class="message bot">
        <div class="message-text">Sesi percakapan direset. Silakan ajukan pertanyaan baru seputar keamanan aset kripto.</div>
      </div>
    `;
  });

  [els.sliderTHigh, els.sliderTLow, els.sliderMargin].forEach((sl) => {
    sl.addEventListener("input", updateConfigFromSliders);
  });

  document.addEventListener("click", (ev) => {
    const promptBtn = ev.target.closest("[data-prompt]");
    if (promptBtn) {
      window.showTab("chat");
      sendChat({ pesan: promptBtn.dataset.prompt });
      return;
    }
    const intentBtn = ev.target.closest("[data-select-intent]");
    if (intentBtn) {
      sendChat({
        pesan: intentBtn.dataset.label || intentBtn.dataset.selectIntent,
        selectedIntent: intentBtn.dataset.selectIntent,
        displayLabel: `Topik: ${intentBtn.dataset.label}`,
      });
      return;
    }
    const followBtn = ev.target.closest("[data-followup]");
    if (followBtn) {
      const slot = followBtn.dataset.followup;
      sendChat({
        pesan: `minta_${slot}`,
        followupSlot: slot,
        displayLabel: `Tindak lanjut: ${slot}`,
      });
      return;
    }
    const analyzeBtn = ev.target.closest("[data-analyze]");
    if (analyzeBtn) {
      els.analisisInput.value = analyzeBtn.dataset.analyze;
      window.analisisKalimat();
    }
  });

  // Init health & config
  (async () => {
    try {
      const [health, cfg] = await Promise.all([
        apiRequest("/api/health"),
        apiRequest(`/api/config?session_id=${encodeURIComponent(sessionId)}`),
      ]);
      els.statusBadge.textContent = `Backend Siap (${health.intents_count} Intent)`;
      els.sliderTHigh.value = Number(cfg.t_high).toFixed(2);
      els.sliderTLow.value = Number(cfg.t_low).toFixed(2);
      els.sliderMargin.value = Number(cfg.margin).toFixed(2);
      els.lblTHigh.textContent = Number(cfg.t_high).toFixed(2);
      els.lblTLow.textContent = Number(cfg.t_low).toFixed(2);
      els.lblMargin.textContent = Number(cfg.margin).toFixed(2);
    } catch (err) {
      els.statusBadge.textContent = "Backend Terputus";
      els.statusBadge.style.color = "var(--danger)";
    }
  })();
})();
