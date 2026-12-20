// Android presentation only. Keep the player's original DOM nodes and event handlers:
// the desktop code remains the single source of truth for playback, answers and imports.
(() => {
  "use strict";

  const $ = (selector) => document.querySelector(selector);
  const byId = (id) => document.getElementById(id);
  const icon = (paths) => '<svg viewBox="0 0 24 24" width="22" height="22" fill="none" ' +
    'stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" ' +
    'aria-hidden="true">' + paths + '</svg>';
  function button(id, label, content, onClick) {
    const el = document.createElement("button");
    el.type = "button";
    el.id = id;
    el.className = "phone-btn";
    el.setAttribute("aria-label", label);
    el.innerHTML = content;
    el.addEventListener("click", onClick);
    return el;
  }
  function watchClass(el, update) {
    new MutationObserver(update).observe(el, { attributes: true, attributeFilter: ["class"] });
    update();
  }

  const workspace = byId("workspace");
  const library = byId("left-sidebar");
  const questions = byId("right-panel");
  const libraryToggle = byId("toggle-left-btn");
  const examToggle = byId("toggle-right-btn");
  const title = byId("current-set-badge");
  const more = button("phone-more", "更多设置",
    icon('<path stroke-width="3.6" d="M5 12h.01M12 12h.01M19 12h.01"/>'), openSettings);
  libraryToggle.innerHTML = icon('<path d="M4 4v16M9 4v16M14 5l5 14M4 8h5"/>') + "<span>曲库</span>";
  libraryToggle.setAttribute("aria-label", "曲库和目录");
  libraryToggle.setAttribute("aria-controls", library.id);
  examToggle.setAttribute("aria-controls", questions.id);
  examToggle.querySelector("span").textContent = "题目";
  const addQuestions = byId("toolbar-add-questions-btn");
  addQuestions.textContent = "＋题目";
  addQuestions.setAttribute("aria-label", "添加配套题目和解析");
  const track = document.createElement("div");
  track.className = "phone-track";
  track.append(title, byId("sentence-progress-tag"));
  $(".header-left").append(track);
  $(".header-right").append(addQuestions, more);
  watchClass(byId("active-job-banner"), () => {
    libraryToggle.classList.toggle("phone-importing", !byId("active-job-banner").classList.contains("hidden"));
  });

  // On phones a panel is a temporary layer, not a saved desktop preference.
  const shade = button("phone-shade", "收起面板", "", closeDrawer);
  workspace.prepend(shade);
  const tabs = document.createElement("div");
  tabs.className = "phone-tabs";
  const setsTab = button("phone-sets", "听力曲库", "听力曲库", () => libraryTab(false));
  const indexTab = button("phone-outline", "结构和题号", "目录与题号", () => libraryTab(true));
  const closeIcon = icon('<path d="M6 6l12 12M18 6L6 18"/>');
  tabs.append(setsTab, indexTab, button("phone-close-library", "关闭曲库", closeIcon, closeDrawer));
  library.prepend(tabs);
  function libraryTab(outline) {
    library.classList.toggle("phone-show-outline", outline);
    setsTab.setAttribute("aria-pressed", String(!outline));
    indexTab.setAttribute("aria-pressed", String(outline));
  }
  libraryTab(false);
  $(".exam-header").append(button("phone-close-exam", "关闭题目", closeIcon, closeDrawer));
  function drawer(name) {
    workspace.dataset.drawer = name;
    libraryToggle.setAttribute("aria-expanded", String(name === "library"));
    examToggle.setAttribute("aria-expanded", String(name === "exam"));
    $(".center-pane .transcript-wrapper").inert = Boolean(name);
    $(".transcript-toolbar").inert = Boolean(name);
  }
  function closeDrawer() { drawer(""); }
  closeDrawer();
  for (const [toggle, name] of [[libraryToggle, "library"], [examToggle, "exam"]]) {
    toggle.addEventListener("click", (event) => {
      event.stopImmediatePropagation();
      // Dismiss the dock popover before covering it; Back should close the visible drawer.
      setAdjustment("");
      if (name === "library") libraryTab(false);
      drawer(workspace.dataset.drawer === name ? "" : name);
    }, true);
  }
  watchClass(examToggle, () => {
    if (examToggle.classList.contains("hidden") && workspace.dataset.drawer === "exam") closeDrawer();
  });
  library.addEventListener("click", (event) => {
    if (event.target.closest(".set-item, .outline-item, .q-chip, #open-import-btn, #active-job-banner")) {
      closeDrawer();
    }
  }, true);
  questions.addEventListener("click", (event) => {
    if (event.target.closest(".q-jump-btn, .q-evidence-chip, .q-evidence-jump-btn")) closeDrawer();
  }, true);

  // Search replaces the mode strip instead of reducing transcript height.
  const toolbar = $(".transcript-toolbar");
  const tools = $(".transcript-toolbar-left");
  const searchArea = $(".transcript-toolbar-right");
  const searchInput = byId("transcript-search-input");
  searchInput.placeholder = "搜索原文或译文";
  const filters = document.createElement("div");
  filters.className = "phone-filters";
  const star = byId("starred-filter-btn");
  star.setAttribute("aria-label", "只看收藏");
  star.firstElementChild.innerHTML = icon('<path d="M12 3l2.8 5.8 6.4.9-4.6 4.5 1.1 6.4-5.7-3-5.7 3 1.1-6.4-4.6-4.5 6.4-.9z"/>');
  const searchToggle = button("phone-search", "搜索原文或译文",
    icon('<circle cx="10.5" cy="10.5" r="6.8"/><path d="M16 16l5 5"/>'), () => {
      toolbar.classList.add("phone-searching");
      searchInput.focus();
    });
  function closeSearch() {
    if (searchInput.value) {
      searchInput.value = "";
      searchInput.dispatchEvent(new Event("input", { bubbles: true }));
    }
    searchInput.blur();
    toolbar.classList.remove("phone-searching");
  }
  filters.append($(".player-row-tools .segmented-control"), star, searchToggle);
  toolbar.prepend(filters);
  tools.append(byId("starred-loop-btn"));
  searchArea.append(button("phone-search-done", "结束搜索", "取消", closeSearch));
  searchInput.addEventListener("keydown", (event) => {
    if (event.key === "Enter") searchInput.blur();
  });
  searchInput.addEventListener("focus", () => document.body.classList.add("phone-typing"));
  searchInput.addEventListener("blur", () => document.body.classList.remove("phone-typing"));

  // Both the transcript and the question sheet share this live, bottom-aligned transport.
  const player = $(".player-bar");
  const transport = $(".transport-group");
  const timeline = $(".timeline-group");
  const speedChoices = $(".speed-group");
  const points = $(".ab-group");
  const controls = document.createElement("div");
  controls.className = "phone-controls";
  const speed = button("phone-speed", "选择播放倍速", "", () => adjust("speed"));
  const ab = button("phone-ab", "设置 A–B 区间复读", "A–B", () => adjust("ab"));
  function setAdjustment(which) {
    player.dataset.adjust = which;
    speed.setAttribute("aria-expanded", String(which === "speed"));
    ab.setAttribute("aria-expanded", String(which === "ab"));
  }
  function adjust(which) {
    setAdjustment(player.dataset.adjust === which ? "" : which);
  }
  setAdjustment("");
  const syncSpeed = () => {
    const selected = speedChoices.querySelector(".active");
    if (selected) speed.textContent = selected.dataset.speed + "×";
  };
  new MutationObserver(syncSpeed).observe(speedChoices,
    { subtree: true, attributes: true, attributeFilter: ["class"] });
  syncSpeed();
  speedChoices.addEventListener("click", (event) => {
    if (event.target.closest(".speed-pill")) setAdjustment("");
  });
  watchClass(byId("ab-set-a-btn"), () => {
    ab.classList.toggle("active", byId("ab-set-a-btn").classList.contains("active"));
  });
  byId("ab-set-a-btn").textContent = "设 A 点";
  byId("ab-set-b-btn").textContent = "设 B 点";
  byId("ab-clear-btn").textContent = "清除";
  points.append(button("phone-close-ab", "收起区间设置", closeIcon, () => setAdjustment("")));
  speedChoices.append(button("phone-close-speed", "收起倍速选择", closeIcon, () => setAdjustment("")));
  const icons = {
    "prev-seg-btn": ["上一句", '<path d="M5 5v14"/><path d="M19 5L9 12l10 7z" fill="currentColor"/>'],
    "next-seg-btn": ["下一句", '<path d="M19 5v14"/><path d="M5 5l10 7-10 7z" fill="currentColor"/>'],
    "rewind-btn": ["后退 5 秒", '<path d="M4 10a8.5 8.5 0 1 0 3-5L4 8M4 3v5h5"/>'],
    "forward-btn": ["前进 5 秒", '<path d="M20 10a8.5 8.5 0 1 1-3-5l3 3M20 3v5h-5"/>'],
  };
  for (const [id, [label, path]] of Object.entries(icons)) {
    const btn = byId(id);
    btn.setAttribute("aria-label", label);
    btn.innerHTML = icon(path + (label.includes("5") ?
      '<text x="12" y="16" text-anchor="middle" stroke="none" fill="currentColor" font-size="10" font-weight="700">5</text>' : ""));
  }
  controls.append(speed, byId("replay-seg-btn"), byId("single-loop-btn"), byId("sentence-pause-btn"), ab);
  player.append(speedChoices, points, timeline, transport, controls);
  new ResizeObserver(() => {
    document.body.style.setProperty("--dock-height", player.offsetHeight + "px");
  }).observe(player);
  document.body.append(byId("toast-banner"));

  // Less frequent controls are one tap away. Move, don't clone, so their state stays in sync.
  const settings = document.createElement("div");
  settings.id = "phone-settings";
  settings.className = "modal-backdrop hidden";
  settings.setAttribute("role", "dialog");
  settings.setAttribute("aria-modal", "true");
  settings.setAttribute("aria-label", "精听设置");
  settings.innerHTML = '<div class="modal-card"><div class="modal-header"><h3>精听设置</h3></div>' +
    '<div class="phone-title"></div><div class="phone-track-info"></div>' +
    '<div class="phone-options"></div></div>';
  document.body.append(settings);
  const closeSettings = () => settings.classList.add("hidden");
  function openSettings() {
    setAdjustment("");
    closeDrawer();
    $(".phone-title").textContent = title.textContent;
    settings.classList.remove("hidden");
  }
  settings.querySelector(".modal-header").append(button("phone-close-settings", "关闭设置", closeIcon, closeSettings));
  settings.addEventListener("click", (event) => {
    if (event.target === settings) closeSettings();
  });
  $(".phone-track-info").append(byId("current-project-badge"), byId("current-lang-badge"));
  const theme = byId("theme-toggle-btn");
  theme.append("切换明暗");
  const subtitle = byId("srt-download-link");
  subtitle.querySelector("span").textContent = "导出字幕";
  $(".phone-options").append(byId("hide-directions-btn"), $(".player-row-tools .toggle-pill"), theme, subtitle);
  // Drop obsolete desktop-only layout wrappers now that all their controls have moved.
  $(".player-row-main").remove();
  $(".player-row-tools").remove();

  // The shared empty-library hint references a desktop sidebar. Show a real action instead.
  const transcript = byId("transcript-container");
  function showFirstImport() {
    const empty = transcript.querySelector(".empty-state");
    if (!empty || title.textContent !== "暂无曲目" || empty.querySelector("button")) return;
    const heading = document.createElement("h2");
    heading.textContent = "导入第一段听力";
    const note = document.createElement("p");
    note.textContent = "选择手机里的音频，就能离线生成字幕。已有原文和题目也可以一起导入。";
    const start = button("phone-first-import", "导入音频", "＋ 导入音频", () => byId("open-import-btn").click());
    empty.replaceChildren(heading, note, start);
  }
  new MutationObserver(showFirstImport).observe(transcript, { childList: true });
  showFirstImport();

  // Submit stays visible at the foot of long forms; scroll to the result when it appears.
  const importDialog = byId("import-modal");
  watchClass(importDialog, () => {
    const resetScroll = () => {
      if (importDialog.classList.contains("hidden") || !byId("import-progress-box").classList.contains("hidden")) return;
      const card = importDialog.querySelector(".modal-card");
      const body = importDialog.querySelector(".import-modal-body");
      if (card) card.scrollTop = 0;
      if (body) body.scrollTop = 0;
    };
    resetScroll();
    requestAnimationFrame(resetScroll);
  });
  for (const id of ["import-error-msg", "import-progress-box", "questions-modal-error"]) {
    const item = byId(id);
    watchClass(item, () => {
      if (item.offsetHeight) item.scrollIntoView({ block: "center" });
    });
  }

  // Let app.js handle dismissal of its own dialogs, including confirmation and nested menus.
  function desktopOverlay() {
    return $("#floating-context-menu:not(.hidden), .modal-backdrop:not(#phone-settings):not(#phone-review):not(.hidden)");
  }
  function dismissPhoneLayer() {
    const review = byId("phone-review");
    if (review) review.remove();
    else if (!settings.classList.contains("hidden")) closeSettings();
    else if (player.dataset.adjust) setAdjustment("");
    else if (workspace.dataset.drawer) closeDrawer();
    else if (toolbar.classList.contains("phone-searching")) closeSearch();
    else return false;
    return true;
  }
  window.phoneBack = () => {
    if (!desktopOverlay()) return dismissPhoneLayer();
    document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    return true;
  };
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && !desktopOverlay() && dismissPhoneLayer()) {
      event.preventDefault();
      event.stopImmediatePropagation();
    }
  }, true);
})();
