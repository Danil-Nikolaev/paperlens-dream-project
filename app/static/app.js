"use strict";

const state = {
  view: "home",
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
  exportMarkdown: "",
};

const TAG_PALETTE = [
  "#0f6b53",
  "#1e5c8a",
  "#7b4b94",
  "#b85a1c",
  "#2f7d4d",
  "#4c5c96",
  "#9a3f5c",
];

function tagColor(tag) {
  let hash = 0;
  const s = String(tag || "research");
  for (let i = 0; i < s.length; i += 1) {
    hash = (hash * 31 + s.charCodeAt(i)) % 997;
  }
  return TAG_PALETTE[hash % TAG_PALETTE.length];
}

function shortGist(text, maxLen = 105) {
  const clean = String(text || "").replace(/\s+/g, " ").trim();
  if (!clean) return "Нажмите, чтобы открыть структурированный разбор";
  if (clean.length <= maxLen) return clean;
  return clean.slice(0, maxLen - 1).trimEnd() + "...";
}

function shortPaperName(title) {
  const clean = String(title || "").trim();
  if (clean.includes(":")) {
    const prefix = clean.split(":", 1)[0].trim();
    if (prefix.length >= 3 && prefix.length <= 34) return prefix;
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
    if (typeof child === "string") {
      node.appendChild(document.createTextNode(child));
    } else {
      node.appendChild(child);
    }
  }
  return node;
}

function showToast(message, isError = false) {
  const toast = document.getElementById("toast");
  toast.textContent = message;
  toast.classList.toggle("error", isError);
  toast.classList.remove("hidden");
  window.clearTimeout(showToast._timer);
  showToast._timer = window.setTimeout(() => toast.classList.add("hidden"), 4200);
}

async function apiJson(url, options = {}) {
  const resp = await fetch(url, options);
  const contentType = resp.headers.get("content-type") || "";
  const data = contentType.includes("application/json") ? await resp.json() : await resp.text();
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
  const normalized = viewName === "add" ? "home" : viewName;
  const allowed = ["home", "library", "matrix", "graph"];
  const target = allowed.includes(normalized) ? normalized : "home";
  state.view = target;
  for (const btn of document.querySelectorAll(".nav-tab")) {
    btn.classList.toggle("active", btn.dataset.view === target);
  }
  for (const sec of document.querySelectorAll(".view")) {
    sec.classList.toggle("active", sec.id === `view-${target}`);
  }
  if (syncUrl) {
    const url = new URL(window.location.href);
    url.searchParams.set("view", target);
    window.history.replaceState({}, "", url.toString());
  }
  if (target === "matrix") renderMatrix();
  if (target === "graph") loadAndRenderGraph();
}

async function loadHealth() {
  state.health = await apiJson("/api/health");
  const badge = document.getElementById("modeBadge");
  const cfg = state.health.config || {};
  badge.textContent = cfg.llm_configured ? `LLM: ${cfg.llm_model}` : "Офлайн-режим";

  for (const [boxId, labelId] of [
    ["pdfUseLlm", "pdfLlmLabel"],
    ["textUseLlm", "textLlmLabel"],
  ]) {
    const box = document.getElementById(boxId);
    const lbl = document.getElementById(labelId);
    if (!cfg.llm_configured) {
      box.checked = false;
      box.disabled = true;
      lbl.textContent = "Работает встроенный офлайн-разбор (LLM подключается через .env)";
    } else {
      box.disabled = false;
      lbl.textContent = `Усилить разбор через LLM (${cfg.llm_model})`;
    }
  }
}

async function loadTags() {
  const data = await apiJson("/api/tags");
  state.tags = data.tags || [];
  renderTagFilters();
  renderMatrixTagOptions();
}

async function loadPapers() {
  const params = new URLSearchParams();
  if (state.searchQuery) params.set("q", state.searchQuery);
  if (state.activeTag) params.set("tag", state.activeTag);
  const qs = params.toString() ? `?${params.toString()}` : "";
  const data = await apiJson(`/api/papers${qs}`);
  state.papers = data.papers || [];

  document.getElementById("navPaperCount").textContent = String(state.papers.length);
  document.getElementById("homePaperCount").textContent = String(state.papers.length);

  renderHomePapers();
  renderPaperList();

  if (state.papers.length === 0) {
    state.activePaperId = null;
    state.activePaperDetail = null;
    renderPaperDetail();
  } else {
    const stillPresent = state.papers.some((p) => p.id === state.activePaperId);
    const nextId = stillPresent ? state.activePaperId : state.papers[0].id;
    await selectPaper(nextId);
  }
}

