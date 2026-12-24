"use strict";

const state = {
  view: "library",
  papers: [],
  tags: [],
  activeTag: "",
  searchQuery: "",
  activePaperId: null,
  activePaperDetail: null,
  activeSimilar: [],
  selectedIds: new Set(),
  health: null,
  graphData: null,
  graphNodes: [],
  graphSelectedNodeId: null,
  graphThreshold: 0.06,
  matrixLens: "all",
  exportMarkdown: "",
};

const NODE_COLORS = ["#146c52", "#275d8c", "#744c8f", "#a6541e", "#366e4e", "#4d5b8c"];

function nodeColor(tag) {
  let hash = 0;
  const s = String(tag || "research");
  for (let i = 0; i < s.length; i += 1) {
    hash = (hash * 31 + s.charCodeAt(i)) % 997;
  }
  return NODE_COLORS[hash % NODE_COLORS.length];
}

function shortPaperName(title) {
  const clean = String(title || "").trim();
  if (clean.includes(":")) {
    const prefix = clean.split(":", 1)[0].trim();
    if (prefix.length >= 3 && prefix.length <= 36) return prefix;
  }
  return clean.length > 42 ? clean.slice(0, 40).trimEnd() + "..." : clean;
}

function pct(score) {
  return `${Math.round(Number(score || 0) * 100)}%`;
}

function el(tag, attrs = {}, children = []) {
  const node = document.createElement(tag);
  for (const [key, val] of Object.entries(attrs)) {
    if (key === "class") {
      node.className = val;
    } else if (key === "text") {
      node.textContent = val;
    } else if (key.startsWith("on") && typeof val === "function") {
      node.addEventListener(key.slice(2).toLowerCase(), val);
    } else if (val !== null && val !== undefined) {
      node.setAttribute(key, String(val));
    }
  }
  for (const child of Array.isArray(children) ? children : [children]) {
    if (child === null || child === undefined) continue;
    if (typeof child === "string") node.appendChild(document.createTextNode(child));
    else node.appendChild(child);
  }
  return node;
}

function showToast(message, isError = false) {
  const toast = document.getElementById("toast");
  toast.textContent = message;
  toast.classList.toggle("error", isError);
  toast.classList.remove("hidden");
  window.clearTimeout(showToast._timer);
  showToast._timer = window.setTimeout(() => toast.classList.add("hidden"), 3800);
}

async function apiJson(url, options = {}) {
  const resp = await fetch(url, options);
  const ct = resp.headers.get("content-type") || "";
  const data = ct.includes("application/json") ? await resp.json() : await resp.text();
  if (!resp.ok) {
    const detail = typeof data === "object" && data && data.detail ? data.detail : `Ошибка ${resp.status}`;
    throw new Error(detail);
  }
  return data;
}

function updateSelectionBadges() {
  const count = state.selectedIds.size;
  const badge = document.getElementById("selectedBadge");
  const clearBtn = document.getElementById("clearSelectionBtn");
  const matrixCount = document.getElementById("matrixSelectedCount");
  if (count > 0) {
    badge.textContent = String(count);
    badge.classList.remove("hidden");
    clearBtn.classList.remove("hidden");
  } else {
    badge.classList.add("hidden");
    clearBtn.classList.add("hidden");
  }
  if (matrixCount) matrixCount.textContent = String(count);
}

function setView(viewName, syncUrl = true) {
  const normalized = viewName === "home" ? "library" : viewName;
  const allowed = ["library", "paper", "matrix", "graph", "add"];
  const target = allowed.includes(normalized) ? normalized : "library";
  state.view = target;

  // Highlight "Статьи" in the rail both on catalog and while reading a paper.
  const navHighlight = target === "paper" ? "library" : target;
  for (const btn of document.querySelectorAll(".rail-tab")) {
    btn.classList.toggle("active", btn.dataset.view === navHighlight);
  }
  for (const sec of document.querySelectorAll(".view")) {
    sec.classList.toggle("active", sec.id === `view-${target}`);
  }
  if (syncUrl) {
    const url = new URL(window.location.href);
    url.searchParams.set("view", target);
    if (target === "paper" && state.activePaperId) {
      url.searchParams.set("paper", String(state.activePaperId));
    } else {
      url.searchParams.delete("paper");
    }
    window.history.replaceState({}, "", url.toString());
  }
  if (target === "matrix") renderMatrix();
  if (target === "graph") loadAndRenderGraph();
}

async function loadHealth() {
  state.health = await apiJson("/api/health");
  const cfg = state.health.config || {};
  document.getElementById("modeBadge").textContent = cfg.llm_configured ? `LLM: ${cfg.llm_model}` : "Офлайн";

  for (const [boxId, labelId] of [
    ["pdfUseLlm", "pdfLlmLabel"],
    ["textUseLlm", "textLlmLabel"],
  ]) {
    const box = document.getElementById(boxId);
    const lbl = document.getElementById(labelId);
    if (!cfg.llm_configured) {
      box.checked = false;
      box.disabled = true;
      lbl.textContent = "LLM API не задан в .env (работает офлайн-парсер)";
    } else {
      box.disabled = false;
      lbl.textContent = `Усилить разбор через LLM (${cfg.llm_model})`;
    }
  }
}

async function loadTags() {
  const data = await apiJson("/api/tags");
  state.tags = data.tags || [];
  renderTagSelects();
  renderTopicBar();
}

