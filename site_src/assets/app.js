const state = {
  category: "all",
  query: "",
  items: [],
  catalog: null,
};

const $ = (sel) => document.querySelector(sel);

function apiBase() {
  // Works for both docs/ at domain root and project Pages (/repo/).
  const path = location.pathname.replace(/\/[^/]*$/, "/");
  return new URL("./api/v1/", location.origin + path).href;
}

async function fetchJson(url) {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`${res.status} ${url}`);
  return res.json();
}

function matches(item, q) {
  if (!q) return true;
  const hay = `${item.title} ${item.snippet} ${item.category}`.toLowerCase();
  return hay.includes(q);
}

function renderList() {
  const q = state.query.trim().toLowerCase();
  const filtered = state.items.filter((item) => {
    if (state.category !== "all" && item.category !== state.category) return false;
    return matches(item, q);
  });

  $("#result-count").textContent = `${filtered.length} item${filtered.length === 1 ? "" : "s"}`;
  const ul = $("#results");
  ul.innerHTML = "";

  for (const item of filtered) {
    const li = document.createElement("li");
    li.className = "result";
    li.tabIndex = 0;
    li.innerHTML = `
      <div class="result-top">
        <span class="badge">${item.category}</span>
        <span class="muted">${item.pub_date ? escapeHtml(item.pub_date) : ""}</span>
      </div>
      <h3>${escapeHtml(item.title)}</h3>
      <p>${escapeHtml(item.snippet || "")}</p>
    `;
    const open = () => showDetail(item);
    li.addEventListener("click", open);
    li.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        open();
      }
    });
    ul.appendChild(li);
  }
}

function escapeHtml(s) {
  return String(s)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

async function showDetail(card) {
  $("#list-view").classList.add("hidden");
  $("#list-view").hidden = true;
  const detail = $("#detail-view");
  detail.classList.remove("hidden");
  detail.hidden = false;
  $("#article").innerHTML = `<p class="muted">Loading…</p>`;

  const url = new URL(`./${card.category}/${card.id}.json`, apiBase()).href;
  history.replaceState({ view: "detail", category: card.category, id: card.id }, "", `#/${card.category}/${card.id}`);

  try {
    const item = await fetchJson(url);
    const links = [];
    if (item.final_url) links.push(`<a href="${escapeHtml(item.final_url)}" target="_blank" rel="noopener">Source</a>`);
    if (item.source_url && item.source_url !== item.final_url) {
      links.push(`<a href="${escapeHtml(item.source_url)}" target="_blank" rel="noopener">Campaign</a>`);
    }
    links.push(`<a href="${escapeHtml(url)}" target="_blank" rel="noopener">JSON</a>`);

    $("#article").innerHTML = `
      <span class="badge">${escapeHtml(item.category)}</span>
      <h2>${escapeHtml(item.title)}</h2>
      <div class="meta-row">
        ${item.author ? escapeHtml(item.author) + " · " : ""}
        ${item.pub_date ? escapeHtml(item.pub_date) + " · " : ""}
        ${item.content_chars?.toLocaleString?.() || item.content?.length || 0} characters
      </div>
      <div class="links">${links.join("")}</div>
      <div class="body">${escapeHtml(item.content || "")}</div>
    `;
  } catch (err) {
    $("#article").innerHTML = `<p>Failed to load item: ${escapeHtml(err.message)}</p>`;
  }
}

function showList() {
  $("#detail-view").classList.add("hidden");
  $("#detail-view").hidden = true;
  $("#list-view").classList.remove("hidden");
  $("#list-view").hidden = false;
  history.replaceState({ view: "list" }, "", "#/");
}

async function boot() {
  const base = apiBase();
  try {
    const [catalog, search] = await Promise.all([
      fetchJson(new URL("./index.json", base).href),
      fetchJson(new URL("./search-index.json", base).href),
    ]);
    state.catalog = catalog;
    state.items = search.items || [];

    const parts = Object.entries(catalog.categories || {})
      .map(([k, v]) => `${k}: ${v.count}`)
      .join(" · ");
    $("#catalog-meta").textContent = `${catalog.total_items} items · ${parts} · ${catalog.generated_at}`;
    $("#catalog-link").href = new URL("./index.json", base).href;

    renderList();

    const hash = location.hash.replace(/^#\/?/, "");
    if (hash) {
      const [category, id] = hash.split("/");
      const card = state.items.find((i) => i.category === category && i.id === id);
      if (card) showDetail(card);
    }
  } catch (err) {
    $("#catalog-meta").textContent = `Failed to load API: ${err.message}`;
    $("#results").innerHTML = `<li class="result"><p>Could not load <code>api/v1/search-index.json</code>. Run <code>python build_site.py</code> first.</p></li>`;
  }
}

$("#q").addEventListener("input", (e) => {
  state.query = e.target.value;
  renderList();
});

document.querySelectorAll(".chip").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".chip").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    state.category = btn.dataset.cat;
    renderList();
  });
});

$("#back").addEventListener("click", showList);

boot();