function renderHomePapers() {
  const box = document.getElementById("homePaperList");
  box.innerHTML = "";
  if (state.papers.length === 0) {
    box.appendChild(el("div", { class: "empty-state", text: "Пока нет статей. Загрузите первую слева." }));
    return;
  }
  for (const paper of state.papers.slice(0, 7)) {
    const row = el(
      "button",
      {
        type: "button",
        class: "home-paper-row",
        onClick: async () => {
          setView("library");
          await selectPaper(paper.id);
        },
      },
      [
        el("div", {}, [
          el("div", { class: "home-paper-title", text: shortPaperName(paper.title) }),
          el("div", { class: "home-paper-gist", text: shortGist(paper.objective || paper.method, 95) }),
        ]),
        el("span", { class: "year-pill", text: String(paper.year || "PDF") }),
      ]
    );
    box.appendChild(row);
  }
}

function renderTagFilters() {
  const wrap = document.getElementById("tagFilters");
  wrap.innerHTML = "";
  wrap.appendChild(
    el("button", {
      type: "button",
      class: `tag-chip ${state.activeTag === "" ? "active" : ""}`,
      text: "Все темы",
      onClick: () => {
        state.activeTag = "";
        renderTagFilters();
        loadPapers();
      },
    })
  );

  // Show only top 5 recurring tags to avoid clutter.
  for (const item of state.tags.slice(0, 5)) {
    wrap.appendChild(
      el("button", {
        type: "button",
        class: `tag-chip ${state.activeTag === item.tag ? "active" : ""}`,
        text: `${item.tag} (${item.count})`,
        onClick: () => {
          state.activeTag = state.activeTag === item.tag ? "" : item.tag;
          renderTagFilters();
          loadPapers();
        },
      })
    );
  }
}

function renderPaperList() {
  const list = document.getElementById("paperList");
  list.innerHTML = "";
  if (state.papers.length === 0) {
    list.appendChild(el("div", { class: "empty-state", text: "Ничего не найдено по этому фильтру." }));
    return;
  }

  for (const paper of state.papers) {
    const checkbox = el("input", {
      type: "checkbox",
      title: "Выбрать для таблицы и экспорта",
      onClick: (ev) => {
        ev.stopPropagation();
        if (ev.target.checked) state.selectedIds.add(paper.id);
        else state.selectedIds.delete(paper.id);
        updateSelectionBadges();
      },
    });
    checkbox.checked = state.selectedIds.has(paper.id);

    const card = el(
      "div",
      {
        class: `paper-item ${paper.id === state.activePaperId ? "active" : ""}`,
        onClick: () => selectPaper(paper.id),
      },
      [
        el("div", { class: "paper-item-top" }, [
          el("label", { class: "paper-item-check", onClick: (e) => e.stopPropagation() }, [
            checkbox,
            el("span", { text: paper.venue || paper.source_type }),
          ]),
          el("span", { class: "year-pill", text: String(paper.year || "n/a") }),
        ]),
        el("div", { class: "paper-item-title", text: shortPaperName(paper.title) }),
        el("p", { class: "paper-item-snippet", text: shortGist(paper.objective || paper.method, 92) }),
      ]
    );
    list.appendChild(card);
  }
}

async function selectPaper(paperId) {
  state.activePaperId = paperId;
  renderPaperList();
  try {
    const data = await apiJson(`/api/papers/${paperId}`);
    state.activePaperDetail = data.paper;
    state.activeSimilar = data.similar || [];
    renderPaperDetail();
  } catch (err) {
    showToast(err.message, true);
  }
}

function renderInfoBox(label, value, variant = "") {
  return el("div", { class: `info-box ${variant}`.trim() }, [
    el("div", { class: "info-label", text: label }),
    el("p", { class: "info-value", text: value || "Не указано" }),
  ]);
}