function renderTagSelects() {
  const sel = document.getElementById("matrixTagSelect");
  if (!sel) return;
  const prev = sel.value;
  sel.innerHTML = '<option value="">Все темы</option>';
  for (const item of state.tags) {
    sel.appendChild(el("option", { value: item.tag, text: `${item.tag} (${item.count})` }));
  }
  sel.value = prev;
}

function renderTopicBar() {
  const bar = document.getElementById("topicBar");
  bar.innerHTML = "";
  bar.appendChild(
    el("button", {
      type: "button",
      class: `topic-pill ${state.activeTag === "" ? "active" : ""}`,
      text: "Все темы",
      onClick: () => {
        state.activeTag = "";
        renderTopicBar();
        loadPapers();
      },
    })
  );
  for (const item of state.tags.slice(0, 7)) {
    bar.appendChild(
      el("button", {
        type: "button",
        class: `topic-pill ${state.activeTag === item.tag ? "active" : ""}`,
        text: `${item.tag} (${item.count})`,
        onClick: () => {
          state.activeTag = state.activeTag === item.tag ? "" : item.tag;
          renderTopicBar();
          loadPapers();
        },
      })
    );
  }
}

async function loadPapers() {
  const params = new URLSearchParams();
  if (state.searchQuery) params.set("q", state.searchQuery);
  if (state.activeTag) params.set("tag", state.activeTag);
  const qs = params.toString() ? `?${params.toString()}` : "";
  const data = await apiJson(`/api/papers${qs}`);
  state.papers = data.papers || [];
  document.getElementById("navPaperCount").textContent = String(state.papers.length);
  renderCatalog();
}

function renderCatalog() {
  const list = document.getElementById("paperCatalog");
  list.innerHTML = "";
  if (state.papers.length === 0) {
    list.appendChild(el("div", { class: "empty-state", text: "По этому фильтру статей не найдено." }));
    return;
  }

  for (const paper of state.papers) {
    const checkbox = el("input", {
      type: "checkbox",
      title: "Выбрать для экспорта",
      onClick: (ev) => {
        ev.stopPropagation();
        if (ev.target.checked) state.selectedIds.add(paper.id);
        else state.selectedIds.delete(paper.id);
        updateSelectionBadges();
      },
    });
    checkbox.checked = state.selectedIds.has(paper.id);

    const row = el(
      "div",
      {
        class: "catalog-row",
        onClick: () => openPaper(paper.id),
      },
      [
        checkbox,
        el("div", {}, [
          el("div", { class: "catalog-title", text: paper.title }),
          el("p", { class: "catalog-summary", text: paper.objective || paper.method || "" }),
          el(
            "div",
            { class: "catalog-tags" },
            (paper.tags || []).slice(0, 5).map((t) => el("span", { class: "tag-inline", text: t }))
          ),
        ]),
        el("div", { class: "catalog-meta" }, [
          el("div", { class: "catalog-year", text: String(paper.year || "n/a") }),
          el("div", { text: paper.venue || paper.source_type }),
        ]),
      ]
    );
    list.appendChild(row);
  }
}

async function openPaper(paperId) {
  state.activePaperId = paperId;
  try {
    const data = await apiJson(`/api/papers/${paperId}`);
    state.activePaperDetail = data.paper;
    state.activeSimilar = data.similar || [];
    renderPaperDetail();
    setView("paper");
    window.scrollTo({ top: 0 });
  } catch (err) {
    showToast(err.message, true);
  }
}

