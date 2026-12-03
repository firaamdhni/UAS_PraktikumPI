(() => {
  "use strict";

  const PAGE_SIZE = 24;

  const state = {
    query: "",
    category: "ALL",
    sort: "relevance",
    offset: 0,
    items: [],
    total: 0,
    hasMore: false,
    highlightTerms: [],
  };

  const SUGGESTIONS = [
    "tas ransel tahan air",
    "sepatu yang nyaman dipakai",
    "pembersih wajah untuk kulit berjerawat",
    "serum mencerahkan kulit",
    "jaket wanita bahannya tebal",
    "pelembab untuk kulit kering",
    "rok plisket",
    "topi baseball pria",
  ];

  const $ = (sel) => document.querySelector(sel);

  function escapeHtml(str) {
    if (str === null || str === undefined) return "";
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function escapeRegex(str) {
    return str.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  }

  function highlightText(text, terms) {
    const safe = escapeHtml(text);
    if (!terms || !terms.length) return safe;
    const unique = [...new Set(terms.filter((t) => t && t.length >= 2))].sort(
      (a, b) => b.length - a.length
    );
    if (!unique.length) return safe;
    const pattern = new RegExp(`(${unique.map(escapeRegex).join("|")})`, "gi");
    return safe.replace(pattern, '<mark class="hl">$1</mark>');
  }

  async function apiFetch(url, options = {}) {
    const resp = await fetch(url, {
      headers: { "Content-Type": "application/json", ...(options.headers || {}) },
      ...options,
    });
    const data = await resp.json();
    if (!resp.ok) {
      throw new Error(data.error || `HTTP ${resp.status}`);
    }
    return data;
  }

  function categoryVisual(category) {
    const cat = (category || "").toLowerCase();
    if (cat.includes("tas")) {
      return {
        tone: "tone-bag",
        svg: `<svg width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M6 7h12l1 13H5L6 7z"></path><path d="M9 7V5a3 3 0 0 1 6 0v2"></path></svg>`,
      };
    }
    if (cat.includes("sepatu")) {
      return {
        tone: "tone-shoe",
        svg: `<svg width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M4 16v2a2 2 0 0 0 2 2h13a2 2 0 0 0 2-2v-1c0-1.5-1.5-2.5-3.5-2.8L13 13l-2-5H7l-1 4-2 4z"></path></svg>`,
      };
    }
    if (
      cat.includes("skincare") ||
      cat.includes("serum") ||
      cat.includes("pelembab") ||
      cat.includes("pembersih")
    ) {
      return {
        tone: "tone-care",
        svg: `<svg width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><rect x="8" y="7" width="8" height="14" rx="2"></rect><path d="M10 7V4h4v3"></path><line x1="12" y1="2" x2="12" y2="4"></line></svg>`,
      };
    }
    return {
      tone: "tone-wear",
      svg: `<svg width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M20.38 3.46L16 2a4 4 0 0 1-8 0L3.62 3.46a2 2 0 0 0-1.34 2.23l.58 3.47a1 1 0 0 0 .99.84H6v10c0 1.1.9 2 2 2h8a2 2 0 0 0 2-2V10h2.15a1 1 0 0 0 .99-.84l.58-3.47a2 2 0 0 0-1.34-2.23z"></path></svg>`,
    };
  }

  function renderSuggestions() {
    const box = $("#suggestion-chips");
    box.innerHTML = `<span class="sug-label">Populer:</span>`;
    SUGGESTIONS.forEach((q) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "sug-chip";
      btn.textContent = q;
      btn.addEventListener("click", () => {
        $("#search-input").value = q;
        syncClearButton();
        runSearch(true);
      });
      box.appendChild(btn);
    });
  }

  function renderCategories(categories) {
    const strip = $("#category-pills");
    const allBtn = `<button type="button" class="cat-pill ${state.category === "ALL" ? "active" : ""}" data-cat="ALL">Semua Produk</button>`;
    const catBtns = categories
      .map(
        (c) =>
          `<button type="button" class="cat-pill ${state.category === c.name ? "active" : ""}" data-cat="${escapeHtml(c.name)}">${escapeHtml(c.name)}</button>`
      )
      .join("");
    strip.innerHTML = allBtn + catBtns;
  }

  function syncClearButton() {
    const hasVal = $("#search-input").value.trim().length > 0;
    $("#btn-clear").classList.toggle("hidden", !hasVal);
  }

  async function runSearch(reset = true) {
    state.query = $("#search-input").value.trim();
    state.sort = $("#sort-select").value;
    if (reset) {
      state.offset = 0;
      state.items = [];
    }

    const grid = $("#product-grid");
    if (reset) {
      grid.innerHTML = `<div class="empty-box">Mencari produk...</div>`;
    }

    try {
      const res = await apiFetch("/api/storefront", {
        method: "POST",
        body: JSON.stringify({
          query: state.query,
          category: state.category,
          sort: state.sort,
          limit: PAGE_SIZE,
          offset: state.offset,
        }),
      });

      state.total = res.total;
      state.hasMore = res.has_more;
      state.highlightTerms = res.highlight_terms || [];
      state.items = reset ? res.items : [...state.items, ...res.items];

      renderSummary();
      renderProductGrid();
    } catch (err) {
      grid.innerHTML = `<div class="empty-box"><h3>Gagal memuat produk</h3><p>${escapeHtml(err.message)}</p></div>`;
    }
  }

  function renderSummary() {
    const el = $("#result-summary");
    if (state.query) {
      el.innerHTML = `Ditemukan <strong>${state.total}</strong> produk untuk "<strong>${escapeHtml(state.query)}</strong>"`;
    } else if (state.category !== "ALL") {
      el.innerHTML = `Menampilkan <strong>${state.total}</strong> produk di kategori <strong>${escapeHtml(state.category)}</strong>`;
    } else {
      el.innerHTML = `Menampilkan <strong>${state.items.length}</strong> dari <strong>${state.total}</strong> produk`;
    }
  }

  function renderProductGrid() {
    const grid = $("#product-grid");
    const loadWrap = $("#load-more-wrap");

    if (!state.items.length) {
      loadWrap.classList.add("hidden");
      grid.innerHTML = `
        <div class="empty-box">
          <h3>Produk tidak ditemukan</h3>
          <p>Coba kata kunci lain atau pilih kategori "Semua Produk".</p>
        </div>`;
      return;
    }

    const rawWords = state.query ? state.query.split(/\s+/).filter((w) => w.length >= 2) : [];
    const hlTerms = [...new Set([...state.highlightTerms, ...rawWords])];

    grid.innerHTML = state.items
      .map((item) => {
        const vis = categoryVisual(item.kategori);
        const discBadge = item.harga.discount
          ? `<span class="card-disc-badge">${escapeHtml(item.harga.discount)}</span>`
          : "";
        const origPrice = item.harga.original
          ? `<span class="price-orig">${escapeHtml(item.harga.original)}</span>`
          : "";
        const reviewSnippet = item.best_review && item.best_review.komentar
          ? `<div class="card-quote">"${highlightText(item.best_review.komentar, hlTerms)}"</div>`
          : "";

        return `
        <article class="product-card" data-doc-id="${escapeHtml(item.id)}" tabindex="0">
          <div class="card-visual ${vis.tone}">
            ${vis.svg}
            <span class="card-cat-tag">${escapeHtml(item.kategori)}</span>
            ${discBadge}
          </div>
          <div class="card-body">
            <h3 class="card-title" title="${escapeHtml(item.judul)}">
              ${highlightText(item.judul, hlTerms)}
            </h3>
            <div class="card-price-block">
              <span class="price-now">${escapeHtml(item.harga.current)}</span>
              ${origPrice}
            </div>
            ${reviewSnippet}
            <div class="card-footer">
              <span>💬 ${item.jumlah_ulasan} ulasan</span>
              <span class="card-link-hint">Lihat ulasan &rsaquo;</span>
            </div>
          </div>
        </article>`;
      })
      .join("");

    loadWrap.classList.toggle("hidden", !state.hasMore);
  }

  async function openProductModal(docId) {
    const modal = $("#product-modal");
    const content = $("#modal-content");
    content.innerHTML = `<p>Memuat informasi produk...</p>`;
    modal.classList.remove("hidden");

    try {
      const doc = await apiFetch(`/api/document/${encodeURIComponent(docId)}`);
      const origHtml = doc.harga.original
        ? `<span class="price-orig">${escapeHtml(doc.harga.original)}</span>`
        : "";
      const discHtml = doc.harga.discount
        ? `<span class="modal-disc">Hemat ${escapeHtml(doc.harga.discount.replace("-", ""))}</span>`
        : "";

      const reviewsHtml = doc.ulasan
        .map((u) => {
          const varian = u.varian && u.varian !== "-" ? ` · ${escapeHtml(u.varian)}` : "";
          return `
          <div class="review-card">
            <div class="review-head">
              <span><strong>${escapeHtml(u.penulis || "Pembeli")}</strong>${varian}</span>
              <span>${escapeHtml(u.tanggal || "")}</span>
            </div>
            <p class="review-text">${escapeHtml(u.komentar || "")}</p>
          </div>`;
        })
        .join("");

      content.innerHTML = `
        <span class="modal-cat">${escapeHtml(doc.kategori)}</span>
        <h2 class="modal-title">${escapeHtml(doc.nama_produk)}</h2>
        <div class="modal-price-row">
          <span class="modal-price-now">${escapeHtml(doc.harga.current)}</span>
          ${origHtml}
          ${discHtml}
        </div>
        <a href="${escapeHtml(doc.url)}" target="_blank" rel="noopener noreferrer" class="modal-cta">
          Lihat Produk di Lazada &#8599;
        </a>
        <h3 class="reviews-heading">Ulasan Pembeli (${doc.jumlah_ulasan})</h3>
        <div class="review-list">${reviewsHtml}</div>`;
    } catch (err) {
      content.innerHTML = `<p>Gagal memuat detail produk: ${escapeHtml(err.message)}</p>`;
    }
  }

  function closeModal() {
    $("#product-modal").classList.add("hidden");
  }

  function bindEvents() {
    $("#search-form").addEventListener("submit", (e) => {
      e.preventDefault();
      runSearch(true);
    });

    $("#search-input").addEventListener("input", syncClearButton);

    $("#btn-clear").addEventListener("click", () => {
      $("#search-input").value = "";
      syncClearButton();
      runSearch(true);
      $("#search-input").focus();
    });

    $("#brand-home").addEventListener("click", (e) => {
      e.preventDefault();
      $("#search-input").value = "";
      state.category = "ALL";
      $("#sort-select").value = "relevance";
      syncClearButton();
      document.querySelectorAll(".cat-pill").forEach((b) => {
        b.classList.toggle("active", b.dataset.cat === "ALL");
      });
      runSearch(true);
    });

    $("#category-pills").addEventListener("click", (e) => {
      const btn = e.target.closest(".cat-pill");
      if (!btn) return;
      state.category = btn.dataset.cat;
      document.querySelectorAll(".cat-pill").forEach((b) => {
        b.classList.toggle("active", b === btn);
      });
      runSearch(true);
    });

    $("#sort-select").addEventListener("change", () => runSearch(true));

    $("#btn-load-more").addEventListener("click", () => {
      state.offset += PAGE_SIZE;
      runSearch(false);
    });

    $("#product-grid").addEventListener("click", (e) => {
      const card = e.target.closest(".product-card");
      if (card) openProductModal(card.dataset.docId);
    });

    $("#product-grid").addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        const card = e.target.closest(".product-card");
        if (card) {
          e.preventDefault();
          openProductModal(card.dataset.docId);
        }
      }
    });

    $("#modal-close").addEventListener("click", closeModal);
    $("#product-modal").addEventListener("click", (e) => {
      if (e.target.id === "product-modal") closeModal();
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") closeModal();
    });
  }

  async function init() {
    renderSuggestions();
    bindEvents();
    const st = await apiFetch("/api/status");
    renderCategories(st.categories || []);
    await runSearch(true);
  }

  init().catch((err) => {
    console.error(err);
    $("#product-grid").innerHTML = `<div class="empty-box"><h3>Gagal memuat katalog</h3><p>${escapeHtml(err.message)}</p></div>`;
  });
})();