function renderPaperDetail() {
  const panel = document.getElementById("paperDetail");
  panel.innerHTML = "";
  const p = state.activePaperDetail;
  if (!p) {
    panel.appendChild(el("div", { class: "empty-state", text: "Выберите статью слева или загрузите новую на Главной." }));
    return;
  }

  const metaItems = [
    el("span", { text: `${p.year || "год не указан"} · ${p.venue || "Preprint"}` }),
    el("span", { text: `· ${p.authors || "Авторы не указаны"}` }),
  ];
  if (p.url && /^https?:\/\//i.test(p.url)) {
    metaItems.push(
      el("a", {
        href: p.url,
        target: "_blank",
        rel: "noopener noreferrer",
        text: "Открыть оригинал",
      })
    );
  }

  const header = el("div", { class: "detail-header" }, [
    el("div", {}, [
      el("h2", { class: "detail-title", text: p.title }),
      el("div", { class: "detail-meta" }, metaItems),
      el(
        "div",
        { class: "mini-tags" },
        (p.tags || []).map((t) => el("span", { class: "mini-tag", text: `#${t}` }))
      ),
    ]),
    el("div", { class: "detail-actions" }, [
      el("button", {
        type: "button",
        class: "btn btn-secondary",
        text: "Изменить",
        onClick: () => openEditModal(p),
      }),
      el("button", {
        type: "button",
        class: "btn btn-danger",
        text: "Удалить",
        onClick: () => deletePaper(p.id),
      }),
    ]),
  ]);

  panel.appendChild(header);

  panel.appendChild(
    el("div", { class: "summary-pair" }, [
      renderInfoBox("Зачем делали (цель)", p.objective),
      renderInfoBox("Как работает (метод)", p.method),
    ])
  );

  panel.appendChild(
    el("div", { class: "facts-strip" }, [
      renderInfoBox("На каких данных проверяли", p.datasets),
      renderInfoBox("Главные цифры и метрики", p.metrics),
    ])
  );

  panel.appendChild(
    el("div", { class: "summary-pair" }, [
      renderInfoBox("Плюсы подхода", p.strengths, "positive"),
      renderInfoBox("Минусы и ограничения", p.limitations, "caution"),
    ])
  );

  if (state.activeSimilar.length > 0) {
    panel.appendChild(
      el("div", { class: "section-block" }, [
        el("h3", { text: "Похожие статьи в вашей библиотеке" }),
        el(
          "div",
          { class: "similar-list" },
          state.activeSimilar.map((sim) =>
            el(
              "button",
              {
                type: "button",
                class: "similar-card",
                onClick: () => selectPaper(sim.id),
              },
              [
                el("span", { class: "sim-score", text: `${pct(sim.similarity)} сходства` }),
                el("div", { class: "sim-title", text: `${shortPaperName(sim.title)} (${sim.year || "n/a"})` }),
                el("div", {
                  class: "matrix-sub",
                  text: sim.shared_tags.length ? `Общие темы: ${sim.shared_tags.join(", ")}` : "Близки по тексту",
                }),
              ]
            )
          )
        ),
      ])
    );
  }

  if (p.key_quotes && p.key_quotes.length > 0) {
    panel.appendChild(
      el("div", { class: "section-block" }, [
        el("h3", { text: "Ключевые цитаты из оригинала" }),
        el(
          "div",
          { class: "quote-list" },
          p.key_quotes.map((q) => el("blockquote", { class: "quote-item", text: `"${q}"` }))
        ),
      ])
    );
  }

  const notesInput = el("textarea", { rows: "2", placeholder: "Напишите здесь вывод для своего обзора ВКР..." });
  notesInput.value = p.notes || "";
  panel.appendChild(
    el("div", { class: "section-block" }, [
      el("h3", { text: "Моя заметка для обзора ВКР" }),
      el("div", { class: "notes-row" }, [
        notesInput,
        el("button", {
          type: "button",
          class: "btn btn-secondary",
          text: "Сохранить",
          onClick: async () => {
            try {
              const res = await apiJson(`/api/papers/${p.id}`, {
                method: "PATCH",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ notes: notesInput.value }),
              });
              state.activePaperDetail = res.paper;
              showToast("Заметка сохранена.");
            } catch (err) {
              showToast(err.message, true);
            }
          },
        }),
      ]),
    ])
  );
}

async function deletePaper(paperId) {
  try {
    await apiJson(`/api/papers/${paperId}`, { method: "DELETE" });
    state.selectedIds.delete(paperId);
    updateSelectionBadges();
    await loadHealth();
    await loadTags();
    await loadPapers();
    showToast("Статья удалена.");
  } catch (err) {
    showToast(err.message, true);
  }
}