function renderPaperDetail() {
  const panel = document.getElementById("paperDetail");
  panel.innerHTML = "";
  const p = state.activePaperDetail;
  if (!p) return;

  const idx = state.papers.findIndex((item) => item.id === p.id);
  const prevPaper = idx > 0 ? state.papers[idx - 1] : null;
  const nextPaper = idx >= 0 && idx < state.papers.length - 1 ? state.papers[idx + 1] : null;

  const inExportCheck = el("input", {
    type: "checkbox",
    onChange: (ev) => {
      if (ev.target.checked) state.selectedIds.add(p.id);
      else state.selectedIds.delete(p.id);
      updateSelectionBadges();
      renderCatalog();
    },
  });
  inExportCheck.checked = state.selectedIds.has(p.id);

  const pagerNodes = [];
  if (idx >= 0) {
    pagerNodes.push(
      el("span", { class: "doc-pager" }, [
        el("button", {
          type: "button",
          class: "btn-ghost",
          text: "<",
          title: "Предыдущая статья",
          disabled: prevPaper ? null : "disabled",
          onClick: () => prevPaper && openPaper(prevPaper.id),
        }),
        el("span", { text: `${idx + 1} / ${state.papers.length}` }),
        el("button", {
          type: "button",
          class: "btn-ghost",
          text: ">",
          title: "Следующая статья",
          disabled: nextPaper ? null : "disabled",
          onClick: () => nextPaper && openPaper(nextPaper.id),
        }),
      ])
    );
  }

  const topbar = el("div", { class: "doc-topbar" }, [
    el("button", {
      type: "button",
      class: "btn-back",
      text: "← Все статьи",
      onClick: () => setView("library"),
    }),
    el("div", { class: "doc-topbar-actions" }, [
      ...pagerNodes,
      el("label", { class: "inline-check", style: "margin-right: 6px;" }, [
        inExportCheck,
        el("span", { text: "В обзор" }),
      ]),
      el("button", {
        type: "button",
        class: "btn-ghost",
        text: "Редактировать",
        onClick: () => openEditDialog(p),
      }),
      el("button", {
        type: "button",
        class: "btn-danger-ghost",
        text: "Удалить",
        onClick: () => deletePaper(p.id),
      }),
    ]),
  ]);

  const linkItems = [
    el("span", { style: "color: var(--ink-secondary);", text: `${p.year || "Год не указан"}, ${p.venue || "Preprint"}` }),
  ];
  if (p.url && /^https?:\/\//i.test(p.url)) {
    linkItems.push(
      el("a", {
        class: "doc-ext-link",
        href: p.url,
        target: "_blank",
        rel: "noopener noreferrer",
        text: "Открыть оригинал",
      })
    );
  }
  for (const t of p.tags || []) {
    linkItems.push(el("span", { class: "tag-inline", text: t }));
  }

  panel.appendChild(topbar);
  panel.appendChild(el("h1", { class: "doc-title", text: p.title }));
  panel.appendChild(el("p", { class: "doc-authors", text: p.authors || "Авторы не указаны" }));
  panel.appendChild(el("div", { class: "doc-links-row" }, linkItems));

  panel.appendChild(
    el("section", { class: "doc-section" }, [
      el("h2", { text: "Зачем делали (цель)" }),
      el("p", { class: "doc-prose", text: p.objective || "Не указано" }),
    ])
  );

  panel.appendChild(
    el("section", { class: "doc-section" }, [
      el("h2", { text: "Как работает (метод и архитектура)" }),
      el("p", { class: "doc-prose", text: p.method || "Не указано" }),
    ])
  );

  panel.appendChild(
    el("section", { class: "doc-section" }, [
      el("div", { class: "doc-kv-grid" }, [
        el("div", {}, [
          el("h2", { text: "Датасеты и бенчмарки" }),
          el("p", { class: "doc-prose", text: p.datasets || "Не указаны" }),
        ]),
        el("div", {}, [
          el("h2", { text: "Ключевые цифры и метрики" }),
          el("p", { class: "doc-prose", text: p.metrics || "Не указаны" }),
        ]),
      ]),
    ])
  );

  panel.appendChild(
    el("section", { class: "doc-section" }, [
      el("div", { class: "doc-pros-cons" }, [
        el("div", {}, [
          el("h2", { class: "pro-heading", text: "+ Сильные стороны" }),
          el("p", { class: "doc-prose", text: p.strengths || "Не указаны" }),
        ]),
        el("div", {}, [
          el("h2", { class: "con-heading", text: "- Ограничения и риски" }),
          el("p", { class: "doc-prose", text: p.limitations || "Не указаны" }),
        ]),
      ]),
    ])
  );

  if (p.key_quotes && p.key_quotes.length > 0) {
    panel.appendChild(
      el("section", { class: "doc-section" }, [
        el("h2", { text: "Цитаты из оригинала" }),
        ...p.key_quotes.map((q) => el("blockquote", { class: "doc-quote", text: `"${q}"` })),
      ])
    );
  }

  if (state.activeSimilar.length > 0) {
    panel.appendChild(
      el("section", { class: "doc-section" }, [
        el("h2", { text: "Похожие статьи в библиотеке" }),
        el(
          "div",
          { class: "doc-similar-list" },
          state.activeSimilar.map((sim) =>
            el(
              "button",
              {
                type: "button",
                class: "doc-similar-row",
                onClick: () => openPaper(sim.id),
              },
              [
                el("span", {}, [
                  el("span", { class: "doc-similar-title", text: shortPaperName(sim.title) }),
                  el("span", {
                    class: "doc-similar-meta",
                    text: sim.shared_tags.length ? `(${sim.year || "n/a"}, ${sim.shared_tags.join(", ")})` : `(${sim.year || "n/a"})`,
                  }),
                ]),
                el("span", { class: "doc-similar-pct", text: pct(sim.similarity) }),
              ]
            )
          )
        ),
      ])
    );
  }

  const notesArea = el("textarea", { rows: "2", placeholder: "Запишите короткий вывод для своего обзора ВКР..." });
  notesArea.value = p.notes || "";
  panel.appendChild(
    el("section", { class: "doc-section" }, [
      el("h2", { text: "Личная заметка" }),
      el("div", { class: "notes-editor" }, [
        notesArea,
        el("div", { class: "notes-editor-foot" }, [
          el("button", {
            type: "button",
            class: "btn-ghost",
            text: "Сохранить заметку",
            onClick: async () => {
              try {
                const res = await apiJson(`/api/papers/${p.id}`, {
                  method: "PATCH",
                  headers: { "Content-Type": "application/json" },
                  body: JSON.stringify({ notes: notesArea.value }),
                });
                state.activePaperDetail = res.paper;
                showToast("Заметка сохранена.");
              } catch (err) {
                showToast(err.message, true);
              }
            },
          }),
        ]),
      ]),
    ])
  );
}

async function deletePaper(paperId) {
  try {
    await apiJson(`/api/papers/${paperId}`, { method: "DELETE" });
    state.selectedIds.delete(paperId);
    state.activePaperId = null;
    state.activePaperDetail = null;
    updateSelectionBadges();
    await loadHealth();
    await loadTags();
    await loadPapers();
    setView("library");
    showToast("Статья удалена.");
  } catch (err) {
    showToast(err.message, true);
  }
}

