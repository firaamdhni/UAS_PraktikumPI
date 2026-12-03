(() => {
  "use strict";
  const $ = (s, r = document) => r.querySelector(s);
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const fmt = (x, d = 3) => Number(x).toLocaleString("id-ID", { minimumFractionDigits: d, maximumFractionDigits: d });
  const NAMA = { bm25: "BM25 (custom)", lmd: "LM Dirichlet (custom)", baseline: "Baseline (StandardAnalyzer)", compare: "Bandingkan 3 model" };
  const MODEL3 = ["bm25", "lmd", "baseline"];
  const state = { metode: "bm25", query: "", data: null, relevan: new Set(), tidak: new Set(), st: null, evalMuat: false };

  async function api(url, body) {
    let r;
    try {
      r = await fetch(url, body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    } catch { throw new Error("Server tidak menjawab. Pastikan python app.py masih berjalan."); }
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(j.error || `Permintaan gagal (${r.status})`);
    return j;
  }

  /* ---------- Highlight ---------- */
  function sorot(teks, utama, tambahan) {
    const cocok = (w, arr) => arr.some((t) => (t.length >= 3 ? w.startsWith(t) : w === t));
    const u = [...utama].filter(Boolean), t = [...tambahan].filter(Boolean);
    let out = "", pos = 0;
    for (const m of String(teks ?? "").matchAll(/[\p{L}\p{N}]+/gu)) {
      out += esc(teks.slice(pos, m.index));
      const w = m[0].toLowerCase();
      out += cocok(w, u) ? `<mark>${esc(m[0])}</mark>` : cocok(w, t) ? `<mark class="s">${esc(m[0])}</mark>` : esc(m[0]);
      pos = m.index + m[0].length;
    }
    return out + esc(String(teks ?? "").slice(pos));
  }
  function setSorot(d, extraBaru = []) {
    const raw = (d.query || "").toLowerCase().split(/\s+/);
    const utama = new Set([...(d.original_terms || []), ...raw]);
    const tambahan = new Set([...Object.keys(d.synonym_origin || {}), ...extraBaru]);
    return { utama, tambahan };
  }
  const urlAman = (u) => (/^https?:\/\//i.test(u || "") ? u : "#");

  /* ---------- Status ---------- */
  async function muatStatus() {
    try {
      const s = await api("/api/status");
      state.st = s;
      const p = $("#lab-backend");
      if (s.active_backend === "elasticsearch") {
        p.className = "lab-pill es"; p.textContent = `Backend: Elasticsearch ${s.es_version || ""}`.trim();
        p.title = "Skor dihitung oleh Lucene di Elasticsearch.";
      } else {
        p.className = "lab-pill py"; p.textContent = "Backend: Python (Elasticsearch mati)";
        p.title = "Elasticsearch tidak aktif, jadi skor dihitung mesin Python bawaan dan bisa sedikit berbeda dari Lucene. Nyalakan Elasticsearch untuk demo.";
      }
      $("#lab-kategori").innerHTML = '<option value="">Semua kategori</option>' +
        (s.categories || []).map((k) => `<option value="${esc(k.name)}">${esc(k.name)} (${k.count})</option>`).join("");
      $("#lab-contoh").innerHTML = (s.example_queries || []).slice(0, 8).map((q) => `<li><button type="button">${esc(q)}</button></li>`).join("");
      ketMetode();
    } catch (e) {
      const p = $("#lab-backend"); p.className = "lab-pill"; p.textContent = "Tidak terhubung"; p.title = e.message;
      $("#lab-banner").innerHTML = `<div class="lab-banner err"><h2>Tidak terhubung</h2><p>${esc(e.message)}</p></div>`;
    }
  }

  function ketMetode() {
    const d = (state.st && state.st.defaults) || { k1: 1.2, b: 0.75, mu: 100, w_sin: 0.5 };
    $("#lab-ket").innerHTML = {
      bm25: `Model probabilistik, <code>k1 = ${d.k1}</code>, <code>b = ${d.b}</code>. Teks melewati preprocessing custom.`,
      lmd: `Language model smoothing Dirichlet, <code>μ = ${d.mu}</code>. Teks melewati preprocessing custom.`,
      baseline: "BM25 pada teks mentah dengan StandardAnalyzer (tanpa stemming dan stopword), pembanding efek preprocessing.",
      compare: "Query yang sama dijalankan ke BM25, LM Dirichlet, dan Baseline, lalu hasilnya ditampilkan berdampingan.",
    }[state.metode];
    const eks = $("#lab-ekspansi");
    eks.disabled = state.metode === "baseline";
    if (eks.disabled) eks.checked = false;
  }

  /* ---------- Pencarian ---------- */
  async function cari(q, { simpan = true } = {}) {
    q = (q || "").trim();
    if (!q) { $("#lab-q").focus(); return; }
    $("#lab-q").value = q;
    const body = { query: q, config: state.metode === "compare" ? "bm25" : state.metode, compare: state.metode === "compare",
                   k: Number($("#lab-k").value), use_expansion: $("#lab-ekspansi").checked, category: $("#lab-kategori").value || null };
    try {
      const d = await api("/api/search", body);
      state.query = q; state.data = d; state.relevan.clear(); state.tidak.clear();
      $("#lab-banner").innerHTML = "";
      d.mode === "compare" ? renderCompare(d) : renderSingle(d);
      perbaruiRbar();
      if (simpan) simpanRiwayat(q);
    } catch (e) {
      $("#lab-prep").innerHTML = ""; $("#lab-hasil").innerHTML = "";
      $("#lab-banner").innerHTML = `<div class="lab-banner err"><h2>Pencarian gagal</h2><p>${esc(e.message)}</p></div>`;
    }
  }

  function chipsTerm(d) {
    const asal = d.synonym_origin || {};
    const asli = (d.original_terms || []).map((t) => `<span class="lab-chip">${esc(t)}</span>`).join("");
    const syn = Object.keys(asal).map((s) => `<span class="lab-chip syn" title="sinonim dari ${esc(asal[s])}">${esc(s)}<small>dari ${esc(asal[s])}, bobot ${fmt((d.weights || {})[s] ?? 0.5, 1)}</small></span>`).join("");
    return asli + syn || '<span class="lab-kecil">Tidak ada term tersisa (semua kata terbuang sebagai stopword).</span>';
  }

  function barisUbah(p) {
    if (!p) return "";
    const slang = (p.slang_changes || []).filter((c) => c.from !== c.to).map((c) => `<s>${esc(c.from)}</s> ${esc(c.to)}`).join(", ");
    const sw = (p.removed_stopwords || []).map(esc).join(", ");
    return (slang ? `<div><span class="k">Normalisasi slang</span><span class="lab-ubah">${slang}</span></div>` : "") +
           (sw ? `<div><span class="k">Stopword dibuang</span><span class="lab-ubah">${sw}</span></div>` : "");
  }

  function renderPrep(d, ringkasHasil) {
    const base = d.config === "baseline";
    $("#lab-prep").innerHTML = `<div class="lab-prep">
      <div><span class="k">Query asli</span><span>${esc(d.query)}</span></div>
      ${base ? "" : `<div><span class="k">Setelah preprocessing</span><span class="lab-mono">${esc((d.preprocessing || {}).final_text || "")}</span></div>`}
      ${base ? "" : barisUbah(d.preprocessing)}
      <div><span class="k">${base ? "Term (StandardAnalyzer)" : "Term untuk pencarian"}</span><span class="lab-chips">${chipsTerm(d)}</span></div>
      <div><span class="k">Hasil</span><span>${ringkasHasil}</span></div></div>`;
  }

  function kartu(h, ctx, { nilai = true, delta = null } = {}) {
    const r = state.relevan.has(h.id), n = state.tidak.has(h.id);
    const harga = h.harga && h.harga.current ? `<span class="lab-harga">${esc(h.harga.current)}</span>` : "";
    const kutip = h.best_review && h.best_review.komentar ? `<p class="lab-kutip">${sorot(h.best_review.komentar, ctx.utama, ctx.tambahan)}</p>` : "";
    return `<article class="lab-kartu" data-id="${esc(h.id)}">
      <div class="lab-rank">${h.rank}</div>
      <div>
        <div class="lab-atas"><span class="lab-tag">${esc(h.kategori)}</span>${harga}${delta || ""}${h.is_new_from_expansion || (ctx.baru && ctx.baru.has(h.id)) ? '<span class="lab-baruekspansi">baru dari sinonim</span>' : ""}</div>
        <h3><a href="${esc(urlAman(h.url))}" target="_blank" rel="noopener noreferrer">${sorot(h.judul, ctx.utama, ctx.tambahan)}</a></h3>
        ${kutip}
        <div class="lab-meta"><span class="lab-mt">${esc(h.id)}</span><span>${h.jumlah_ulasan} ulasan</span>
          <span class="lab-chips">${(h.matched_terms || []).map((t) => `<span class="lab-mt">${esc(t)}</span>`).join("")}</span>
          <a href="${esc(urlAman(h.url))}" target="_blank" rel="noopener noreferrer">Buka sumber</a></div>
      </div>
      <div class="lab-sisi">
        <div><div class="lab-skor">${fmt(h.skor)}<small>skor</small></div><div class="lab-bar"><i style="width:${Math.max(3, (h.skor / ctx.maks) * 100).toFixed(1)}%"></i></div></div>
        ${nilai ? `<div class="lab-nilai"><button type="button" data-n="r" aria-pressed="${r}">Relevan</button><button type="button" data-n="n" aria-pressed="${n}">Tidak relevan</button></div>` : ""}
      </div></article>`;
  }

  function renderSingle(d) {
    const ctx = { ...setSorot(d), maks: Math.max(...d.hits.map((h) => h.skor), 1e-9), baru: new Set(d.new_from_expansion || []) };
    const baru = (d.new_from_expansion || []).length;
    renderPrep(d, `${d.total_hits} dokumen cocok, menampilkan ${d.hits.length} teratas dengan ${esc(NAMA[d.config])}. ${baru ? `${baru} dokumen masuk hanya karena sinonim.` : ""}`);
    $("#lab-hasil").innerHTML = d.hits.length
      ? d.hits.map((h) => kartu(h, ctx, { nilai: d.config !== "baseline" })).join("")
      : '<div class="lab-kosong">Tidak ada dokumen yang cocok. Coba kata lain, aktifkan sinonim, atau ganti kategori.</div>';
  }

  function mini(h, ctx, cls = "", extra = "") {
    return `<div class="lab-mini ${cls}"><span class="no">${h.rank}</span>
      <div><a href="${esc(urlAman(h.url))}" target="_blank" rel="noopener noreferrer">${sorot(h.judul, ctx.utama, ctx.tambahan)}</a>
        <div class="lab-atas"><span class="lab-tag">${esc(h.kategori)}</span><span class="lab-mt">${esc(h.id)}</span>${extra}</div></div>
      <span class="sk">${fmt(h.skor)}</span></div>`;
  }

  function renderCompare(d) {
    const m = d.models, ids = {};
    MODEL3.forEach((k) => (ids[k] = new Set(m[k].hits.map((h) => h.id))));
    const hitung = (id) => MODEL3.filter((k) => ids[k].has(id)).length;
    const o = d.overlap || {};
    $("#lab-prep").innerHTML = ""; // pakai prep BM25 sebagai ringkasan
    renderPrep({ ...m.bm25, config: "bm25" }, `Dibandingkan 3 model. Irisan top-${d.k}: BM25 dan LM Dirichlet ${o.bm25_lmd}, BM25 dan Baseline ${o.bm25_baseline}, LM Dirichlet dan Baseline ${o.lmd_baseline}, ketiganya ${o.all_three}.`);
    $("#lab-hasil").innerHTML = `<p class="lab-legend"><span><i></i>muncul di ketiga model</span><span><i class="d"></i>hanya di model ini</span></p>
      <div class="lab-kolom k3">${MODEL3.map((k) => {
        const x = m[k], ctx = setSorot(x);
        return `<section class="lab-kol"><h2>${esc(NAMA[k])}</h2><p>${x.total_hits} dokumen cocok</p>
          ${x.hits.map((h) => { const n = hitung(h.id); return mini(h, ctx, n === 3 ? "semua" : n === 1 ? "sendiri" : ""); }).join("") || '<div class="lab-kosong">Tidak ada hasil.</div>'}</section>`;
      }).join("")}</div>`;
  }

  /* ---------- Relevance feedback (Rocchio) ---------- */
  $("#lab-hasil").addEventListener("click", (e) => {
    const b = e.target.closest("button[data-n]"); if (!b) return;
    const li = b.closest(".lab-kartu"), id = li.dataset.id;
    const [dari, ke] = b.dataset.n === "r" ? [state.relevan, state.tidak] : [state.tidak, state.relevan];
    if (dari.has(id)) dari.delete(id); else { dari.add(id); ke.delete(id); }
    li.querySelector('[data-n="r"]').setAttribute("aria-pressed", state.relevan.has(id));
    li.querySelector('[data-n="n"]').setAttribute("aria-pressed", state.tidak.has(id));
    perbaruiRbar();
  });

  function perbaruiRbar() {
    const a = state.relevan.size, b = state.tidak.size;
    $("#lab-rbar").classList.toggle("hidden", !(a + b) || !["bm25", "lmd"].includes(state.metode));
    $("#lab-rhitung").textContent = `${a} relevan, ${b} tidak relevan`;
  }

  function tampilRocchio(d, ctxCfg) {
    state.data = null;
    const p = d.param, a = d.avg_rank || {};
    const awalRank = Object.fromEntries((d.awal || []).map((h) => [h.id, h.rank]));
    const baru = new Set(d.baru_di_top_k || []);
    const tw = d.term_weights || [];
    const tambahan = tw.filter((t) => String(t.status).toLowerCase() !== "asli").map((t) => t.term);
    const ctx = { ...setSorot({ query: d.query, original_terms: tw.filter((t) => !tambahan.includes(t.term)).map((t) => t.term) }, tambahan) };
    const rata = (x, y) => (x == null ? "-" : `${fmt(x, 2)} menjadi ${fmt(y, 2)}`);
    $("#lab-prep").innerHTML = "";
    $("#lab-banner").innerHTML = `<div class="lab-banner"><h2>Hasil setelah relevance feedback (${esc(NAMA[d.config] || d.config)})</h2>
      <p>Query: <b>${esc(d.query)}</b>. α = ${fmt(p.alpha, 2)}, β = ${fmt(p.beta, 2)}, γ = ${fmt(p.gamma, 2)}, ${p.n_expansi} term baru. Term hitam adalah tambahan dari dokumen yang dinilai.</p>
      <div class="lab-chips">${tw.map((t) => `<span class="lab-chip ${String(t.status).toLowerCase() === "asli" ? "" : "baru"}" title="bobot q0 ${fmt(t.bobot_q0, 3)}">${esc(t.term)}<small>${fmt(t.bobot_qm, 3)}</small></span>`).join("")}</div>
      <p>Rata-rata peringkat dokumen relevan: ${rata(a.relevan_awal, a.relevan_akhir)}. Dokumen tidak relevan: ${rata(a.tidak_relevan_awal, a.tidak_relevan_akhir)}.</p>
      <button type="button" class="lab-btn ghost" id="lab-kembali">Kembali ke pencarian biasa</button></div>`;
    $("#lab-kembali").onclick = () => cari(d.query, { simpan: false });
    const kolom = (judul, ket, daftar, akhir) => `<section class="lab-kol"><h2>${judul}</h2><p>${ket}</p>${daftar.map((h) => {
      let extra = h.feedback === "relevant" ? '<span class="lab-delta naik">dinilai relevan</span>' : h.feedback === "irrelevant" || h.feedback === "not_relevant" ? '<span class="lab-delta turun">dinilai tidak relevan</span>' : "";
      if (akhir) {
        const r0 = awalRank[h.id];
        extra += baru.has(h.id) || r0 == null ? '<span class="lab-delta baru">baru di top-k</span>'
          : r0 > h.rank ? `<span class="lab-delta naik">naik ${r0 - h.rank}</span>` : r0 < h.rank ? `<span class="lab-delta turun">turun ${h.rank - r0}</span>` : '<span class="lab-delta tetap">tetap</span>';
      }
      return mini(h, ctx, "", extra);
    }).join("")}</section>`;
    $("#lab-hasil").innerHTML = `<div class="lab-kolom k2">${kolom("Sebelum feedback", "Query asli", d.awal || [], false)}${kolom("Sesudah feedback", "Query hasil Rocchio", d.akhir || [], true)}</div>`;
    $("#lab-banner").scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "start" });
  }

  async function jalankanRocchio(payload) {
    try { tampilRocchio(await api("/api/rocchio", payload)); }
    catch (e) { $("#lab-banner").innerHTML = `<div class="lab-banner err"><h2>Relevance feedback gagal</h2><p>${esc(e.message)}</p></div>`; }
  }
  $("#lab-rjalan").onclick = () => jalankanRocchio({
    query: state.query, config: state.metode === "lmd" ? "lmd" : "bm25", k: Number($("#lab-k").value),
    relevan: [...state.relevan], tidak_relevan: [...state.tidak],
    alpha: Number($("#lab-alpha").value), beta: Number($("#lab-beta").value), gamma: Number($("#lab-gamma").value), n_expansi: Number($("#lab-nexp").value) });
  $("#lab-rreset").onclick = () => {
    state.relevan.clear(); state.tidak.clear(); perbaruiRbar();
    document.querySelectorAll(".lab-nilai button").forEach((b) => b.setAttribute("aria-pressed", "false"));
  };
  $("#lab-demo-rocchio").onclick = () => {
    const dm = state.st && state.st.rocchio_demo; if (!dm) return;
    $("#lab-q").value = dm.query; state.query = dm.query;
    jalankanRocchio({ ...dm, config: "bm25", k: Number($("#lab-k").value) });
  };

  /* ---------- Riwayat ---------- */
  const KUNCI = "lab-riwayat-pencarian";
  const bacaR = () => { try { return JSON.parse(localStorage.getItem(KUNCI)) || []; } catch { return []; } };
  function simpanRiwayat(q) {
    const it = { q, metode: state.metode, ekspansi: $("#lab-ekspansi").checked, kategori: $("#lab-kategori").value };
    const d = [it, ...bacaR().filter((r) => !(r.q === q && r.metode === it.metode && r.ekspansi === it.ekspansi))].slice(0, 12);
    try { localStorage.setItem(KUNCI, JSON.stringify(d)); } catch { /* abaikan */ }
    renderRiwayat();
  }
  function renderRiwayat() {
    const d = bacaR();
    $("#lab-hapus").hidden = !d.length;
    $("#lab-riwayat").innerHTML = d.length
      ? d.map((r, i) => `<li><button type="button" data-i="${i}">${esc(r.q)}<small>${esc(NAMA[r.metode] || r.metode)}${r.ekspansi ? ", dengan sinonim" : ""}</small></button></li>`).join("")
      : '<li class="lab-kecil">Belum ada.</li>';
  }
  $("#lab-riwayat").addEventListener("click", (e) => {
    const b = e.target.closest("button[data-i]"); if (!b) return;
    const r = bacaR()[Number(b.dataset.i)]; if (!r) return;
    setMetode(r.metode); $("#lab-ekspansi").checked = !!r.ekspansi && r.metode !== "baseline";
    if ([...$("#lab-kategori").options].some((o) => o.value === r.kategori)) $("#lab-kategori").value = r.kategori;
    cari(r.q, { simpan: false });
  });
  $("#lab-hapus").onclick = () => { try { localStorage.removeItem(KUNCI); } catch { /* abaikan */ } renderRiwayat(); };

  /* ---------- Kontrol ---------- */
  function setMetode(m) { state.metode = m; document.querySelector(`input[name=metode][value=${m}]`).checked = true; ketMetode(); }
  $("#lab-form").addEventListener("submit", (e) => { e.preventDefault(); cari($("#lab-q").value); });
  document.querySelectorAll("input[name=metode]").forEach((r) => r.addEventListener("change", () => {
    state.metode = r.value; ketMetode(); if (state.query) cari(state.query, { simpan: false }); else perbaruiRbar();
  }));
  ["#lab-ekspansi", "#lab-kategori", "#lab-k"].forEach((s) => $(s).addEventListener("change", () => { if (state.query) cari(state.query, { simpan: false }); }));
  $("#lab-contoh").addEventListener("click", (e) => { const b = e.target.closest("button"); if (b) cari(b.textContent); });

  /* ---------- Tab & evaluasi ---------- */
  function bukaTab(n) {
    $("#pane-cari").classList.toggle("hidden", n !== "cari"); $("#pane-eval").classList.toggle("hidden", n !== "eval");
    $("#tab-cari").setAttribute("aria-selected", n === "cari"); $("#tab-eval").setAttribute("aria-selected", n === "eval");
    if (n === "eval" && !state.evalMuat) muatEval();
  }
  $("#tab-cari").onclick = () => bukaTab("cari");
  $("#tab-eval").onclick = () => bukaTab("eval");

  const WARNA = ["#00aa5b", "#f59e0b", "#6b7280", "#3b82f6", "#ef4444"];
  const METRIK = ["P@10", "Recall@10", "F1@10", "MAP"];

  async function muatEval() {
    const box = $("#lab-eval");
    try {
      const e = await api("/api/evaluation");
      if (!e.summary || !e.summary.length) { box.innerHTML = '<div class="lab-banner"><p>Hasil evaluasi belum ada. Letakkan evaluasi_ringkasan.csv, evaluasi_per_query.csv, dan qrels.csv di folder aplikasi.</p></div>'; return; }
      state.evalMuat = true;
      const kfg = e.summary.map((r) => r.konfigurasi);
      box.innerHTML = `<div class="lab-evgrid">
        <div class="lab-grafik"><div class="lab-lg">${kfg.map((k, i) => `<span><i style="background:${WARNA[i % 5]}"></i>${esc(k)}</span>`).join("")}</div>${grafik(e.summary)}</div>
        <div><div class="lab-th"><h2>Rata-rata seluruh query (hasil notebook bagian E)</h2></div><div class="lab-tabel">${tabelRingkas(e.summary)}</div></div>
        <div id="lab-live"><div class="lab-th"><h2>Hitung ulang di backend aktif</h2><button type="button" class="lab-btn ghost" id="lab-hitung">Hitung ulang</button></div>
          <p class="lab-catatan">Menjalankan semua query uji dan qrels yang sama ke backend yang sedang aktif (${esc((state.st || {}).active_backend || "?")}).</p><div id="lab-live-isi"></div></div>
        ${e.per_query ? `<div><div class="lab-th"><h2>Per query</h2><label class="lab-fld">Metrik
          <select id="lab-pm"><option value="AP">AP (average precision)</option><option>P@10</option><option>Recall@10</option><option>F1@10</option></select></label></div>
          <div class="lab-tabel" id="lab-pq"></div></div>` : ""}</div>`;
      if (e.per_query) { const g = () => ($("#lab-pq").innerHTML = tabelPQ(e.per_query, kfg, $("#lab-pm").value)); $("#lab-pm").onchange = g; g(); }
      $("#lab-hitung").onclick = hitungLive;
    } catch (err) { box.innerHTML = `<div class="lab-banner err"><p>${esc(err.message)}</p></div>`; }
  }

  async function hitungLive() {
    const tgt = $("#lab-live-isi"); tgt.innerHTML = '<p class="lab-kecil">Menghitung…</p>';
    try {
      const r = await api("/api/evaluation/live", {});
      const es = state.st && state.st.active_backend === "elasticsearch";
      tgt.innerHTML = `<div class="lab-tabel">${tabelRingkas(r.summary)}</div>` +
        (es ? "" : '<p class="lab-catatan">Backend Python: angkanya bisa sedikit berbeda dari tabel notebook (Elasticsearch/Lucene), antara lain karena Lucene membulatkan panjang dokumen. Nyalakan Elasticsearch untuk angka yang sama dengan notebook.</p>');
    } catch (err) { tgt.innerHTML = `<div class="lab-banner err"><p>${esc(err.message)}</p></div>`; }
  }

  function grafik(rows) {
    const W = 760, H = 320, ml = 44, mr = 12, mt = 22, mb = 40, ph = H - mt - mb, gw = (W - ml - mr) / METRIK.length;
    const n = rows.length, bw = Math.min(46, (gw * 0.8) / n);
    let s = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Grafik batang ${METRIK.join(", ")} per konfigurasi">`;
    for (let v = 0; v <= 1.0001; v += 0.25) {
      const y = mt + ph * (1 - v);
      s += `<line x1="${ml}" x2="${W - mr}" y1="${y}" y2="${y}" stroke="#e5e7eb"/><text x="${ml - 8}" y="${y + 4}" font-size="12" text-anchor="end" style="fill:#6b7280">${fmt(v, 2)}</text>`;
    }
    METRIK.forEach((m, gi) => {
      const x0 = ml + gi * gw + (gw - bw * n - 4 * (n - 1)) / 2;
      rows.forEach((r, i) => {
        const v = Number(r[m]) || 0, h = ph * v, x = x0 + i * (bw + 4);
        s += `<rect x="${x}" y="${mt + ph - h}" width="${bw}" height="${h}" rx="3" fill="${WARNA[i % 5]}"><title>${esc(r.konfigurasi)}, ${m}: ${fmt(v, 4)}</title></rect><text x="${x + bw / 2}" y="${mt + ph - h - 6}" font-size="12" font-weight="600" text-anchor="middle">${fmt(v, 2)}</text>`;
      });
      s += `<text x="${ml + gi * gw + gw / 2}" y="${H - 14}" font-size="14" font-weight="600" text-anchor="middle">${m}</text>`;
    });
    return s + "</svg>";
  }
  function tabelRingkas(rows) {
    const best = Object.fromEntries(METRIK.map((m) => [m, Math.max(...rows.map((r) => Number(r[m]) || 0))]));
    return `<table><thead><tr><th>Konfigurasi</th>${METRIK.map((m) => `<th class="n">${m}</th>`).join("")}</tr></thead><tbody>${rows.map((r) =>
      `<tr><td>${esc(r.konfigurasi)}</td>${METRIK.map((m) => `<td class="n ${Number(r[m]) === best[m] ? "best" : ""}">${fmt(r[m], 4)}</td>`).join("")}</tr>`).join("")}</tbody></table>`;
  }
  function tabelPQ(rows, kfg, metrik) {
    const per = new Map();
    rows.forEach((r) => { if (!per.has(r.qid)) per.set(r.qid, { qid: r.qid, query: r.query, R: r.R, v: {} }); per.get(r.qid).v[r.konfigurasi] = Number(r[metrik]); });
    return `<table><thead><tr><th>ID</th><th>Query</th><th class="n">R</th>${kfg.map((k) => `<th class="n">${esc(k)}</th>`).join("")}</tr></thead><tbody>${[...per.values()].map((q) => {
      const mx = Math.max(...kfg.map((k) => q.v[k] ?? 0));
      return `<tr><td class="lab-mono">${esc(q.qid)}</td><td>${esc(q.query)}</td><td class="n">${q.R}</td>${kfg.map((k) => `<td class="n ${q.v[k] === mx ? "best" : ""}">${fmt(q.v[k] ?? 0, 3)}</td>`).join("")}</tr>`;
    }).join("")}</tbody></table>`;
  }

  renderRiwayat();
  muatStatus();
})();