/* ==================== MATRIX VIEW ==================== */
function renderMatrixTagOptions() {
  const sel = document.getElementById("matrixTagSelect");
  const prev = sel.value;
  sel.innerHTML = '<option value="">Все темы</option>';
  for (const item of state.tags) {
    sel.appendChild(el("option", { value: item.tag, text: `${item.tag} (${item.count})` }));
  }
  sel.value = prev;
}

async function renderMatrix() {
  const q = document.getElementById("matrixSearch").value.trim();
  const tag = document.getElementById("matrixTagSelect").value;
  const sortMode = document.getElementById("matrixSortSelect").value;
  const selectedOnly = document.getElementById("matrixSelectedOnly").checked;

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

  const tbody = document.getElementById("matrixBody");
  tbody.innerHTML = "";
  if (rows.length === 0) {
    tbody.appendChild(
      el("tr", {}, el("td", { colspan: "8", class: "empty-state", text: "Нет статей для отображения." }))
    );
    return;
  }

  for (const row of rows) {
    const check = el("input", {
      type: "checkbox",
      onChange: (ev) => {
        if (ev.target.checked) state.selectedIds.add(row.id);
        else state.selectedIds.delete(row.id);
        updateSelectionBadges();
      },
    });
    check.checked = state.selectedIds.has(row.id);

    const tr = el("tr", {}, [
      el("td", { class: "col-check" }, check),
      el("td", {}, [
        el("button", {
          type: "button",
          class: "matrix-title-btn",
          text: shortPaperName(row.title),
          onClick: async () => {
            setView("library");
            await selectPaper(row.id);
          },
        }),
        el("div", { class: "matrix-sub", text: row.venue || "Preprint" }),
      ]),
      el("td", { text: String(row.year || "n/a") }),
      el("td", {}, el("div", { class: "cell-clamp", text: row.objective })),
      el("td", {}, el("div", { class: "cell-clamp", text: row.method })),
      el("td", {}, el("div", { class: "cell-clamp", text: row.datasets })),
      el("td", {}, el("div", { class: "cell-clamp", text: row.metrics })),
      el("td", {}, el("div", { class: "cell-clamp", text: row.limitations })),
    ]);
    tbody.appendChild(tr);
  }
}

/* ==================== GRAPH VIEW ==================== */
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
    `Статей на карте: ${data.summary.nodes_count} · Найденных связей: ${data.summary.edges_count} · Макс. сходство: ${pct(data.summary.max_similarity)}`;
}

function layoutGraphNodes(nodes, edges) {
  const width = 920;
  const height = 520;
  const cx = width / 2;
  const cy = height / 2 - 10;
  const rx = 310;
  const ry = 180;

  const ordered = [...nodes].sort((a, b) =>
    `${a.primary_tag}:${a.year || 0}`.localeCompare(`${b.primary_tag}:${b.year || 0}`)
  );
  const positioned = ordered.map((n, idx) => {
    const angle = (2 * Math.PI * idx) / Math.max(1, ordered.length) - Math.PI / 2;
    return {
      ...n,
      x: cx + rx * Math.cos(angle),
      y: cy + ry * Math.sin(angle),
      vx: 0,
      vy: 0,
    };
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
        const repulse = 38000 / (dist * dist);
        const fx = (dx / dist) * repulse;
        const fy = (dy / dist) * repulse;
        a.vx -= fx;
        a.vy -= fy;
        b.vx += fx;
        b.vy += fy;
      }
    }
    for (const edge of edges) {
      const a = byId.get(edge.source);
      const b = byId.get(edge.target);
      if (!a || !b) continue;
      const dx = b.x - a.x;
      const dy = b.y - a.y;
      const dist = Math.hypot(dx, dy) || 1;
      const ideal = 290 - Math.min(edge.similarity, 0.5) * 130;
      const spring = (dist - ideal) * 0.008;
      const fx = (dx / dist) * spring;
      const fy = (dy / dist) * spring;
      a.vx += fx;
      a.vy += fy;
      b.vx -= fx;
      b.vy -= fy;
    }
    for (const n of positioned) {
      n.vx += (cx - n.x) * 0.0025;
      n.vy += (cy - n.y) * 0.004;
      n.x = Math.max(130, Math.min(width - 130, n.x + n.vx * 0.22));
      n.y = Math.max(60, Math.min(height - 78, n.y + n.vy * 0.22));
      n.vx *= 0.65;
      n.vy *= 0.65;
    }
  }
  state.graphNodes = positioned;
}