/* ==================== MATRIX ==================== */
function renderDatasetChips(datasetsText) {
  const raw = String(datasetsText || "").trim();
  if (!raw || raw.toLowerCase().startsWith("не выделен")) {
    return el("span", { class: "table-sub", text: raw || "Не указаны" });
  }
  const items = raw
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);
  return el(
    "div",
    { class: "cell-datasets" },
    items.slice(0, 6).map((ds) => el("span", { class: "dataset-chip", text: ds }))
  );
}

async function renderMatrix() {
  const q = document.getElementById("matrixSearch").value.trim();
  const tag = document.getElementById("matrixTagSelect").value;
  const sortMode = document.getElementById("matrixSortSelect").value;
  const selectedOnly = document.getElementById("matrixSelectedOnly").checked;
  const lens = state.matrixLens || "all";

  const params = new URLSearchParams();
  if (q) params.set("q", q);
  if (tag) params.set("tag", tag);
  if (selectedOnly && state.selectedIds.size > 0) {
    params.set("ids", Array.from(state.selectedIds).join(","));
  }

  const data = await apiJson(`/api/matrix?${params.toString()}`);
  const rows = data.rows || [];
  if (sortMode === "year_asc") rows.sort((a, b) => (a.year || 0) - (b.year || 0));
  else if (sortMode === "title_asc") rows.sort((a, b) => a.title.localeCompare(b.title));
  else rows.sort((a, b) => (b.year || 0) - (a.year || 0));

  const years = rows.map((r) => r.year).filter(Boolean);
  const yearSpan = years.length ? ` · ${Math.min(...years)}-${Math.max(...years)}` : "";
  document.getElementById("matrixSummaryMeta").textContent = `Показано: ${rows.length}${yearSpan}`;

  // Build header dynamically for the active comparison lens
  const thead = document.getElementById("matrixHead");
  thead.innerHTML = "";
  const allVisibleSelected = rows.length > 0 && rows.every((r) => state.selectedIds.has(r.id));
  const selectAllBox = el("input", {
    type: "checkbox",
    "aria-label": "Выбрать все видимые статьи",
    onChange: (ev) => {
      for (const r of rows) {
        if (ev.target.checked) state.selectedIds.add(r.id);
        else state.selectedIds.delete(r.id);
      }
      updateSelectionBadges();
      renderCatalog();
      renderMatrix();
    },
  });
  selectAllBox.checked = allVisibleSelected;

  const headerCells = [el("th", { class: "col-check" }, selectAllBox), el("th", { class: "matrix-col-paper", text: "Статья" })];
  if (lens === "results") {
    headerCells.push(
      el("th", { style: "width:34%;", text: "Метод и архитектура" }),
      el("th", { style: "width:24%;", text: "Ключевые цифры" }),
      el("th", { style: "width:20%;", text: "Датасеты" })
    );
  } else if (lens === "tradeoffs") {
    headerCells.push(
      el("th", { style: "width:39%; color: var(--accent);", text: "+ Сильные стороны" }),
      el("th", { style: "width:39%; color: var(--caution);", text: "- Ограничения и риски" })
    );
  } else {
    headerCells.push(
      el("th", { style: "width:29%;", text: "Задача и метод" }),
      el("th", { style: "width:26%;", text: "Цифры и датасеты" }),
      el("th", { style: "width:23%;", text: "Главное ограничение" })
    );
  }
  thead.appendChild(el("tr", {}, headerCells));

  const tbody = document.getElementById("matrixBody");
  tbody.innerHTML = "";
  if (rows.length === 0) {
    tbody.appendChild(
      el("tr", {}, el("td", { colspan: String(headerCells.length), class: "empty-state", text: "Нет статей по этому фильтру." }))
    );
    return;
  }

  for (const row of rows) {
    const isChecked = state.selectedIds.has(row.id);
    const check = el("input", {
      type: "checkbox",
      onChange: (ev) => {
        if (ev.target.checked) state.selectedIds.add(row.id);
        else state.selectedIds.delete(row.id);
        updateSelectionBadges();
        renderCatalog();
        renderMatrix();
      },
    });
    check.checked = isChecked;

    const paperCell = el("td", { class: "matrix-col-paper" }, [
      el("button", {
        type: "button",
        class: "table-link",
        text: shortPaperName(row.title),
        title: row.title,
        onClick: () => openPaper(row.id),
      }),
      el("div", { class: "matrix-paper-meta", text: `${row.year || "n/a"} · ${row.venue || "Preprint"}` }),
      el(
        "div",
        { class: "matrix-paper-tags" },
        (row.tags || []).slice(0, 3).map((t) => el("span", { class: "tag-inline", text: t }))
      ),
    ]);

    const cells = [el("td", { class: "col-check" }, check), paperCell];

    if (lens === "results") {
      cells.push(
        el("td", { text: row.method || "Не указан" }),
        el("td", {}, el("div", { class: "cell-metric-val", text: row.metrics || "Не указаны" })),
        el("td", {}, renderDatasetChips(row.datasets))
      );
    } else if (lens === "tradeoffs") {
      cells.push(
        el("td", { class: "cell-pro", text: row.strengths || "Не указаны" }),
        el("td", { class: "cell-con", text: row.limitations || "Не указаны" })
      );
    } else {
      cells.push(
        el("td", {}, [
          el("div", { class: "cell-stack" }, [
            el("div", {}, [
              el("span", { class: "cell-block-label", text: "Задача" }),
              el("span", { text: row.objective || "Не указана" }),
            ]),
            el("div", {}, [
              el("span", { class: "cell-block-label", text: "Метод" }),
              el("span", { text: row.method || "Не указан" }),
            ]),
          ]),
        ]),
        el("td", {}, [
          el("div", { class: "cell-stack" }, [
            el("div", { class: "cell-metric-val", text: row.metrics || "Не указаны" }),
            renderDatasetChips(row.datasets),
          ]),
        ]),
        el("td", { class: "cell-con", text: row.limitations || "Не указаны" })
      );
    }

    tbody.appendChild(el("tr", { class: isChecked ? "row-selected" : "" }, cells));
  }
}

