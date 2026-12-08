(() => {
  "use strict";

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));
  const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const fmtNum = (n) => n >= 1e6 ? (n / 1e6).toFixed(2) + "M" : n >= 1e3 ? (n / 1e3).toFixed(1) + "K" : String(n || 0);
  const fmtSize = (b) => {
    if (!b) return "0 B";
    if (b >= 1073741824) return (b / 1073741824).toFixed(2) + " GB";
    if (b >= 1048576) return (b / 1048576).toFixed(1) + " MB";
    return Math.max(1, Math.round(b / 1024)) + " KB";
  };
  const patchNum = (v) => {
    const m = /^4\.1\.(\d+)$/.exec(v || "");
    return m ? Number(m[1]) : -1;
  };
  const CAT_CN = {
    "Bots": "Bot AI", "Other": "其他", "Overhauls": "综合改动", "UI": "界面",
    "Retextures": "材质", "Scripting": "脚本", "Items": "物品", "Quests": "任务",
    "Traders": "商人", "Weapons": "武器", "Maps": "地图", "Audio": "音频",
    "Gear": "装备", "Locales": "本地化", "Tools": "工具", "Clothing": "服装",
    "Equipment": "装备", "Hideout": "藏身处", "Models": "模型", "Locations": "地点",
    "Barter": "交易", "Keys": "钥匙", "Containers": "容器",
  };
  const CAT_ORDER = [
    "Overhauls", "Bots", "Items", "Weapons", "Gear", "Equipment", "Clothing", "Quests",
    "Traders", "Hideout", "Maps", "Locations", "UI", "Tools", "Scripting", "Retextures",
    "Models", "Audio", "Locales", "Barter", "Keys", "Containers", "Other",
  ];
  const svgIcon = (body) => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${body}</svg>`;
  const CAT_ICON = {
    Overhauls: svgIcon('<circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3M4.9 4.9 7 7M17 17l2.1 2.1M19.1 4.9 17 7M7 17l-2.1 2.1"/>'),
    Bots: svgIcon('<rect x="5" y="8" width="14" height="10" rx="2"/><path d="M12 4v4M9 13h.01M15 13h.01M9 17h6"/>'),
    Items: svgIcon('<path d="M8 8V6a4 4 0 0 1 8 0v2"/><rect x="5" y="8" width="14" height="12" rx="2"/><path d="M9 12h6"/>'),
    Weapons: svgIcon('<circle cx="12" cy="12" r="7"/><path d="M12 2v4M12 18v4M2 12h4M18 12h4"/>'),
    Gear: svgIcon('<path d="M12 3 5 6v5c0 4.5 3 8 7 10 4-2 7-5.5 7-10V6l-7-3Z"/>'),
    Equipment: svgIcon('<path d="M12 3 5 6v5c0 4.5 3 8 7 10 4-2 7-5.5 7-10V6l-7-3Z"/>'),
    Clothing: svgIcon('<path d="m8 4-4 3 2 3 2-1v11h8V9l2 1 2-3-4-3-2 2h-4L8 4Z"/>'),
    Quests: svgIcon('<rect x="6" y="4" width="12" height="17" rx="2"/><path d="M9 4h6v3H9zM9 11h6M9 15h6"/>'),
    Traders: svgIcon('<rect x="3" y="6" width="18" height="12" rx="2"/><circle cx="12" cy="12" r="2.5"/><path d="M6 9v6M18 9v6"/>'),
    Hideout: svgIcon('<path d="m4 11 8-7 8 7v8a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2v-8Z"/><path d="M9 21v-6h6v6"/>'),
    Maps: svgIcon('<path d="m3 6 6-3 6 3 6-3v15l-6 3-6-3-6 3V6Z"/><path d="M9 3v15M15 6v15"/>'),
    Locations: svgIcon('<path d="M12 21s7-6 7-11a7 7 0 1 0-14 0c0 5 7 11 7 11Z"/><circle cx="12" cy="10" r="2.5"/>'),
    UI: svgIcon('<rect x="3" y="4" width="18" height="12" rx="1.5"/><path d="M8 20h8M12 16v4"/>'),
    Tools: svgIcon('<path d="M14 7a4 4 0 0 0-5 5l-6 6 2 2 6-6a4 4 0 0 0 5-5l-3 3-2-2 3-3Z"/>'),
    Scripting: svgIcon('<path d="m9 8-5 4 5 4M15 8l5 4-5 4"/>'),
    Retextures: svgIcon('<path d="m12 3 9 5-9 5-9-5 9-5Z"/><path d="m3 13 9 5 9-5"/>'),
    Models: svgIcon('<path d="m12 3 8 4.5v9L12 21l-8-4.5v-9L12 3Z"/><path d="m4 7.5 8 4.5 8-4.5M12 12v9"/>'),
    Audio: svgIcon('<path d="M4 14v-2a8 8 0 0 1 16 0v2"/><rect x="3" y="14" width="4" height="6" rx="1.5"/><rect x="17" y="14" width="4" height="6" rx="1.5"/>'),
    Locales: svgIcon('<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18"/>'),
    Barter: svgIcon('<path d="m8 12 2 2 4-4 2 2M3 12l4-4 3 3M21 12l-4-4-3 3"/>'),
    Keys: svgIcon('<circle cx="8" cy="12" r="4"/><path d="M12 12h9M17 12v4M20 12v3"/>'),
    Containers: svgIcon('<rect x="3" y="4" width="18" height="5" rx="1"/><path d="M5 9v10a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V9M10 13h4"/>'),
    Other: svgIcon('<rect x="4" y="4" width="16" height="16" rx="2"/><path d="M8 9h8M8 13h8M8 17h5"/>'),
  };
  const CAT_ALL_ICON = svgIcon('<rect x="4" y="4" width="7" height="7" rx="1"/><rect x="13" y="4" width="7" height="7" rx="1"/><rect x="4" y="13" width="7" height="7" rx="1"/><rect x="13" y="13" width="7" height="7" rx="1"/>');
  const PAGE_SIZE = 50;
  const loadedThumbs = new Set();

  const state = {
    mods: [],
    forgeMods: [],
    oddbaMods: [],
    oddbaBoards: [],
    oddbaLoggedIn: false,
    byId: new Map(),
    snapshot: "",
    target: "4.1.6",
    page: 1,
    query: "",
    categories: new Set(),
    fikaOnly: false,
    fikaNoOnly: false,
    fikaUnknownOnly: false,
    favOnly: false,
    selectedOnly: false,
    sort: "downloads",
    sortDir: "desc",
    selected: new Set(),
    queue: [],
    running: false,
    paused: false,
    boost: false,
    concurrency: 3,
    speedCap: 0,
    netSpeed: 0,
    qView: "pending",
    dragging: false,
    recentDone: new Map(),
    recentTimer: null,
    conflictAck: false,
    statusTimer: null,
    updateTimer: null,
    folder: "",
    hidden: new Set(),
    favorites: new Set(),
    showHidden: false,
    list: { exists: false, path: "", ext: ".sptmodlist", name: "", created_at: "", updated_at: "", items: [], auto: true },
  };

  const el = {
    search: $("#search"),
    themeToggle: $("#themeToggle"),
    listBtn: $("#listBtn"),
    folderBtn: $("#folderBtn"),
    updateBtn: $("#updateBtn"),
    appUpdateBtn: $("#appUpdateBtn"),
    appUpdateBar: $("#appUpdateBar"),
    appUpdateGo: $("#appUpdateGo"),
    appUpdateClose: $("#appUpdateClose"),
    appUpdateLatest: $("#appUpdateLatest"),
    appUpdateCurrent: $("#appUpdateCurrent"),
    catList: $("#catList"),
    fikaOnly: $("#fikaOnly"),
    fikaNoOnly: $("#fikaNoOnly"),
    fikaUnknownOnly: $("#fikaUnknownOnly"),
    favOnly: $("#favOnly"),
    selectedOnly: $("#selectedOnly"),
    resultCount: $("#resultCount"),
    filterHint: $("#filterHint"),
    sort: $("#sort"),
    sortDir: $("#sortDir"),
    modList: $("#modList"),
    pager: $("#pager"),
    pageJump: $("#pageJump"),
    pageJumpWrap: $("#pageJumpWrap"),
    selectVisible: $("#selectVisible"),
    selectFiltered: $("#selectFiltered"),
    clearSelection: $("#clearSelection"),
    directDownloadBtn: $("#directDownloadBtn"),
    folderPath: $("#folderPath"),
    resetFilters: $("#resetFilters"),
    statusText: $("#statusText"),
    statusQueue: $("#statusQueue"),
    queueOpenBtn: $("#queueOpenBtn"),
    statusTarget: $("#statusTarget"),
    selMain: $("#selMain"),
    selSub: $("#selSub"),
    selConflicts: $("#selConflicts"),
    selectionbar: $("#selectionbar"),
    selListBtn: $("#selListBtn"),
    selQueueBtn: $("#selQueueBtn"),
    queuePanel: $("#queuePanel"),
    queueSummary: $("#queueSummary"),
    queueBody: $("#queueBody"),
    queueFoot: $("#queueFoot"),
    boostToggle: $("#boostToggle"),
    concurrencyInput: $("#concurrencyInput"),
    effHint: $("#effHint"),
    closeQueue: $("#closeQueue"),
    scrim: $("#scrim"),
    overlay: $("#overlay"),
    modal: $("#modal"),
    toasts: $("#toasts"),
    sidebar: $("#sidebar"),
    sidebarToggle: $("#sidebarToggle"),
    snapshot: $("#snapshot"),
    dataCount: $("#dataCount"),
    showHidden: $("#showHidden"),
    hiddenCount: $("#hiddenCount"),
    fikaCount: $("#fikaCount"),
    fikaNoCount: $("#fikaNoCount"),
    fikaUnknownCount: $("#fikaUnknownCount"),
    favCount: $("#favCount"),
    selectedCount: $("#selectedCount"),
    selListLabel: $("#selListLabel"),
    selQueueLabel: $("#selQueueLabel"),
    listFileInput: $("#listFileInput"),
  };

  /* ---------- theme ---------- */
  function initTheme() {
    const saved = localStorage.getItem("forge-theme");
    const prefersDark = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
    document.documentElement.dataset.theme = saved || (prefersDark ? "dark" : "light");
  }
  function toggleTheme() {
    const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    localStorage.setItem("forge-theme", next);
  }

  /* ---------- hidden mods ---------- */
  function initHidden() {
    try {
      const arr = JSON.parse(localStorage.getItem("forge-hidden") || "[]");
      state.hidden = new Set((Array.isArray(arr) ? arr : []).map(Number).filter((n) => Number.isFinite(n)));
    } catch (_) {
      state.hidden = new Set();
    }
    state.showHidden = localStorage.getItem("forge-show-hidden") === "1";
    el.showHidden.checked = state.showHidden;
    el.hiddenCount.textContent = String(state.hidden.size);
  }
  function saveHidden() {
    localStorage.setItem("forge-hidden", JSON.stringify(Array.from(state.hidden)));
    el.hiddenCount.textContent = String(state.hidden.size);
  }
  function toggleHidden(id) {
    const m = state.byId.get(id);
    if (!m) return;
    if (state.hidden.has(id)) {
      state.hidden.delete(id);
      toast(`已取消隐藏 ${m.name_cn || m.name}`);
    } else {
      state.hidden.add(id);
      state.selected.delete(id);
      state.conflictAck = false;
      toast(`已隐藏 ${m.name_cn || m.name}，可在侧栏勾选“隐藏的mod”查看`, "warn");
    }
    saveHidden();
    state.page = 1;
    render();
  }

  /* ---------- favorites ---------- */
  function initFavorites() {
    try {
      const arr = JSON.parse(localStorage.getItem("forge-favorites") || "[]");
      state.favorites = new Set((Array.isArray(arr) ? arr : []).map(Number).filter((n) => Number.isFinite(n)));
    } catch (_) {
      state.favorites = new Set();
    }
    el.favOnly.checked = state.favOnly;
  }
  function saveFavorites() {
    localStorage.setItem("forge-favorites", JSON.stringify(Array.from(state.favorites)));
  }
  function toggleFavorite(id) {
    const m = state.byId.get(id);
    if (!m) return;
    if (state.favorites.has(id)) {
      state.favorites.delete(id);
      toast(`已取消收藏 ${m.name_cn || m.name}`);
    } else {
      state.favorites.add(id);
      toast(`已收藏 ${m.name_cn || m.name}`);
    }
    saveFavorites();
    state._keepScroll = true;
    render();
    state._keepScroll = false;
    const btn = el.modal.querySelector(`[data-fav="${id}"]`);
    if (btn) {
      const active = state.favorites.has(id);
      btn.classList.toggle("active", active);
      btn.title = active ? "取消收藏" : "收藏此mod";
      btn.setAttribute("aria-label", btn.title);
    }
  }

  /* ---------- data ---------- */
  const ODDBA_BOARD_CAT = {
    "独立物品道具": "Items",
    "语言环境": "Locales",
    "贸易商": "Traders",
    "Bots数据": "Bots",
    "战局地图": "Maps",
    "任务": "Quests",
    "藏身处": "Hideout",
    "武器皮肤": "Retextures",
    "物品道具皮肤": "Retextures",
    "服装防具皮肤": "Retextures",
    "人物皮肤": "Retextures",
    "环境美化皮肤": "Retextures",
    "配件皮肤": "Retextures",
    "MG-Mod专区": "Overhauls",
    "超级模块衍生专区": "Overhauls",
    "Neko Manager": "Tools",
  };
  const ODDBA_CAT_RULES = [
    [/皮肤|材质|贴图|模型|外观|retexture|model/i, "Retextures"],
    [/语言|汉化|本地化|翻译|locale/i, "Locales"],
    [/地图|战局|map/i, "Maps"],
    [/任务|quest/i, "Quests"],
    [/藏身处|hideout/i, "Hideout"],
    [/bots?|scav|pmc|\bai\b/i, "Bots"],
    [/界面|启动器|launcher|\bui\b|hud/i, "UI"],
    [/音效|音频|声音|降噪|audio/i, "Audio"],
    [/商人|贸易|交易商|trader/i, "Traders"],
    [/武器|枪械|弹药|瞄具|弹匣|weapon/i, "Weapons"],
    [/防具|护甲|服装|衣服|背包|胸挂|头盔|clothing/i, "Clothing"],
    [/物品|道具|容器|item|container/i, "Items"],
    [/工具|管理器|助手|tool|manager/i, "Tools"],
    [/综合|大修|整合|overhaul/i, "Overhauls"],
  ];
  function oddbaCategory(o) {
    const hay = `${o.title || ""} ${(o.tags || []).join(" ")}`;
    for (const [re, cat] of ODDBA_CAT_RULES) {
      if (re.test(hay)) return cat;
    }
    return ODDBA_BOARD_CAT[o.board] || "Other";
  }

  function mapOddba(o) {
    const files = o.files || [];
    const cover = o.cover && !o.cover.includes("/sns/images/bg/") ? o.cover : "";
    return {
      id: Number(o.post_id),
      source: "oddba",
      name: o.display_name || o.title || "",
      name_cn: o.display_name || o.title || "",
      author: o.author || "",
      summary_cn: o.summary || o.snippet || "",
      teaser: "",
      category: "__oddba__",
      oddba_board: o.board || "",
      oddba_cat: oddbaCategory(o),
      oddba_kind: o.kind || "original",
      version: o.version || "",
      spt_version: o.spt_version || "",
      views: Number(o.views) || 0,
      comments: Number(o.comments) || 0,
      likes: Number(o.likes) || 0,
      collects: Number(o.collects) || 0,
      size_bytes: Number(o.size_bytes) || 0,
      file_count: Number(o.file_count) || 0,
      file_downloads: files.reduce((s, f) => s + (Number(f.downloads) || 0), 0),
      files,
      netdisk: o.netdisk || [],
      coins: Number(o.coins) || 0,
      paid: !!o.paid,
      unlocked: !!o.has_access || !!o.paid,
      need_comment: !!o.need_comment,
      login_required: !!o.login_required,
      open_files: Number(o.open_files) || 0,
      has_netdisk: !!o.has_netdisk || (o.netdisk || []).length > 0,
      need_login: !!o.need_login,
      url: o.url || "",
      cover,
      updated_at: o.updated_at || o.post_date || "",
      created_at: o.post_date || "",
      tags: o.tags || [],
      fika: false,
    };
  }

  async function loadData() {
    const [res, oddbaRes] = await Promise.all([
      fetch("/api/mods", { cache: "no-store" }),
      fetch("/api/oddba", { cache: "no-store" }).catch(() => null),
    ]);
    if (!res.ok) throw new Error("HTTP " + res.status);
    const payload = await res.json();
    state.forgeMods = payload.mods || [];
    let oddbaMods = [];
    if (oddbaRes && oddbaRes.ok) {
      const op = await oddbaRes.json();
      oddbaMods = (op.mods || []).map(mapOddba);
      state.oddbaBoards = (op.boards || []).filter((b) => (b.kept || 0) > 0);
      state.oddbaLoggedIn = !!op.logged_in;
    }
    state.oddbaMods = oddbaMods;
    state.mods = state.forgeMods.concat(oddbaMods);
    for (const m of state.mods) m.fika_state = fikaState(m);
    state.byId = new Map(state.mods.map((m) => [m.id, m]));
    const valid = new Set(state.mods.map((m) => m.id));
    state.hidden = new Set([...state.hidden].filter((id) => valid.has(id)));
    saveHidden();
    state.favorites = new Set([...state.favorites].filter((id) => valid.has(id)));
    saveFavorites();
    state.snapshot = payload.snapshot || "";
    el.snapshot.textContent = formatTime(state.snapshot);
    el.dataCount.textContent = String(state.forgeMods.length);
    renderCategories();
    render();
    loadStatus();
    fetchList().catch(() => {});
  }
  function formatTime(iso) {
    if (!iso) return "--";
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return "--";
    const p = (n) => String(n).padStart(2, "0");
    return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`;
  }

  /* ---------- version helpers ---------- */
  function resolveVersion(mod, target = state.target) {
    const best = mod.best || {};
    if (best[target]) {
      const v = (mod.versions || []).find((x) => x.version === best[target]) || null;
      return { version: best[target], obj: v, exact: true };
    }
    const keys = Object.keys(best).sort((a, b) => patchNum(b) - patchNum(a));
    if (!keys.length) return { version: null, obj: null, exact: false };
    const fallback = keys[0];
    const v = (mod.versions || []).find((x) => x.version === best[fallback]) || null;
    return { version: best[fallback], obj: v, exact: false, from: fallback };
  }
  function versionObj(mod, version) {
    return (mod.versions || []).find((x) => x.version === version) || null;
  }
  // Fika 兼容性三态：yes=站点标注兼容；no=有版本被明确标为 incompatible；
  // unknown=站点没给过声明（含 ODDBA 全部条目，以及 spmod 里各版本只标 unknown 的）。
  // 未知必须独立成类，不能并进“不兼容”。
  function fikaState(m) {
    if (!m || m.source === "oddba") return "unknown";
    if (m.fika === true) return "yes";
    if ((m.versions || []).some((v) => String(v.fika) === "incompatible")) return "no";
    return "unknown";
  }
  const FIKA_CN = { yes: "兼容", no: "不兼容", unknown: "未知" };
  function depsOf(mod, version) {
    const d = mod.deps?.[version];
    if (!d) return { dep_ids: [], deps: [], constraint: null };
    return { dep_ids: d.dep_ids || [], deps: d.deps || [], constraint: d.constraint || null };
  }
  function sptRangeLabel(mod) {
    const keys = Object.keys(mod.best || {}).sort((a, b) => patchNum(a) - patchNum(b));
    if (!keys.length) return "4.1.x";
    const nums = keys.map(patchNum).filter((n) => n >= 0);
    if (!nums.length) return "4.1.x";
    const min = Math.min(...nums), max = Math.max(...nums);
    if (min === 0 && max === 6) return "4.1.x";
    if (min === max) return "4.1." + min;
    if (max === 6) return "4.1." + min + "+";
    return "4.1." + min + "–4.1." + max;
  }
  function modSize(mod) {
    if (mod.source === "oddba") return Number(mod.size_bytes) || 0;
    const r = resolveVersion(mod);
    return r.obj?.size || 0;
  }
  function modVersionLabel(mod) {
    const r = resolveVersion(mod);
    if (!r.version) return "无版本";
    return "v" + r.version;
  }

  /* ---------- filters / list ---------- */
  function filteredMods() {
    const q = state.query.trim().toLowerCase();
    const cats = [...state.categories];
    const forgeAll = cats.includes("__forge__");
    const oddbaAll = cats.includes("__oddba__");
    const forgeTyped = cats.filter((c) => c.startsWith("__forge__:")).map((c) => c.slice(10));
    const oddbaTyped = cats.filter((c) => c.startsWith("__oddba__:")).map((c) => c.slice(10));
    const plainTypes = cats.filter((c) =>
      c !== "__forge__" && c !== "__oddba__" && !c.startsWith("__forge__:") && !c.startsWith("__oddba__:"));
    const out = state.mods.filter((m) => {
      if (m.source === "oddba") {
        if (cats.length) {
          if (oddbaAll) {
            /* 二级 oddba：全部 */
          } else if (oddbaTyped.length) {
            if (!oddbaTyped.includes(m.oddba_cat)) return false;
          } else if (plainTypes.length) {
            if (!plainTypes.includes(m.oddba_cat)) return false;
          } else {
            return false;
          }
        }
      } else {
        if (cats.length) {
          if (forgeAll) {
            /* 二级 spmod：全部 */
          } else if (forgeTyped.length) {
            if (!forgeTyped.includes(m.category)) return false;
          } else if (plainTypes.length) {
            if (!plainTypes.includes(m.category)) return false;
          } else {
            return false;
          }
        }
      }
      if (state.fikaOnly && m.fika_state !== "yes") return false;
      if (state.fikaNoOnly && m.fika_state !== "no") return false;
      if (state.fikaUnknownOnly && m.fika_state !== "unknown") return false;
      if (state.favOnly && !state.favorites.has(m.id)) return false;
      if (state.selectedOnly && !state.selected.has(m.id)) return false;
      // “隐藏的mod”是独立类型筛选：只看已隐藏，不与正常 mod 混合
      if (state.showHidden) {
        if (!state.hidden.has(m.id)) return false;
      } else if (state.hidden.has(m.id)) {
        return false;
      }
      if (q) {
        const hay = m.source === "oddba"
          ? `${m.name} ${m.author} ${m.summary_cn} ${m.oddba_board} ${CAT_CN[m.oddba_cat] || m.oddba_cat} ${(m.tags || []).join(" ")}`.toLowerCase()
          : `${m.name} ${m.name_cn || ""} ${m.author || ""} ${m.summary_cn || ""} ${m.teaser || ""} ${m.category}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
    const dir = state.sortDir === "asc" ? 1 : -1;
    const num = (v) => { const n = Number(v); return Number.isFinite(n) ? n : 0; };
    const isO = (m) => m.source === "oddba";
    const dl = (m) => isO(m) ? (m.file_downloads || m.views || 0) : num(m.downloads);
    const fav = (m) => isO(m) ? num(m.collects) : num(m.favourites ?? m.favourites_count);
    const end = (m) => isO(m) ? num(m.likes) : num(m.endorsements ?? m.endorsements_count);
    const size = (m) => isO(m) ? num(m.size_bytes) : modSize(m);
    const stamp = (m, key) => {
      if (isO(m)) return key === "newest" ? (m.created_at || "") : (m.updated_at || m.created_at || "");
      if (key === "newest") return m.created_at || m.published_at || "";
      const r = resolveVersion(m);
      return m.updated_at || r.obj?.published_at || "";
    };
    out.sort((a, b) => {
      if (state.sort === "name") return String(a.name_cn || a.name || "").localeCompare(String(b.name_cn || b.name || ""), "zh") * dir;
      if (state.sort === "size") return (size(a) - size(b)) * dir;
      if (state.sort === "deps") {
        const da = isO(a) ? 0 : depsOf(a, resolveVersion(a).version).dep_ids.length;
        const db = isO(b) ? 0 : depsOf(b, resolveVersion(b).version).dep_ids.length;
        return (da - db) * dir;
      }
      if (state.sort === "newest") {
        return stamp(a, "newest").localeCompare(stamp(b, "newest")) * dir
          || (num(a.id) - num(b.id)) * dir;
      }
      if (state.sort === "updated") {
        return stamp(a, "updated").localeCompare(stamp(b, "updated")) * dir
          || (num(a.id) - num(b.id)) * dir;
      }
      if (state.sort === "favourites") return (fav(a) - fav(b)) * dir;
      if (state.sort === "endorsements") return (end(a) - end(b)) * dir;
      return (dl(a) - dl(b)) * dir;
    });
    return out;
  }

  function renderCategories() {
    const catsSel = [...state.categories];
    const ctxForge = catsSel.some((c) => c === "__forge__" || c.startsWith("__forge__:"));
    const ctxOddba = catsSel.some((c) => c === "__oddba__" || c.startsWith("__oddba__:"));
    const mode = ctxForge && !ctxOddba ? "forge" : ctxOddba && !ctxForge ? "oddba" : "all";

    const forgeCounts = new Map();
    for (const m of state.forgeMods) forgeCounts.set(m.category, (forgeCounts.get(m.category) || 0) + 1);
    const oddbaCounts = new Map();
    for (const m of state.oddbaMods) {
      const cat = m.oddba_cat || "Other";
      oddbaCounts.set(cat, (oddbaCounts.get(cat) || 0) + 1);
    }
    const counts = new Map();
    if (mode !== "oddba") {
      for (const [k, v] of forgeCounts) counts.set(k, (counts.get(k) || 0) + v);
    }
    if (mode !== "forge") {
      for (const [k, v] of oddbaCounts) counts.set(k, (counts.get(k) || 0) + v);
    }
    const ordered = Array.from(counts.keys()).sort((a, b) => {
      const diff = (counts.get(b) || 0) - (counts.get(a) || 0);
      if (diff) return diff;
      const ia = CAT_ORDER.indexOf(a), ib = CAT_ORDER.indexOf(b);
      if (ia !== -1 && ib !== -1) return ia - ib;
      if (ia !== -1) return -1;
      if (ib !== -1) return 1;
      return String(CAT_CN[a] || a).localeCompare(String(CAT_CN[b] || b), "zh");
    });
    const allActive = state.categories.size === 0;
    let html = `<button class="side-item cat-item ${allActive ? "active" : ""}" data-cat="all"><span class="cat-ico">${CAT_ALL_ICON}</span><span class="cat-name">全部</span><span class="count">${state.mods.length}</span></button>`;

    // 2 级：spmod → oddba；3 级类型随选中的二级只显示该来源的分类
    const forgeAll = state.categories.has("__forge__");
    html += `<button class="side-item cat-item cat-level2 ${forgeAll ? "active" : ""}" data-cat="__forge__"><span class="cat-ico">${CAT_ICON.Other || CAT_ALL_ICON}</span><span class="cat-name">spmod</span><span class="count">${state.forgeMods.length}</span></button>`;
    if (state.oddbaMods.length) {
      const oddbaAll = state.categories.has("__oddba__");
      html += `<button class="side-item cat-item cat-level2 ${oddbaAll ? "active" : ""}" data-cat="__oddba__"><span class="cat-ico">${CAT_ICON.Other || CAT_ALL_ICON}</span><span class="cat-name">oddba</span><span class="count">${state.oddbaMods.length}</span></button>`;
    }
    const prefix = mode === "forge" ? "__forge__:" : mode === "oddba" ? "__oddba__:" : "";
    for (const cat of ordered) {
      const key = prefix + cat;
      const active = state.categories.has(key);
      const countHtml = `<span class="count">${counts.get(cat) || 0}</span>`;
      html += `<button class="side-item cat-item cat-sub ${active ? "active" : ""}" data-cat="${esc(key)}"><span class="cat-ico">${CAT_ICON[cat] || CAT_ICON.Other}</span><span class="cat-name">${esc(CAT_CN[cat] || cat)}</span>${countHtml}</button>`;
    }
    el.catList.innerHTML = html;
  }

  function jumpToMod(targetId, fromId = null) {
    const target = state.byId.get(targetId);
    if (!target) return;
    let list = filteredMods();
    if (!list.some((m) => m.id === targetId)) {
      state.query = "";
      state.categories.clear();
      state.fikaOnly = false;
      state.fikaNoOnly = false;
      state.fikaUnknownOnly = false;
      state.favOnly = false;
      state.selectedOnly = false;
      // 目标本身隐藏时才切到“只看隐藏”，否则保持正常列表，避免跳转目标被筛掉
      state.showHidden = state.hidden.has(targetId);
      el.search.value = "";
      el.fikaOnly.checked = false;
      el.fikaNoOnly.checked = false;
      el.fikaUnknownOnly.checked = false;
      el.favOnly.checked = false;
      el.selectedOnly.checked = false;
      el.showHidden.checked = state.showHidden;
      localStorage.setItem("forge-show-hidden", state.showHidden ? "1" : "0");
      renderCategories();
      list = filteredMods();
    }
    const idx = list.findIndex((m) => m.id === targetId);
    if (idx < 0) { toast("目标 mod 不在当前数据里", "warn"); return; }
    state._jumpFrom = fromId;
    state._jumpTarget = targetId;
    state.page = Math.floor(idx / PAGE_SIZE) + 1;
    render();
    const row = el.modList.querySelector(`.mod-row[data-id="${targetId}"]`);
    if (!row) return;
    row.scrollIntoView({ block: "center", behavior: "smooth" });
    row.classList.add("jump-target");
    setTimeout(() => row.classList.remove("jump-target"), 2400);
  }

  function conflictMap() {
    const map = new Map();
    for (const sid of state.selected) {
      const m = state.byId.get(sid);
      if (!m) continue;
      for (const c of (m.conflicts || [])) {
        const cid = typeof c === "number" ? c : c.id;
        if (!cid || !state.byId.has(cid)) continue;
        if (!map.has(cid)) map.set(cid, new Set());
        map.get(cid).add(m.name_cn || m.name);
        if (state.selected.has(cid)) {
          if (!map.has(sid)) map.set(sid, new Set());
          map.get(sid).add(state.byId.get(cid).name_cn || state.byId.get(cid).name);
        }
      }
    }
    return map;
  }
  function pairsInSet(set) {
    const out = [], seen = new Set();
    for (const id of set) {
      const m = state.byId.get(id);
      if (!m) continue;
      for (const c of (m.conflicts || [])) {
        const cid = typeof c === "number" ? c : c.id;
        if (!cid || !set.has(cid)) continue;
        const key = [id, cid].sort((a, b) => a - b).join("-");
        if (seen.has(key)) continue;
        seen.add(key);
        out.push([id, cid]);
      }
    }
    return out;
  }
  function collectMissing(ids) {
    const missing = new Set();
    const seen = new Set();
    const visit = (id) => {
      if (seen.has(id)) return;
      seen.add(id);
      const m = state.byId.get(id);
      if (!m) return;
      const r = resolveVersion(m);
      for (const d of depsOf(m, r.version).dep_ids) {
        if (!state.byId.has(d)) continue;
        if (!ids.has(d)) missing.add(d);
        visit(d);
      }
    };
    for (const id of ids) visit(id);
    return missing;
  }

  function buildPlan(ids) {
    const nodes = new Set(ids);
    const missing = new Set();
    const add = (id) => {
      const m = state.byId.get(id);
      if (!m) return;
      const r = resolveVersion(m);
      for (const d of depsOf(m, r.version).dep_ids) {
        if (!state.byId.has(d)) continue;
        if (!ids.has(d)) missing.add(d);
        if (!nodes.has(d)) { nodes.add(d); add(d); }
      }
    };
    for (const id of ids) add(id);
    const order = [], seen = new Set(), temp = new Set();
    const dfs = (id) => {
      if (seen.has(id) || temp.has(id)) return;
      temp.add(id);
      const m = state.byId.get(id);
      if (m) {
        const r = resolveVersion(m);
        for (const d of depsOf(m, r.version).dep_ids) if (nodes.has(d)) dfs(d);
      }
      temp.delete(id);
      seen.add(id);
      order.push(id);
    };
    for (const id of ids) dfs(id);
    for (const id of missing) dfs(id);
    return { order, missing, nodes };
  }

  /* ---------- ODDBA 行（方案 C：混合） ---------- */
  const ODDBA_KIND_CN = { original: "原创", translation: "汉化", port: "移植", improved: "改进" };

  function oddbaRow(m) {
    const fav = state.favorites.has(m.id);
    const hidden = state.hidden.has(m.id);
    const sel = state.selected.has(m.id);
    const initial = esc((m.name || "?")[0]);
    const cover = m.cover
      ? `<img src="${esc(m.cover)}" alt="" loading="lazy" referrerpolicy="no-referrer" onerror="this.style.display='none';this.nextElementSibling.style.display='block'"><span class="ph" style="display:none">${initial}</span>`
      : `<span class="ph">${initial}</span>`;
    const kind = m.oddba_kind || "original";
    const meta = [];
    if (m.version) meta.push(`<span class="m-version"><i>版本：</i>${esc(m.version)}</span>`);
    meta.push(`<span class="m-author"><i>作者：</i>${esc(m.author || "未知")}</span>`);
    meta.push(`<span class="m-views"><i>浏览：</i>${fmtNum(m.views)}</span>`);
    meta.push(`<span class="m-reply"><i>回复：</i>${fmtNum(m.comments)}</span>`);
    if (m.size_bytes) meta.push(`<span class="m-size"><i>大小：</i>${fmtSize(m.size_bytes)}</span>`);
    else if (m.file_count) meta.push(`<span class="m-size"><i>附件：</i>${m.file_count} 个</span>`);
    else meta.push(`<span class="m-size"><i>大小：</i>—</span>`);
    meta.push(`<span class="m-upd"><i>更新：</i>${esc((m.updated_at || "").slice(0, 10) || "—")}</span>`);
    const groups = [];
    if (m.coins > 0) {
      groups.push(`<div class="side-group notice"><div class="side-label">金币</div><div class="side-chips"><span class="side-chip notice-chip">${fmtNum(m.coins)}</span></div></div>`);
    }
    const gated = m.coins > 0 || m.need_comment;
    const locked = gated && !m.unlocked;
    const dlChips = [];
    if (gated) dlChips.push(`<span class="side-chip">${locked ? "未解锁" : "已解锁"}</span>`);
    if (m.need_comment && !m.unlocked) dlChips.push(`<span class="side-chip">需要评论</span>`);
    if (m.login_required) {
      dlChips.push(state.oddbaLoggedIn
        ? `<span class="side-chip">已登录</span>`
        : `<span class="side-chip login-warn-chip">未登录</span>`);
    }
    if (m.unlocked && m.open_files > 0) dlChips.push(`<span class="side-chip">可直接下载</span>`);
    if (m.has_netdisk) dlChips.push(`<span class="side-chip netdisk-chip">需要网盘</span>`);
    groups.push(`<div class="side-group ${locked ? "incompat" : "compat"}"><div class="side-label">下载</div><div class="side-chips">${dlChips.join("")}</div></div>`);
    const gc = Math.max(1, groups.length);
    const cls = ["mod-row", "o-row", hidden ? "hidden-row" : ""].filter(Boolean).join(" ");
    return `<div class="${cls}" data-id="${m.id}">
      <div class="check-wrap"><input type="checkbox" data-check="${m.id}" ${sel ? "checked" : ""} aria-label="选择 ${esc(m.name)}"></div>
      <div class="thumb o-thumb">${cover}</div>
      <div class="row-main">
        <div class="row-info">
          <div class="info-tip">
            <div class="title-line">
              <button class="mod-name o-name" data-oddba-detail="${m.id}" title="${esc(m.name)}">${esc(m.name)}</button>
              <span class="o-kind o-kind-${esc(kind)}">${ODDBA_KIND_CN[kind] || "原创"}</span>
              ${hidden ? `<span class="badge warn">已隐藏</span>` : ""}
            </div>
            <div class="summary o-sum" data-oddba-detail="${m.id}">${esc(m.summary_cn || "作者未提供说明。")}</div>
          </div>
          <div class="row-meta-line o-meta">${meta.join("")}</div>
        </div>
        <div class="row-metablock">
          <div class="row-tag-rail"><span class="badge o-board">${esc(m.oddba_board)}</span></div>
        </div>
      </div>
      <div class="row-side groups-${gc}">
        <div class="side-groups">${groups.join("")}</div>
        <div class="row-actions o-actions">
          <a class="row-act" href="${esc(m.url)}" target="_blank" rel="noreferrer" title="打开 ODDBA 原帖">${svgIcon('<path d="M14 3h7v7"/><path d="M10 14 21 3"/><path d="M21 14v6a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h6"/>')}</a>
          <button class="row-act o-dl" data-oddba-dlrow="${m.id}" title="${m.coins > 0 && !m.paid ? `下载（自动扣 ${m.coins} 金币）` : "下载附件"}">下载</button>
          <button class="row-act fav-act ${fav ? "active" : ""}" data-fav="${m.id}" title="${fav ? "取消收藏" : "收藏"}"><svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="m12 2.6 2.9 5.9 6.5.9-4.7 4.6 1.1 6.5L12 17.6l-5.8 3 1.1-6.5-4.7-4.6 6.5-.9L12 2.6Z"/></svg></button>
          <button class="row-act hide-act" data-hide="${m.id}">${hidden ? "取消隐藏" : "隐藏"}</button>
        </div>
      </div>
    </div>`;
  }

  /* ---------- ODDBA 详情弹窗 + 下载 ---------- */
  function closeOddbaModal() {
    const box = document.getElementById("oddbaModal");
    if (box) box.remove();
  }

  async function fetchOddbaDetail(m) {
    try {
      const res = await fetch(`/api/oddba/detail?post_id=${m.id}`, { cache: "no-store" });
      const d = await res.json();
      return res.ok && d && !d.error ? d : null;
    } catch (_) {
      return null;
    }
  }

  async function oddbaUnlock(m) {
    const res = await fetch("/api/oddba/unlock", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ post_id: m.id }),
    });
    return res.json();
  }

  async function oddbaComment(m, text = "111") {
    const res = await fetch("/api/oddba/comment", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ post_id: m.id, text }),
    });
    return res.json();
  }

  function copyText(text) {
    if (!text) return;
    const done = () => toast("提取码已复制：" + text, "ok");
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done).catch(() => {});
      return;
    }
    const ta = document.createElement("textarea");
    ta.value = text;
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    try { document.execCommand("copy"); done(); } catch (_) {}
    ta.remove();
  }

  function refreshListRow() {
    state._keepScroll = true;
    render();
    state._keepScroll = false;
  }

  async function oddbaDownload(m, fid, name, locked) {
    try {
      toast(`开始处理：${name}`, "info");
      let d = await fetchOddbaDetail(m);
      if (!d) {
        toast("无法读取帖子状态，请打开原帖。", "err");
        return false;
      }
      let commented = false;
      if (!d.unlocked) {
        if (d.need_pay && Number(d.coins) > 0) {
          toast(`正在扣除 ${d.coins} 金币…`, "warn");
          const r = await oddbaUnlock(m);
          if (!r.ok) {
            toast((r.result && r.result.msg) || r.error || "金币扣除失败", "err");
            return false;
          }
          m.paid = true;
          m.unlocked = true;
          toast(`金币已扣除${r.balance != null ? `，余额 ${r.balance}` : ""}`, "ok");
          d = await fetchOddbaDetail(m);
        }
        if (d && !d.unlocked && d.need_comment) {
          const r = await oddbaComment(m, "111");
          if (!r.ok) {
            toast((r.result && r.result.msg) || r.error || "评论失败", "err");
            return false;
          }
          commented = true;
          toast("已评论 111 解锁", "ok");
          d = await fetchOddbaDetail(m);
        }
      }
      if (d && d.unlocked && locked && !commented) {
        const r = await oddbaComment(m, "111");
        if (!r.ok) {
          toast((r.result && r.result.msg) || r.error || "评论失败", "err");
          return false;
        }
        toast("已评论 111 解锁", "ok");
      }
      if (!d || !d.unlocked) {
        toast("该帖未获得下载权限：请在详情里用网盘链接或打开原帖下载。", "err");
        return false;
      }
      const url = `/api/oddba/file?post=${m.id}&file=${fid}&name=${encodeURIComponent(name || "")}`;
      const a = document.createElement("a");
      a.href = url;
      a.download = name || "";
      document.body.appendChild(a);
      a.click();
      a.remove();
      return true;
    } catch (e) {
      toast("下载失败：" + e.message, "err");
      return false;
    }
  }

  async function openOddbaDetails(m) {
    closeOddbaModal();
    const initial = esc((m.name || "?")[0]);
    const cover = m.cover
      ? `<img src="${esc(m.cover)}" alt="" referrerpolicy="no-referrer" onerror="this.style.display='none';this.nextElementSibling.style.display='grid'"><span class="ph" style="display:none">${initial}</span>`
      : `<span class="ph">${initial}</span>`;
    const wrap = document.createElement("div");
    wrap.id = "oddbaModal";
    wrap.className = "overlay show";
    wrap.innerHTML = `<div class="modal show oddba-modal">
      <div class="oddba-head">
        <div class="oddba-cover">${cover}</div>
        <div class="oddba-head-main">
          <div class="oddba-title">${esc(m.name)}</div>
          <div class="oddba-sub">${esc(m.oddba_board)} · ${esc(m.author || "未知作者")} · ${ODDBA_KIND_CN[m.oddba_kind] || "原创"}</div>
          <div class="oddba-stats">
            <span>浏览 ${fmtNum(m.views)}</span><span>回复 ${fmtNum(m.comments)}</span>
            <span>点赞 ${fmtNum(m.likes)}</span><span>收藏 ${fmtNum(m.collects)}</span>
            ${m.coins > 0 ? `<span class="oddba-coin">${fmtNum(m.coins)} 金币</span>` : ""}
          </div>
          <div class="oddba-hint" id="oddbaHint" style="display:none"></div>
        </div>
        <button class="oddba-x" data-oddba-close="1" aria-label="关闭">×</button>
      </div>
      <div class="oddba-body" id="oddbaBody"><div class="oddba-loading">正在加载附件列表…</div></div>
      <div class="oddba-foot">
        <a class="btn ghost" href="${esc(m.url)}" target="_blank" rel="noreferrer">打开 ODDBA 原帖</a>
        <button class="btn ghost" data-oddba-close="1">关闭</button>
      </div>
    </div>`;
    document.body.appendChild(wrap);

    const bodyEl = () => document.getElementById("oddbaBody");
    let detail = null;

    const renderHead = (d) => {
      const h = document.getElementById("oddbaHint");
      if (!h) return;
      if (d.unlocked) {
        h.innerHTML = Number(d.coins) > 0 ? `<span>已解锁，可直接下载。</span>` : "";
        h.style.display = h.innerHTML ? "" : "none";
        return;
      }
      const parts = [`<span>该帖需先解锁才能获取下载地址。</span>`];
      if (d.need_pay && Number(d.coins) > 0) {
        parts.push(`<button class="btn small" data-oddba-pay="1">支付 ${fmtNum(d.coins)} 金币解锁</button>`);
      }
      if (d.need_comment) {
        parts.push(`<button class="btn small" data-oddba-cmt="1">评论 111 解锁</button>`);
      }
      h.innerHTML = parts.join("");
      h.style.display = "";
    };

    const fileRow = (f, locked) => {
      const fid = f.id || 0;
      const name = f.name || `附件 ${fid}`;
      return `<div class="oddba-file">
        <div class="oddba-file-main"><b>${esc(name)}</b><span>${esc(f.size || "")}${f.download_times ? ` · 下载 ${fmtNum(f.download_times)} 次` : ""}</span></div>
        <button class="btn small" data-oddba-dl="${fid}" data-name="${esc(name)}" data-locked="${locked ? "1" : "0"}">${locked ? "解锁并下载" : "下载"}</button>
      </div>`;
    };

    const netdiskRow = (n) => {
      const url = n.url || "";
      const pw = n.password || "";
      const label = n.platform_name || n.platform || "网盘";
      const name = n.name || label;
      const meta = [label, pw ? `提取码：${pw}` : ""].filter(Boolean).join(" · ");
      const action = url
        ? `<a class="btn small" href="${esc(url)}" target="_blank" rel="noreferrer" download>下载</a>${pw ? `<button class="btn small" data-copy="${esc(pw)}">复制提取码</button>` : ""}`
        : `<span class="oddba-lock">未解锁，暂不显示链接</span>`;
      return `<div class="oddba-file"><div class="oddba-file-main"><b>${esc(name)}</b><span>${esc(meta)}</span></div>${action}</div>`;
    };

    const render = (d) => {
      detail = d;
      if (d.title) {
        m.name = d.title;
        const t = wrap.querySelector(".oddba-title");
        if (t) t.textContent = d.title;
      }
      if (d.unlocked && !m.unlocked) {
        m.unlocked = true;
        if (Number(d.coins) > 0) m.paid = true;
        refreshListRow();
      }
      renderHead(d);
      const openFiles = (d.files && d.files.open) || [];
      const hideFiles = (d.files && d.files.hide) || [];
      const netdisks = d.netdisk || [];
      const unlocked = !!d.unlocked;
      const totalFiles = openFiles.length + hideFiles.length;
      bodyEl().innerHTML = `
        ${totalFiles > 1 ? `<div class="oddba-multi-tip">本帖有 ${totalFiles} 个附件可下载，请在下方列表中选择。</div>` : ""}
        <div class="oddba-sec-title">附件（${totalFiles}）</div>
        ${openFiles.map((f) => fileRow(f, !unlocked)).join("")}
        ${hideFiles.map((f) => fileRow(f, true)).join("")}
        ${!openFiles.length && !hideFiles.length ? `<div class="oddba-loading">本帖没有站内附件${netdisks.length ? "，请用下方网盘链接" : "。"}</div>` : ""}
        ${netdisks.length ? `<div class="oddba-sec-title">网盘链接</div>` + netdisks.map(netdiskRow).join("") : ""}
        <div class="oddba-sec-title">原帖内容</div>
        <div class="oddba-rich">${d.content_html || esc((d.text || m.summary_cn || "").slice(0, 4000))}</div>
      `;
    };

    const refresh = async () => {
      const d = await fetchOddbaDetail(m);
      if (!d) {
        const b = bodyEl();
        if (b) b.innerHTML = `<div class="oddba-loading">附件读取失败，请打开原帖查看。</div>`;
        return;
      }
      render(d);
    };

    wrap.addEventListener("click", async (e) => {
      if (e.target === wrap || e.target.closest("[data-oddba-close]")) {
        closeOddbaModal();
        return;
      }
      const copy = e.target.closest("[data-copy]");
      if (copy) {
        copyText(copy.dataset.copy);
        return;
      }
      const payBtn = e.target.closest("[data-oddba-pay]");
      if (payBtn) {
        payBtn.disabled = true;
        toast(`正在扣除 ${detail ? fmtNum(detail.coins) : ""} 金币…`, "warn");
        const r = await oddbaUnlock(m);
        if (r.ok) {
          m.paid = true;
          m.unlocked = true;
          toast(`金币已扣除${r.balance != null ? `，余额 ${r.balance}` : ""}，已解锁`, "ok");
          refreshListRow();
          await refresh();
        } else {
          toast((r.result && r.result.msg) || r.error || "金币扣除失败", "err");
          payBtn.disabled = false;
        }
        return;
      }
      const cmtBtn = e.target.closest("[data-oddba-cmt]");
      if (cmtBtn) {
        cmtBtn.disabled = true;
        const r = await oddbaComment(m, "111");
        if (r.ok) {
          toast("已评论 111 解锁", "ok");
          await refresh();
        } else {
          toast((r.result && r.result.msg) || r.error || "评论失败", "err");
          cmtBtn.disabled = false;
        }
        return;
      }
      const dl = e.target.closest("[data-oddba-dl]");
      if (dl) {
        const ok = await oddbaDownload(m, Number(dl.dataset.oddbaDl), dl.dataset.name || "", dl.dataset.locked === "1");
        if (ok) refreshListRow();
        await refresh();
      }
    });

    await refresh();
  }

  /* ---------- render list ---------- */
  function render() {
    const keepScroll = state._keepScroll ? (el.modList?.scrollTop || 0) : 0;
    const list = filteredMods();
    const totalPages = Math.max(1, Math.ceil(list.length / PAGE_SIZE));
    if (state.page > totalPages) state.page = totalPages;
    const start = (state.page - 1) * PAGE_SIZE;
    const pageItems = list.slice(start, start + PAGE_SIZE);
    const cmap = conflictMap();
    const missing = collectMissing(state.selected);

    el.resultCount.textContent = String(list.length);
    el.filterHint.textContent = state.query ? `（搜索：${state.query}）` : "";
    el.fikaCount.textContent = String(state.mods.filter((m) => m.fika_state === "yes").length);
    el.fikaNoCount.textContent = String(state.mods.filter((m) => m.fika_state === "no").length);
    el.fikaUnknownCount.textContent = String(state.mods.filter((m) => m.fika_state === "unknown").length);
    el.favCount.textContent = String(state.favorites.size);
    el.selectedCount.textContent = String(state.selected.size);
    el.hiddenCount.textContent = String(state.hidden.size);

    if (!pageItems.length) {
      el.modList.innerHTML = `<div class="empty">没有符合当前筛选条件的 mod。</div>`;
      renderPager(0, 1);
      updateSelectionBar(cmap, missing);
      return;
    }

    el.modList.innerHTML = pageItems.map((m) => {
      if (m.source === "oddba") return oddbaRow(m);
      const r = resolveVersion(m);
      const sel = state.selected.has(m.id);
      const hidden = state.hidden.has(m.id);
      const active = cmap.get(m.id);
      const need = missing.has(m.id);
      const conflicted = !!active;
      const cls = ["mod-row", sel ? "selected" : "", conflicted ? "conflicted" : "", need ? "dep-needed" : "", hidden ? "hidden-row" : ""].filter(Boolean).join(" ");
      const initial = esc((m.name || "?")[0]);
      const thumb = m.thumbnail
        ? `${loadedThumbs.has(m.id) ? "" : '<span class="thumb-spin" aria-hidden="true"></span>'}<img src="/api/thumb/${m.id}" alt="" loading="lazy" onload="this.previousElementSibling?.remove()" onerror="this.style.display='none';this.previousElementSibling?.remove();this.nextElementSibling.style.display='block'"><span class="ph" style="display:none">${initial}</span>`
        : `<span class="ph">${initial}</span>`;
      const depIds = depsOf(m, r.version).dep_ids;
      const depNames = depIds.map((id) => state.byId.get(id)?.name_cn || state.byId.get(id)?.name || ("#" + id));
      const fikaBadge = m.fika ? `<span class="badge">Fika</span>` : "";
      const verLabel = r.version ? `v${esc(r.version)}` : "无版本";
      const showEn = m.name_cn && m.name_cn !== m.name;
      const summary = m.summary_cn || m.teaser || "作者未提供说明。";
      const fav = state.favorites.has(m.id);
      const chipHtml = (id, name, extra = "") => state.byId.has(id)
        ? `<button class="side-chip ${extra}" data-jump="${id}" title="跳转到 ${esc(name)}">${esc(name)}</button>`
        : `<span class="side-chip ${extra}">${esc(name)}</span>`;
      const compatBoxes = depIds.map((id, i) => chipHtml(id, depNames[i])).join("");
      const incompatItems = [];
      const seenConflicts = new Set();
      const pushConflict = (id, name) => {
        if (!id || seenConflicts.has(id)) return;
        seenConflicts.add(id);
        incompatItems.push(chipHtml(id, name, state.selected.has(id) ? "active" : ""));
      };
      for (const c of (m.conflicts || [])) {
        const cid = typeof c === "number" ? c : c.id;
        pushConflict(cid, state.byId.get(cid)?.name_cn || state.byId.get(cid)?.name || c.name || ("#" + cid));
      }
      if (active) {
        for (const sid of state.selected) {
          if (sid === m.id) continue;
          const sm = state.byId.get(sid);
          if (!sm) continue;
          const hits = (sm.conflicts || []).some((c) => (typeof c === "number" ? c : c.id) === m.id);
          if (hits) pushConflict(sid, sm.name_cn || sm.name);
        }
      }
      const incompatBoxes = incompatItems.join("");
      const groupCount = 1 + (incompatBoxes ? 1 : 0) + (m.profile_notice ? 1 : 0);
      const favCount = Number(m.favourites ?? m.favourites_count) || 0;
      const endCount = Number(m.endorsements ?? m.endorsements_count) || 0;
      const backBtn = state._jumpFrom && state._jumpTarget === m.id
        ? `<button class="jump-back" data-jump-back="${state._jumpFrom}" title="返回原 mod">${svgIcon('<path d="M19 12H5M12 19l-7-7 7-7"/>')}<span>返回</span></button>`
        : "";
      return `<div class="${cls}" data-id="${m.id}">
        <div class="check-wrap"><input type="checkbox" data-check="${m.id}" ${sel ? "checked" : ""} aria-label="选择 ${esc(m.name_cn || m.name)}"></div>
        <div class="thumb">${thumb}</div>
        <div class="row-main">
          <div class="row-info">
            <div class="info-tip">
              <div class="title-line">
                <button class="mod-name" data-detail="${m.id}"><span class="cn">${esc(m.name_cn || m.name)}</span>${showEn ? `<span class="en">${esc(m.name)}</span>` : ""}</button>
                ${hidden ? `<span class="badge warn">已隐藏</span>` : ""}
              </div>
              <div class="summary"><span class="summary-text">${esc(summary)}</span></div>
            </div>
            <div class="row-meta-line">
              <span class="m-version"><i>版本：</i>${verLabel}</span>
              <span class="m-author"><i>作者：</i>${esc(m.author || "未知作者")}</span>
              <span class="m-dl"><i>下载：</i>${fmtNum(m.downloads)} 次</span>
              <span class="m-fav"><i>收藏：</i>${fmtNum(favCount)}<span class="m-dot">·</span><i>推荐：</i>${fmtNum(endCount)}</span>
              <span class="m-size"><i>大小：</i>${fmtSize(r.obj?.size || 0)}</span>
            </div>
          </div>
          <div class="row-metablock">
            <div class="row-tag-rail">${fikaBadge}<span class="badge">${esc(CAT_CN[m.category] || m.category)}</span></div>
          </div>
          ${backBtn}
        </div>
        <div class="row-side groups-${groupCount}">
          <div class="side-groups">
            ${compatBoxes
              ? `<div class="side-group compat">
                  <div class="side-label">前置</div>
                  <div class="side-chips">${need ? `<span class="side-need">将补齐</span>` : ""}${compatBoxes}</div>
                 </div>`
              : `<div class="side-group compat">
                  <div class="side-label">前置</div>
                  <div class="side-chips"><span class="side-empty">无</span></div>
                 </div>`}
            ${incompatBoxes ? `<div class="side-group incompat">
              <div class="side-label">不兼容</div>
              <div class="side-chips">${incompatBoxes}</div>
            </div>` : ""}
            ${m.profile_notice ? `<div class="side-group notice">
              <div class="side-label">提示</div>
              <div class="side-chips"><span class="side-chip notice-chip">永久修改存档</span></div>
            </div>` : ""}
          </div>
          <div class="row-actions">
            <a class="row-act open-act" href="${esc(m.detail_url || "#")}" target="_blank" rel="noreferrer" title="打开 Mod 原网站" aria-label="打开 Mod 原网站">${svgIcon('<path d="M14 3h7v7"/><path d="M10 14 21 3"/><path d="M21 14v6a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h6"/>')}</a>
            <button class="row-act" data-direct="${m.id}" title="直接下载此 mod">下载</button>
            <button class="row-act fav-act ${fav ? "active" : ""}" data-fav="${m.id}" title="${fav ? "取消收藏" : "收藏此mod"}" aria-label="${fav ? "取消收藏" : "收藏此mod"}"><svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="m12 2.6 2.9 5.9 6.5.9-4.7 4.6 1.1 6.5L12 17.6l-5.8 3 1.1-6.5-4.7-4.6 6.5-.9L12 2.6Z"/></svg></button>
            <button class="row-act hide-act" data-hide="${m.id}" title="${hidden ? "取消隐藏" : "隐藏"}">${hidden ? "取消隐藏" : "隐藏"}</button>
          </div>
        </div>
      </div>`;
    }).join("");

    renderPager(list.length, totalPages);
    if (state._keepScroll && el.modList) el.modList.scrollTop = keepScroll;
    updateSelectionBar(cmap, missing);
  }

  function refreshSelection() {
    const cmap = conflictMap();
    const missing = collectMissing(state.selected);
    for (const row of el.modList.querySelectorAll(".mod-row")) {
      const id = Number(row.dataset.id);
      const sel = state.selected.has(id);
      row.classList.toggle("selected", sel);
      row.classList.toggle("conflicted", cmap.has(id));
      row.classList.toggle("dep-needed", missing.has(id));
      const cb = row.querySelector("input[data-check]");
      if (cb) cb.checked = sel;
      for (const chip of row.querySelectorAll(".side-group.incompat button.side-chip[data-jump]")) {
        chip.classList.toggle("active", state.selected.has(Number(chip.dataset.jump)));
      }
      const chipsBox = row.querySelector(".side-group.compat .side-chips");
      if (chipsBox) {
        let tag = chipsBox.querySelector(".side-need");
        if (missing.has(id)) {
          if (!tag) {
            tag = document.createElement("span");
            tag.className = "side-need";
            tag.textContent = "将补齐";
            chipsBox.prepend(tag);
          }
        } else if (tag) {
          tag.remove();
        }
      }
    }
    el.selectedCount.textContent = String(state.selected.size);
    updateSelectionBar(cmap, missing);
  }

  function renderPager(total, totalPages) {
    // 分页器常驻：即使只有一页也保持固定高度，不随列表滚动
    const last = Math.max(1, totalPages);
    const page = Math.min(Math.max(1, state.page), last);
    const parts = [];
    parts.push(`<button class="page-btn" data-page="${page - 1}" ${page <= 1 ? "disabled" : ""}>上一页</button>`);
    const pages = new Set([1, last, page - 1, page, page + 1].filter((p) => p >= 1 && p <= last));
    const sorted = Array.from(pages).sort((a, b) => a - b);
    let prev = 0;
    for (const p of sorted) {
      if (p - prev > 1) parts.push(`<span class="page-gap">…</span>`);
      parts.push(`<button class="page-btn ${p === page ? "active" : ""}" data-page="${p}">${p}</button>`);
      prev = p;
    }
    parts.push(`<button class="page-btn" data-page="${page + 1}" ${page >= last ? "disabled" : ""}>下一页</button>`);
    parts.push(`<span class="page-info"><b>${total}</b><span class="page-unit">个 mod</span></span>`);
    parts.push(`<span class="page-sep" aria-hidden="true">·</span>`);
    parts.push(`<span class="page-info">共 <b>${last}</b><span class="page-unit">页</span></span>`);
    el.pager.innerHTML = parts.join("");
    // 跳页输入框在底栏，不在分页器里
    if (el.pageJump) {
      el.pageJump.max = String(last);
      el.pageJump.value = String(page);
      el.pageJump.disabled = last <= 1;
      if (el.pageJumpWrap) el.pageJumpWrap.classList.toggle("is-disabled", last <= 1);
    }
  }

  function updateSelectionBar(cmap, missing) {
    const n = state.selected.size;
    if (el.selectionbar) el.selectionbar.classList.toggle("is-empty", !n);
    const pairs = pairsInSet(state.selected);
    let selSize = 0;
    for (const id of state.selected) selSize += modSize(state.byId.get(id));
    let depSize = 0;
    for (const id of missing) if (state.byId.has(id)) depSize += modSize(state.byId.get(id));
    if (!n) {
      el.selMain.textContent = "未选择 mod";
      el.selSub.textContent = "勾选左侧复选框开始";
      el.selConflicts.textContent = "";
      el.selQueueBtn.disabled = true;
      el.selListBtn.disabled = true;
      el.directDownloadBtn.disabled = true;
    } else {
      el.selMain.innerHTML = `已选 <b>${n}</b> 个，本体 ${fmtSize(selSize)}`;
      el.selSub.textContent = missing.size ? `· 自动前置 ${missing.size} 个，${fmtSize(depSize)}` : "· 没有需要补齐的前置";
      el.selConflicts.textContent = pairs.length
        ? `${pairs.length} 组冲突：${pairs.map(([a, b]) => `${state.byId.get(a)?.name_cn} / ${state.byId.get(b)?.name_cn}`).join("；")}`
        : "";
      el.selQueueBtn.disabled = false;
      el.selListBtn.disabled = false;
      el.directDownloadBtn.disabled = false;
    }
    el.selQueueLabel.textContent = n ? `加入下载队列（${n + missing.size}）` : "加入下载队列";
    el.selListLabel.textContent = n ? `加入清单（${n}）` : "加入清单";
  }

  /* ---------- details ---------- */
  async function openDetails(id) {
    const m = state.byId.get(id);
    if (!m) return;
    const hidden = state.hidden.has(m.id);
    const r = resolveVersion(m);
    const depIds = depsOf(m, r.version).dep_ids;
    const depNames = depIds.map((d) => state.byId.get(d)?.name_cn || state.byId.get(d)?.name || ("#" + d));
    const conflictNames = (m.conflicts || []).map((c) => {
      const cid = typeof c === "number" ? c : c.id;
      return state.byId.get(cid)?.name_cn || state.byId.get(cid)?.name || c.name || ("#" + cid);
    });
    const fav = state.favorites.has(m.id);
    const ver = r.version ? "v" + esc(r.version) : "无版本";
    let pageSrc = `/api/page/${m.id}`;
    try {
      const u = new URL(m.detail_url);
      pageSrc = "/proxy" + u.pathname + (u.search || "");
    } catch (_) { /* keep api/page */ }
    openModal(`
      <div class="modal-head detail-head">
        <div class="detail-thumb">${m.thumbnail ? `<img src="/api/thumb/${m.id}" alt="">` : `<span>${esc((m.name || "?")[0])}</span>`}</div>
        <div class="detail-title">
          <h2>${esc(m.name_cn || m.name)}</h2>
          <p>${esc(m.name)} · 作者：${esc(m.author || "未知作者")} · ${ver}</p>
        </div>
        <button class="icon-btn" data-close-modal aria-label="关闭">✕</button>
      </div>
      <div class="detail-stats">
        <span class="stat-size"><b>大小</b><span class="stat-val">${fmtSize(r.obj?.size || 0)}</span></span>
        <span class="stat-dl"><b>下载量</b><span class="stat-val">${fmtNum(m.downloads || 0)}</span></span>
        <span class="stat-fav"><b>收藏量</b><span class="stat-val">${fmtNum(m.favourites ?? m.favourites_count ?? 0)}</span></span>
        <span class="stat-end"><b>推荐量</b><span class="stat-val">${fmtNum(m.endorsements ?? m.endorsements_count ?? 0)}</span></span>
        <span class="stat-deps"><b>前置</b>${depNames.length ? depNames.map((n) => `<span class="stat-box dep">${esc(n)}</span>`).join("") : '<span class="stat-val">无</span>'}</span>
        <span class="stat-conflict"><b>冲突</b>${conflictNames.length ? conflictNames.map((n) => `<span class="stat-box conflict">${esc(n)}</span>`).join("") : '<span class="stat-val">无</span>'}</span>
        <span class="stat-fika"><b>Fika</b><span class="stat-val">${FIKA_CN[m.fika_state] || "未知"}</span></span>
        <span class="stat-open"><a href="${esc(m.detail_url)}" target="_blank" rel="noreferrer">在新标签页中打开 ↗</a></span>
      </div>
      <div class="detail-notice" hidden></div>
      <div class="modal-body detail-body">
        <div class="web-frame">
          <div class="web-frame-head">
            <span>Mod 原网站</span>
          </div>
          <div class="web-frame-body">
            <iframe src="${pageSrc}" title="${esc(m.name)} 原网站" loading="eager" onload="this.closest('.web-frame-body').classList.add('loaded')"></iframe>
            <div class="web-loading"><span class="web-spinner" aria-hidden="true"></span><span class="web-loading-text">正在加载原网站…</span></div>
          </div>
        </div>
      </div>
      <div class="modal-foot">
        <button class="btn primary" data-direct="${m.id}"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v12M7 10l5 5 5-5M4 21h16"/></svg><span>下载 mod</span></button>
        <button class="btn" data-add="${m.id}"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M4 6h16M4 12h16M4 18h10M18 16v6M15 19h6"/></svg><span>加入下载队列</span></button>
        <button class="btn ghost" data-hide="${m.id}"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M3 3l18 18M10.6 10.6a2 2 0 0 0 2.8 2.8M9.9 5.2A10.9 10.9 0 0 1 12 5c7 0 10 7 10 7a17 17 0 0 1-3 4M6.6 6.6C4 8.4 2 12 2 12s3 7 10 7c1.5 0 2.8-.3 4-.9"/></svg><span>${hidden ? "取消隐藏" : "隐藏 mod"}</span></button>
        <button class="btn ghost fav-star ${fav ? "active" : ""}" data-fav="${m.id}" title="${fav ? "取消收藏" : "收藏此mod"}" aria-label="${fav ? "取消收藏" : "收藏此mod"}"><svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="m12 2.6 2.9 5.9 6.5.9-4.7 4.6 1.1 6.5L12 17.6l-5.8 3 1.1-6.5-4.7-4.6 6.5-.9L12 2.6Z"/></svg></button>
        <button class="btn ghost" data-close-modal><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="m6 6 12 12M18 6 6 18"/></svg><span>关闭</span></button>
      </div>`);
    el.modal.classList.add("detail-modal");
    const frameBody = el.modal.querySelector(".web-frame-body");
    if (frameBody) {
      setTimeout(() => {
        if (frameBody.classList.contains("loaded")) return;
        const text = frameBody.querySelector(".web-loading-text");
        if (text) text.textContent = "加载较慢，可点上方“在新标签页中打开”";
      }, 8000);
    }
    fetch(`/api/page/${m.id}`, { cache: "no-store" })
      .then((res) => (res.ok ? res.text() : ""))
      .then((html) => {
        if (!html || !el.modal.classList.contains("show")) return;
        const doc = new DOMParser().parseFromString(html, "text/html");
        const node = [...doc.querySelectorAll("p,div,span,li")].find((n) => {
          const t = (n.textContent || "").replace(/\s+/g, " ").trim();
          return /permanent changes to your profile/i.test(t) && t.length < 500;
        });
        if (!node) return;
        const box = el.modal.querySelector(".detail-notice");
        if (box) {
          const en = (node.textContent || "").replace(/\s+/g, " ").trim();
          const cn = "注意：此 mod 会永久修改存档。安装后存档将依赖此 mod，未来删除它可能导致存档出错，甚至死档。更多信息请查看原网站。";
          box.hidden = false;
          box.innerHTML = `<div class="notice-cn">${esc(cn)}</div><div class="notice-en">${esc(en)}</div>`;
        }
      })
      .catch(() => {});
  }

  /* ---------- mod list ---------- */
  async function fetchList() {
    const res = await fetch("/api/list", { cache: "no-store" });
    if (!res.ok) throw new Error("HTTP " + res.status);
    state.list = await res.json();
    updateListButton();
    return state.list;
  }
  function updateListButton() {
    const n = (state.list.items || []).length;
    if (el.listBtn) el.listBtn.title = n ? `mod 清单（${n} 项）` : "mod 清单";
  }
  async function addSelectedToList(opts = {}) {
    if (!state.selected.size) { toast("先勾选 mod", "warn"); return; }
    const listIds = Array.from(state.selected).filter((id) => state.byId.get(id)?.source !== "oddba");
    if (!listIds.length) { toast("ODDBA 帖子不能加入 mod 清单", "warn"); return; }
    if (listIds.length < state.selected.size) toast(`已跳过 ${state.selected.size - listIds.length} 个 ODDBA 帖子`, "warn");
    try {
      const res = await fetch("/api/list/add", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ids: listIds, spt: state.target, source: "manual" }),
      });
      const payload = await res.json();
      if (!res.ok) throw new Error(payload.error || "HTTP " + res.status);
      state.list = payload.list;
      updateListButton();
      const skipped = (payload.skipped || []).length;
      toast(`已加入清单 ${payload.added || 0} 个${skipped ? `，跳过 ${skipped} 个无版本` : ""}`);
      if (opts.rerender) renderListModal();
    } catch (e) {
      toast("加入清单失败：" + e.message, "err");
    }
  }
  function compareListEntry(entry) {
    const m = state.byId.get(entry.id);
    if (!m) return { kind: "missing", m: null, cur: null, depAdd: [], depDel: [], conAdd: [], conDel: [] };
    const r = resolveVersion(m);
    const cur = r.version || null;
    let kind = "same";
    if (!cur) kind = "noversion";
    else if (!entry.version) kind = "unknown";
    else if (String(entry.version) !== String(cur)) kind = "updated";
    const curDep = cur ? depsOf(m, cur).dep_ids : [];
    const savedDep = Array.isArray(entry.dep_ids) ? entry.dep_ids : [];
    const curCon = (m.conflicts || []).map((c) => (typeof c === "number" ? c : c.id)).filter(Boolean);
    const savedCon = Array.isArray(entry.conflict_ids) ? entry.conflict_ids : [];
    return {
      kind, m, cur,
      depAdd: curDep.filter((id) => !savedDep.includes(id)),
      depDel: savedDep.filter((id) => !curDep.includes(id)),
      conAdd: curCon.filter((id) => !savedCon.includes(id)),
      conDel: savedCon.filter((id) => !curCon.includes(id)),
    };
  }
  function listBadge(kind) {
    const map = {
      updated: ["warn", "有更新"],
      same: ["spt", "版本一致"],
      missing: ["error", "当前数据没有"],
      noversion: ["error", "无目标版本"],
      unknown: ["", "未记录版本"],
    };
    const [cls, text] = map[kind] || ["", "未知"];
    return `<span class="badge ${cls}">${esc(text)}</span>`;
  }
  function renderListModal() {
    const list = state.list || {};
    const items = list.items || [];
    const cmps = items.map((entry) => ({ entry, cmp: compareListEntry(entry) }));
    const counts = { updated: 0, same: 0, missing: 0, noversion: 0, unknown: 0 };
    for (const { cmp } of cmps) counts[cmp.kind] = (counts[cmp.kind] || 0) + 1;
    const summary = items.length
      ? `共 ${items.length} 项 · 有更新 ${counts.updated} · 版本一致 ${counts.same}`
        + (counts.missing ? ` · 已下架 ${counts.missing}` : "")
        + (counts.noversion ? ` · 无 ${state.target} 版本 ${counts.noversion}` : "")
      : "清单为空";
    const nameOf = (id) => state.byId.get(id)?.name_cn || state.byId.get(id)?.name || ("#" + id);
    const rows = cmps.map(({ entry, cmp }) => {
      const currentMod = state.byId.get(entry.id);
      const savedName = entry.name_cn || entry.name
        || (currentMod ? (currentMod.name_cn || currentMod.name) : ("#" + entry.id));
      const showEn = entry.name && entry.name !== savedName;
      const diffs = [];
      if (cmp.kind === "updated") diffs.push(`<span class="chip note">版本 ${esc(entry.version || "?")} → ${esc(cmp.cur)}</span>`);
      if (cmp.kind === "missing") diffs.push(`<span class="chip conflict">当前数据中找不到，可能已下架</span>`);
      if (cmp.kind === "noversion") diffs.push(`<span class="chip conflict">当前目标版本没有可用版本</span>`);
      if (cmp.depAdd.length) diffs.push(`<span class="chip dep">新增前置：${esc(cmp.depAdd.map(nameOf).join("、"))}</span>`);
      if (cmp.depDel.length) diffs.push(`<span class="chip note">移除前置：${esc(cmp.depDel.map(nameOf).join("、"))}</span>`);
      if (cmp.conAdd.length) diffs.push(`<span class="chip conflict">新增冲突：${esc(cmp.conAdd.map(nameOf).join("、"))}</span>`);
      if (cmp.conDel.length) diffs.push(`<span class="chip dep">解除冲突：${esc(cmp.conDel.map(nameOf).join("、"))}</span>`);
      if (!diffs.length) diffs.push(`<span class="chip">没有检测到变化</span>`);
      const source = entry.source === "download" ? "下载记录" : entry.source === "import" ? "导入" : "手动";
      return `<div class="list-item">
        <div class="li-main">
          <div class="li-name">${esc(savedName)}${showEn ? `<span class="en">${esc(entry.name)}</span>` : ""}${listBadge(cmp.kind)}</div>
          <div class="li-sub">清单 v${esc(entry.version || "—")} · 当前 ${cmp.cur ? "v" + esc(cmp.cur) : "—"} · SPT ${esc(entry.spt || "—")} · ${source}${entry.file ? " · " + esc(entry.file) : ""}</div>
          <div class="li-diff">${diffs.join("")}</div>
        </div>
        <button class="li-x" data-list-remove="${entry.id}" title="从清单移除">✕</button>
      </div>`;
    }).join("");
    const ext = list.ext || ".sptmodlist";
    const tools = `<div class="list-tools">
        <label class="list-auto"><input type="checkbox" id="autoListToggle" ${list.auto ? "checked" : ""}> 下载完成后自动加入清单</label>
        <div class="list-tool-btns">
          <button class="tool-btn" data-list-import>导入文件</button>
          <button class="tool-btn" data-list-scan>查找本机</button>
          <button class="tool-btn" data-list-refresh>刷新</button>
          <button class="tool-btn" data-list-open ${list.exists ? "" : "disabled"}>打开文件</button>
          <button class="tool-btn" data-list-select ${items.length ? "" : "disabled"}>按清单勾选</button>
        </div>
      </div>`;
    const empty = items.length ? "" : `<div class="queue-empty">清单还是空的。<br>勾选 mod 后点“加入清单”，开启自动后下载完成也会写入。<br>也可以导入已有的 ${esc(ext)} 文件，或点“查找本机”。</div>`;
    const hint = `<div class="list-hint">清单文件（${esc(ext)}）可直接编辑：每项至少保留 id 和 version，改完点“刷新”即可重新对比。</div>`;
    openModal(`
      <div class="modal-head">
        <div><h2>mod 清单</h2><p>${esc(summary)}<br><span class="mono">${esc(list.path || "")}</span></p></div>
        <button class="icon-btn" data-close-modal aria-label="关闭">✕</button>
      </div>
      <div class="modal-body">
        ${tools}
        ${hint}
        ${items.length ? `<div class="list-rows">${rows}</div>` : empty}
      </div>
      <div class="modal-foot">
        ${list.exists ? "" : `<button class="btn ghost" data-list-create>新建清单</button>`}
        ${items.length ? `<button class="btn ghost" data-list-clear>清空</button>` : ""}
        <button class="btn ghost" data-close-modal>关闭</button>
        <button class="btn primary" data-list-addsel ${state.selected.size ? "" : "disabled"}>加入已选（${state.selected.size}）</button>
      </div>`);
  }
  async function openListModal() {
    try { await fetchList(); } catch (e) { toast("读取清单失败：" + e.message, "err"); }
    renderListModal();
  }
  async function refreshListModal() {
    try { await fetchList(); renderListModal(); } catch (e) { toast("刷新失败：" + e.message, "err"); }
  }
  async function removeListEntry(id) {
    try {
      const res = await fetch("/api/list/remove", {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ id }),
      });
      const payload = await res.json();
      if (!res.ok) throw new Error(payload.error || "HTTP " + res.status);
      state.list = payload.list;
      updateListButton();
      renderListModal();
      toast("已从清单移除");
    } catch (e) { toast("移除失败：" + e.message, "err"); }
  }
  async function createList() {
    try {
      const res = await fetch("/api/list/create", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
      const payload = await res.json();
      if (!res.ok) throw new Error(payload.error || "HTTP " + res.status);
      state.list = payload.list;
      updateListButton();
      renderListModal();
      toast(payload.created ? "清单已创建" : "清单已存在");
    } catch (e) { toast("创建失败：" + e.message, "err"); }
  }
  async function clearList() {
    if (!window.confirm("清空清单？清单文件里的记录会全部删除。")) return;
    try {
      const res = await fetch("/api/list/clear", { method: "POST" });
      const payload = await res.json();
      if (!res.ok) throw new Error(payload.error || "HTTP " + res.status);
      state.list = payload.list;
      updateListButton();
      renderListModal();
      toast("清单已清空");
    } catch (e) { toast("清空失败：" + e.message, "err"); }
  }
  async function openListFile() {
    try {
      const res = await fetch("/api/list/open", { method: "POST" });
      const payload = await res.json();
      if (!res.ok) throw new Error(payload.error || "HTTP " + res.status);
      toast("已打开清单文件");
    } catch (e) { toast("打开失败：" + e.message, "err"); }
  }
  function selectFromList() {
    const items = state.list.items || [];
    const ids = [];
    let skipped = 0;
    for (const entry of items) {
      if (state.byId.has(entry.id)) ids.push(entry.id);
      else skipped++;
    }
    state.selected = new Set(ids);
    state.page = 1;
    closeModal();
    render();
    toast(`已按清单勾选 ${ids.length} 个${skipped ? `，${skipped} 个不在当前数据` : ""}`);
  }

  async function importList(body) {
    const res = await fetch("/api/list/import", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const payload = await res.json();
    if (!res.ok) throw new Error(payload.error || "HTTP " + res.status);
    state.list = payload.list;
    updateListButton();
    return payload;
  }
  function openScanModal() {
    const ext = state.list.ext || ".sptmodlist";
    openModal(`
      <div class="modal-head">
        <div><h2>查找本机清单</h2><p>在程序目录、下载/桌面/文档和本机磁盘中查找 ${esc(ext)} 文件。</p></div>
        <button class="icon-btn" data-close-modal aria-label="关闭">✕</button>
      </div>
      <div class="modal-body" id="scanBody">
        <div class="queue-empty">点击“开始查找”，扫描最多约 8 秒。</div>
      </div>
      <div class="modal-foot">
        <button class="btn ghost" data-list-back>返回清单</button>
        <button class="btn primary" data-scan-start>开始查找</button>
      </div>`);
  }
  async function startScan() {
    const box = $("#scanBody");
    if (box) box.innerHTML = `<div class="queue-empty">正在查找本机清单文件…</div>`;
    const startBtn = $("[data-scan-start]");
    if (startBtn) startBtn.disabled = true;
    try {
      const res = await fetch("/api/list/scan", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: "{}",
      });
      const payload = await res.json();
      if (!res.ok) throw new Error(payload.error || "HTTP " + res.status);
      const files = payload.files || [];
      if (!files.length) {
        if (box) box.innerHTML = `<div class="queue-empty">没有找到清单文件。<br>清单文件后缀是 ${esc(payload.ext || state.list.ext || ".sptmodlist")}。</div>`;
      } else {
        const rows = files.map((f) => `<div class="list-item">
          <div class="li-main">
            <div class="li-name">${esc(f.name || "mod 清单")}<span class="badge">${Number(f.items) || 0} 项</span><span class="badge">${fmtSize(f.size)}</span></div>
            <div class="li-sub">${esc(f.path)}</div>
            <div class="li-sub">${esc(formatTime(f.updated_at))}</div>
          </div>
          <button class="btn ghost" data-scan-import="${esc(f.path)}">导入</button>
        </div>`).join("");
        if (box) {
          box.innerHTML = `<div class="list-rows">${rows}</div>`
            + (payload.truncated ? `<div class="warn-box" style="margin-top:8px">扫描达到时间或数量上限，结果可能不完整。</div>` : "");
        }
      }
    } catch (e) {
      if (box) box.innerHTML = `<div class="warn-box bad">查找失败：${esc(e.message)}</div>`;
    } finally {
      const btn = $("[data-scan-start]");
      if (btn) btn.disabled = false;
    }
  }

  /* ---------- queue plan ---------- */
  function openQueueModal(ids) {
    const idSet = new Set(ids);
    const plan = buildPlan(idSet);
    const scope = new Set([...plan.nodes, ...state.selected, ...state.queue.map((q) => q.id)]);
    const pairs = pairsInSet(scope).filter(([a, b]) => plan.nodes.has(a) || plan.nodes.has(b));
    const unresolved = [];
    for (const id of plan.nodes) {
      const m = state.byId.get(id);
      if (!m) continue;
      const r = resolveVersion(m);
      for (const d of depsOf(m, r.version).dep_ids) {
        if (!state.byId.has(d)) {
          const info = depsOf(m, r.version).deps.find((x) => x.id === d);
          unresolved.push({ parent: m.name_cn || m.name, name: info?.name || ("#" + d), id: d });
        }
      }
    }
    const rows = plan.order.map((id, i) => {
      const m = state.byId.get(id);
      const r = resolveVersion(m);
      const isDep = plan.missing.has(id);
      const showEn = m.name_cn && m.name_cn !== m.name;
      return `<div class="plan-row">
        <span class="idx">${String(i + 1).padStart(2, "0")}</span>
        <span class="nm">${esc(m.name_cn || m.name)}${showEn ? ` <span style="color:var(--faint);font-size:10px">${esc(m.name)}</span>` : ""}</span>
        <span class="ver">${r.version ? "v" + esc(r.version) : "—"} · ${fmtSize(r.obj?.size || 0)}</span>
        <span class="tag ${isDep ? "dep" : ""}">${isDep ? "自动前置" : "本体"}</span>
      </div>`;
    }).join("");
    const warn = pairs.length
      ? `<div class="warn-box bad">检测到 ${pairs.length} 组冲突：${esc(pairs.map(([a, b]) => `${state.byId.get(a)?.name_cn} ↔ ${state.byId.get(b)?.name_cn}`).join("；"))}。可以继续下载。</div>
         <label class="ack"><input type="checkbox" id="ackConflicts"> 我知道有冲突，仍然加入队列</label>`
      : "";
    const unresolvedBox = unresolved.length
      ? `<div class="warn-box" style="margin-top:8px">以下前置不在 4.1.x 数据里，未自动加入：${esc(unresolved.map((u) => `${u.name}（被 ${u.parent} 需要）`).join("；"))}</div>`
      : "";
    const fallbackRows = plan.order
      .map((id) => {
        const m = state.byId.get(id);
        const r = resolveVersion(m);
        return !r.exact && r.version ? `${m.name_cn || m.name}（用 ${r.from || "最近 4.1.x"} 版）` : "";
      })
      .filter(Boolean);
    const fallbackBox = fallbackRows.length
      ? `<div class="warn-box" style="margin-top:8px">以下 mod 没有 ${esc(state.target)} 版本，会下载最近的 4.1.x 版本：${esc(fallbackRows.join("；"))}</div>`
      : "";
    openModal(`
      <div class="modal-head">
        <div>
          <h2>加入下载队列</h2>
          <p>已选 ${ids.length} 个，自动前置 ${plan.missing.size} 个，共 ${plan.order.length} 项</p>
        </div>
        <button class="icon-btn" data-close-modal aria-label="关闭">✕</button>
      </div>
      <div class="modal-body">
        <div class="section"><h3>下载顺序</h3><div class="plan-list">${rows}</div></div>
        ${warn}${fallbackBox}${unresolvedBox}
      </div>
      <div class="modal-foot">
        <button class="btn ghost" data-close-modal>取消</button>
        <button class="btn primary" data-confirm-queue>加入队列（${plan.order.length}）</button>
      </div>`);
    state._pendingPlan = { plan, pairs };
  }

  async function confirmQueue() {
    const pending = state._pendingPlan;
    if (!pending) return;
    const { plan, pairs } = pending;
    const ack = $("#ackConflicts");
    if (pairs.length && ack && !ack.checked) {
      toast("先勾选“我知道有冲突”", "warn");
      return;
    }
    const items = plan.order.map((id) => {
      const m = state.byId.get(id);
      const r = resolveVersion(m);
      return {
        id,
        version: r.version,
        spt: r.exact ? state.target : (r.from || state.target),
        dep: plan.missing.has(id),
        fallback: !r.exact,
      };
    });
    try {
      const res = await fetch("/api/queue", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ items }),
      });
      const payload = await res.json();
      if (!res.ok) throw new Error(payload.error || "HTTP " + res.status);
      state.queue = payload.queue || [];
      state.conflictAck = pairs.length > 0;
      state._pendingPlan = null;
      closeModal();
      openQueue();
      renderQueue();
      toast(`已加入 ${items.length} 项`);
    } catch (e) {
      toast("加入队列失败：" + e.message, "err");
    }
  }

  async function directDownload(ids) {
    const total = ids.length;
    ids = ids.filter((id) => state.byId.get(id)?.source !== "oddba");
    if (!ids.length) { toast("ODDBA 帖子请在条目右侧「下载」中处理", "warn"); return; }
    if (ids.length < total) toast(`已跳过 ${total - ids.length} 个 ODDBA 帖子`, "warn");
    const plan = buildPlan(new Set(ids));
    if (!plan.order.length) { toast("没有可下载的版本", "warn"); return; }
    const items = plan.order.map((id) => {
      const m = state.byId.get(id);
      const r = resolveVersion(m);
      return {
        id,
        version: r.version,
        spt: r.exact ? state.target : (r.from || state.target),
        dep: plan.missing.has(id),
        fallback: !r.exact,
      };
    });
    try {
      const res = await fetch("/api/queue", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ items }),
      });
      const payload = await res.json();
      if (!res.ok) throw new Error(payload.error || "HTTP " + res.status);
      state.queue = payload.queue || [];
      state.conflictAck = false;
      closeModal();
      openQueue();
      renderQueue();
      await startDownload();
    } catch (e) {
      toast("直接下载失败：" + e.message, "err");
    }
  }

  async function addToQueue(ids) {
    const total = ids.length;
    ids = ids.filter((id) => state.byId.get(id)?.source !== "oddba");
    if (!ids.length) { toast("ODDBA 帖子请在条目右侧「下载」中处理", "warn"); return; }
    if (ids.length < total) toast(`已跳过 ${total - ids.length} 个 ODDBA 帖子`, "warn");
    const plan = buildPlan(new Set(ids));
    if (!plan.order.length) { toast("没有可下载的版本", "warn"); return; }
    const pairs = pairsInSet(new Set([...plan.nodes, ...ids]));
    const items = plan.order.map((id) => {
      const m = state.byId.get(id);
      const r = resolveVersion(m);
      return {
        id,
        version: r.version,
        spt: r.exact ? state.target : (r.from || state.target),
        dep: plan.missing.has(id),
        fallback: !r.exact,
      };
    });
    try {
      const res = await fetch("/api/queue", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ items }),
      });
      const payload = await res.json();
      if (!res.ok) throw new Error(payload.error || "HTTP " + res.status);
      state.queue = payload.queue || [];
      state.conflictAck = pairs.length > 0;
      closeModal();
      openQueue();
      renderQueue();
      toast(`已加入下载队列 ${items.length} 项`);
    } catch (e) {
      toast("加入下载队列失败：" + e.message, "err");
    }
  }

  /* ---------- queue panel ---------- */
  function openQueue() {
    el.queuePanel.classList.add("open");
    el.scrim.classList.add("show");
  }
  function closeQueue() {
    el.queuePanel.classList.remove("open");
    el.scrim.classList.remove("show");
  }
  function renderQueue() {
    const q = state.queue;
    if (el.boostToggle) {
      el.boostToggle.textContent = `极速加速：${state.boost ? "开" : "关"}`;
      el.boostToggle.classList.toggle("on", !!state.boost);
    }
    if (el.concurrencyInput && document.activeElement !== el.concurrencyInput) {
      el.concurrencyInput.value = String(state.concurrency || 3);
    }
    if (el.effHint) {
      el.effHint.textContent = state.speedCap ? `上限 ${fmtSize(state.speedCap)}/s` : "";
      el.effHint.title = "站点可承受的最大总下载速度；命中限流会自动下调并保存";
    }
    el.queueSummary.textContent = `${q.length} 项`;
    const total = q.reduce((n, x) => n + (x.size || 0), 0);
    const done = q.filter((x) => x.status === "done").length;
    el.statusQueue.textContent = q.length ? `正在下载 ${done}/${q.length}` : "正在下载";
    el.statusText.textContent = state.running
      ? (state.paused ? "已暂停" : "正在下载")
      : q.length ? "队列已就绪" : "就绪";
    if (state.dragging) return;
    if (!q.length) {
      el.queueBody.innerHTML = `<div class="queue-empty">队列为空。<br>在列表里勾选 mod，再点“加入下载队列”。</div>`;
      el.queueFoot.innerHTML = "";
      return;
    }
    const set = new Set(q.map((x) => x.id));
    const pairs = pairsInSet(set);
    let html = "";
    if (pairs.length) {
      html += `<div class="q-warning">队列中有 ${pairs.length} 组冲突：${esc(pairs.map(([a, b]) => `${state.byId.get(a)?.name_cn} ↔ ${state.byId.get(b)?.name_cn}`).join("；"))}</div>`;
    }
    const itemHtml = (item, ordinal) => {
      const i = q.indexOf(item);
      const m = state.byId.get(item.id);
      const v = m ? versionObj(m, item.version) : null;
      const bad = (m?.conflicts || []).some((c) => {
        const cid = typeof c === "number" ? c : c.id;
        return set.has(cid);
      });
      const statusText = item.status === "done" ? '<span class="ok">完成</span>'
        : item.status === "downloading" ? `<span class="run">下载中${item.speed ? " " + item.speed : ""}</span>`
        : item.status === "starting" ? '<span class="wait">连接中</span>'
        : item.status === "paused" ? '<span class="pause">已暂停</span>'
        : item.status === "error" ? '<span class="err">失败</span>'
        : item.status === "cancelled" ? '<span class="err">已取消</span>' : '<span>等待</span>';
      const pct = Math.max(0, Math.min(100, item.progress || 0));
      const received = Number(item.received || 0) || (item.size ? item.size * pct / 100 : 0);
      const totalSize = Number(item.size || item.total || 0) || 0;
      const sizeInfo = item.status === "downloading"
        ? `<span class="q-dl">已下载 ${fmtSize(received)} / 文件大小 ${fmtSize(totalSize)}</span>` : "";
      const draggable = item.status !== "done";
      const thumb = m?.thumbnail ? `<img src="/api/thumb/${m.id}" alt="" loading="lazy">` : `<span class="ph">${esc((m?.name || "?")[0])}</span>`;
      return `<div class="q-item ${bad ? "bad" : ""}" data-qi="${i}" draggable="${draggable}">
        <div class="q-top">
          <span class="q-index">${String(ordinal + 1).padStart(2, "0")}</span>
          <div class="q-thumb">${thumb}</div>
          <div class="q-main">
            <div class="q-name">${esc(m?.name_cn || m?.name || ("#" + item.id))}</div>
            <div class="q-sub">v${esc(item.version || "?")} · ${fmtNum(v?.downloads || 0)} 次下载 · ${fmtSize(item.size || 0)}</div>
          </div>
          <div class="q-tags">${item.dep ? '<span class="q-tag dep">前置</span>' : ""}${bad ? '<span class="q-tag bad">冲突</span>' : ""}</div>
          ${item.status === "error" ? `<button class="q-retry" data-retry="${i}" title="${esc(item.error || "重试")}">重试</button>` : ""}
          ${item.status !== "downloading" && item.status !== "starting" ? `<button class="q-x" data-remove="${i}" title="移除">✕</button>` : ""}
        </div>
        <div class="progress"><i style="width:${pct}%"></i></div>
        <div class="q-status"><span>${statusText}</span>${sizeInfo}<span>${pct}%</span></div>
      </div>`;
    };
    const pendingItems = q.filter((x) => x.status !== "done");
    const doneItems = q.filter((x) => x.status === "done");
    const view = state.qView === "done" ? "done" : "pending";
    const shown = view === "done" ? doneItems : pendingItems;
    html += `<div class="q-tabs">
      <button class="q-tab ${view === "pending" ? "active" : ""}" data-qview="pending">待下载 <b>${pendingItems.length}</b></button>
      <button class="q-tab ${view === "done" ? "active" : ""}" data-qview="done">已完成 <b>${doneItems.length}</b></button>
    </div>`;
    const recent = view === "pending"
      ? [...state.recentDone.values()].filter((v) => Date.now() - v.ts < 6000)
      : [];
    if (recent.length) {
      html += `<div class="q-done-flash">刚刚完成：${esc(recent.map((v) => v.name).join("、"))}</div>`;
      const newest = Math.max(...recent.map((v) => v.ts));
      clearTimeout(state.recentTimer);
      state.recentTimer = setTimeout(() => {
        for (const [k, v] of state.recentDone) {
          if (Date.now() - v.ts > 6000) state.recentDone.delete(k);
        }
        renderQueue();
      }, Math.max(300, 6100 - (Date.now() - newest)));
    }
    if (!shown.length) {
      html += `<div class="queue-empty">${view === "done" ? "还没有已完成的项目。" : "没有待下载项目。"}</div>`;
    } else {
      html += shown.map((item, idx) => itemHtml(item, idx)).join("");
    }
    el.queueBody.innerHTML = html;
    const errCount = q.filter((x) => x.status === "error").length;
    el.queueFoot.innerHTML = `
      <div class="queue-total"><span>${q.length} 项，已完成 ${done} 项</span><b>${fmtSize(total)}</b></div>
      <div class="queue-actions">
        <button class="btn ghost" id="openFolder">打开目录</button>
        <button class="btn ghost" id="clearQueue" ${state.running ? "disabled" : ""}>清空</button>
        ${errCount ? `<button class="btn ghost" id="retryFailed">重试失败（${errCount}）</button>` : ""}
        ${state.running
          ? `<button class="btn ghost" id="${state.paused ? "resumeQueue" : "pauseQueue"}">${state.paused ? "继续下载" : "暂停"}</button>
             <button class="btn danger" id="cancelQueue">取消</button>`
          : `<button class="btn primary" id="startQueue">开始下载</button>`}
      </div>`;
  }

  /* ---------- download status ---------- */
  function trackCompletions(prev, next) {
    if (!prev.length) return;
    const now = Date.now();
    const prevStatus = new Map(prev.map((x) => [`${x.id}|${x.version}`, x.status]));
    for (const x of next) {
      const k = `${x.id}|${x.version}`;
      if (x.status === "done" && prevStatus.has(k) && prevStatus.get(k) !== "done") {
        const m = state.byId.get(x.id);
        state.recentDone.set(k, {
          name: m?.name_cn || m?.name || ("#" + x.id),
          ts: now,
        });
      }
    }
    for (const [k, v] of state.recentDone) {
      if (now - v.ts > 6000) state.recentDone.delete(k);
    }
  }
  async function loadStatus() {
    try {
      const res = await fetch("/api/status", { cache: "no-store" });
      if (!res.ok) return;
      const s = await res.json();
      state.folder = s.folder || state.folder;
      el.folderBtn.title = "下载目录：" + state.folder;
      if (el.folderPath) el.folderPath.textContent = state.folder || "下载目录";
      state.running = !!s.running;
      state.paused = !!s.paused;
      state.boost = !!s.boost;
      state.concurrency = Number(s.concurrency) || state.concurrency;
      state.speedCap = Number(s.speedCap) || state.speedCap;
      state.netSpeed = Number(s.netSpeed) || 0;
      trackCompletions(state.queue, s.queue || []);
      state.queue = s.queue || [];
      if (s.update?.running) startUpdatePolling();
      renderQueue();
      if (state.running) startStatusPolling();
    } catch (_) { /* 服务未启动时忽略 */ }
  }
  function startStatusPolling() {
    if (state.statusTimer) return;
    state.statusTimer = setInterval(async () => {
      try {
        const res = await fetch("/api/status", { cache: "no-store" });
        if (!res.ok) return;
        const s = await res.json();
        state.running = !!s.running;
        state.paused = !!s.paused;
        state.boost = !!s.boost;
        state.concurrency = Number(s.concurrency) || state.concurrency;
        state.speedCap = Number(s.speedCap) || state.speedCap;
        state.netSpeed = Number(s.netSpeed) || 0;
        trackCompletions(state.queue, s.queue || []);
        state.queue = s.queue || [];
        renderQueue();
        if (!state.running) {
          clearInterval(state.statusTimer);
          state.statusTimer = null;
          fetchList().catch(() => {});
          toast("下载结束");
        }
      } catch (_) { /* ignore */ }
    }, 500);
  }
  async function retryQueueItem(id, version) {
    try {
      const body = id === undefined ? {} : { id, version };
      const res = await fetch("/api/queue/retry", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      const payload = await res.json();
      if (!res.ok) throw new Error(payload.error || "HTTP " + res.status);
      state.queue = payload.queue || state.queue;
      renderQueue();
      if (!state.running) await startDownload();
      else toast("失败项已重新排队");
    } catch (e) {
      toast("重试失败：" + e.message, "err");
    }
  }
  async function toggleBoost() {
    const next = !state.boost;
    try {
      const res = await fetch("/api/boost", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ enabled: next }),
      });
      const payload = await res.json();
      if (!res.ok) throw new Error(payload.error || "HTTP " + res.status);
      state.boost = !!payload.boost;
      renderQueue();
      toast(state.boost ? "极速加速已开启（单文件最多 16 连接）" : "极速加速已关闭");
    } catch (e) {
      toast("切换加速失败：" + e.message, "err");
    }
  }
  async function pauseDownload() {
    try {
      const res = await fetch("/api/pause", { method: "POST" });
      if (!res.ok) throw new Error("HTTP " + res.status);
      state.paused = true;
      renderQueue();
      toast("已暂停下载");
    } catch (e) {
      toast("暂停失败：" + e.message, "err");
    }
  }
  async function resumeDownload() {
    try {
      const res = await fetch("/api/resume", { method: "POST" });
      const payload = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(payload.error || "HTTP " + res.status);
      state.paused = false;
      renderQueue();
      startStatusPolling();
      toast("继续下载");
    } catch (e) {
      toast("继续失败：" + e.message, "err");
    }
  }
  async function startDownload() {
    if (!state.queue.length) { toast("队列为空", "warn"); return; }
    const pairs = pairsInSet(new Set(state.queue.map((x) => x.id)));
    if (pairs.length && !state.conflictAck) {
      openModal(`
        <div class="modal-head"><div><h2>队列中有冲突</h2><p>下载可以继续，但安装后可能出问题。</p></div><button class="icon-btn" data-close-modal>✕</button></div>
        <div class="modal-body"><div class="warn-box bad">${esc(pairs.map(([a, b]) => `${state.byId.get(a)?.name_cn} ↔ ${state.byId.get(b)?.name_cn}`).join("；"))}</div>
        <label class="ack"><input type="checkbox" id="ackStart"> 我知道有冲突，仍然开始</label></div>
        <div class="modal-foot"><button class="btn ghost" data-close-modal>取消</button><button class="btn primary" data-start-anyway>开始下载</button></div>`);
      return;
    }
    await postStart();
  }
  async function postStart() {
    try {
      const res = await fetch("/api/start", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ack_conflicts: state.conflictAck }),
      });
      const payload = await res.json();
      if (!res.ok) {
        if (payload.conflicts) {
          state.conflictAck = false;
          toast("有冲突，需要先确认", "warn");
          return;
        }
        throw new Error(payload.error || "HTTP " + res.status);
      }
      state.running = true;
      state.paused = false;
      state.conflictAck = false;
      renderQueue();
      startStatusPolling();
      loadStatus();
    } catch (e) {
      toast("开始失败：" + e.message, "err");
    }
  }

  /* ---------- modals ---------- */
  function openModal(html) {
    el.modal.classList.remove("detail-modal");
    el.modal.innerHTML = html;
    el.modal.classList.add("show");
    el.overlay.classList.add("show");
  }
  function closeModal() {
    el.modal.classList.remove("show", "detail-modal");
    el.overlay.classList.remove("show");
    state._pendingPlan = null;
  }
  function openFolderModal() {
    openModal(`
      <div class="modal-head"><div><h2>下载目录</h2><p>文件会保存到这个目录。目录不存在时会自动创建。</p></div><button class="icon-btn" data-close-modal>✕</button></div>
      <div class="modal-body">
        <div class="field"><label for="folderInput">绝对路径</label><input id="folderInput" value="${esc(state.folder || "")}" placeholder="D:\\SPT\\downloads"></div>
      </div>
      <div class="modal-foot"><button class="btn ghost" data-close-modal>取消</button><button class="btn primary" data-save-folder>保存</button></div>`);
  }
  async function saveFolder() {
    const value = ($("#folderInput")?.value || "").trim();
    if (!value) { toast("路径不能为空", "warn"); return; }
    try {
      const res = await fetch("/api/config", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ folder: value }),
      });
      const payload = await res.json();
      if (!res.ok) throw new Error(payload.error || "HTTP " + res.status);
      state.folder = payload.folder;
      if (el.folderPath) el.folderPath.textContent = state.folder || "下载目录";
      el.folderBtn.title = "下载目录：" + state.folder;
      closeModal();
      toast("下载目录已保存");
    } catch (e) {
      toast("保存失败：" + e.message, "err");
    }
  }
  function openUpdateModal() {
    openModal(`
      <div class="modal-head"><div><h2>更新数据</h2><p>从 The Forge API 重新抓取 4.1.x mod 列表。已缓存的内容会跳过。</p></div><button class="icon-btn" data-close-modal>✕</button></div>
      <div class="modal-body">
        <div class="section"><h3>说明</h3><ul class="feature-list">
          <li>抓取期间可以继续浏览当前数据。</li>
        </ul></div>
        <div class="section" id="updateLogSection" style="display:none"><h3>进度</h3><div class="log-box" id="updateLog"></div></div>
      </div>
      <div class="modal-foot"><button class="btn ghost" data-close-modal>关闭</button><button class="btn primary" data-start-update>开始更新</button></div>`);
  }

  /* ---------- 软件更新（GitHub Releases） ---------- */
  async function openAppUpdateModal() {
    let res;
    try {
      res = await fetch("/api/app/check?force=1", { cache: "no-store" }).then((r) => r.json());
    } catch (e) {
      toast("检查更新失败：" + e.message, "err");
      return;
    }
    if (!res.ok) { toast(res.message || "检查更新失败", "err"); return; }
    const cur = esc(res.current || "?");
    const head = `<div class="modal-head"><div><h2>软件更新</h2><p>从 GitHub Releases 检查新版本。</p></div><button class="icon-btn" data-close-modal>✕</button></div>`;
    let body, foot;
    if (!res.configured) {
      body = `<div class="modal-body"><div class="warn-box">尚未配置更新仓库。</div>
        <p class="muted" style="margin-top:10px">把 version.json 里的 <code>repo</code> 填成 GitHub 仓库（owner/name），发布 Release 并上传更新包后即可使用。</p></div>`;
      foot = `<div class="modal-foot"><button class="btn ghost" data-close-modal>知道了</button></div>`;
    } else if (!res.asset) {
      body = `<div class="modal-body"><div class="warn-box">${esc(res.message || "Release 里没有可用的更新包")}</div></div>`;
      foot = `<div class="modal-foot"><button class="btn ghost" data-close-modal>关闭</button></div>`;
    } else if (!res.update_available) {
      body = `<div class="modal-body"><p>当前版本 <b>v${cur}</b>，已经是最新。</p>
        ${res.latest ? `<p class="muted">最新发布：v${esc(res.latest)}${res.published_at ? " · " + esc(res.published_at.slice(0, 10)) : ""}</p>` : ""}</div>`;
      foot = `<div class="modal-foot"><button class="btn ghost" data-close-modal>关闭</button></div>`;
    } else {
      body = `<div class="modal-body">
        <p>当前版本 <b>v${cur}</b> → 最新版本 <b>v${esc(res.latest)}</b></p>
        <p class="muted">更新包 ${fmtSize(res.asset.size || 0)} · ${res.asset.digest ? "GitHub 提供 sha256" : "无 sha256，仅校验包完整性"}</p>
        ${res.notes ? `<div class="section"><h3>更新说明</h3><div class="log-box" style="max-height:200px;white-space:pre-wrap">${esc(res.notes)}</div></div>` : ""}
        <p class="muted" style="margin-top:12px">只替换程序文件（app/、server.py、updater.py、version.json 等），data、cache、downloads、网站快照数据不动；安装时服务会重启几秒。</p>
      </div>`;
      foot = `<div class="modal-foot"><button class="btn ghost" data-close-modal>取消</button><button class="btn primary" data-app-update>下载并安装</button></div>`;
    }
    openModal(head + body + foot);
  }

  /* ---------- 打开网站时自动检查新版本 ---------- */
  async function checkAppVersionOnBoot() {
    if (!el.appUpdateBar) return;
    try {
      const ctrl = new AbortController();
      const timer = setTimeout(() => ctrl.abort(), 8000);
      const res = await fetch("/api/app/check", { cache: "no-store", signal: ctrl.signal });
      clearTimeout(timer);
      if (!res.ok) return;
      const info = await res.json();
      if (!info || info.ok === false || !info.configured || !info.update_available) return;
      el.appUpdateLatest.textContent = "v" + (info.latest || "");
      el.appUpdateCurrent.textContent = info.current ? `（当前 v${info.current}）` : "";
      el.appUpdateBar.hidden = false;
    } catch (e) { /* 网络失败/超时：静默，不影响正常使用 */ }
  }

  async function startAppUpdate() {
    const btn = document.querySelector("[data-app-update]");
    if (btn) { btn.disabled = true; btn.textContent = "下载中…"; }
    try {
      const res = await fetch("/api/app/apply", { method: "POST" });
      const payload = await res.json();
      if (!res.ok) throw new Error(payload.error || "HTTP " + res.status);
      openModal(`<div class="modal-head"><div><h2>正在安装更新</h2><p>服务会短暂重启，请不要关闭本页。</p></div></div>
        <div class="modal-body"><p>更新包已下载并校验${payload.checked ? "（sha256 通过）" : "（仅检查了包完整性）"}，正在替换文件并重启服务…</p>
        <p class="muted">页面会自动刷新，通常不超过 15 秒。</p></div>`);
      waitServerRestart();
    } catch (e) {
      toast("更新失败：" + e.message, "err");
      if (btn) { btn.disabled = false; btn.textContent = "下载并安装"; }
    }
  }

  async function waitServerRestart() {
    const started = Date.now();
    await new Promise((r) => setTimeout(r, 1500));
    while (Date.now() - started < 90000) {
      try {
        const r = await fetch("/api/status", { cache: "no-store" });
        if (r.ok) {
          toast("更新完成，正在刷新");
          setTimeout(() => location.reload(), 700);
          return;
        }
      } catch (e) { /* 服务重启中，继续等 */ }
      await new Promise((r) => setTimeout(r, 1200));
    }
    toast("服务没有在 90 秒内回来，请手动重启", "warn");
  }
  async function startUpdate() {
    try {
      const res = await fetch("/api/refresh", { method: "POST" });
      const payload = await res.json();
      if (!res.ok) throw new Error(payload.error || "HTTP " + res.status);
      const sec = $("#updateLogSection");
      if (sec) sec.style.display = "";
      startUpdatePolling();
      toast("已开始更新数据");
    } catch (e) {
      toast("更新失败：" + e.message, "err");
    }
  }
  function startUpdatePolling() {
    if (state.updateTimer) return;
    const section = () => $("#updateLogSection");
    state.updateTimer = setInterval(async () => {
      try {
        const res = await fetch("/api/status", { cache: "no-store" });
        if (!res.ok) return;
        const s = await res.json();
        const sec = section();
        if (sec && s.update) {
          sec.style.display = "";
          const box = $("#updateLog");
          if (box) {
            box.textContent = s.update.log || "";
            box.scrollTop = box.scrollHeight;
          }
        }
        if (s.update && !s.update.running) {
          clearInterval(state.updateTimer);
          state.updateTimer = null;
          toast("数据更新完成，正在重新加载");
          await loadData();
          closeModal();
        }
      } catch (_) { /* ignore */ }
    }, 1200);
  }

  /* ---------- toasts ---------- */
  function toast(msg, kind = "") {
    const node = document.createElement("div");
    node.className = "toast " + kind;
    node.textContent = msg;
    el.toasts.appendChild(node);
    setTimeout(() => {
      node.style.opacity = "0";
      node.style.transition = ".18s";
      setTimeout(() => node.remove(), 200);
    }, 3200);
  }

  /* ---------- events ---------- */
  function updateSortDir() {
    el.sortDir.classList.toggle("asc", state.sortDir === "asc");
    el.sortDir.title = state.sortDir === "asc" ? "升序" : "降序";
  }
  function bind() {
    let dragQi = null;
    const applyPageJump = () => {
      if (!el.pageJump) return;
      const totalPages = Math.max(1, Math.ceil(filteredMods().length / PAGE_SIZE));
      state.page = Math.max(1, Math.min(Number(el.pageJump.value) || 1, totalPages));
      render();
      el.modList.scrollTop = 0;
    };
    if (el.pageJump) {
      el.pageJump.addEventListener("change", applyPageJump);
      el.pageJump.addEventListener("keydown", (e) => {
        if (e.key === "Enter") {
          e.preventDefault();
          applyPageJump();
          el.pageJump.blur();
        }
      });
    }
    el.queueBody.addEventListener("dragstart", (e) => {
      const item = e.target.closest(".q-item[draggable='true']");
      if (!item) return;
      dragQi = Number(item.dataset.qi);
      state.dragging = true;
      item.classList.add("dragging");
      e.dataTransfer.effectAllowed = "move";
      e.dataTransfer.setData("text/plain", String(dragQi));
    });
    el.queueBody.addEventListener("dragend", (e) => {
      e.target.closest(".q-item")?.classList.remove("dragging");
      el.queueBody.querySelectorAll(".drop-target").forEach((n) => n.classList.remove("drop-target"));
      state.dragging = false;
      dragQi = null;
      renderQueue();
    });
    el.queueBody.addEventListener("dragover", (e) => {
      const item = e.target.closest(".q-item");
      if (!item || dragQi === null) return;
      e.preventDefault();
      el.queueBody.querySelectorAll(".drop-target").forEach((n) => n.classList.remove("drop-target"));
      if (Number(item.dataset.qi) !== dragQi) item.classList.add("drop-target");
    });
    el.queueBody.addEventListener("drop", async (e) => {
      const item = e.target.closest(".q-item");
      if (!item || dragQi === null) return;
      e.preventDefault();
      state.dragging = false;
      const target = Number(item.dataset.qi);
      const targetItem = state.queue[target];
      const moved = state.queue[dragQi];
      if (!moved) { dragQi = null; return; }
      // 任一方正在下载：交换两者位置，正在下载的一方中止后按新位置重新排队
      if (targetItem && (targetItem.status === "downloading" || moved.status === "downloading")) {
        try {
          const res = await fetch("/api/queue/swap", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              a: { id: moved.id, version: moved.version },
              b: { id: targetItem.id, version: targetItem.version },
            }),
          });
          const payload = await res.json();
          if (!res.ok) throw new Error(payload.error || "HTTP " + res.status);
          state.queue = payload.queue || state.queue;
          renderQueue();
        } catch (err) {
          toast("替换下载位置失败：" + err.message, "err");
        }
        dragQi = null;
        return;
      }
      const order = state.queue.slice();
      const [movedItem] = order.splice(dragQi, 1);
      if (movedItem) order.splice(target, 0, movedItem);
      state.queue = order;
      renderQueue();
      try {
        const res = await fetch("/api/queue/reorder", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ items: order.map((x) => ({ id: x.id, version: x.version })) }),
        });
        const payload = await res.json();
        if (!res.ok) throw new Error(payload.error || "HTTP " + res.status);
        state.queue = payload.queue || state.queue;
        renderQueue();
      } catch (err) {
        toast("调整顺序失败：" + err.message, "err");
      }
      dragQi = null;
    });
    el.themeToggle.addEventListener("click", toggleTheme);
    el.listBtn.addEventListener("click", openListModal);
    el.selListBtn.addEventListener("click", () => addSelectedToList());
    el.folderBtn.addEventListener("click", openFolderModal);
    el.updateBtn.addEventListener("click", openUpdateModal);
    el.appUpdateBtn.addEventListener("click", openAppUpdateModal);
    if (el.appUpdateGo) el.appUpdateGo.addEventListener("click", openAppUpdateModal);
    if (el.appUpdateClose) el.appUpdateClose.addEventListener("click", () => { el.appUpdateBar.hidden = true; });
    el.closeQueue.addEventListener("click", closeQueue);
    if (el.queueOpenBtn) el.queueOpenBtn.addEventListener("click", () => { openQueue(); renderQueue(); });
    if (el.concurrencyInput) {
      el.concurrencyInput.addEventListener("change", async () => {
        const n = Math.max(1, Math.floor(Number(el.concurrencyInput.value) || 1));
        try {
          const res = await fetch("/api/concurrency", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ value: n }),
          });
          const payload = await res.json();
          if (!res.ok) throw new Error(payload.error || "HTTP " + res.status);
          state.concurrency = Number(payload.concurrency) || n;
          el.concurrencyInput.value = String(state.concurrency);
          toast(`并行下载数已设为 ${state.concurrency}`);
        } catch (e) {
          el.concurrencyInput.value = String(state.concurrency);
          toast("设置并行数失败：" + e.message, "err");
        }
      });
    }
    el.scrim.addEventListener("click", closeQueue);
    el.overlay.addEventListener("click", closeModal);
    el.selQueueBtn.addEventListener("click", () => addToQueue(Array.from(state.selected)));
    el.clearSelection.addEventListener("click", () => {
      state.selected.clear();
      state.page = 1;
      if (state.selectedOnly) render();
      else refreshSelection();
    });
    el.directDownloadBtn.addEventListener("click", () => directDownload(Array.from(state.selected)));
    el.resetFilters.addEventListener("click", () => {
      state.query = "";
      state.categories.clear();
      state.fikaOnly = false;
      state.fikaNoOnly = false;
      state.fikaUnknownOnly = false;
      state.favOnly = false;
      state.selectedOnly = false;
      state.showHidden = false;
      state.page = 1;
      el.search.value = "";
      el.fikaOnly.checked = false;
      el.fikaNoOnly.checked = false;
      el.fikaUnknownOnly.checked = false;
      el.favOnly.checked = false;
      el.selectedOnly.checked = false;
      el.showHidden.checked = false;
      localStorage.setItem("forge-show-hidden", "0");
      renderCategories();
      render();
    });
    el.selectVisible.addEventListener("click", () => {
      const list = filteredMods();
      const start = (state.page - 1) * PAGE_SIZE;
      const pageItems = list.slice(start, start + PAGE_SIZE);
      if (!pageItems.length) return;
      const allSelected = pageItems.every((m) => state.selected.has(m.id));
      for (const m of pageItems) {
        if (allSelected) state.selected.delete(m.id);
        else state.selected.add(m.id);
      }
      state.conflictAck = false;
      if (state.selectedOnly) render();
      else refreshSelection();
    });
    el.selectFiltered.addEventListener("click", () => {
      const list = filteredMods();
      if (!list.length) return;
      const allSelected = list.every((m) => state.selected.has(m.id));
      for (const m of list) {
        if (allSelected) state.selected.delete(m.id);
        else state.selected.add(m.id);
      }
      state.conflictAck = false;
      if (state.selectedOnly) render();
      else refreshSelection();
    });
    el.search.addEventListener("input", () => {
      state.query = el.search.value;
      state.page = 1;
      render();
    });
    el.sort.addEventListener("change", () => {
      state.sort = el.sort.value;
      state.sortDir = state.sort === "name" ? "asc" : "desc";
      updateSortDir();
      state.page = 1;
      render();
    });
    el.sortDir.addEventListener("click", () => {
      state.sortDir = state.sortDir === "asc" ? "desc" : "asc";
      updateSortDir();
      state.page = 1;
      render();
    });
    for (const [input, key] of [[el.fikaOnly, "fikaOnly"], [el.fikaNoOnly, "fikaNoOnly"], [el.fikaUnknownOnly, "fikaUnknownOnly"], [el.favOnly, "favOnly"], [el.selectedOnly, "selectedOnly"]]) {
      input.addEventListener("change", () => { state[key] = input.checked; state.page = 1; render(); });
    }
    el.showHidden.addEventListener("change", () => {
      state.showHidden = el.showHidden.checked;
      localStorage.setItem("forge-show-hidden", state.showHidden ? "1" : "0");
      state.page = 1;
      render();
    });
    el.listFileInput.addEventListener("change", async () => {
      const file = el.listFileInput.files?.[0];
      el.listFileInput.value = "";
      if (!file) return;
      try {
        const text = await file.text();
        const payload = await importList({ content: text, filename: file.name });
        toast(`已导入 ${payload.added} 个，更新 ${payload.updated} 个`);
        openListModal();
      } catch (e) {
        toast("导入失败：" + e.message, "err");
      }
    });
    document.addEventListener("change", (e) => {
      const t = e.target;
      if (t.id === "autoListToggle") {
        const enabled = t.checked;
        fetch("/api/list/auto", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ enabled }),
        })
          .then(async (r) => {
            const p = await r.json();
            if (!r.ok) throw new Error(p.error || "HTTP " + r.status);
            state.list.auto = p.auto;
            toast(enabled ? "下载完成后会自动加入清单" : "已关闭自动加入清单");
          })
          .catch((err) => {
            t.checked = !enabled;
            toast("设置失败：" + err.message, "err");
          });
        return;
      }
      if (t.matches("[data-check]")) {
        const id = Number(t.dataset.check);
        const m = state.byId.get(id);
        if (t.checked) {
          const names = Array.from(conflictMap().get(id) || []);
          state.selected.add(id);
          state.conflictAck = false;
          if (names.length) toast(`已选 ${m.name_cn || m.name}，与 ${names.join("、")} 冲突`, "warn");
        } else {
          state.selected.delete(id);
        }
        if (state.selectedOnly) render();
        else refreshSelection();
      }
    });
    el.modList.addEventListener("load", (e) => {
      const img = e.target;
      if (!(img instanceof HTMLImageElement) || !img.closest(".thumb")) return;
      const row = img.closest(".mod-row");
      if (row) loadedThumbs.add(Number(row.dataset.id));
    }, true);
    el.modList.addEventListener("click", (e) => {
      const row = e.target.closest(".mod-row");
      if (!row) return;
      const od = e.target.closest("[data-oddba-detail]");
      if (od) {
        const om = state.byId.get(Number(od.dataset.oddbaDetail));
        if (om) openOddbaDetails(om);
        return;
      }
      const dlRow = e.target.closest("[data-oddba-dlrow]");
      if (dlRow) {
        const om = state.byId.get(Number(dlRow.dataset.oddbaDlrow));
        if (om) {
          const totalFiles = Math.max((om.files || []).length, Number(om.open_files) || 0);
          if (totalFiles > 1) {
            toast(`本帖有 ${totalFiles} 个附件，请在详情中选择要下载的文件`, "warn");
            openOddbaDetails(om);
            return;
          }
          const f = (om.files || []).find((x) => x && x.link);
          if (f) {
            const fid = Number((String(f.link).match(/\/file\/post\/\d+\/(\d+)/) || [])[1] || 0);
            oddbaDownload(om, fid, f.name || "", !!f.need_login).then((ok) => {
              if (!ok) openOddbaDetails(om);
            });
          } else {
            openOddbaDetails(om);
          }
        }
        return;
      }
      if (e.target.closest("button, input, a, label, select, textarea")) return;
      if (e.target.closest(".summary-text")) { openDetails(Number(row.dataset.id)); return; }
      const cb = row.querySelector("input[data-check]");
      if (!cb) return;
      cb.checked = !cb.checked;
      cb.dispatchEvent(new Event("change", { bubbles: true }));
    });
    document.addEventListener("click", (e) => {
      const btn = e.target.closest("button");
      if (btn) {
        if (btn.dataset.jump !== undefined) {
          const row = btn.closest(".mod-row");
          jumpToMod(Number(btn.dataset.jump), row ? Number(row.dataset.id) : null);
          return;
        }
        if (btn.dataset.jumpBack !== undefined) {
          jumpToMod(Number(btn.dataset.jumpBack), null);
          return;
        }
        if (btn.dataset.fav !== undefined) { toggleFavorite(Number(btn.dataset.fav)); return; }
        if (btn.dataset.direct !== undefined) { directDownload([Number(btn.dataset.direct)]); return; }
        if (btn.dataset.add !== undefined) {
          if (btn.closest("#modal")) closeModal();
          addToQueue([Number(btn.dataset.add)]);
          return;
        }
        if (btn.dataset.detail !== undefined) { openDetails(Number(btn.dataset.detail)); return; }
        if (btn.dataset.hide !== undefined) {
          toggleHidden(Number(btn.dataset.hide));
          if (btn.closest("#modal")) closeModal();
          return;
        }
        if (btn.dataset.cat !== undefined) {
          const cat = btn.dataset.cat;
          if (cat === "all") {
            state.categories.clear();
          } else if (e.shiftKey) {
            if (state.categories.has(cat)) state.categories.delete(cat);
            else state.categories.add(cat);
          } else {
            state.categories.clear();
            state.categories.add(cat);
          }
          state.page = 1;
          renderCategories();
          render();
          el.sidebar.classList.remove("open");
          return;
        }
        if (btn.dataset.page !== undefined) {
          const p = Number(btn.dataset.page);
          if (p >= 1) { state.page = p; render(); el.modList.scrollTop = 0; }
          return;
        }
        if (btn.dataset.retry !== undefined) {
          const item = state.queue[Number(btn.dataset.retry)];
          if (item) retryQueueItem(item.id, item.version);
          return;
        }
        if (btn.dataset.remove !== undefined) {
          const idx = Number(btn.dataset.remove);
          const item = state.queue[idx];
          if (!item) return;
          fetch("/api/queue/remove", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ id: item.id, version: item.version }),
          }).then(async (r) => {
            const p = await r.json().catch(() => ({}));
            if (!r.ok) throw new Error(p.error || "HTTP " + r.status);
            state.queue = p.queue || [];
            renderQueue();
          }).catch((e) => toast("移除失败：" + e.message, "err"));
          return;
        }
        if (btn.dataset.confirmQueue !== undefined) { confirmQueue(); return; }
        if (btn.dataset.closeModal !== undefined) { closeModal(); return; }
        if (btn.dataset.listRemove !== undefined) { removeListEntry(Number(btn.dataset.listRemove)); return; }
        if (btn.dataset.listRefresh !== undefined) { refreshListModal(); return; }
        if (btn.dataset.listOpen !== undefined) { openListFile(); return; }
        if (btn.dataset.listSelect !== undefined) { selectFromList(); return; }
        if (btn.dataset.listCreate !== undefined) { createList(); return; }
        if (btn.dataset.listClear !== undefined) { clearList(); return; }
        if (btn.dataset.listAddsel !== undefined) { addSelectedToList({ rerender: true }); return; }
        if (btn.dataset.listImport !== undefined) { el.listFileInput.click(); return; }
        if (btn.dataset.listScan !== undefined) { openScanModal(); return; }
        if (btn.dataset.listBack !== undefined) { openListModal(); return; }
        if (btn.dataset.scanStart !== undefined) { startScan(); return; }
        if (btn.dataset.scanImport !== undefined) {
          importList({ path: btn.dataset.scanImport })
            .then((p) => { toast(`已导入 ${p.added} 个，更新 ${p.updated} 个`); openListModal(); })
            .catch((e) => toast("导入失败：" + e.message, "err"));
          return;
        }
        if (btn.dataset.saveFolder !== undefined) { saveFolder(); return; }
        if (btn.dataset.startUpdate !== undefined) { startUpdate(); return; }
        if (btn.dataset.appUpdate !== undefined) { startAppUpdate(); return; }
        if (btn.dataset.startAnyway !== undefined) {
          const ack = $("#ackStart");
          if (ack && !ack.checked) { toast("先勾选确认", "warn"); return; }
          state.conflictAck = true;
          closeModal();
          postStart();
          return;
        }
        if (btn.dataset.qview !== undefined) {
          state.qView = btn.dataset.qview === "done" ? "done" : "pending";
          renderQueue();
          return;
        }
        if (btn.id === "boostToggle") { toggleBoost(); return; }
        if (btn.id === "retryFailed") { retryQueueItem(); return; }
        if (btn.id === "startQueue") { startDownload(); return; }
        if (btn.id === "pauseQueue") { pauseDownload(); return; }
        if (btn.id === "resumeQueue") { resumeDownload(); return; }
        if (btn.id === "cancelQueue") {
          fetch("/api/cancel", { method: "POST" }).then(() => toast("已请求取消")).catch(() => {});
          return;
        }
        if (btn.id === "clearQueue") {
          fetch("/api/clear", { method: "POST" }).then((r) => r.json()).then((p) => { state.queue = p.queue || []; renderQueue(); }).catch(() => {});
          return;
        }
        if (btn.id === "openFolder") {
          fetch("/api/open-folder", { method: "POST" }).then(() => toast("已打开下载目录")).catch(() => toast("打开失败", "err"));
          return;
        }
      }
      const sideToggle = e.target.closest("#sidebarToggle");
      if (sideToggle) { el.sidebar.classList.toggle("open"); return; }
    });
    document.addEventListener("keydown", (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        el.search.focus();
      }
      if (e.key === "Escape") { closeModal(); closeQueue(); el.sidebar.classList.remove("open"); }
    });
  }

  /* ---------- boot ---------- */
  function syncSelbarHeight() {
    if (!el.selectionbar) return;
    document.documentElement.style.setProperty("--selbar-h", el.selectionbar.offsetHeight + "px");
  }
  initTheme();
  initHidden();
  initFavorites();
  bind();
  syncSelbarHeight();
  if (window.ResizeObserver) new ResizeObserver(syncSelbarHeight).observe(el.selectionbar);
  window.addEventListener("resize", syncSelbarHeight);
  setTimeout(checkAppVersionOnBoot, 700);
  loadData().catch((e) => {
    el.modList.innerHTML = `<div class="empty">数据加载失败：${esc(e.message)}<br>请确认本地服务已启动。</div>`;
    el.statusText.textContent = "数据加载失败";
  });
})();