function svgEl(tag, attrs = {}) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [k, v] of Object.entries(attrs)) {
    node.setAttribute(k, String(v));
  }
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
    const isHighlighted =
      edge.source === state.graphSelectedNodeId || edge.target === state.graphSelectedNodeId;
    const strokeWidth = Math.max(1.8, Math.min(6, 1.2 + edge.similarity * 13));
    svg.appendChild(
      svgEl("line", {
        x1: a.x,
        y1: a.y,
        x2: b.x,
        y2: b.y,
        stroke: isHighlighted ? "#0f6b53" : "#bccdc5",
        "stroke-opacity": isHighlighted ? "0.9" : "0.7",
        "stroke-width": strokeWidth.toFixed(1),
      })
    );
    let mx = (a.x + b.x) / 2;
    let my = (a.y + b.y) / 2;
    for (const prev of placedPills) {
      if (Math.hypot(mx - prev.x, my - prev.y) < 36) {
        mx = a.x + (b.x - a.x) * 0.34;
        my = a.y + (b.y - a.y) * 0.34;
      }
    }
    placedPills.push({ x: mx, y: my });

    const textVal = pct(edge.similarity);
    svg.appendChild(
      svgEl("rect", {
        x: mx - 20,
        y: my - 10,
        width: 40,
        height: 19,
        rx: 6,
        fill: isHighlighted ? "#e8f5ef" : "#ffffff",
        stroke: isHighlighted ? "#0f6b53" : "#d4dfd9",
        "stroke-width": "1",
      })
    );
    const label = svgEl("text", {
      x: mx,
      y: my + 3.5,
      "text-anchor": "middle",
      fill: isHighlighted ? "#0f6b53" : "#566860",
      "font-size": "11",
      "font-family": "ui-monospace, SFMono-Regular, Menlo, monospace",
      "font-weight": isHighlighted ? "700" : "600",
    });
    label.textContent = textVal;
    svg.appendChild(label);
  }

  for (const n of nodes) {
    const isSelected = n.id === state.graphSelectedNodeId;
    const color = tagColor(n.primary_tag);
    const group = svgEl("g", { style: "cursor: grab;" });

    if (isSelected) {
      group.appendChild(
        svgEl("circle", {
          cx: n.x,
          cy: n.y,
          r: 32,
          fill: "none",
          stroke: color,
          "stroke-opacity": "0.26",
          "stroke-width": "6",
        })
      );
    }

    group.appendChild(
      svgEl("circle", {
        cx: n.x,
        cy: n.y,
        r: 24,
        fill: color,
        stroke: "#ffffff",
        "stroke-width": "3",
      })
    );

    const yearText = svgEl("text", {
      x: n.x,
      y: n.y + 4,
      "text-anchor": "middle",
      fill: "#ffffff",
      "font-size": "12",
      "font-weight": "700",
    });
    yearText.textContent = n.year ? String(n.year) : "PDF";
    group.appendChild(yearText);

    const boxWidth = Math.max(118, Math.min(210, n.short_title.length * 7.2 + 24));
    group.appendChild(
      svgEl("rect", {
        x: n.x - boxWidth / 2,
        y: n.y + 30,
        width: boxWidth,
        height: 23,
        rx: 7,
        fill: "rgba(255,255,255,0.96)",
        stroke: isSelected ? color : "#dbe3de",
        "stroke-width": isSelected ? "1.6" : "1",
      })
    );
    const caption = svgEl("text", {
      x: n.x,
      y: n.y + 45,
      "text-anchor": "middle",
      fill: "#13221c",
      "font-size": "11.8",
      "font-weight": isSelected ? "700" : "600",
    });
    caption.textContent = n.short_title;
    group.appendChild(caption);

    group.addEventListener("pointerdown", (ev) => {
      state.graphSelectedNodeId = n.id;
      drawGraph();
      renderGraphInspector();
      const rect = svg.getBoundingClientRect();
      const scaleX = 920 / rect.width;
      const scaleY = 520 / rect.height;

      const onMove = (moveEv) => {
        n.x = Math.max(95, Math.min(825, (moveEv.clientX - rect.left) * scaleX));
        n.y = Math.max(45, Math.min(455, (moveEv.clientY - rect.top) * scaleY));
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

    svg.appendChild(group);
  }
}

function renderGraphInspector() {
  const box = document.getElementById("graphInspector");
  box.innerHTML = "";
  const node = state.graphNodes.find((n) => n.id === state.graphSelectedNodeId);
  if (!node) {
    box.appendChild(el("h3", { text: "Выберите статью на карте" }));
    box.appendChild(el("p", { class: "subtext", text: "Нажмите на любой кружок слева." }));
    return;
  }

  const edges = ((state.graphData && state.graphData.edges) || []).filter(
    (e) => e.source === node.id || e.target === node.id
  );
  const byId = new Map(state.graphNodes.map((n) => [n.id, n]));

  box.appendChild(el("h3", { text: node.title }));
  box.appendChild(el("p", { class: "subtext", text: `${node.year || "n/a"} · ${node.venue || "Preprint"}` }));
  box.appendChild(
    el(
      "div",
      { class: "mini-tags", style: "margin: 10px 0 14px;" },
      (node.tags || []).map((t) => el("span", { class: "mini-tag", text: `#${t}` }))
    )
  );
  box.appendChild(
    el("button", {
      type: "button",
      class: "btn btn-soft",
      style: "width:100%; margin-bottom:16px;",
      text: "Открыть полный разбор",
      onClick: async () => {
        setView("library");
        await selectPaper(node.id);
      },
    })
  );

  box.appendChild(el("h3", { text: `Похожие работы (${edges.length})` }));
  if (edges.length === 0) {
    box.appendChild(el("p", { class: "subtext", text: "Сдвиньте ползунок порога влево, чтобы увидеть слабые связи." }));
    return;
  }
  for (const e of edges) {
    const otherId = e.source === node.id ? e.target : e.source;
    const other = byId.get(otherId);
    if (!other) continue;
    box.appendChild(
      el("div", { class: "edge-row" }, [
        el("div", {}, [
          el("div", { style: "font-weight:650;", text: other.short_title }),
          el("div", {
            class: "matrix-sub",
            text: e.shared_tags.length ? `Общие темы: ${e.shared_tags.join(", ")}` : "Сходство по тексту (TF-IDF)",
          }),
        ]),
        el("span", { class: "sim-score", text: pct(e.similarity) }),
      ])
    );
  }
}

/* ==================== MODALS ==================== */
function openModal(id) {
  document.getElementById(id).classList.remove("hidden");
}

function closeModal(id) {
  document.getElementById(id).classList.add("hidden");
}

async function openExportModal() {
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
      ? `Выбрано статей: ${ids.length}. Сводные выводы сверху, ниже сравнительная таблица и карточки со ссылками.`
      : `Экспорт всей библиотеки (${state.papers.length} ст.). Можно выбрать часть статей галочками.`;
    openModal("exportModal");
  } catch (err) {
    showToast(`Не удалось собрать обзор: ${err.message}`, true);
  }
}

function openEditModal(paper) {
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
  openModal("editModal");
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

function switchUploadTab(mode) {
  const isPdf = mode === "pdf";
  document.getElementById("tabUploadPdf").classList.toggle("active", isPdf);
  document.getElementById("tabPasteText").classList.toggle("active", !isPdf);
  document.getElementById("pdfForm").classList.toggle("hidden", !isPdf);
  document.getElementById("textForm").classList.toggle("hidden", isPdf);
}

function bindEvents() {
  document.getElementById("brandHomeBtn").addEventListener("click", () => setView("home"));

  for (const btn of document.querySelectorAll(".nav-tab")) {
    btn.addEventListener("click", () => setView(btn.dataset.view));
  }

  for (const btn of document.querySelectorAll("[data-jump-view]")) {
    btn.addEventListener("click", () => setView(btn.dataset.jumpView));
  }

  document.getElementById("tabUploadPdf").addEventListener("click", () => switchUploadTab("pdf"));
  document.getElementById("tabPasteText").addEventListener("click", () => switchUploadTab("text"));

  let searchTimer = null;
  document.getElementById("searchInput").addEventListener("input", (ev) => {
    state.searchQuery = ev.target.value.trim();
    window.clearTimeout(searchTimer);
    searchTimer = window.setTimeout(() => loadPapers(), 180);
  });

  document.getElementById("clearSelectionBtn").addEventListener("click", () => {
    state.selectedIds.clear();
    updateSelectionBadges();
    renderPaperList();
    if (state.view === "matrix") renderMatrix();
  });

  document.getElementById("openExportBtn").addEventListener("click", openExportModal);
  document.getElementById("matrixExportBtn").addEventListener("click", openExportModal);

  document.getElementById("copyExportBtn").addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(state.exportMarkdown);
      showToast("Текст обзора скопирован в буфер обмена.");
    } catch {
      showToast("Не удалось скопировать; используйте кнопку скачивания.", true);
    }
  });

  for (const btn of document.querySelectorAll("[data-close-modal]")) {
    btn.addEventListener("click", () => closeModal(btn.dataset.closeModal));
  }

  /* Matrix controls */
  document.getElementById("matrixSearch").addEventListener("input", renderMatrix);
  document.getElementById("matrixTagSelect").addEventListener("change", renderMatrix);
  document.getElementById("matrixSortSelect").addEventListener("change", renderMatrix);
  document.getElementById("matrixSelectedOnly").addEventListener("change", renderMatrix);
  document.getElementById("matrixSelectAll").addEventListener("change", (ev) => {
    for (const p of state.papers) {
      if (ev.target.checked) state.selectedIds.add(p.id);
      else state.selectedIds.delete(p.id);
    }
    updateSelectionBadges();
    renderMatrix();
  });

  /* Graph controls */
  document.getElementById("thresholdSlider").addEventListener("input", (ev) => {
    state.graphThreshold = parseFloat(ev.target.value);
    document.getElementById("thresholdVal").textContent = pct(state.graphThreshold);
    loadAndRenderGraph();
  });
  document.getElementById("resetGraphBtn").addEventListener("click", loadAndRenderGraph);

  /* PDF form */
  const pdfInput = document.getElementById("pdfFileInput");
  const dropzone = document.getElementById("pdfDropzone");
  pdfInput.addEventListener("change", () => {
    const file = pdfInput.files[0];
    document.getElementById("pdfFileLabel").textContent = file
      ? `Выбран файл: ${file.name} (${(file.size / 1024).toFixed(1)} КБ)`
      : "Перетащите PDF-статью сюда или нажмите, чтобы выбрать файл";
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
      document.getElementById("pdfFileLabel").textContent =
        "Перетащите PDF-статью сюда или нажмите, чтобы выбрать файл";
      await loadHealth();
      await loadTags();
      await loadPapers();
      await selectPaper(res.paper.id);
      setView("library");
      showToast(`Готово: PDF (${res.pdf_pages} стр.) разобран за ${res.duration_ms} мс.`);
    } catch (err) {
      showToast(err.message, true);
    }
  });

  /* 1-click live demo parse right from Home */
  document.getElementById("quickDemoBtn").addEventListener("click", async () => {
    switchUploadTab("text");
    fillDemoTextForm();
    document.getElementById("textForm").requestSubmit();
  });

  document.getElementById("fillDemoTextBtn").addEventListener("click", fillDemoTextForm);

  document.getElementById("textForm").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const form = ev.target;
    const rawTags = form.elements.tags.value
      .split(",")
      .map((t) => t.trim())
      .filter(Boolean);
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
      await selectPaper(res.paper.id);
      setView("library");
      showToast(`Готово: статья разобрана за ${res.duration_ms} мс и добавлена в библиотеку.`);
    } catch (err) {
      showToast(err.message, true);
    }
  });

  /* Edit form */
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
      tags: form.elements.tags.value
        .split(",")
        .map((t) => t.trim())
        .filter(Boolean),
      notes: form.elements.notes.value.trim(),
    };
    try {
      const res = await apiJson(`/api/papers/${id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      state.activePaperDetail = res.paper;
      closeModal("editModal");
      await loadTags();
      await loadPapers();
      showToast("Карточка обновлена.");
    } catch (err) {
      showToast(err.message, true);
    }
  });
}

async function init() {
  bindEvents();
  const params = new URLSearchParams(window.location.search);
  const initialView = params.get("view") || "home";
  const initialPaper = params.get("paper") ? parseInt(params.get("paper"), 10) : null;

  await loadHealth();
  await loadTags();
  await loadPapers();
  if (initialPaper) {
    await selectPaper(initialPaper);
  }
  setView(initialView, false);
}

init().catch((err) => showToast(`Ошибка запуска: ${err.message}`, true));