/* ==================== GRAPH ==================== */
async function loadAndRenderGraph() {
  const data = await apiJson(`/api/graph?threshold=${state.graphThreshold}`);
  state.graphData = data;
  layoutGraphNodes(data.nodes, data.edges);
  if (!state.graphSelectedNodeId && data.nodes.length > 0) {
    const degree = new Map(data.nodes.map((n) => [n.id, 0]));
    for (const e of data.edges) {
      degree.set(e.source, (degree.get(e.source) || 0) + 1);
      degree.set(e.target, (degree.get(e.target) || 0) + 1);
    }
    const hub = [...data.nodes].sort((a, b) => (degree.get(b.id) || 0) - (degree.get(a.id) || 0))[0];
    state.graphSelectedNodeId = hub.id;
  }
  drawGraph();
  renderGraphInspector();
  document.getElementById("graphStatsBar").textContent =
    `Статей: ${data.summary.nodes_count}, связей: ${data.summary.edges_count}, максимальное сходство: ${pct(data.summary.max_similarity)}`;
}

function layoutGraphNodes(nodes, edges) {
  const width = 860;
  const height = 500;
  const cx = width / 2;
  const cy = height / 2 - 8;
  const rx = 290;
  const ry = 172;

  const ordered = [...nodes].sort((a, b) =>
    `${a.primary_tag}:${a.year || 0}`.localeCompare(`${b.primary_tag}:${b.year || 0}`)
  );
  const positioned = ordered.map((n, idx) => {
    const angle = (2 * Math.PI * idx) / Math.max(1, ordered.length) - Math.PI / 2;
    return { ...n, x: cx + rx * Math.cos(angle), y: cy + ry * Math.sin(angle), vx: 0, vy: 0 };
  });

  const byId = new Map(positioned.map((n) => [n.id, n]));
  for (let step = 0; step < 50; step += 1) {
    for (let i = 0; i < positioned.length; i += 1) {
      for (let j = i + 1; j < positioned.length; j += 1) {
        const a = positioned[i];
        const b = positioned[j];
        const dx = b.x - a.x;
        const dy = b.y - a.y;
        const dist = Math.hypot(dx, dy) || 1;
        const repulse = 35000 / (dist * dist);
        a.vx -= (dx / dist) * repulse;
        a.vy -= (dy / dist) * repulse;
        b.vx += (dx / dist) * repulse;
        b.vy += (dy / dist) * repulse;
      }
    }
    for (const edge of edges) {
      const a = byId.get(edge.source);
      const b = byId.get(edge.target);
      if (!a || !b) continue;
      const dx = b.x - a.x;
      const dy = b.y - a.y;
      const dist = Math.hypot(dx, dy) || 1;
      const ideal = 275 - Math.min(edge.similarity, 0.5) * 125;
      const spring = (dist - ideal) * 0.008;
      a.vx += (dx / dist) * spring;
      a.vy += (dy / dist) * spring;
      b.vx -= (dx / dist) * spring;
      b.vy -= (dy / dist) * spring;
    }
    for (const n of positioned) {
      n.vx += (cx - n.x) * 0.0025;
      n.vy += (cy - n.y) * 0.004;
      n.x = Math.max(120, Math.min(width - 120, n.x + n.vx * 0.22));
      n.y = Math.max(58, Math.min(height - 76, n.y + n.vy * 0.22));
      n.vx *= 0.65;
      n.vy *= 0.65;
    }
  }
  state.graphNodes = positioned;
}

function svgEl(tag, attrs = {}) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, String(v));
  return node;
}

function drawGraph() {
  const svg = document.getElementById("graphSvg");
  svg.innerHTML = "";
  const nodes = state.graphNodes;
  const edges = (state.graphData && state.graphData.edges) || [];
  const byId = new Map(nodes.map((n) => [n.id, n]));

  const placedPills = [];
  for (const edge of edges) {
    const a = byId.get(edge.source);
    const b = byId.get(edge.target);
    if (!a || !b) continue;
    const active = edge.source === state.graphSelectedNodeId || edge.target === state.graphSelectedNodeId;
    const width = Math.max(1.5, Math.min(5.5, 1.1 + edge.similarity * 12));

    svg.appendChild(
      svgEl("line", {
        x1: a.x,
        y1: a.y,
        x2: b.x,
        y2: b.y,
        stroke: active ? "#146c52" : "#cfd4d0",
        "stroke-width": width.toFixed(1),
      })
    );

    let mx = (a.x + b.x) / 2;
    let my = (a.y + b.y) / 2;
    for (const prev of placedPills) {
      if (Math.hypot(mx - prev.x, my - prev.y) < 34) {
        mx = a.x + (b.x - a.x) * 0.34;
        my = a.y + (b.y - a.y) * 0.34;
      }
    }
    placedPills.push({ x: mx, y: my });

    svg.appendChild(
      svgEl("rect", {
        x: mx - 19,
        y: my - 9,
        width: 38,
        height: 18,
        rx: 5,
        fill: active ? "#ebf5f1" : "#ffffff",
        stroke: active ? "#146c52" : "#dcded9",
        "stroke-width": "1",
      })
    );
    const lbl = svgEl("text", {
      x: mx,
      y: my + 3.5,
      "text-anchor": "middle",
      fill: active ? "#146c52" : "#5c5f5c",
      "font-size": "10.5",
      "font-family": "ui-monospace, SFMono-Regular, Menlo, monospace",
      "font-weight": active ? "700" : "500",
    });
    lbl.textContent = pct(edge.similarity);
    svg.appendChild(lbl);
  }

  for (const n of nodes) {
    const isSelected = n.id === state.graphSelectedNodeId;
    const color = nodeColor(n.primary_tag);
    const g = svgEl("g", { style: "cursor: grab;" });

    if (isSelected) {
      g.appendChild(
        svgEl("circle", {
          cx: n.x,
          cy: n.y,
          r: 30,
          fill: "none",
          stroke: color,
          "stroke-opacity": "0.25",
          "stroke-width": "5",
        })
      );
    }
    g.appendChild(svgEl("circle", { cx: n.x, cy: n.y, r: 22, fill: color, stroke: "#ffffff", "stroke-width": "2.5" }));
    const yearLbl = svgEl("text", {
      x: n.x,
      y: n.y + 4,
      "text-anchor": "middle",
      fill: "#ffffff",
      "font-size": "11.5",
      "font-weight": "700",
    });
    yearLbl.textContent = n.year ? String(n.year) : "PDF";
    g.appendChild(yearLbl);

    const w = Math.max(110, Math.min(200, n.short_title.length * 7 + 22));
    g.appendChild(
      svgEl("rect", {
        x: n.x - w / 2,
        y: n.y + 28,
        width: w,
        height: 22,
        rx: 5,
        fill: "#ffffff",
        stroke: isSelected ? color : "#e0e2dd",
        "stroke-width": isSelected ? "1.5" : "1",
      })
    );
    const cap = svgEl("text", {
      x: n.x,
      y: n.y + 42.5,
      "text-anchor": "middle",
      fill: "#171817",
      "font-size": "11.5",
      "font-weight": isSelected ? "700" : "500",
    });
    cap.textContent = n.short_title;
    g.appendChild(cap);

    g.addEventListener("pointerdown", (ev) => {
      state.graphSelectedNodeId = n.id;
      drawGraph();
      renderGraphInspector();
      const rect = svg.getBoundingClientRect();
      const sx = 860 / rect.width;
      const sy = 500 / rect.height;
      const onMove = (m) => {
        n.x = Math.max(90, Math.min(770, (m.clientX - rect.left) * sx));
        n.y = Math.max(45, Math.min(435, (m.clientY - rect.top) * sy));
        drawGraph();
      };
      const onUp = () => {
        window.removeEventListener("pointermove", onMove);
        window.removeEventListener("pointerup", onUp);
      };
      window.addEventListener("pointermove", onMove);
      window.addEventListener("pointerup", onUp);
      ev.preventDefault();
    });

    svg.appendChild(g);
  }
}

function renderGraphInspector() {
  const box = document.getElementById("graphInspector");
  box.innerHTML = "";
  const node = state.graphNodes.find((n) => n.id === state.graphSelectedNodeId);
  if (!node) return;

  const edges = ((state.graphData && state.graphData.edges) || []).filter(
    (e) => e.source === node.id || e.target === node.id
  );
  const byId = new Map(state.graphNodes.map((n) => [n.id, n]));

  box.appendChild(el("h3", { class: "inspector-title", text: node.title }));
  box.appendChild(el("p", { class: "inspector-meta", text: `${node.year || "n/a"}, ${node.venue || "Preprint"}` }));
  box.appendChild(
    el("button", {
      type: "button",
      class: "btn-ghost",
      text: "Открыть статью",
      onClick: () => openPaper(node.id),
    })
  );

  const listWrap = el("div", { class: "inspector-list" }, [el("h2", { text: `Связанные работы (${edges.length})` })]);
  if (edges.length === 0) {
    listWrap.appendChild(el("p", { class: "view-sub", text: "Уменьшите порог, чтобы увидеть слабые связи." }));
  } else {
    for (const e of edges) {
      const other = byId.get(e.source === node.id ? e.target : e.source);
      if (!other) continue;
      listWrap.appendChild(
        el("div", { class: "inspector-edge" }, [
          el("div", {}, [
            el("div", { style: "font-weight:560;", text: other.short_title }),
            el("div", {
              class: "table-sub",
              text: e.shared_tags.length ? e.shared_tags.join(", ") : "лексическое сходство",
            }),
          ]),
          el("span", { class: "doc-similar-pct", text: pct(e.similarity) }),
        ])
      );
    }
  }
  box.appendChild(listWrap);
}

/* ==================== DIALOGS ==================== */
async function openExportDialog() {
  const ids = Array.from(state.selectedIds);
  const qs = ids.length ? `?ids=${ids.join(",")}&download=false` : "?download=false";
  const downloadQs = ids.length ? `?ids=${ids.join(",")}&download=true` : "?download=true";

  try {
    const resp = await fetch(`/api/export/markdown${qs}`);
    const md = await resp.text();
    state.exportMarkdown = md;
    document.getElementById("exportPreview").textContent = md;
    document.getElementById("downloadExportLink").href = `/api/export/markdown${downloadQs}`;
    document.getElementById("exportScopeHint").textContent = ids.length
      ? `Выбрано статей: ${ids.length}. Сводные выводы сверху, далее таблица и карточки со ссылками.`
      : `Вся библиотека (${state.papers.length} ст.). Можно выбрать часть статей галочками.`;
    document.getElementById("exportDialog").showModal();
  } catch (err) {
    showToast(`Не удалось собрать обзор: ${err.message}`, true);
  }
}

function openEditDialog(paper) {
  const form = document.getElementById("editForm");
  form.elements.id.value = paper.id;
  form.elements.title.value = paper.title || "";
  form.elements.authors.value = paper.authors || "";
  form.elements.year.value = paper.year || "";
  form.elements.venue.value = paper.venue || "";
  form.elements.url.value = paper.url || "";
  form.elements.objective.value = paper.objective || "";
  form.elements.method.value = paper.method || "";
  form.elements.datasets.value = paper.datasets || "";
  form.elements.metrics.value = paper.metrics || "";
  form.elements.strengths.value = paper.strengths || "";
  form.elements.limitations.value = paper.limitations || "";
  form.elements.tags.value = (paper.tags || []).join(", ");
  form.elements.notes.value = paper.notes || "";
  document.getElementById("editDialog").showModal();
}

function switchUploadTab(mode) {
  const isPdf = mode === "pdf";
  document.getElementById("tabUploadPdf").classList.toggle("active", isPdf);
  document.getElementById("tabPasteText").classList.toggle("active", !isPdf);
  document.getElementById("pdfForm").classList.toggle("hidden", !isPdf);
  document.getElementById("textForm").classList.toggle("hidden", isPdf);
}

function fillDemoTextForm() {
  const form = document.getElementById("textForm");
  form.elements.title.value = "QLoRA: Efficient Finetuning of Quantized LLMs";
  form.elements.authors.value = "Tim Dettmers, Artidoro Pagnoni, Ari Holtzman, Luke Zettlemoyer";
  form.elements.year.value = "2023";
  form.elements.venue.value = "NeurIPS 2023";
  form.elements.url.value = "2305.14314";
  form.elements.tags.value = "peft, quantization, llm, efficiency";
  form.elements.raw_text.value =
    "We present QLoRA, an efficient finetuning approach that reduces memory usage enough to finetune a 65B parameter model on a single 48GB GPU while preserving full 16-bit task performance. QLoRA backpropagates gradients through a frozen 4-bit quantized pretrained language model into Low Rank Adapters (LoRA). Our innovations include 4-bit NormalFloat (NF4), Double Quantization, and Paged Optimizers. On MMLU and Vicuna benchmarks, Guanaco models achieve 99.3% Accuracy relative to ChatGPT while requiring only 24 hours of finetuning on a single GPU. However, 4-bit dequantization introduces slight training throughput overhead compared to unquantized LoRA.";
}

function bindEvents() {
  document.getElementById("openAddBtn").addEventListener("click", () => setView("add"));

  for (const btn of document.querySelectorAll(".rail-tab")) {
    btn.addEventListener("click", () => setView(btn.dataset.view));
  }

  let searchTimer = null;
  document.getElementById("searchInput").addEventListener("input", (ev) => {
    state.searchQuery = ev.target.value.trim();
    window.clearTimeout(searchTimer);
    searchTimer = window.setTimeout(() => loadPapers(), 160);
  });

  document.getElementById("clearSelectionBtn").addEventListener("click", () => {
    state.selectedIds.clear();
    updateSelectionBadges();
    renderCatalog();
    if (state.view === "matrix") renderMatrix();
    if (state.view === "paper") renderPaperDetail();
  });

  document.getElementById("openExportBtn").addEventListener("click", openExportDialog);
  document.getElementById("copyExportBtn").addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(state.exportMarkdown);
      showToast("Markdown скопирован.");
    } catch {
      showToast("Не удалось скопировать; используйте кнопку скачивания.", true);
    }
  });

  for (const btn of document.querySelectorAll("[data-close-dialog]")) {
    btn.addEventListener("click", () => document.getElementById(btn.dataset.closeDialog).close());
  }

  /* Matrix */
  document.getElementById("matrixSearch").addEventListener("input", renderMatrix);
  document.getElementById("matrixTagSelect").addEventListener("change", renderMatrix);
  document.getElementById("matrixSortSelect").addEventListener("change", renderMatrix);
  document.getElementById("matrixSelectedOnly").addEventListener("change", renderMatrix);
  for (const btn of document.querySelectorAll("[data-matrix-lens]")) {
    btn.addEventListener("click", () => {
      state.matrixLens = btn.dataset.matrixLens;
      for (const other of document.querySelectorAll("[data-matrix-lens]")) {
        other.classList.toggle("active", other === btn);
      }
      renderMatrix();
    });
  }

  /* Graph */
  document.getElementById("thresholdSlider").addEventListener("input", (ev) => {
    state.graphThreshold = parseFloat(ev.target.value);
    document.getElementById("thresholdVal").textContent = pct(state.graphThreshold);
    loadAndRenderGraph();
  });
  document.getElementById("resetGraphBtn").addEventListener("click", loadAndRenderGraph);

  /* Upload tabs & forms */
  document.getElementById("tabUploadPdf").addEventListener("click", () => switchUploadTab("pdf"));
  document.getElementById("tabPasteText").addEventListener("click", () => switchUploadTab("text"));
  document.getElementById("fillDemoTextBtn").addEventListener("click", fillDemoTextForm);
  document.getElementById("quickDemoBtn").addEventListener("click", () => {
    switchUploadTab("text");
    fillDemoTextForm();
    document.getElementById("textForm").requestSubmit();
  });

  const pdfInput = document.getElementById("pdfFileInput");
  const dropzone = document.getElementById("pdfDropzone");
  pdfInput.addEventListener("change", () => {
    const file = pdfInput.files[0];
    document.getElementById("pdfFileLabel").textContent = file
      ? `Выбран файл: ${file.name} (${(file.size / 1024).toFixed(1)} КБ)`
      : "Перетащите PDF сюда или нажмите для выбора";
  });
  dropzone.addEventListener("dragover", (ev) => {
    ev.preventDefault();
    dropzone.classList.add("dragover");
  });
  dropzone.addEventListener("dragleave", () => dropzone.classList.remove("dragover"));
  dropzone.addEventListener("drop", (ev) => {
    ev.preventDefault();
    dropzone.classList.remove("dragover");
    if (ev.dataTransfer.files && ev.dataTransfer.files.length > 0) {
      pdfInput.files = ev.dataTransfer.files;
      pdfInput.dispatchEvent(new Event("change"));
    }
  });

  document.getElementById("pdfForm").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const form = ev.target;
    const fd = new FormData(form);
    if (!document.getElementById("pdfUseLlm").checked) fd.set("use_llm", "false");
    try {
      const res = await apiJson("/api/papers/upload-pdf", { method: "POST", body: fd });
      form.reset();
      document.getElementById("pdfFileLabel").textContent = "Перетащите PDF сюда или нажмите для выбора";
      await loadHealth();
      await loadTags();
      await loadPapers();
      await openPaper(res.paper.id);
      showToast(`PDF (${res.pdf_pages} стр.) разобран за ${res.duration_ms} мс.`);
    } catch (err) {
      showToast(err.message, true);
    }
  });

  document.getElementById("textForm").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const form = ev.target;
    const rawTags = form.elements.tags.value.split(",").map((t) => t.trim()).filter(Boolean);
    const payload = {
      title: form.elements.title.value.trim(),
      authors: form.elements.authors.value.trim(),
      year: form.elements.year.value ? parseInt(form.elements.year.value, 10) : null,
      venue: form.elements.venue.value.trim(),
      url: form.elements.url.value.trim(),
      raw_text: form.elements.raw_text.value.trim(),
      tags: rawTags,
      use_llm: document.getElementById("textUseLlm").checked,
    };
    try {
      const res = await apiJson("/api/papers/ingest-text", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      form.reset();
      await loadHealth();
      await loadTags();
      await loadPapers();
      await openPaper(res.paper.id);
      showToast(`Статья добавлена за ${res.duration_ms} мс.`);
    } catch (err) {
      showToast(err.message, true);
    }
  });

  document.getElementById("editForm").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const form = ev.target;
    const id = parseInt(form.elements.id.value, 10);
    const payload = {
      title: form.elements.title.value.trim(),
      authors: form.elements.authors.value.trim(),
      year: form.elements.year.value ? parseInt(form.elements.year.value, 10) : null,
      venue: form.elements.venue.value.trim(),
      url: form.elements.url.value.trim(),
      objective: form.elements.objective.value.trim(),
      method: form.elements.method.value.trim(),
      datasets: form.elements.datasets.value.trim(),
      metrics: form.elements.metrics.value.trim(),
      strengths: form.elements.strengths.value.trim(),
      limitations: form.elements.limitations.value.trim(),
      tags: form.elements.tags.value.split(",").map((t) => t.trim()).filter(Boolean),
      notes: form.elements.notes.value.trim(),
    };
    try {
      const res = await apiJson(`/api/papers/${id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      state.activePaperDetail = res.paper;
      document.getElementById("editDialog").close();
      await loadTags();
      await loadPapers();
      renderPaperDetail();
      showToast("Изменения сохранены.");
    } catch (err) {
      showToast(err.message, true);
    }
  });
}

async function init() {
  bindEvents();
  const params = new URLSearchParams(window.location.search);
  const initialView = params.get("view") || "library";
  const initialPaper = params.get("paper") ? parseInt(params.get("paper"), 10) : null;

  await loadHealth();
  await loadTags();
  await loadPapers();
  if (initialPaper) {
    await openPaper(initialPaper);
  } else {
    setView(initialView, false);
  }
}

init().catch((err) => showToast(`Ошибка запуска: ${err.message}`, true));
