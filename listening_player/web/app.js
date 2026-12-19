(() => {
  "use strict";

  const SPEEDS = [0.75, 0.85, 1.0, 1.15, 1.25, 1.5];
  const MODES = ["bilingual", "en", "zh", "blind"];
  const AUTO_RETURN_MS = 8000;
  const SYNC_LEAD_SEC = 0.06;
  const AUDIO_EXTS = new Set([".mp3", ".m4a", ".wav", ".flac", ".ogg", ".aac", ".mp4", ".webm", ".opus"]);
  const DOCUMENT_EXTS = [".docx", ".doc", ".pdf"];
  const SUBTITLE_EXTS = new Set([...DOCUMENT_EXTS, ".txt", ".srt", ".vtt"]);
  const QUESTION_EXTS = new Set([...DOCUMENT_EXTS, ".txt", ".md", ".json"]);
  const SUBTITLE_FORMATS = "Word / PDF / TXT / SRT / VTT";
  const QUESTION_FORMATS = "Word / PDF / TXT / MD / JSON";
  const MAX_AUDIO_BYTES = 250 * 1024 * 1024;
  const MAX_TEXT_BYTES = 20 * 1024 * 1024;
  const QUESTION_STEM_RE = /^\s*(?:Question\s+\d+\b|第\s*\d+\s*题)/i;
  const QUESTIONS_FORMAT_SAMPLE = [
    "Section A · Conversation 1",
    "1. What does the speaker mainly suggest doing?",
    "A) Checking the schedule first.",
    "B) Booking a quieter room.",
    "C) Waiting until next Monday.",
    "D) Calling the front desk.",
    "答案：B",
    "定位：You can book a quieter study room on the second floor.",
    "解析：说话人明确建议预订二楼更安静的房间，因此选 B。",
    "",
    "2. A) By subway.  B) By bus.  C) On foot.  D) By bike.",
    "答案：A",
    "（也支持文末集中附答案，如：1-2 BA，或 Markdown / JSON 格式）",
  ].join("\n");

  const DEFAULT_LANGUAGES = [
    { code: "en", name: "英语", native: "English", short: "英", whisper: "english" },
    { code: "zh", name: "中文", native: "简体中文", short: "中", whisper: "chinese" },
    { code: "ja", name: "日语", native: "日本語", short: "日", whisper: "japanese" },
    { code: "ko", name: "韩语", native: "한국어", short: "韩", whisper: "korean" },
    { code: "fr", name: "法语", native: "Français", short: "法", whisper: "french" },
    { code: "de", name: "德语", native: "Deutsch", short: "德", whisper: "german" },
    { code: "es", name: "西班牙语", native: "Español", short: "西", whisper: "spanish" },
    { code: "ru", name: "俄语", native: "Русский", short: "俄", whisper: "russian" },
  ];

  const STORAGE_KEYS = {
    theme: "cet6_player_theme",
    speed: "cet6_player_speed",
    skipPause: "cet6_player_skip_pause",
    mode: "cet6_player_mode",
    hideDirections: "cet6_player_hide_directions",
    lastSet: "cet6_player_last_set",
    starsPrefix: "cet6_player_stars_",
    answersPrefix: "cet6_player_answers_",
    gradedPrefix: "cet6_player_graded_",
    posPrefix: "cet6_player_pos_",
    localModelPath: "cet6_player_local_model_path",
    importTranslation: "cet6_player_import_translation",
    importSourceLang: "cet6_player_import_source_lang",
    importTargetLang: "cet6_player_import_target_lang",
    projectFilter: "cet6_player_project_filter",
    collapsedProjects: "cet6_player_collapsed_projects",
    importProject: "cet6_player_import_project",
    rightCollapsed: "cet6_player_right_collapsed",
  };

  const state = {
    languages: DEFAULT_LANGUAGES.slice(),
    langMap: new Map(DEFAULT_LANGUAGES.map((l) => [l.code, l])),
    leftCollapsed: false,
    userCollapsedRightPanel: localStorage.getItem("cet6_player_right_collapsed") === "1",
    sets: [],
    currentSetId: null,
    loadedAudioSetId: null,
    isSwitchingSet: false,
    selectSeq: 0,
    currentData: null,
    currentSourceLang: "en",
    currentTargetLang: "zh",
    segments: [],
    segCardEls: new Map(),
    pauseSkips: [],
    hasAcousticPauseSkips: false,
    directionSkipRanges: [],
    questions: {},
    activeSegIdx: -1,
    lastSegIdx: -1,
    singleLoop: false,
    singleLoopSegIdx: -1,
    sentencePause: false,
    pauseBoundary: null,
    sentenceSeekIdx: -1,
    pausedSentence: -1,
    abA: null,
    abB: null,
    skipPause: true,
    hideDirections: false,
    displayMode: "bilingual",
    starredOnly: false,
    starredLoop: false,
    lastStarredSegId: null,
    searchQuery: "",
    starredIds: new Set(),
    revealedIds: new Set(),
    expandedExplanations: new Set(),
    answers: {},
    graded: false,
    autoFollow: true,
    programmaticScrollUntil: 0,
    lastProgrammaticScrollTop: -1,
    scrollAnimRaf: null,
    autoReturnTimer: null,
    autoReturnInterval: null,
    autoReturnAt: 0,
    isSeeking: false,
    rafId: null,
    clockLastRawTime: 0,
    clockLastPerfMs: 0,
    clockLastEffectiveTime: 0,
    lastSkippedKey: null,
    lastDirSkipKey: null,
    lastPosSaveAt: 0,
    pendingRestorePos: false,
    positionTouched: false,
    toastTimer: null,
    selectedImportFile: null,
    selectedTranscriptFile: null,
    selectedTranslationFile: null,
    selectedQuestionsFile: null,
    importQuestionsMode: "file",
    questionsModalSetId: null,
    questionsModalMode: "file",
    questionsModalFile: null,
    isSavingQuestions: false,
    questionsClearConfirmArmed: false,
    questionsClearConfirmTimer: null,
    lastAutoTitle: "",
    isUploadingImport: false,
    activeJobId: null,
    importSelectionSeq: null,
    jobPollTimer: null,
    localModelCheck: { checked: false, ok: false, path: "" },
    modelCheckTimer: null,
    modelCheckSeq: 0,
    useDefaultTranslation: true,
    fillJobs: new Map(),
    manageProjectFilter: "all",
    manageSelectedIds: new Set(),
    importProjectId: localStorage.getItem("cet6_player_import_project") || "",
    projects: [],
    activeProjectFilter: localStorage.getItem("cet6_player_project_filter") || "all",
    collapsedProjects: new Set(),
    draggingSetId: null,
    projectModalContext: null,
    floatingMenuAnchorEl: null,
  };

  const els = {
    workspace: document.getElementById("workspace"),
    toggleLeftBtn: document.getElementById("toggle-left-btn"),
    openImportBtn: document.getElementById("open-import-btn"),
    openManageBtn: document.getElementById("open-manage-btn"),
    toggleRightBtn: document.getElementById("toggle-right-btn"),
    themeToggleBtn: document.getElementById("theme-toggle-btn"),
    themeIconSun: document.getElementById("theme-icon-sun"),
    themeIconMoon: document.getElementById("theme-icon-moon"),
    shortcutHelpBtn: document.getElementById("shortcut-help-btn"),
    shortcutModal: document.getElementById("shortcut-modal"),
    closeShortcutModalBtn: document.getElementById("close-shortcut-modal-btn"),
    importModal: document.getElementById("import-modal"),
    closeImportModalBtn: document.getElementById("close-import-modal-btn"),
    importDropzone: document.getElementById("import-dropzone"),
    importFileInput: document.getElementById("import-file-input"),
    importFileLabel: document.getElementById("import-file-label"),
    importFileSub: document.getElementById("import-file-sub"),
    importTitleInput: document.getElementById("import-title-input"),
    importProjectPills: document.getElementById("import-project-pills"),
    importTranscriptZone: document.getElementById("import-transcript-zone"),
    importTranscriptInput: document.getElementById("import-transcript-input"),
    importTranscriptName: document.getElementById("import-transcript-name"),
    importTranscriptClear: document.getElementById("import-transcript-clear"),
    importTranslationZone: document.getElementById("import-translation-zone"),
    importTranslationInput: document.getElementById("import-translation-input"),
    importTranslationName: document.getElementById("import-translation-name"),
    importTranslationClear: document.getElementById("import-translation-clear"),
    importQuestionsModeBtn: document.getElementById("import-questions-mode-btn"),
    importQuestionsSampleBtn: document.getElementById("import-questions-sample-btn"),
    importQuestionsSample: document.getElementById("import-questions-sample"),
    importQuestionsZone: document.getElementById("import-questions-zone"),
    importQuestionsInput: document.getElementById("import-questions-input"),
    importQuestionsName: document.getElementById("import-questions-name"),
    importQuestionsClear: document.getElementById("import-questions-clear"),
    importQuestionsPasteWrap: document.getElementById("import-questions-paste-wrap"),
    importQuestionsTextarea: document.getElementById("import-questions-textarea"),
    importPipelineHint: document.getElementById("import-pipeline-hint"),
    importSourceLang: document.getElementById("import-source-lang"),
    importTargetLang: document.getElementById("import-target-lang"),
    importTranslateSection: document.getElementById("import-translate-section"),
    importTranslateMode: document.getElementById("import-translate-mode"),
    importTranslationProvidedNote: document.getElementById("import-translation-provided-note"),
    importLocalModelFields: document.getElementById("import-local-model-fields"),
    importLocalModelPath: document.getElementById("import-local-model-path"),
    importBrowseModelBtn: document.getElementById("import-browse-model-btn"),
    importCheckModelBtn: document.getElementById("import-check-model-btn"),
    importLocalModelStatus: document.getElementById("import-local-model-status"),
    importModelCandidates: document.getElementById("import-model-candidates"),
    importApiFields: document.getElementById("import-api-fields"),
    importApiBase: document.getElementById("import-api-base"),
    importApiKey: document.getElementById("import-api-key"),
    importApiModel: document.getElementById("import-api-model"),
    importProgressBox: document.getElementById("import-progress-box"),
    importProgressMsg: document.getElementById("import-progress-msg"),
    importProgressPct: document.getElementById("import-progress-pct"),
    importProgressFill: document.getElementById("import-progress-fill"),
    importErrorMsg: document.getElementById("import-error-msg"),
    importCancelBtn: document.getElementById("import-cancel-btn"),
    importSubmitBtn: document.getElementById("import-submit-btn"),
    manageModal: document.getElementById("manage-modal"),
    closeManageModalBtn: document.getElementById("close-manage-modal-btn"),
    manageFilterGroup: document.getElementById("manage-filter-group"),
    manageSelectAll: document.getElementById("manage-select-all"),
    manageSummaryText: document.getElementById("manage-summary-text"),
    manageSetsList: document.getElementById("manage-sets-list"),
    manageMoveBar: document.getElementById("manage-move-bar"),
    manageMoveLabel: document.getElementById("manage-move-label"),
    manageMovePills: document.getElementById("manage-move-pills"),
    manageSelectedSummary: document.getElementById("manage-selected-summary"),
    manageCloseBtn: document.getElementById("manage-close-btn"),
    manageDeleteSelectedBtn: document.getElementById("manage-delete-selected-btn"),
    projectModal: document.getElementById("project-modal"),
    projectModalTitle: document.getElementById("project-modal-title"),
    closeProjectModalBtn: document.getElementById("close-project-modal-btn"),
    projectNameInput: document.getElementById("project-name-input"),
    projectModalHint: document.getElementById("project-modal-hint"),
    projectModalError: document.getElementById("project-modal-error"),
    projectCancelBtn: document.getElementById("project-cancel-btn"),
    projectSubmitBtn: document.getElementById("project-submit-btn"),
    floatingContextMenu: document.getElementById("floating-context-menu"),
    activeJobBanner: document.getElementById("active-job-banner"),
    activeJobTitle: document.getElementById("active-job-title"),
    activeJobPct: document.getElementById("active-job-pct"),
    activeJobFill: document.getElementById("active-job-fill"),
    activeJobMsg: document.getElementById("active-job-msg"),
    currentSetBadge: document.getElementById("current-set-badge"),
    currentProjectBadge: document.getElementById("current-project-badge"),
    currentLangBadge: document.getElementById("current-lang-badge"),
    setsReadyCount: document.getElementById("sets-ready-count"),
    newProjectBtn: document.getElementById("new-project-btn"),
    projectFilterBar: document.getElementById("project-filter-bar"),
    setsList: document.getElementById("sets-list"),
    outlineSectionTitle: document.getElementById("outline-section-title"),
    outlineList: document.getElementById("outline-list"),
    audio: document.getElementById("audio-el"),
    prevSegBtn: document.getElementById("prev-seg-btn"),
    rewindBtn: document.getElementById("rewind-btn"),
    playPauseBtn: document.getElementById("play-pause-btn"),
    iconPlay: document.getElementById("icon-play"),
    iconPause: document.getElementById("icon-pause"),
    forwardBtn: document.getElementById("forward-btn"),
    nextSegBtn: document.getElementById("next-seg-btn"),
    replaySegBtn: document.getElementById("replay-seg-btn"),
    seekSlider: document.getElementById("seek-slider"),
    timelineProgressFill: document.getElementById("timeline-progress-fill"),
    abRangeHighlight: document.getElementById("ab-range-highlight"),
    timeCurrent: document.getElementById("time-current"),
    timeTotal: document.getElementById("time-total"),
    speedPills: Array.from(document.querySelectorAll(".speed-pill")),
    singleLoopBtn: document.getElementById("single-loop-btn"),
    sentencePauseBtn: document.getElementById("sentence-pause-btn"),
    fillTranslationsBtn: document.getElementById("fill-translations-btn"),
    modelSettings: document.getElementById("model-settings"),
    abSetABtn: document.getElementById("ab-set-a-btn"),
    abSetBBtn: document.getElementById("ab-set-b-btn"),
    abClearBtn: document.getElementById("ab-clear-btn"),
    abStatusLabel: document.getElementById("ab-status-label"),
    skipPauseToggle: document.getElementById("skip-pause-toggle"),
    modeBtns: Array.from(document.querySelectorAll(".mode-btn[data-mode]")),
    modeBtnSource: document.getElementById("mode-btn-source"),
    modeBtnTarget: document.getElementById("mode-btn-target"),
    starredFilterBtn: document.getElementById("starred-filter-btn"),
    starredCountBadge: document.getElementById("starred-count-badge"),
    starredLoopBtn: document.getElementById("starred-loop-btn"),
    srtDownloadLink: document.getElementById("srt-download-link"),
    hideDirectionsBtn: document.getElementById("hide-directions-btn"),
    sentenceProgressTag: document.getElementById("sentence-progress-tag"),
    toolbarAddQuestionsBtn: document.getElementById("toolbar-add-questions-btn"),
    transcriptSearchInput: document.getElementById("transcript-search-input"),
    transcriptSearchClear: document.getElementById("transcript-search-clear"),
    transcriptSearchCount: document.getElementById("transcript-search-count"),
    transcriptContainer: document.getElementById("transcript-container"),
    backToCurrentBtn: document.getElementById("back-to-current-btn"),
    backToCurrentLabel: document.getElementById("back-to-current-label"),
    backToCurrentCountdown: document.getElementById("back-to-current-countdown"),
    toastBanner: document.getElementById("toast-banner"),
    examProgressTag: document.getElementById("exam-progress-tag"),
    panelEditQuestionsBtn: document.getElementById("panel-edit-questions-btn"),
    gradeBtn: document.getElementById("grade-btn"),
    resetAnswersBtn: document.getElementById("reset-answers-btn"),
    scoreBanner: document.getElementById("score-banner"),
    resetConfirmModal: document.getElementById("reset-confirm-modal"),
    resetConfirmMsg: document.getElementById("reset-confirm-msg"),
    closeResetConfirmBtn: document.getElementById("close-reset-confirm-btn"),
    resetCancelBtn: document.getElementById("reset-cancel-btn"),
    resetConfirmBtn: document.getElementById("reset-confirm-btn"),
    questionsContainer: document.getElementById("questions-container"),
    questionsModal: document.getElementById("questions-modal"),
    questionsModalTitle: document.getElementById("questions-modal-title"),
    closeQuestionsModalBtn: document.getElementById("close-questions-modal-btn"),
    questionsModalTrackInfo: document.getElementById("questions-modal-track-info"),
    questionsModeFileBtn: document.getElementById("questions-mode-file-btn"),
    questionsModePasteBtn: document.getElementById("questions-mode-paste-btn"),
    questionsModalSampleBtn: document.getElementById("questions-modal-sample-btn"),
    questionsModalSample: document.getElementById("questions-modal-sample"),
    questionsModalDropzone: document.getElementById("questions-modal-dropzone"),
    questionsModalFileInput: document.getElementById("questions-modal-file-input"),
    questionsModalFileLabel: document.getElementById("questions-modal-file-label"),
    questionsModalFileClear: document.getElementById("questions-modal-file-clear"),
    questionsModalFileSub: document.getElementById("questions-modal-file-sub"),
    questionsModalPasteWrap: document.getElementById("questions-modal-paste-wrap"),
    questionsModalTextarea: document.getElementById("questions-modal-textarea"),
    questionsModalError: document.getElementById("questions-modal-error"),
    questionsClearBtn: document.getElementById("questions-clear-btn"),
    questionsCancelBtn: document.getElementById("questions-cancel-btn"),
    questionsSubmitBtn: document.getElementById("questions-submit-btn"),
  };

  function formatTime(sec) {
    if (!Number.isFinite(sec) || sec < 0) return "00:00";
    const total = Math.floor(sec);
    const m = Math.floor(total / 60);
    const s = total % 60;
    return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
  }

  function showToast(msg, durationMs = 2000) {
    els.toastBanner.textContent = msg;
    els.toastBanner.classList.remove("hidden");
    if (state.toastTimer) clearTimeout(state.toastTimer);
    state.toastTimer = setTimeout(() => {
      els.toastBanner.classList.add("hidden");
    }, durationMs);
  }

  function safeReadJSON(key, fallback) {
    try {
      const raw = localStorage.getItem(key);
      return raw ? JSON.parse(raw) : fallback;
    } catch {
      return fallback;
    }
  }

  function safeWriteJSON(key, val) {
    try {
      localStorage.setItem(key, JSON.stringify(val));
    } catch {
      // Ignore storage quota errors
    }
  }

  function escapeHtml(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function highlightText(text, query) {
    if (!text) return "";
    const q = (query || "").trim();
    if (!q) return escapeHtml(text);
    const lowerText = text.toLowerCase();
    const lowerQ = q.toLowerCase();
    let out = "";
    let pos = 0;
    let idx = lowerText.indexOf(lowerQ, pos);
    while (idx !== -1) {
      out += escapeHtml(text.slice(pos, idx));
      out += `<mark>${escapeHtml(text.slice(idx, idx + q.length))}</mark>`;
      pos = idx + q.length;
      idx = lowerText.indexOf(lowerQ, pos);
    }
    out += escapeHtml(text.slice(pos));
    return out;
  }

  // Language helpers
  function getLangInfo(code) {
    if (!code) return null;
    const norm = String(code).trim().toLowerCase();
    return state.langMap.get(norm) || null;
  }

  function formatLangPairBadge(srcLang, tgtLang, hasTranslation = true) {
    const srcInfo = getLangInfo(srcLang);
    const tgtInfo = getLangInfo(tgtLang);
    const srcShort = srcInfo ? srcInfo.short : (srcLang ? srcLang.toUpperCase() : "原");
    if (!hasTranslation || !tgtLang) {
      return srcShort;
    }
    const tgtShort = tgtInfo ? tgtInfo.short : tgtLang.toUpperCase();
    return `${srcShort} → ${tgtShort}`;
  }

  function syncLanguageUI() {
    syncFillButton();
    const srcCode = state.currentSourceLang || "en";
    const tgtCode = state.currentTargetLang || "";
    const hasTranslation = state.segments.some((s) => Boolean(s.zh && String(s.zh).trim()));
    const srcInfo = getLangInfo(srcCode);
    const tgtInfo = getLangInfo(tgtCode);

    if (state.currentSetId) {
      const badgeText = formatLangPairBadge(srcCode, tgtCode, hasTranslation);
      els.currentLangBadge.textContent = badgeText;
      els.currentLangBadge.title = hasTranslation && tgtInfo
        ? `原文：${srcInfo ? srcInfo.name : srcCode} · 译文：${tgtInfo.name}`
        : `原文：${srcInfo ? srcInfo.name : srcCode}`;
      els.currentLangBadge.classList.remove("hidden");
    } else {
      els.currentLangBadge.classList.add("hidden");
    }

    if (els.modeBtnSource) {
      const srcLabel = srcInfo ? `仅${srcInfo.short}` : "仅原文";
      els.modeBtnSource.textContent = srcLabel;
      els.modeBtnSource.title = `仅显示${srcInfo ? srcInfo.name : "原文"} (2)`;
    }
    if (els.modeBtnTarget) {
      const tgtLabel = tgtInfo && (!srcInfo || tgtInfo.code !== srcInfo.code)
        ? `仅${tgtInfo.short}`
        : "仅译文";
      els.modeBtnTarget.textContent = tgtLabel;
      els.modeBtnTarget.disabled = !hasTranslation;
      els.modeBtnTarget.title = hasTranslation ? `仅显示${tgtInfo ? tgtInfo.name : "译文"} (3)` : "当前曲目没有译文";
      if (state.currentSetId && localStorage.getItem(STORAGE_KEYS.mode) === "zh") {
        setDisplayMode(hasTranslation ? "zh" : "en", false);
      }
    }
  }

  async function fetchLanguages() {
    try {
      const res = await fetch("/api/languages");
      if (!res.ok) return;
      const payload = await res.json();
      const langs = Array.isArray(payload) ? payload : payload.languages;
      if (!Array.isArray(langs) || !langs.length) return;
      state.languages = langs;
      state.langMap = new Map(langs.map((l) => [String(l.code).toLowerCase(), l]));
      populateImportLanguageSelects();
      syncLanguageUI();
    } catch {
      // Fallback to DEFAULT_LANGUAGES
    }
  }

  function populateImportLanguageSelects(useSavedPreference = false) {
    const savedSrc = localStorage.getItem(STORAGE_KEYS.importSourceLang) || "auto";
    const savedTgt = localStorage.getItem(STORAGE_KEYS.importTargetLang) || "zh";

    if (els.importSourceLang) {
      const curVal = useSavedPreference ? savedSrc : (els.importSourceLang.value || savedSrc);
      els.importSourceLang.innerHTML = `<option value="auto">自动检测（推荐）</option>`;
      state.languages.forEach((lang) => {
        const opt = document.createElement("option");
        opt.value = lang.code;
        opt.textContent = `${lang.name} (${lang.native})`;
        els.importSourceLang.appendChild(opt);
      });
      els.importSourceLang.value = curVal === "auto" || state.langMap.has(curVal) ? curVal : "auto";
    }

    if (els.importTargetLang) {
      const curVal = useSavedPreference ? savedTgt : (els.importTargetLang.value || savedTgt);
      els.importTargetLang.innerHTML = "";
      state.languages.forEach((lang) => {
        const opt = document.createElement("option");
        opt.value = lang.code;
        opt.textContent = `${lang.name} (${lang.native})`;
        els.importTargetLang.appendChild(opt);
      });
      els.importTargetLang.value = state.langMap.has(curVal) ? curVal : "zh";
    }
  }

  // Acoustic segment boundary helpers
  function getSegSyncStart(seg) {
    if (!seg) return 0;
    return Number.isFinite(Number(seg.speech_start)) ? Number(seg.speech_start) : Number(seg.start || 0);
  }

  function getSegSyncEnd(seg) {
    if (!seg) return 0;
    const endVal = Number.isFinite(Number(seg.speech_end)) ? Number(seg.speech_end) : Number(seg.end || 0);
    return Math.max(getSegSyncStart(seg) + 0.05, endVal);
  }

  // Requirement #2: Strictly distinguish skippable directions from question stems
  function isSkippableDirection(seg) {
    if (!seg) return false;
    if (seg.kind === "question" || seg.question_num != null) return false;
    if (seg.kind !== "direction") return false;
    const txt = String(seg.en || "").trim();
    if (!txt) return false;
    if (QUESTION_STEM_RE.test(txt) || txt.includes("?") || txt.includes("？")) return false;
    return true;
  }

  function buildDirectionSkipRanges(segments) {
    const ranges = [];
    if (!Array.isArray(segments) || !segments.length) return ranges;

    let i = 0;
    while (i < segments.length) {
      if (!isSkippableDirection(segments[i])) {
        i++;
        continue;
      }
      const blockStartIdx = i;
      let j = i;
      while (j + 1 < segments.length && isSkippableDirection(segments[j + 1])) {
        j++;
      }

      const firstDir = segments[blockStartIdx];
      const lastDir = segments[j];
      const prevPlayable = blockStartIdx > 0 ? segments[blockStartIdx - 1] : null;
      const nextPlayableIdx = j + 1 < segments.length ? j + 1 : -1;
      const nextPlayable = nextPlayableIdx >= 0 ? segments[nextPlayableIdx] : null;

      let triggerStart;
      if (blockStartIdx === 0) {
        // Cover leading 00:00 through opening directions
        triggerStart = 0.0;
      } else {
        const dirStart = getSegSyncStart(firstDir);
        const prevEnd = getSegSyncEnd(prevPlayable);
        // Never cut off the tail of the previous playable sentence, and never trigger after dirStart
        const gapBefore = dirStart - prevEnd;
        if (gapBefore >= 0.16) {
          triggerStart = Math.max(prevEnd + 0.12, dirStart - 0.06);
        } else if (gapBefore > 0) {
          triggerStart = prevEnd + gapBefore * 0.5;
        } else {
          triggerStart = dirStart;
        }
      }

      let triggerEnd;
      let jumpTo = null;
      let isTrailing = false;

      if (nextPlayable) {
        const nextStart = getSegSyncStart(nextPlayable);
        const lastDirEnd = getSegSyncEnd(lastDir);
        // Never land before lastDirEnd when nextStart >= lastDirEnd (avoids leaking trailing direction syllables)
        if (nextStart - lastDirEnd >= 0.18) {
          jumpTo = Math.max(lastDirEnd, nextStart - 0.20);
        } else if (nextStart >= lastDirEnd) {
          jumpTo = lastDirEnd;
        } else {
          jumpTo = Math.max(triggerStart + 0.05, nextStart - 0.04);
        }
        triggerEnd = Math.max(triggerStart + 0.05, jumpTo - 0.03);
      } else {
        isTrailing = true;
        triggerEnd = Math.max(triggerStart + 0.05, getSegSyncEnd(lastDir));
      }

      ranges.push({
        key: `dir:${firstDir.id}-${lastDir.id}`,
        firstDirId: firstDir.id,
        blockStartIdx,
        blockEndIdx: j,
        nextPlayableIdx,
        triggerStart,
        triggerEnd,
        jumpTo,
        isTrailing,
      });

      i = j + 1;
    }
    return ranges;
  }

  function findActiveDirectionSkipRange(t) {
    for (let i = 0; i < state.directionSkipRanges.length; i++) {
      const r = state.directionSkipRanges[i];
      if (t >= r.triggerStart && t < r.triggerEnd) {
        return r;
      }
    }
    return null;
  }

  function findDirectionRangeForPauseSkip(skipEntry, targetTime) {
    if (!state.directionSkipRanges.length) return null;
    if (skipEntry && skipEntry.to_id != null) {
      const byId = state.directionSkipRanges.find((r) => Number(r.firstDirId) === Number(skipEntry.to_id));
      if (byId) return byId;
    }
    return findActiveDirectionSkipRange(targetTime) || findActiveDirectionSkipRange(targetTime + 0.42);
  }

  // Clock interpolation for real-time sub-frame subtitle synchronization (Requirement #6)
  function resetAudioClockAnchor(rawTimeOverride = null) {
    const raw = rawTimeOverride !== null ? rawTimeOverride : (els.audio.currentTime || 0);
    const clean = Number.isFinite(raw) ? raw : 0;
    state.clockLastRawTime = clean;
    state.clockLastEffectiveTime = clean;
    state.clockLastPerfMs = performance.now();
  }

  function getEffectiveAudioTime() {
    const raw = Number.isFinite(els.audio.currentTime) ? els.audio.currentTime : 0;
    const playing = !els.audio.paused && !els.audio.ended && !els.audio.seeking && els.audio.readyState >= 2;
    if (!playing) {
      state.clockLastRawTime = raw;
      state.clockLastEffectiveTime = raw;
      state.clockLastPerfMs = performance.now();
      return raw;
    }
    const now = performance.now();
    if (Math.abs(raw - state.clockLastRawTime) > 1e-4) {
      const backwardTiny = raw < state.clockLastEffectiveTime && (state.clockLastEffectiveTime - raw) <= 0.05 && raw >= state.clockLastRawTime;
      state.clockLastRawTime = raw;
      state.clockLastPerfMs = now;
      state.clockLastEffectiveTime = backwardTiny ? state.clockLastEffectiveTime : raw;
      return state.clockLastEffectiveTime;
    }
    const rate = els.audio.playbackRate || 1.0;
    const dt = Math.min(0.25, Math.max(0, (now - state.clockLastPerfMs) / 1000));
    const dur = Number.isFinite(els.audio.duration) ? els.audio.duration : Infinity;
    state.clockLastEffectiveTime = Math.min(dur, raw + dt * rate);
    return state.clockLastEffectiveTime;
  }

  // Theme management
  function initTheme() {
    const saved = localStorage.getItem(STORAGE_KEYS.theme);
    const prefersDark = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
    applyTheme(saved || (prefersDark ? "dark" : "light"));
  }

  function applyTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem(STORAGE_KEYS.theme, theme);
    if (theme === "dark") {
      els.themeIconSun.classList.remove("hidden");
      els.themeIconMoon.classList.add("hidden");
    } else {
      els.themeIconSun.classList.add("hidden");
      els.themeIconMoon.classList.remove("hidden");
    }
  }

  // Display mode
  function setDisplayMode(mode, remember = true) {
    if (!MODES.includes(mode)) return;
    if (mode === "zh" && els.modeBtnTarget?.disabled) {
      showToast("当前曲目没有译文");
      return;
    }
    state.displayMode = mode;
    syncFillButton();
    if (remember) localStorage.setItem(STORAGE_KEYS.mode, mode);
    els.modeBtns.forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.mode === mode);
    });
    state.programmaticScrollUntil = performance.now() + 300;
    els.transcriptContainer.classList.remove("mode-bilingual", "mode-en", "mode-zh", "mode-blind");
    els.transcriptContainer.classList.add(`mode-${mode}`);
    state.lastProgrammaticScrollTop = els.transcriptContainer.scrollTop;
    if (state.autoFollow && state.activeSegIdx >= 0 && state.segCardEls.has(state.activeSegIdx)) {
      scrollToSegmentIndex(state.activeSegIdx, true);
    }
  }

  // Playback speed
  function setSpeed(speed) {
    const num = Number(speed);
    if (!Number.isFinite(num)) return;
    els.audio.playbackRate = num;
    resetAudioClockAnchor();
    localStorage.setItem(STORAGE_KEYS.speed, String(num));
    els.speedPills.forEach((btn) => {
      btn.classList.toggle("active", Math.abs(Number(btn.dataset.speed) - num) < 0.01);
    });
  }

  function stepSpeed(delta) {
    const cur = els.audio.playbackRate || 1.0;
    let idx = SPEEDS.findIndex((s) => Math.abs(s - cur) < 0.01);
    if (idx === -1) idx = SPEEDS.indexOf(1.0);
    const nextIdx = Math.max(0, Math.min(SPEEDS.length - 1, idx + delta));
    setSpeed(SPEEDS[nextIdx]);
    showToast(`倍速 ${SPEEDS[nextIdx]}x`);
  }

  // Playback position persistence (strictly guarded against cross-track leakage!)
  function savePlaybackPosition(setId = state.currentSetId) {
    // Selecting a track loads it at zero; that alone must not overwrite a bookmark.
    if (state.isSwitchingSet || !state.positionTouched) return;
    if (!setId || state.loadedAudioSetId !== setId) return;
    if (!els.audio.src || els.audio.readyState < 1) return;
    const t = els.audio.currentTime;
    if (!Number.isFinite(t) || t < 0) return;
    try {
      localStorage.setItem(STORAGE_KEYS.posPrefix + setId, t.toFixed(2));
      state.lastPosSaveAt = performance.now();
    } catch {
      // Ignore storage quota errors
    }
  }

  // Play/Pause state UI
  function updatePlayButtonUI() {
    const playing = !els.audio.paused && !els.audio.ended;
    els.iconPlay.classList.toggle("hidden", playing);
    els.iconPause.classList.toggle("hidden", !playing);
  }

  function finishHiddenTail(message) {
    // Complete the track, rather than leaving Play parked in a skipped gap.
    els.audio.pause();
    const end = Number.isFinite(els.audio.duration) ? els.audio.duration : state.currentData?.duration;
    if (end > 0) seekTo(end);
    showToast(message, 2000);
  }

  function togglePlayPause() {
    if (!els.audio.src) {
      showToast("当前曲目未检测到本地音频文件，请先导入音频或放入对应听力 MP3/M4A。", 2800);
      return;
    }
    if (els.audio.paused || els.audio.ended) {
      if (state.sentencePause && state.pausedSentence >= 0) {
        const next = state.segments.findIndex((seg, i) => i > state.pausedSentence &&
          !(state.hideDirections && isSkippableDirection(seg)));
        state.pausedSentence = -1;
        if (next >= 0) {
          // Resume with a short lead-in, including any onset crossed by the last frame.
          const start = getSegSyncStart(state.segments[next]);
          seekTo(Math.max(0, start - .04), true, start + .01, next);
          return;
        }
      }
      if (els.audio.ended) {
        state.lastSkippedKey = null;
        state.lastDirSkipKey = null;
      }
      // If Hide Directions is ON and we're currently inside a skippable direction (e.g. 00:00),
      // jump cleanly to the next playable sentence BEFORE starting audio to avoid any audible blip.
      if (state.hideDirections && !state.singleLoop && !(state.starredOnly && state.starredLoop)) {
        const atEnd = els.audio.ended || (els.audio.duration > 0 && els.audio.currentTime >= els.audio.duration);
        const curT = atEnd ? 0 : (els.audio.currentTime || 0);
        const dirRange = findActiveDirectionSkipRange(curT);
        if (dirRange) {
          if (dirRange.jumpTo !== null) {
            const abBlocks = state.abA !== null && state.abB !== null && state.abA <= dirRange.triggerEnd && state.abB < dirRange.jumpTo;
            if (!abBlocks) {
              const nextSeg = dirRange.nextPlayableIdx >= 0 ? state.segments[dirRange.nextPlayableIdx] : null;
              seekTo(dirRange.jumpTo, true, nextSeg ? getSegSyncStart(nextSeg) + 0.01 : dirRange.jumpTo);
              state.lastDirSkipKey = dirRange.key;
              showToast(`已自动跳过说明音频 (${formatTime(dirRange.jumpTo)})`, 1700);
              return;
            }
          } else if (dirRange.isTrailing) {
            const first = state.segments.find((s) => !isSkippableDirection(s));
            if (first) seekTo(Math.max(0, getSegSyncStart(first) - 0.04), true);
            else showToast("没有可播放的正文，请先关闭隐藏说明", 1800);
            return;
          }
        }
      }
      els.audio.play().catch(() => {});
    } else {
      els.audio.pause();
    }
  }

  function seekTo(seconds, autoPlay = false, syncTimeOverride = null, sentenceIdx = -1) {
    if (!els.audio.src) return;
    state.positionTouched = true;
    state.pendingRestorePos = false;
    state.pausedSentence = -1;
    state.pauseBoundary = null;
    const dur = Number.isFinite(els.audio.duration) ? els.audio.duration : Infinity;
    // A 40 ms lead-in can land in the previous cue. Keep the intended
    // sentence across the asynchronous seeking/seeked events, not a drag.
    state.sentenceSeekIdx = state.sentencePause ? sentenceIdx : -1;
    if (state.sentenceSeekIdx > 0) {
      const priorEnd = getSegSyncEnd(state.segments[sentenceIdx - 1]);
      const start = getSegSyncStart(state.segments[sentenceIdx]);
      seconds = Math.max(seconds, Math.min(start, priorEnd));
    }
    const target = Math.max(0, Math.min(dur, seconds));
    state.lastSkippedKey = null;
    state.lastDirSkipKey = null;
    els.audio.currentTime = target;
    resetAudioClockAnchor(target);
    updateTimelineUI(target);
    syncHighlight(syncTimeOverride !== null ? syncTimeOverride : target);
    if (autoPlay && els.audio.paused) {
      els.audio.play().catch(() => {});
    }
  }

  function seekRelative(delta) {
    seekTo((els.audio.currentTime || 0) + delta, false);
  }

  function findNearestVisibleSegmentIndex(t) {
    const visible = getVisibleSegmentIndices();
    if (!visible.length) return findNearestSegmentIndex(t);
    if (state.activeSegIdx >= 0 && isSegmentVisible(state.segments[state.activeSegIdx])) {
      return state.activeSegIdx;
    }
    for (let i = visible.length - 1; i >= 0; i--) {
      const idx = visible[i];
      if (getSegSyncStart(state.segments[idx]) <= t) return idx;
    }
    return visible[0];
  }

  function setSentencePause(on) {
    state.sentencePause = on;
    state.sentenceSeekIdx = -1;
    state.pauseBoundary = null;
    state.pausedSentence = -1;
    els.sentencePauseBtn.classList.toggle("active", on);
    els.sentencePauseBtn.setAttribute("aria-pressed", String(on));
  }

  function pauseAtSentenceEnd() {
    if (!state.sentencePause || els.audio.seeking || state.isSeeking) return false;
    // Only use the actual audio clock; highlight lead must never cut a word short.
    const now = els.audio.currentTime;
    if (!state.pauseBoundary) {
      const from = state.sentenceSeekIdx;
      state.sentenceSeekIdx = -1;
      const idx = state.segments.findIndex((seg, i) => i >= from && getSegSyncEnd(seg) > now &&
        !(state.hideDirections && isSkippableDirection(seg)));
      if (idx < 0) return false;
      const end = getSegSyncEnd(state.segments[idx]);
      const next = state.segments[idx + 1];
      const gap = next ? Math.max(0, getSegSyncStart(next) - end) : Infinity;
      state.pauseBoundary = {idx, end: end + Math.min(.04, gap / 2)};
    }
    const {idx, end} = state.pauseBoundary;
    if (now < end) return false;
    state.pauseBoundary = null;
    state.pausedSentence = idx;
    els.audio.pause();
    updateTimelineUI(now);
    syncHighlight(getSegSyncStart(state.segments[idx]) + .01);
    return true;
  }

  // Only one loop may own the clock. A new mode supersedes the previous one.
  function stopOtherLoops(keep) {
    if (state.sentencePause) setSentencePause(false);
    if (keep !== "ab") clearABLoop(true);
    if (keep !== "single" && state.singleLoop) {
      state.singleLoop = false;
      state.singleLoopSegIdx = -1;
      els.singleLoopBtn.classList.remove("active");
    }
    if (keep !== "starred" && state.starredLoop) {
      state.starredLoop = false;
      state.lastStarredSegId = null;
      syncStarredFilterUI();
    }
  }

  function playableStarredSegments() {
    return state.segments.filter((s) => state.starredIds.has(s.id)
      && !(state.hideDirections && isSkippableDirection(s)));
  }

  function reconcileLoopTargets() {
    if (state.starredOnly && !playableStarredSegments().length) {
      stopOtherLoops();
      els.audio.pause();
      showToast("当前没有可循环的收藏句，已暂停");
    }
    if (!state.hideDirections) return;
    if (state.singleLoop && isSkippableDirection(state.segments[state.singleLoopSegIdx])) {
      stopOtherLoops();
    }
    if (state.abA !== null && state.directionSkipRanges.some((r) =>
      state.abA < r.triggerEnd && (state.abB ?? state.abA) >= r.triggerStart)) {
      clearABLoop(true);
    }
  }

  function toggleSingleLoop() {
    if (state.singleLoop) {
      stopOtherLoops();
      showToast("单句循环已关闭");
      return;
    }
    const idx = findNearestVisibleSegmentIndex(els.audio.currentTime || 0);
    if (!isSegmentVisible(state.segments[idx])) {
      showToast("当前没有可循环的句子");
      return;
    }
    stopOtherLoops("single");
    state.singleLoop = true;
    state.singleLoopSegIdx = idx;
    els.singleLoopBtn.classList.add("active");
    showToast(`单句循环开启 (#${state.segments[idx].id})`);
  }

  function toggleStarredLoop() {
    if (!state.starredOnly) return;
    if (!state.starredLoop && !playableStarredSegments().length) {
      showToast("请先收藏至少 1 个可播放的句子");
      return;
    }
    if (!state.starredLoop) stopOtherLoops("starred");
    state.starredLoop = !state.starredLoop;
    state.lastStarredSegId = null;
    syncStarredFilterUI();
    showToast(state.starredLoop ? "已开启收藏句连续循环" : "已关闭收藏句循环");
  }

  function setLoopPointA() {
    if (state.hideDirections && findActiveDirectionSkipRange(els.audio.currentTime || 0)) {
      showToast("请在正文中设置 A 点");
      return;
    }
    stopOtherLoops("ab");
    state.abA = els.audio.currentTime || 0;
    if (state.abB !== null && state.abB <= state.abA) {
      state.abB = null;
    }
    updateABUI();
    showToast(`已设 A 点 ${formatTime(state.abA)}`);
  }

  function setLoopPointB() {
    const t = els.audio.currentTime || 0;
    if (state.abA === null) {
      showToast("请先按 A 设置起点");
      return;
    }
    if (t <= state.abA + 0.2) {
      showToast("B 点需晚于 A 点");
      return;
    }
    if (state.hideDirections && findActiveDirectionSkipRange(t)) {
      showToast("请在正文中设置 B 点");
      return;
    }
    state.abB = t;
    updateABUI();
    showToast(`A-B 循环已开启 (${formatTime(state.abA)} - ${formatTime(state.abB)})`);
  }

  function clearABLoop(silent = false) {
    if (state.abA === null && state.abB === null) return;
    state.abA = null;
    state.abB = null;
    updateABUI();
    if (!silent) showToast("已清除 A-B 循环");
  }

  function clearABIfOutside(targetTime) {
    if (state.abA !== null && state.abB !== null && (targetTime < state.abA || targetTime >= state.abB)) {
      clearABLoop();
    }
  }

  function updateABUI() {
    const hasA = state.abA !== null;
    const hasB = state.abB !== null;
    els.abSetABtn.classList.toggle("active", hasA);
    els.abSetBBtn.classList.toggle("active", hasB);
    els.abClearBtn.classList.toggle("hidden", !hasA && !hasB);

    if (hasA && hasB) {
      els.abStatusLabel.textContent = `${formatTime(state.abA)} → ${formatTime(state.abB)}`;
      els.abStatusLabel.classList.remove("hidden");
    } else if (hasA) {
      els.abStatusLabel.textContent = `A: ${formatTime(state.abA)}`;
      els.abStatusLabel.classList.remove("hidden");
    } else {
      els.abStatusLabel.classList.add("hidden");
    }

    const dur = els.audio.duration;
    if (hasA && hasB && Number.isFinite(dur) && dur > 0) {
      const leftPct = Math.max(0, Math.min(100, (state.abA / dur) * 100));
      const widthPct = Math.max(0.5, Math.min(100 - leftPct, ((state.abB - state.abA) / dur) * 100));
      els.abRangeHighlight.style.left = `${leftPct}%`;
      els.abRangeHighlight.style.width = `${widthPct}%`;
      els.abRangeHighlight.classList.remove("hidden");
    } else {
      els.abRangeHighlight.classList.add("hidden");
    }
  }

  // Timeline UI (Requirement #1: always sync slider + progress bar, including 0)
  function updateSeekProgressVisual(cur, dur) {
    if (!els.timelineProgressFill) return;
    const pct = dur > 0 ? Math.max(0, Math.min(100, (cur / dur) * 100)) : 0;
    els.timelineProgressFill.style.width = `${pct.toFixed(3)}%`;
  }

  function resetTimelineUI(totalDuration = 0) {
    const dur = Number.isFinite(totalDuration) && totalDuration > 0 ? totalDuration : 0;
    state.isSeeking = false;
    els.timeCurrent.textContent = "00:00";
    els.timeTotal.textContent = formatTime(dur);
    els.seekSlider.max = String(dur > 0 ? dur : 100);
    els.seekSlider.value = "0";
    updateSeekProgressVisual(0, dur > 0 ? dur : 100);
  }

  function updateTimelineUI(curOverride = null) {
    if (state.isSwitchingSet) return;
    const rawCur = curOverride !== null ? curOverride : (els.audio.src ? (els.audio.currentTime || 0) : 0);
    const cur = Number.isFinite(rawCur) && rawCur >= 0 ? rawCur : 0;
    const dur = (els.audio.src && Number.isFinite(els.audio.duration) && els.audio.duration > 0)
      ? els.audio.duration
      : (Number(state.currentData?.duration) || 0);

    els.timeCurrent.textContent = formatTime(cur);
    els.timeTotal.textContent = formatTime(dur);
    if (!state.isSeeking) {
      if (dur > 0) {
        const clamped = Math.min(cur, dur);
        els.seekSlider.max = String(dur);
        els.seekSlider.value = String(clamped);
        updateSeekProgressVisual(clamped, dur);
      } else {
        els.seekSlider.max = "100";
        els.seekSlider.value = "0";
        updateSeekProgressVisual(0, 100);
      }
    }
  }

  // Segment search & filter helpers
  function segmentMatchesQuery(seg, query) {
    const q = (query || "").trim().toLowerCase();
    if (!q) return true;
    const enMatch = seg.en ? String(seg.en).toLowerCase().includes(q) : false;
    const zhMatch = seg.zh ? String(seg.zh).toLowerCase().includes(q) : false;
    return enMatch || zhMatch;
  }

  function isSegmentVisible(seg) {
    if (!seg) return false;
    if (state.starredOnly && !state.starredIds.has(seg.id)) return false;
    if (state.hideDirections && isSkippableDirection(seg)) return false;
    if (state.searchQuery.trim() && !segmentMatchesQuery(seg, state.searchQuery)) return false;
    return true;
  }

  function getVisibleSegmentIndices() {
    const res = [];
    for (let i = 0; i < state.segments.length; i++) {
      if (isSegmentVisible(state.segments[i])) res.push(i);
    }
    return res;
  }

  function findActiveSegmentIndex(t) {
    const segs = state.segments;
    if (!segs.length) return -1;

    let lo = 0;
    let hi = segs.length - 1;
    let candidate = -1;

    // Binary search for the last segment whose sync start <= t
    while (lo <= hi) {
      const mid = (lo + hi) >> 1;
      const st = getSegSyncStart(segs[mid]);
      if (st <= t) {
        candidate = mid;
        lo = mid + 1;
      } else {
        hi = mid - 1;
      }
    }

    if (candidate < 0) return -1;

    const cur = segs[candidate];
    const curEnd = getSegSyncEnd(cur);
    if (t < curEnd) {
      return candidate;
    }

    // Bridge short natural pauses (<= 0.45s) to prevent flicker between adjacent sentences
    const next = segs[candidate + 1];
    if (next) {
      const nextStart = getSegSyncStart(next);
      if (nextStart - curEnd <= 0.45 && t < nextStart) {
        return candidate;
      }
    }

    return -1;
  }

  function findNearestSegmentIndex(t) {
    const active = findActiveSegmentIndex(t);
    if (active >= 0) return active;
    for (let i = state.segments.length - 1; i >= 0; i--) {
      if (getSegSyncStart(state.segments[i]) <= t) return i;
    }
    return state.segments.length ? 0 : -1;
  }

  // Requirement #5 & #6: Fast custom rAF scroll + 8s inactivity auto-return
  function cancelScrollAnimation() {
    if (state.scrollAnimRaf !== null) {
      cancelAnimationFrame(state.scrollAnimRaf);
      state.scrollAnimRaf = null;
    }
  }

  function clearAutoFollowReturnTimers() {
    if (state.autoReturnTimer !== null) {
      clearTimeout(state.autoReturnTimer);
      state.autoReturnTimer = null;
    }
    if (state.autoReturnInterval !== null) {
      clearInterval(state.autoReturnInterval);
      state.autoReturnInterval = null;
    }
    state.autoReturnAt = 0;
  }

  function updateAutoFollowCountdownUI() {
    if (!els.backToCurrentCountdown) return;
    if (!state.autoReturnAt || state.autoFollow) {
      els.backToCurrentCountdown.classList.add("hidden");
      return;
    }
    const remainingSec = Math.max(1, Math.ceil((state.autoReturnAt - Date.now()) / 1000));
    els.backToCurrentCountdown.textContent = `${remainingSec}s`;
    els.backToCurrentCountdown.classList.remove("hidden");
  }

  function isAnyModalOpen() {
    return (
      !els.importModal.classList.contains("hidden") ||
      !els.manageModal.classList.contains("hidden") ||
      !els.shortcutModal.classList.contains("hidden") ||
      !els.projectModal.classList.contains("hidden") ||
      (els.questionsModal && !els.questionsModal.classList.contains("hidden")) ||
      (els.resetConfirmModal && !els.resetConfirmModal.classList.contains("hidden"))
    );
  }

  function scheduleAutoFollowReturn() {
    clearAutoFollowReturnTimers();
    if (state.autoFollow || !state.segments.length) return;

    state.autoReturnAt = Date.now() + AUTO_RETURN_MS;
    updateAutoFollowCountdownUI();

    state.autoReturnInterval = setInterval(updateAutoFollowCountdownUI, 250);
    state.autoReturnTimer = setTimeout(() => {
      clearAutoFollowReturnTimers();
      if (state.autoFollow || !state.segments.length) return;
      // Don't interrupt if user is actively typing in search or interacting with a modal
      if (document.activeElement === els.transcriptSearchInput || isAnyModalOpen()) {
        scheduleAutoFollowReturn();
        return;
      }
      const targetIdx = state.activeSegIdx >= 0
        ? state.activeSegIdx
        : (state.lastSegIdx >= 0 ? state.lastSegIdx : findNearestVisibleSegmentIndex(els.audio.currentTime || 0));
      if (targetIdx >= 0 && state.segCardEls.has(targetIdx)) {
        resumeAutoFollow(true);
      } else {
        // Current sentence is filtered out (e.g. search/starred view); keep button visible without countdown
        updateAutoFollowCountdownUI();
      }
    }, AUTO_RETURN_MS);
  }

  function scrollToSegmentIndex(idx, instant = false) {
    if (idx < 0) return;
    const card = state.segCardEls.get(idx) || els.transcriptContainer.querySelector(`.seg-card[data-idx="${idx}"]`);
    if (!card) return;

    const container = els.transcriptContainer;
    const delta = card.getBoundingClientRect().top - container.getBoundingClientRect().top;
    const maxScroll = Math.max(0, container.scrollHeight - container.clientHeight);
    const targetTop = Math.max(0, Math.min(maxScroll, container.scrollTop + delta - container.clientHeight * 0.42 + card.offsetHeight / 2));

    if (Math.abs(targetTop - container.scrollTop) < 10) return;

    cancelScrollAnimation();

    if (instant) {
      state.programmaticScrollUntil = performance.now() + 260;
      container.scrollTop = targetTop;
      state.lastProgrammaticScrollTop = container.scrollTop;
      return;
    }

    const startTop = container.scrollTop;
    const dist = targetTop - startTop;
    // Fast, crisp cubic ease-out (180ms max) so scroll never trails audio by half a second
    const duration = Math.min(200, Math.max(110, Math.abs(dist) * 0.25));
    const startTime = performance.now();

    const step = (now) => {
      const elapsed = Math.max(0, now - startTime);
      const progress = Math.min(1, elapsed / duration);
      const eased = 1 - Math.pow(1 - progress, 3);
      state.programmaticScrollUntil = performance.now() + 260;
      container.scrollTop = startTop + dist * eased;
      state.lastProgrammaticScrollTop = container.scrollTop;
      if (progress < 1) {
        state.scrollAnimRaf = requestAnimationFrame(step);
      } else {
        state.scrollAnimRaf = null;
        state.programmaticScrollUntil = performance.now() + 260;
        state.lastProgrammaticScrollTop = container.scrollTop;
      }
    };
    state.programmaticScrollUntil = performance.now() + 260;
    state.scrollAnimRaf = requestAnimationFrame(step);
  }

  function resumeAutoFollow(fromTimer = false) {
    clearAutoFollowReturnTimers();
    state.autoFollow = true;
    els.backToCurrentBtn.classList.add("hidden");
    const idx = state.activeSegIdx >= 0
      ? state.activeSegIdx
      : (state.lastSegIdx >= 0 ? state.lastSegIdx : findNearestVisibleSegmentIndex(els.audio.currentTime || 0));
    if (idx >= 0 && state.segCardEls.has(idx)) {
      scrollToSegmentIndex(idx, false);
      if (fromTimer) {
        showToast("8 秒无操作，已自动回到当前句", 1500);
      }
    } else if (!fromTimer) {
      showToast("当前播放句在当前筛选下已隐藏", 1600);
    }
  }

  function updateSentenceProgressTag(idx) {
    if (!els.sentenceProgressTag) return;
    const total = state.segments.length;
    if (!total) {
      els.sentenceProgressTag.classList.add("hidden");
      return;
    }
    const displayIdx = idx >= 0 ? idx + 1 : (state.lastSegIdx >= 0 ? state.lastSegIdx + 1 : 0);
    els.sentenceProgressTag.textContent = displayIdx > 0 ? `第 ${displayIdx} / ${total} 句` : `共 ${total} 句`;
    els.sentenceProgressTag.classList.remove("hidden");
  }

  function syncHighlight(t) {
    const idx = findActiveSegmentIndex(t);
    if (idx !== state.activeSegIdx) {
      if (state.activeSegIdx >= 0) {
        const prevCard = state.segCardEls.get(state.activeSegIdx);
        if (prevCard) prevCard.classList.remove("active");
      }
      state.activeSegIdx = idx;
      if (idx >= 0) {
        state.lastSegIdx = idx;
        const curCard = state.segCardEls.get(idx);
        if (curCard) {
          curCard.classList.add("active");
          if (state.autoFollow) {
            scrollToSegmentIndex(idx, false);
          }
        }
      }
      updateOutlineHighlight(idx);
      updateSentenceProgressTag(idx);
    }
  }

  // Sentence-level navigation & replay
  function jumpToSegmentIndex(idx, autoPlay = true) {
    if (idx < 0 || idx >= state.segments.length) return;
    const seg = state.segments[idx];
    if (!isSegmentVisible(seg)) {
      if (state.starredOnly && !state.starredIds.has(seg.id)) {
        state.starredOnly = false;
        state.starredLoop = false;
        syncStarredFilterUI();
      }
      if (state.hideDirections && isSkippableDirection(seg)) {
        state.hideDirections = false;
        localStorage.setItem(STORAGE_KEYS.hideDirections, "0");
        syncHideDirectionsUI();
        renderOutline();
      }
      if (state.searchQuery.trim() && !segmentMatchesQuery(seg, state.searchQuery)) {
        state.searchQuery = "";
        syncTranscriptSearchUI();
      }
      renderTranscript();
    }
    if (state.singleLoop) {
      state.singleLoopSegIdx = idx;
    }
    if (state.starredLoop && state.starredIds.has(seg.id)) {
      state.lastStarredSegId = seg.id;
    }
    clearAutoFollowReturnTimers();
    state.autoFollow = true;
    els.backToCurrentBtn.classList.add("hidden");
    const segStart = getSegSyncStart(seg);
    const targetStart = Math.max(0, segStart - 0.04);
    seekTo(targetStart, autoPlay, segStart + 0.01, idx);
    scrollToSegmentIndex(idx, false);
  }

  function stepSentence(delta) {
    if (!state.segments.length) return;
    const visible = getVisibleSegmentIndices();
    const pool = visible.length ? visible : state.segments.map((_, i) => i);
    const curIdx = state.activeSegIdx >= 0 ? state.activeSegIdx : findNearestVisibleSegmentIndex(els.audio.currentTime || 0);

    let targetIdx = pool[0];
    if (delta < 0) {
      const prevCandidates = pool.filter((i) => i < curIdx);
      targetIdx = prevCandidates.length ? prevCandidates[prevCandidates.length - 1] : pool[0];
    } else {
      const nextCandidates = pool.filter((i) => i > curIdx);
      targetIdx = nextCandidates.length ? nextCandidates[0] : pool[pool.length - 1];
    }
    jumpToSegmentIndex(targetIdx, true);
  }

  function replayCurrentSentence() {
    if (!state.segments.length) return;
    const curIdx = state.activeSegIdx >= 0 && isSegmentVisible(state.segments[state.activeSegIdx])
      ? state.activeSegIdx
      : findNearestVisibleSegmentIndex(els.audio.currentTime || 0);
    if (curIdx >= 0) {
      jumpToSegmentIndex(curIdx, true);
    }
  }

  // Playback tick loop: loops, direction auto-skip, acoustic pause skip, real-time highlight
  function handlePlaybackTick() {
    if (state.isSwitchingSet) return;
    if (state.sentencePause && state.pausedSentence >= 0 && els.audio.paused) return;
    const t = getEffectiveAudioTime();
    const playing = !els.audio.paused && !els.audio.ended;

    if (playing) {
      // Throttled position persistence (~1.5s)
      if (performance.now() - state.lastPosSaveAt >= 1500) {
        savePlaybackPosition();
      }

      if (pauseAtSentenceEnd()) return;

      // 1. Single-sentence loop takes priority
      if (state.singleLoop) {
        if (state.singleLoopSegIdx < 0 && state.activeSegIdx >= 0) {
          state.singleLoopSegIdx = state.activeSegIdx;
        }
        const loopSeg = state.segments[state.singleLoopSegIdx];
        if (loopSeg) {
          const segStart = getSegSyncStart(loopSeg);
          const loopStart = Math.max(0, segStart - 0.04);
          const loopEnd = getSegSyncEnd(loopSeg) + 0.06;
          if (t >= loopEnd || t < loopStart - 0.25) {
            state.lastSkippedKey = null;
            state.lastDirSkipKey = null;
            els.audio.currentTime = loopStart;
            resetAudioClockAnchor(loopStart);
            updateTimelineUI(loopStart);
            syncHighlight(segStart + 0.01);
            return;
          }
        }
      }

      // 2. Starred-only continuous loop
      if (state.starredOnly && state.starredLoop && !state.singleLoop) {
        const starredSegs = playableStarredSegments();
        if (starredSegs.length > 0) {
          const inside = starredSegs.find((s) => t >= getSegSyncStart(s) - 0.12 && t < getSegSyncEnd(s) + 0.04);
          if (inside) {
            state.lastStarredSegId = inside.id;
          } else {
            let nextSeg = null;
            if (state.lastStarredSegId != null) {
              const curPos = starredSegs.findIndex((s) => s.id === state.lastStarredSegId);
              if (curPos >= 0) {
                const curS = starredSegs[curPos];
                if (t >= getSegSyncEnd(curS) - 0.02 && t < getSegSyncEnd(curS) + 2.5) {
                  nextSeg = starredSegs[(curPos + 1) % starredSegs.length];
                }
              }
            }
            if (!nextSeg) {
              nextSeg = starredSegs.find((s) => getSegSyncEnd(s) > t) || starredSegs[0];
            }
            if (nextSeg) {
              state.lastStarredSegId = nextSeg.id;
              state.lastSkippedKey = null;
              state.lastDirSkipKey = null;
              const segStart = getSegSyncStart(nextSeg);
              const target = Math.max(0, segStart - 0.04);
              els.audio.currentTime = target;
              resetAudioClockAnchor(target);
              updateTimelineUI(target);
              syncHighlight(segStart + 0.01);
              return;
            }
          }
        }
      }

      // 3. A-B loop
      if (state.abA !== null && state.abB !== null && state.abB > state.abA) {
        if (t >= state.abB - 0.03) {
          state.lastSkippedKey = null;
          state.lastDirSkipKey = null;
          els.audio.currentTime = state.abA;
          resetAudioClockAnchor(state.abA);
          updateTimelineUI(state.abA);
          syncHighlight(state.abA + SYNC_LEAD_SEC);
          return;
        }
      }

      // 4. Requirement #2: Auto-skip skippable direction audio when 「隐藏说明」 is enabled
      if (state.hideDirections && !state.singleLoop && !(state.starredOnly && state.starredLoop)) {
        const dirRange = findActiveDirectionSkipRange(t);
        if (!dirRange && state.lastDirSkipKey && !els.audio.seeking) {
          state.lastDirSkipKey = null;
        }
        if (dirRange && state.lastDirSkipKey !== dirRange.key) {
          const abBlocks = state.abA !== null && state.abB !== null
            && state.abA <= dirRange.triggerEnd
            && (dirRange.jumpTo === null || state.abB < dirRange.jumpTo);
          if (!abBlocks) {
            state.lastDirSkipKey = dirRange.key;
            if (dirRange.isTrailing || dirRange.jumpTo === null) {
              finishHiddenTail("正文播放完毕（已跳过末尾说明）");
              return;
            }
            const nextSeg = dirRange.nextPlayableIdx >= 0 ? state.segments[dirRange.nextPlayableIdx] : null;
            els.audio.currentTime = dirRange.jumpTo;
            resetAudioClockAnchor(dirRange.jumpTo);
            showToast(`已跳过说明音频 (${formatTime(dirRange.jumpTo)})`, 1600);
            updateTimelineUI(dirRange.jumpTo);
            syncHighlight(nextSeg ? getSegSyncStart(nextSeg) + 0.01 : dirRange.jumpTo + SYNC_LEAD_SEC);
            return;
          }
        }
      }

      // 5. Requirement #4: Accurate exam pause skipping using real acoustic speech boundaries
      if (state.skipPause && !state.singleLoop && !(state.starredOnly && state.starredLoop)) {
        if (state.hasAcousticPauseSkips) {
          let matchedSkip = null;
          for (let i = 0; i < state.pauseSkips.length; i++) {
            const sk = state.pauseSkips[i];
            if (t >= sk.trigger_at && t < sk.jump_to - 0.06) {
              matchedSkip = sk;
              break;
            }
          }
          if (!matchedSkip && state.lastSkippedKey && !els.audio.seeking) {
            state.lastSkippedKey = null;
          }
          if (matchedSkip) {
            const pairKey = `${matchedSkip.from_id}->${matchedSkip.to_id}`;
            if (state.lastSkippedKey !== pairKey) {
              let target = Number(matchedSkip.jump_to);
              let extraNote = "";
              let chainedTrailing = false;
              let nextPlayableSeg = null;

              if (state.hideDirections) {
                const dirAtTarget = findDirectionRangeForPauseSkip(matchedSkip, target);
                if (dirAtTarget) {
                  if (dirAtTarget.isTrailing || dirAtTarget.jumpTo === null) {
                    const abBlocksTrail = state.abA !== null && state.abB !== null && state.abA <= dirAtTarget.triggerEnd;
                    if (!abBlocksTrail) {
                      chainedTrailing = true;
                      state.lastDirSkipKey = dirAtTarget.key;
                    }
                  } else {
                    target = dirAtTarget.jumpTo;
                    extraNote = "与说明";
                    state.lastDirSkipKey = dirAtTarget.key;
                    if (dirAtTarget.nextPlayableIdx >= 0) {
                      nextPlayableSeg = state.segments[dirAtTarget.nextPlayableIdx];
                    }
                  }
                }
              }

              if (chainedTrailing) {
                state.lastSkippedKey = pairKey;
                finishHiddenTail("正文播放完毕（已跳过答题停顿与末尾说明）");
                return;
              }

              const abBlocks = state.abA !== null && state.abB !== null && state.abB < target;
              if (!abBlocks) {
                state.lastSkippedKey = pairKey;
                els.audio.currentTime = target;
                resetAudioClockAnchor(target);
                const skippedSec = extraNote
                  ? Math.max(0.5, target - t)
                  : Math.max(0.5, Number(matchedSkip.gap || (target - t)));
                showToast(`已跳过 ${skippedSec.toFixed(1)}s 答题停顿${extraNote}`, 1600);
                updateTimelineUI(target);
                syncHighlight(nextPlayableSeg ? getSegSyncStart(nextPlayableSeg) + 0.01 : target + SYNC_LEAD_SEC);
                return;
              }
            }
          }
        } else if (state.lastSegIdx >= 0) {
          // Conservative fallback ONLY when acoustic boundary analysis has not run yet
          const cur = state.segments[state.lastSegIdx];
          const next = state.segments[state.lastSegIdx + 1];
          if (cur && next) {
            const curEnd = getSegSyncEnd(cur);
            const nextStart = getSegSyncStart(next);
            const gap = nextStart - curEnd;
            if (gap > 4.0 && t >= curEnd + 0.25 && t < nextStart - 0.45) {
              const abBlocks = state.abA !== null && state.abB !== null && state.abB < nextStart;
              const pairKey = `${cur.id}->${next.id}`;
              if (!abBlocks && state.lastSkippedKey !== pairKey) {
                const target = Math.max(curEnd + 0.25, nextStart - 0.42);
                state.lastSkippedKey = pairKey;
                els.audio.currentTime = target;
                resetAudioClockAnchor(target);
                showToast(`已跳过 ${gap.toFixed(1)}s 答题停顿`, 1600);
                updateTimelineUI(target);
                syncHighlight(target + SYNC_LEAD_SEC);
                return;
              }
            }
          }
        }
      }
    }

    updateTimelineUI(t);
    syncHighlight(playing ? t + SYNC_LEAD_SEC : t);
  }

  function startRafLoop() {
    if (state.rafId !== null) return;
    const step = () => {
      handlePlaybackTick();
      if (!els.audio.paused && !els.audio.ended) {
        state.rafId = requestAnimationFrame(step);
      } else {
        state.rafId = null;
      }
    };
    state.rafId = requestAnimationFrame(step);
  }

  function stopRafLoop() {
    if (state.rafId !== null) {
      cancelAnimationFrame(state.rafId);
      state.rafId = null;
    }
  }

  // Sync filter UI helpers
  function syncStarredFilterUI() {
    els.starredFilterBtn.classList.toggle("active", state.starredOnly);
    els.starredLoopBtn.classList.toggle("hidden", !state.starredOnly);
    els.starredLoopBtn.classList.toggle("active", state.starredOnly && state.starredLoop);
  }

  function syncHideDirectionsUI() {
    els.hideDirectionsBtn.classList.toggle("active", state.hideDirections);
    els.hideDirectionsBtn.textContent = state.hideDirections ? "已隐藏并跳过说明" : "隐藏说明";
  }

  function syncTranscriptSearchUI(renderedCount = null) {
    els.transcriptSearchInput.value = state.searchQuery;
    const trimmed = state.searchQuery.trim();
    els.transcriptSearchClear.classList.toggle("hidden", !state.searchQuery);
    if (trimmed && renderedCount !== null) {
      els.transcriptSearchCount.textContent = `匹配 ${renderedCount} 句`;
      els.transcriptSearchCount.classList.remove("hidden");
    } else if (!trimmed) {
      els.transcriptSearchCount.classList.add("hidden");
    }
  }

  // Project organization, filtering, drag-and-drop & move helpers
  const FOLDER_SVG = `<svg class="project-folder-icon" viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/></svg>`;
  const CHEVRON_SVG = `<svg class="project-chevron" viewBox="0 0 24 24" width="12" height="12" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><polyline points="6 9 12 15 18 9"/></svg>`;
  const MOVE_FOLDER_SVG = `<svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/><polyline points="12 11 16 14 12 17"/><line x1="8" y1="14" x2="16" y2="14"/></svg>`;

  function saveCollapsedProjects() {
    safeWriteJSON(STORAGE_KEYS.collapsedProjects, Array.from(state.collapsedProjects));
  }

  function syncCurrentProjectBadge() {
    if (!els.currentProjectBadge) return;
    const meta = state.sets.find((s) => s.set_id === state.currentSetId);
    if (!meta) {
      els.currentProjectBadge.classList.add("hidden");
      return;
    }
    const label = meta.project_name || "未分类";
    els.currentProjectBadge.textContent = `📁 ${label}`;
    els.currentProjectBadge.title = `所属项目：${label}（点击可移动到其他项目）`;
    els.currentProjectBadge.classList.remove("hidden");
  }

  function getProjectTrackCounts() {
    const counts = new Map();
    let unassignedCount = 0;
    state.sets.forEach((s) => {
      if (s.project_id) {
        counts.set(s.project_id, (counts.get(s.project_id) || 0) + 1);
      } else {
        unassignedCount++;
      }
    });
    return { counts, unassignedCount };
  }

  function renderImportProjectPills() {
    if (!els.importProjectPills) return;
    if (state.importProjectId && !state.projects.some((p) => p.id === state.importProjectId)) {
      state.importProjectId = "";
    }
    els.importProjectPills.innerHTML = "";
    const addPill = (pid, label) => {
      const btn = document.createElement("button");
      btn.type = "button";
      const isActive = state.importProjectId === pid;
      btn.className = `project-choice-pill${isActive ? " active" : ""}`;
      btn.dataset.projectId = pid;
      btn.setAttribute("role", "radio");
      btn.setAttribute("aria-checked", isActive ? "true" : "false");
      btn.textContent = label;
      btn.addEventListener("click", () => {
        state.importProjectId = pid;
        try {
          localStorage.setItem(STORAGE_KEYS.importProject, pid);
        } catch {
          // Ignore
        }
        renderImportProjectPills();
      });
      els.importProjectPills.appendChild(btn);
    };

    state.projects.forEach((p) => addPill(p.id, p.name));
    addPill("", "未分类");

    const newBtn = document.createElement("button");
    newBtn.type = "button";
    newBtn.className = "project-choice-pill new-pill";
    newBtn.textContent = "+ 新建项目";
    newBtn.addEventListener("click", () => {
      openProjectModal({ mode: "create", selectInImport: true });
    });
    els.importProjectPills.appendChild(newBtn);
  }

  function renderManageFilterTabs() {
    if (!els.manageFilterGroup) return;
    if (
      state.manageProjectFilter !== "all" &&
      state.manageProjectFilter !== "unassigned" &&
      !state.projects.some((p) => p.id === state.manageProjectFilter)
    ) {
      state.manageProjectFilter = "all";
    }
    const { counts, unassignedCount } = getProjectTrackCounts();
    els.manageFilterGroup.innerHTML = "";

    const addTab = (key, label, count) => {
      const btn = document.createElement("button");
      btn.type = "button";
      const isActive = state.manageProjectFilter === key;
      btn.className = `manage-filter-btn${isActive ? " active" : ""}`;
      btn.dataset.projectFilter = key;
      btn.setAttribute("role", "tab");
      btn.setAttribute("aria-selected", isActive ? "true" : "false");
      btn.innerHTML = `<span>${escapeHtml(label)}</span><span class="manage-filter-count">${count}</span>`;
      btn.addEventListener("click", () => {
        if (state.manageProjectFilter !== key) {
          state.manageProjectFilter = key;
          state.manageSelectedIds.clear();
          renderManageModal();
        }
      });
      els.manageFilterGroup.appendChild(btn);
    };

    addTab("all", "全部", state.sets.length);
    state.projects.forEach((p) => addTab(p.id, p.name, counts.get(p.id) || 0));
    if (unassignedCount > 0 || state.manageProjectFilter === "unassigned") {
      addTab("unassigned", "未分类", unassignedCount);
    }
  }

  function renderManageMovePills() {
    if (!els.manageMovePills) return;
    const count = state.manageSelectedIds.size;
    if (els.manageMoveLabel) {
      els.manageMoveLabel.textContent = count > 0 ? `将已选 ${count} 项一键移至：` : "勾选曲目后一键移至：";
    }
    els.manageMovePills.innerHTML = "";

    const addMovePill = (pid, label) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "project-choice-pill";
      btn.dataset.projectId = pid;
      btn.disabled = count === 0;
      btn.textContent = label;
      btn.addEventListener("click", () => {
        const ids = getSelectedManageSets().map((s) => s.set_id);
        if (!ids.length) return;
        moveSetsToProject(ids, pid, { clearManageSelection: true });
      });
      els.manageMovePills.appendChild(btn);
    };

    state.projects.forEach((p) => addMovePill(p.id, p.name));
    addMovePill("", "未分类");

    const newBtn = document.createElement("button");
    newBtn.type = "button";
    newBtn.className = "project-choice-pill new-pill";
    newBtn.disabled = count === 0;
    newBtn.textContent = "+ 新建项目";
    newBtn.addEventListener("click", () => {
      const ids = getSelectedManageSets().map((s) => s.set_id);
      if (!ids.length) return;
      openProjectModal({ mode: "create", pendingMoveSetIds: ids, clearManageSelection: true });
    });
    els.manageMovePills.appendChild(newBtn);
  }

  function renderProjectPickers() {
    renderImportProjectPills();
    renderManageFilterTabs();
    renderManageMovePills();
  }

  function bindDropTarget(el, targetProjectId) {
    el.addEventListener("dragover", (e) => {
      if (!state.draggingSetId) return;
      e.preventDefault();
      if (e.dataTransfer) e.dataTransfer.dropEffect = "move";
      el.classList.add("drop-target");
    });
    el.addEventListener("dragleave", (e) => {
      if (e.relatedTarget && el.contains(e.relatedTarget)) return;
      el.classList.remove("drop-target");
    });
    el.addEventListener("drop", async (e) => {
      e.preventDefault();
      el.classList.remove("drop-target");
      const droppedId = (e.dataTransfer && e.dataTransfer.getData("text/plain")) || state.draggingSetId;
      state.draggingSetId = null;
      els.setsList.classList.remove("is-dragging-track");
      els.projectFilterBar.classList.remove("is-dragging-track");
      document.querySelectorAll(".drop-target").forEach((n) => n.classList.remove("drop-target"));
      if (!droppedId) return;
      const item = state.sets.find((s) => s.set_id === droppedId);
      if (!item || (item.project_id || "") === (targetProjectId || "")) return;
      await moveSetsToProject([droppedId], targetProjectId || "");
    });
  }

  function renderProjectFilterBar() {
    if (!els.projectFilterBar) return;
    const counts = new Map();
    let unassignedCount = 0;
    state.sets.forEach((s) => {
      if (s.project_id) {
        counts.set(s.project_id, (counts.get(s.project_id) || 0) + 1);
      } else {
        unassignedCount++;
      }
    });

    els.projectFilterBar.innerHTML = "";
    const addChip = (key, label, count, dropTargetPid = null, extraCls = "") => {
      const chip = document.createElement("button");
      chip.type = "button";
      chip.className = `project-filter-chip${state.activeProjectFilter === key ? " active" : ""}${extraCls ? " " + extraCls : ""}`;
      chip.dataset.projectFilter = key;
      chip.setAttribute("role", "tab");
      chip.setAttribute("aria-selected", state.activeProjectFilter === key ? "true" : "false");
      chip.innerHTML = `<span>${escapeHtml(label)}</span><span class="project-filter-count">${count}</span>`;
      chip.addEventListener("click", () => {
        state.activeProjectFilter = key;
        localStorage.setItem(STORAGE_KEYS.projectFilter, key);
        renderProjectFilterBar();
        renderSetsList();
      });
      if (dropTargetPid !== null) {
        bindDropTarget(chip, dropTargetPid);
      }
      els.projectFilterBar.appendChild(chip);
    };

    addChip("all", "全部", state.sets.length);
    state.projects.forEach((p) => {
      addChip(p.id, p.name, counts.get(p.id) || 0, p.id);
    });
    const hideUnassignedChip = unassignedCount === 0 && state.activeProjectFilter !== "unassigned";
    addChip("unassigned", "未分类", unassignedCount, "", hideUnassignedChip ? "unassigned-empty-chip" : "");
  }

  function closeFloatingMenu() {
    if (!els.floatingContextMenu) return;
    els.floatingContextMenu.classList.add("hidden");
    els.floatingContextMenu.innerHTML = "";
    state.floatingMenuAnchorEl = null;
  }

  function positionFloatingMenu(anchorEl) {
    const menu = els.floatingContextMenu;
    menu.style.visibility = "hidden";
    menu.classList.remove("hidden");
    const rect = anchorEl.getBoundingClientRect();
    const mw = menu.offsetWidth || 200;
    const mh = menu.offsetHeight || 220;
    let left = rect.left;
    if (left + mw > window.innerWidth - 8) {
      left = Math.max(8, rect.right - mw);
    }
    left = Math.max(8, Math.min(left, window.innerWidth - mw - 8));
    let top = rect.bottom + 4;
    if (top + mh > window.innerHeight - 8) {
      top = Math.max(8, rect.top - mh - 4);
    }
    menu.style.left = `${Math.round(left)}px`;
    menu.style.top = `${Math.round(top)}px`;
    menu.style.visibility = "";
  }

  function addFloatingMenuItem(label, { active = false, danger = false, check = "", onClick } = {}) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `floating-menu-item${active ? " active" : ""}${danger ? " danger" : ""}`;
    btn.innerHTML = `
      <span class="floating-menu-item-label">${escapeHtml(label)}</span>
      ${check ? `<span class="floating-menu-check">${escapeHtml(check)}</span>` : ""}
    `;
    btn.addEventListener("click", (e) => {
      e.stopPropagation();
      closeFloatingMenu();
      if (onClick) onClick();
    });
    els.floatingContextMenu.appendChild(btn);
  }

  function openTrackMoveMenu(setIds, currentProjectId, anchorEl, labelHint = "") {
    if (!els.floatingContextMenu || !anchorEl) return;
    if (!els.floatingContextMenu.classList.contains("hidden") && state.floatingMenuAnchorEl === anchorEl) {
      closeFloatingMenu();
      return;
    }
    closeFloatingMenu();
    state.floatingMenuAnchorEl = anchorEl;

    const header = document.createElement("div");
    header.className = "floating-menu-header";
    header.textContent = labelHint ? `移动「${labelHint}」到` : "移动到项目";
    els.floatingContextMenu.appendChild(header);

    state.projects.forEach((p) => {
      const isCur = currentProjectId === p.id;
      addFloatingMenuItem(p.name, {
        active: isCur,
        check: isCur ? "✓" : "",
        onClick: () => {
          if (isCur) {
            showToast(`已在项目「${p.name}」中`, 1400);
          } else {
            moveSetsToProject(setIds, p.id);
          }
        },
      });
    });

    const isUnassigned = !currentProjectId;
    addFloatingMenuItem("未分类", {
      active: isUnassigned,
      check: isUnassigned ? "✓" : "",
      onClick: () => {
        if (isUnassigned) {
          showToast("已在「未分类」中", 1400);
        } else {
          moveSetsToProject(setIds, "");
        }
      },
    });

    const div = document.createElement("div");
    div.className = "floating-menu-divider";
    els.floatingContextMenu.appendChild(div);

    addFloatingMenuItem("+ 新建项目并移入…", {
      onClick: () => openProjectModal({ mode: "create", pendingMoveSetIds: setIds }),
    });

    if (setIds && setIds.length === 1) {
      const singleItem = state.sets.find((s) => s.set_id === setIds[0]);
      if (singleItem && singleItem.is_custom && singleItem.ready) {
        const div2 = document.createElement("div");
        div2.className = "floating-menu-divider";
        els.floatingContextMenu.appendChild(div2);
        const qCount = Number(singleItem.question_count || 0);
        addFloatingMenuItem(qCount > 0 ? `更新配套题目与解析 (${qCount} 题)…` : "上传配套题目与解析…", {
          onClick: () => openQuestionsModal(singleItem.set_id),
        });
      }
    }

    positionFloatingMenu(anchorEl);
  }

  function openProjectContextMenu(proj, anchorEl) {
    if (!els.floatingContextMenu || !anchorEl || !proj) return;
    if (!els.floatingContextMenu.classList.contains("hidden") && state.floatingMenuAnchorEl === anchorEl) {
      closeFloatingMenu();
      return;
    }
    closeFloatingMenu();
    state.floatingMenuAnchorEl = anchorEl;

    const header = document.createElement("div");
    header.className = "floating-menu-header";
    header.textContent = proj.name;
    els.floatingContextMenu.appendChild(header);

    addFloatingMenuItem("导入音频到此项目", {
      onClick: () => openImportForProject(proj.id),
    });
    addFloatingMenuItem("批量移入现有音频…", {
      onClick: () => openManageForTargetProject(proj.id),
    });
    addFloatingMenuItem("重命名项目", {
      onClick: () => openProjectModal({ mode: "rename", project: proj }),
    });

    const idx = state.projects.findIndex((p) => p.id === proj.id);
    if (idx > 0) {
      addFloatingMenuItem("上移项目", {
        onClick: () => reorderProjectByStep(proj.id, -1),
      });
    }
    if (idx >= 0 && idx < state.projects.length - 1) {
      addFloatingMenuItem("下移项目", {
        onClick: () => reorderProjectByStep(proj.id, 1),
      });
    }

    const div = document.createElement("div");
    div.className = "floating-menu-divider";
    els.floatingContextMenu.appendChild(div);

    addFloatingMenuItem("删除项目（音频移至未分类）", {
      danger: true,
      onClick: () => deleteProject(proj),
    });

    positionFloatingMenu(anchorEl);
  }

  async function parseApiJson(res) {
    const text = await res.text();
    try {
      return text ? JSON.parse(text) : {};
    } catch {
      return {};
    }
  }

  async function moveSetsToProject(setIds, targetProjectId, options = {}) {
    const { clearManageSelection = false } = options;
    const cleanIds = Array.from(new Set((setIds || []).filter(Boolean)));
    if (!cleanIds.length) return;
    try {
      const res = await fetch("/api/sets/move", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ set_ids: cleanIds, project_id: targetProjectId || "" }),
      });
      const data = await parseApiJson(res);
      if (res.status === 404 && String(data.error || "").includes("Unsupported")) {
        showToast("请重启播放器服务以启用曲库项目分类功能", 3200);
        return;
      }
      if (!res.ok) {
        showToast(data.error || `移动失败 (${res.status})`, 3000);
        return;
      }
      if (targetProjectId) {
        state.collapsedProjects.delete(targetProjectId);
        saveCollapsedProjects();
      }
      if (clearManageSelection) {
        state.manageSelectedIds.clear();
      }
      await fetchCatalog();
      if (!els.manageModal.classList.contains("hidden")) {
        renderManageModal();
      }
      const pname = data.project_name || "未分类";
      const movedCount = Array.isArray(data.moved) ? data.moved.length : cleanIds.length;
      if (movedCount === 1) {
        const movedItem = state.sets.find((s) => s.set_id === (data.moved?.[0] || cleanIds[0]));
        showToast(`已将「${movedItem ? movedItem.title : cleanIds[0]}」移至「${pname}」`, 2400);
      } else {
        showToast(`已将 ${movedCount} 首音频移至「${pname}」`, 2400);
      }
    } catch (err) {
      showToast(`移动音频失败：${String(err)}`, 3000);
    }
  }

  async function reorderProjectByStep(projectId, delta) {
    const ids = state.projects.map((p) => p.id);
    const idx = ids.indexOf(projectId);
    const nextIdx = idx + delta;
    if (idx < 0 || nextIdx < 0 || nextIdx >= ids.length) return;
    const [moved] = ids.splice(idx, 1);
    ids.splice(nextIdx, 0, moved);
    try {
      const res = await fetch("/api/projects/reorder", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ project_ids: ids }),
      });
      const data = await parseApiJson(res);
      if (!res.ok) {
        showToast(data.error || `调整顺序失败 (${res.status})`, 2600);
        return;
      }
      await fetchCatalog();
      if (!els.manageModal.classList.contains("hidden")) {
        renderManageModal();
      }
    } catch (err) {
      showToast(`调整顺序失败：${String(err)}`, 2600);
    }
  }

  async function deleteProject(proj) {
    if (!proj || !proj.id) return;
    const ok = window.confirm(
      `确定删除项目「${proj.name}」吗？\n\n项目内的音频和字幕不会被删除，将全部移至「未分类」。`
    );
    if (!ok) return;
    try {
      const res = await fetch("/api/projects/delete", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ project_id: proj.id }),
      });
      const data = await parseApiJson(res);
      if (!res.ok) {
        showToast(data.error || `删除项目失败 (${res.status})`, 3000);
        return;
      }
      state.collapsedProjects.delete(proj.id);
      saveCollapsedProjects();
      if (state.activeProjectFilter === proj.id) {
        state.activeProjectFilter = "all";
        localStorage.setItem(STORAGE_KEYS.projectFilter, "all");
      }
      if (state.manageProjectFilter === proj.id) {
        state.manageProjectFilter = "all";
      }
      await fetchCatalog();
      if (!els.manageModal.classList.contains("hidden")) {
        renderManageModal();
      }
      showToast(`已删除项目「${proj.name}」，其中音频已移至「未分类」`, 2800);
    } catch (err) {
      showToast(`删除项目失败：${String(err)}`, 3000);
    }
  }

  function setProjectModalError(msg) {
    if (!els.projectModalError) return;
    if (msg) {
      els.projectModalError.textContent = msg;
      els.projectModalError.classList.remove("hidden");
    } else {
      els.projectModalError.textContent = "";
      els.projectModalError.classList.add("hidden");
    }
  }

  function toggleProjectModal(force) {
    if (!els.projectModal) return;
    const isHidden = els.projectModal.classList.contains("hidden");
    const shouldShow = typeof force === "boolean" ? force : isHidden;
    if (!shouldShow) {
      state.projectModalContext = null;
      setProjectModalError("");
    }
    els.projectModal.classList.toggle("hidden", !shouldShow);
  }

  function openProjectModal(ctx = {}) {
    closeFloatingMenu();
    const mode = ctx.mode === "rename" ? "rename" : "create";
    state.projectModalContext = { ...ctx, mode };
    setProjectModalError("");
    els.projectSubmitBtn.disabled = false;

    if (mode === "rename" && ctx.project) {
      els.projectModalTitle.textContent = "重命名项目";
      els.projectSubmitBtn.textContent = "保存名称";
      els.projectNameInput.value = ctx.project.name || "";
      els.projectModalHint.classList.add("hidden");
    } else {
      els.projectModalTitle.textContent = "新建曲库项目";
      els.projectSubmitBtn.textContent = ctx.pendingMoveSetIds?.length ? "创建并移入" : "创建项目";
      els.projectNameInput.value = "";
      if (ctx.pendingMoveSetIds?.length) {
        els.projectModalHint.textContent = `创建完成后将自动移入 ${ctx.pendingMoveSetIds.length} 首音频。`;
        els.projectModalHint.classList.remove("hidden");
      } else {
        els.projectModalHint.classList.add("hidden");
      }
    }

    els.projectModal.classList.remove("hidden");
    requestAnimationFrame(() => {
      els.projectNameInput.focus();
      els.projectNameInput.select();
    });
  }

  async function submitProjectModal() {
    const ctx = state.projectModalContext || { mode: "create" };
    const name = els.projectNameInput.value.trim();
    if (!name) {
      setProjectModalError("请输入项目名称");
      els.projectNameInput.focus();
      return;
    }

    setProjectModalError("");
    els.projectSubmitBtn.disabled = true;
    try {
      const isRename = ctx.mode === "rename" && ctx.project;
      const url = isRename ? "/api/projects/rename" : "/api/projects";
      const body = isRename
        ? { project_id: ctx.project.id, name }
        : { name, ...(ctx.pendingMoveSetIds?.length ? { set_ids: ctx.pendingMoveSetIds } : {}) };
      const res = await fetch(url, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      const data = await parseApiJson(res);
      if (res.status === 404 && String(data.error || "").includes("Unsupported")) {
        setProjectModalError("当前后台服务版本较旧，请重启播放器后再使用项目分类功能。");
        return;
      }
      if (!res.ok) {
        setProjectModalError(data.error || `操作失败 (${res.status})`);
        return;
      }

      const createdOrRenamed = data.project;
      toggleProjectModal(false);

      if (!isRename && createdOrRenamed?.id) {
        state.collapsedProjects.delete(createdOrRenamed.id);
        saveCollapsedProjects();
      }
      if (ctx.clearManageSelection) {
        state.manageSelectedIds.clear();
      }
      if (ctx.selectInImport && createdOrRenamed?.id) {
        state.importProjectId = createdOrRenamed.id;
        try {
          localStorage.setItem(STORAGE_KEYS.importProject, createdOrRenamed.id);
        } catch {
          // Ignore
        }
      }

      await fetchCatalog();

      if (!els.manageModal.classList.contains("hidden")) {
        renderManageModal();
      }

      if (isRename) {
        showToast(`已将项目重命名为「${createdOrRenamed?.name || name}」`, 2400);
      } else {
        const movedCount = Array.isArray(data.moved) ? data.moved.length : 0;
        const msg = movedCount
          ? `已创建项目「${createdOrRenamed?.name || name}」并移入 ${movedCount} 首音频`
          : `已创建项目「${createdOrRenamed?.name || name}」`;
        showToast(msg, 2600);
      }
    } catch (err) {
      setProjectModalError(`请求失败：${String(err)}`);
    } finally {
      els.projectSubmitBtn.disabled = false;
    }
  }

  function openImportForProject(projectId) {
    closeFloatingMenu();
    toggleImportModal(true, projectId);
  }

  function openManageForTargetProject(_projectId) {
    closeFloatingMenu();
    state.manageProjectFilter = "all";
    toggleManageModal(true);
  }

  // Rendering: Sets list
  function createSetRowElement(item) {
    const row = document.createElement("div");
    row.className = `set-item-row${item.set_id === state.currentSetId ? " active" : ""}`;
    row.dataset.setId = item.set_id;
    row.draggable = true;

    row.addEventListener("dragstart", (e) => {
      state.draggingSetId = item.set_id;
      row.classList.add("dragging");
      els.setsList.classList.add("is-dragging-track");
      if (els.projectFilterBar) els.projectFilterBar.classList.add("is-dragging-track");
      if (e.dataTransfer) {
        e.dataTransfer.effectAllowed = "move";
        e.dataTransfer.setData("text/plain", item.set_id);
      }
    });
    row.addEventListener("dragend", () => {
      state.draggingSetId = null;
      row.classList.remove("dragging");
      els.setsList.classList.remove("is-dragging-track");
      if (els.projectFilterBar) els.projectFilterBar.classList.remove("is-dragging-track");
      document.querySelectorAll(".drop-target").forEach((n) => n.classList.remove("drop-target"));
    });

    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "set-item";

    const durText = item.duration ? formatTime(item.duration) : "--:--";
    const qCount = Number(item.question_count || 0);
    const statusText = item.ready
      ? (item.is_custom && qCount > 0
        ? `${item.segment_count} 句 · ${qCount} 题 · ${durText}`
        : `${item.segment_count} 句 · ${durText}`)
      : "待生成数据";
    const srcLang = item.source_lang || "en";
    const tgtLang = item.target_lang || (item.has_translation ? "zh" : "");
    const showLangBadge = item.is_custom || srcLang !== "en" || (tgtLang && tgtLang !== "zh");
    const langBadgeHtml = showLangBadge
      ? `<span class="set-lang-badge">${escapeHtml(formatLangPairBadge(srcLang, tgtLang, Boolean(item.has_translation ?? tgtLang)))}</span>`
      : "";
    const badgeHtml = item.is_custom ? `<span class="set-custom-badge">自定义</span>` : "";
    const metaLeft = item.is_custom ? (item.source_filename || "导入音频") : item.set_id;

    btn.innerHTML = `
      <div class="set-item-top">
        <span class="set-item-title">${escapeHtml(item.title)}</span>
        <span style="display:inline-flex;align-items:center;gap:4px;flex-shrink:0;">
          ${langBadgeHtml}
          ${badgeHtml}
          <span class="status-dot ${item.ready ? "ready" : "pending"}" title="${item.ready ? "已就绪" : "未生成"}"></span>
        </span>
      </div>
      <div class="set-item-meta">
        <span class="set-item-meta-left">${escapeHtml(metaLeft)}</span>
        <span style="flex-shrink:0;">${escapeHtml(statusText)}</span>
      </div>
    `;
    btn.addEventListener("click", () => selectSet(item.set_id, { restoreSavedPos: false }));
    row.appendChild(btn);

    const actionsWrap = document.createElement("div");
    actionsWrap.className = "set-row-actions";

    const moveBtn = document.createElement("button");
    moveBtn.type = "button";
    moveBtn.className = "set-move-btn";
    moveBtn.title = "移动到项目";
    moveBtn.setAttribute("aria-label", `移动 ${item.title} 到项目`);
    moveBtn.innerHTML = MOVE_FOLDER_SVG;
    moveBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      openTrackMoveMenu([item.set_id], item.project_id || "", moveBtn, item.title);
    });
    actionsWrap.appendChild(moveBtn);

    if (item.is_custom) {
      const delBtn = document.createElement("button");
      delBtn.type = "button";
      delBtn.className = "set-delete-btn";
      delBtn.title = "删除该自定义导入音频";
      delBtn.setAttribute("aria-label", `删除 ${item.title}`);
      delBtn.textContent = "🗑";
      delBtn.addEventListener("click", (e) => {
        e.stopPropagation();
        deleteCustomSet(item);
      });
      actionsWrap.appendChild(delBtn);
    }

    row.appendChild(actionsWrap);
    return row;
  }

  function renderProjectGroup({ id, name, tracks, isUnassigned = false, projObj = null }) {
    const groupKey = isUnassigned ? "__unassigned__" : id;
    const isCollapsed = state.collapsedProjects.has(groupKey);
    const groupEl = document.createElement("div");
    groupEl.className = `project-group${isCollapsed ? " collapsed" : ""}${isUnassigned && tracks.length === 0 ? " unassigned-empty-group" : ""}`;
    groupEl.dataset.projectId = id;

    const header = document.createElement("div");
    header.className = "project-group-header";

    const toggleBtn = document.createElement("button");
    toggleBtn.type = "button";
    toggleBtn.className = "project-toggle-btn";
    toggleBtn.setAttribute("aria-expanded", isCollapsed ? "false" : "true");
    toggleBtn.innerHTML = `
      ${CHEVRON_SVG}
      ${FOLDER_SVG}
      <span class="project-name">${escapeHtml(name)}</span>
      <span class="project-count-badge">${tracks.length}</span>
    `;
    toggleBtn.addEventListener("click", () => {
      if (state.collapsedProjects.has(groupKey)) {
        state.collapsedProjects.delete(groupKey);
        groupEl.classList.remove("collapsed");
        toggleBtn.setAttribute("aria-expanded", "true");
      } else {
        state.collapsedProjects.add(groupKey);
        groupEl.classList.add("collapsed");
        toggleBtn.setAttribute("aria-expanded", "false");
      }
      saveCollapsedProjects();
    });
    header.appendChild(toggleBtn);

    const actions = document.createElement("div");
    actions.className = "project-header-actions";
    if (!isUnassigned && projObj) {
      const addBtn = document.createElement("button");
      addBtn.type = "button";
      addBtn.className = "project-icon-btn";
      addBtn.title = `导入音频到「${name}」`;
      addBtn.setAttribute("aria-label", `导入音频到 ${name}`);
      addBtn.textContent = "+";
      addBtn.addEventListener("click", (e) => {
        e.stopPropagation();
        openImportForProject(projObj.id);
      });
      actions.appendChild(addBtn);

      const menuBtn = document.createElement("button");
      menuBtn.type = "button";
      menuBtn.className = "project-icon-btn";
      menuBtn.title = "项目操作（重命名/排序/批量移入/删除）";
      menuBtn.setAttribute("aria-label", `${name} 项目操作`);
      menuBtn.textContent = "⋯";
      menuBtn.addEventListener("click", (e) => {
        e.stopPropagation();
        openProjectContextMenu(projObj, menuBtn);
      });
      actions.appendChild(menuBtn);
    } else if (isUnassigned) {
      const addBtn = document.createElement("button");
      addBtn.type = "button";
      addBtn.className = "project-icon-btn";
      addBtn.title = "导入音频到「未分类」";
      addBtn.setAttribute("aria-label", "导入音频到未分类");
      addBtn.textContent = "+";
      addBtn.addEventListener("click", (e) => {
        e.stopPropagation();
        openImportForProject("");
      });
      actions.appendChild(addBtn);
    }
    header.appendChild(actions);
    bindDropTarget(header, isUnassigned ? "" : id);
    groupEl.appendChild(header);

    const body = document.createElement("div");
    body.className = "project-group-body";
    if (tracks.length) {
      tracks.forEach((item) => body.appendChild(createSetRowElement(item)));
    } else {
      const emptyDrop = document.createElement("div");
      emptyDrop.className = "project-empty-drop";
      emptyDrop.textContent = isUnassigned ? "拖放到此处移至未分类" : "暂无音频，可拖入或点击 + 导入";
      bindDropTarget(emptyDrop, isUnassigned ? "" : id);
      body.appendChild(emptyDrop);
    }
    groupEl.appendChild(body);
    return groupEl;
  }

  function renderSetsList() {
    const readyCount = state.sets.filter((s) => s.ready).length;
    els.setsReadyCount.textContent = `${readyCount}/${state.sets.length} 就绪`;
    els.setsList.innerHTML = "";

    const grouped = new Map();
    state.sets.forEach((item) => {
      const pid = item.project_id || "";
      if (!grouped.has(pid)) grouped.set(pid, []);
      grouped.get(pid).push(item);
    });

    if (state.activeProjectFilter === "all") {
      state.projects.forEach((p) => {
        els.setsList.appendChild(renderProjectGroup({
          id: p.id,
          name: p.name,
          tracks: grouped.get(p.id) || [],
          projObj: p,
        }));
      });
      const unassigned = grouped.get("") || [];
      els.setsList.appendChild(renderProjectGroup({
        id: "",
        name: "未分类",
        tracks: unassigned,
        isUnassigned: true,
      }));
      return;
    }

    if (state.activeProjectFilter === "unassigned") {
      const unassigned = grouped.get("") || [];
      const bar = document.createElement("div");
      bar.className = "project-focus-bar";
      bar.innerHTML = `<span class="project-focus-title">未分类 · ${unassigned.length} 首</span>`;
      els.setsList.appendChild(bar);
      if (unassigned.length) {
        unassigned.forEach((item) => els.setsList.appendChild(createSetRowElement(item)));
      } else {
        const empty = document.createElement("div");
        empty.className = "project-focus-empty";
        empty.innerHTML = `
          <span>暂无未分类音频</span>
          <div class="project-focus-empty-actions">
            <button type="button" class="ghost-sm-btn focus-all-btn">查看全部项目</button>
          </div>
        `;
        empty.querySelector(".focus-all-btn").addEventListener("click", () => {
          state.activeProjectFilter = "all";
          localStorage.setItem(STORAGE_KEYS.projectFilter, "all");
          renderProjectFilterBar();
          renderSetsList();
        });
        els.setsList.appendChild(empty);
      }
      return;
    }

    const proj = state.projects.find((p) => p.id === state.activeProjectFilter);
    if (!proj) return;
    const tracks = grouped.get(proj.id) || [];

    const bar = document.createElement("div");
    bar.className = "project-focus-bar";
    bar.innerHTML = `<span class="project-focus-title">${escapeHtml(proj.name)} · ${tracks.length} 首</span>`;
    const actions = document.createElement("div");
    actions.className = "project-header-actions";
    const addBtn = document.createElement("button");
    addBtn.type = "button";
    addBtn.className = "project-icon-btn";
    addBtn.title = `导入音频到「${proj.name}」`;
    addBtn.textContent = "+";
    addBtn.addEventListener("click", () => openImportForProject(proj.id));
    actions.appendChild(addBtn);

    const menuBtn = document.createElement("button");
    menuBtn.type = "button";
    menuBtn.className = "project-icon-btn";
    menuBtn.title = "项目操作";
    menuBtn.textContent = "⋯";
    menuBtn.addEventListener("click", () => openProjectContextMenu(proj, menuBtn));
    actions.appendChild(menuBtn);
    bar.appendChild(actions);
    bindDropTarget(bar, proj.id);
    els.setsList.appendChild(bar);

    if (tracks.length) {
      tracks.forEach((item) => els.setsList.appendChild(createSetRowElement(item)));
    } else {
      const empty = document.createElement("div");
      empty.className = "project-focus-empty";
      empty.innerHTML = `
        <span>项目「${escapeHtml(proj.name)}」暂无音频</span>
        <div class="project-focus-empty-actions">
          <button type="button" class="primary-sm-btn focus-import-btn">+ 导入音频</button>
          <button type="button" class="ghost-sm-btn focus-move-btn">移入现有音频</button>
        </div>
      `;
      empty.querySelector(".focus-import-btn").addEventListener("click", () => openImportForProject(proj.id));
      empty.querySelector(".focus-move-btn").addEventListener("click", () => openManageForTargetProject(proj.id));
      els.setsList.appendChild(empty);
    }
  }

  // Rendering: Outline
  function renderOutline() {
    els.outlineList.innerHTML = "";
    if (!state.segments.length) {
      els.outlineList.innerHTML = '<p class="empty-hint">暂无结构目录</p>';
      return;
    }

    const sections = [];
    let currentGroupKey = null;
    let currentSectionObj = null;

    state.segments.forEach((seg, idx) => {
      if (state.hideDirections && isSkippableDirection(seg)) return;

      const sec = seg.section || "";
      const grp = seg.group || "";
      const label = [sec, grp].filter(Boolean).join(" · ") || (isSkippableDirection(seg) ? "Directions" : "");
      const groupKey = label || "__default__";

      if (groupKey !== currentGroupKey) {
        currentGroupKey = groupKey;
        currentSectionObj = {
          label: label || "听力正文",
          firstIdx: idx,
          start: getSegSyncStart(seg),
          questions: [],
        };
        sections.push(currentSectionObj);
      }
      if (seg.question_num != null && currentSectionObj) {
        if (!currentSectionObj.questions.some((q) => q.num === seg.question_num)) {
          currentSectionObj.questions.push({ num: seg.question_num, idx, start: getSegSyncStart(seg) });
        }
      }
    });

    if (!sections.length) {
      els.outlineList.innerHTML = '<p class="empty-hint">暂无可显示的结构目录</p>';
      return;
    }

    sections.forEach((secObj) => {
      const itemBtn = document.createElement("button");
      itemBtn.type = "button";
      itemBtn.className = "outline-item";
      itemBtn.dataset.firstIdx = String(secObj.firstIdx);
      itemBtn.innerHTML = `
        <span>${escapeHtml(secObj.label)}</span>
        <span class="outline-time">${formatTime(secObj.start)}</span>
      `;
      itemBtn.addEventListener("click", () => {
        jumpToSegmentIndex(secObj.firstIdx, true);
      });
      els.outlineList.appendChild(itemBtn);

      if (secObj.questions.length) {
        const chipsWrap = document.createElement("div");
        chipsWrap.className = "outline-q-chips";
        secObj.questions.forEach((q) => {
          const chip = document.createElement("button");
          chip.type = "button";
          chip.className = "q-chip";
          chip.dataset.qNum = String(q.num);
          chip.textContent = `Q${q.num}`;
          chip.addEventListener("click", () => jumpToQuestion(q.num));
          chipsWrap.appendChild(chip);
        });
        els.outlineList.appendChild(chipsWrap);
      }
    });
  }

  function updateOutlineHighlight(segIdx) {
    const effectiveIdx = segIdx >= 0 ? segIdx : state.lastSegIdx;
    const seg = state.segments[effectiveIdx];
    const activeQ = seg && seg.question_num != null ? seg.question_num : null;
    els.outlineList.querySelectorAll(".q-chip").forEach((chip) => {
      chip.classList.toggle("active", activeQ !== null && Number(chip.dataset.qNum) === activeQ);
    });

    const items = Array.from(els.outlineList.querySelectorAll(".outline-item"));
    let activeItem = null;
    items.forEach((item) => {
      const firstIdx = Number(item.dataset.firstIdx);
      if (effectiveIdx >= firstIdx) activeItem = item;
      item.classList.remove("active");
    });
    if (activeItem) activeItem.classList.add("active");
  }

  // Rendering: Transcript
  function renderTranscript() {
    const container = els.transcriptContainer;
    state.programmaticScrollUntil = performance.now() + 300;
    container.innerHTML = "";
    state.segCardEls.clear();

    if (!state.segments.length) {
      const setMeta = state.sets.find((s) => s.set_id === state.currentSetId);
      const hint = setMeta && !setMeta.ready
        ? `曲目 <strong>${escapeHtml(setMeta.title)}</strong> 的双语字幕数据尚未生成。<br>您仍可使用上方播放栏收听原声。`
        : state.sets.length ? "暂无字幕内容。" : "曲库还是空的。点击左上角「导入音频」，开始第一次精听。";
      container.innerHTML = `<div class="empty-state"><p>${hint}</p></div>`;
      state.lastProgrammaticScrollTop = container.scrollTop;
      syncTranscriptSearchUI(0);
      updateSentenceProgressTag(-1);
      return;
    }

    const query = state.searchQuery.trim();
    const inner = document.createElement("div");
    inner.className = "transcript-inner";
    const frag = document.createDocumentFragment();
    let lastGroupKey = null;
    let renderedCount = 0;

    const srcLang = state.currentSourceLang || "en";
    const tgtLang = state.currentTargetLang || "zh";
    const markMissing = canFillTranslations() && state.segments.some(s => String(s.zh || "").trim());

    state.segments.forEach((seg, idx) => {
      if (!isSegmentVisible(seg)) return;

      const isStarred = state.starredIds.has(seg.id);
      const isRevealed = state.revealedIds.has(seg.id);
      const isDir = isSkippableDirection(seg);

      const secLabel = [seg.section, seg.group].filter(Boolean).join(" · ");
      if (secLabel && secLabel !== lastGroupKey) {
        lastGroupKey = secLabel;
        const divider = document.createElement("div");
        divider.className = "section-divider";
        divider.innerHTML = `<span>${escapeHtml(secLabel)}</span><span class="seg-time">${formatTime(getSegSyncStart(seg))}</span>`;
        frag.appendChild(divider);
      }

      const card = document.createElement("div");
      card.className = "seg-card";
      if (isDir) card.classList.add("is-direction");
      if (idx === state.activeSegIdx) card.classList.add("active");
      if (isRevealed) card.classList.add("revealed");
      card.dataset.idx = String(idx);
      card.dataset.id = String(seg.id);

      const tags = [];
      if (seg.question_num != null) {
        tags.push(`<span class="seg-tag q-tag">Q${seg.question_num}</span>`);
      }
      if (isDir) {
        tags.push(`<span class="seg-tag">Directions</span>`);
      }
      if (seg.speaker) {
        tags.push(`<span class="seg-tag speaker-tag">${escapeHtml(seg.speaker)}</span>`);
      }

      const enHtml = seg.en
        ? `<p class="seg-en" data-lang="${escapeHtml(srcLang)}" lang="${escapeHtml(srcLang)}">${highlightText(seg.en, query)}</p>`
        : "";
      const zhHtml = String(seg.zh || "").trim()
        ? `<p class="seg-zh" data-lang="${escapeHtml(tgtLang)}" lang="${escapeHtml(tgtLang)}">${highlightText(seg.zh, query)}</p>`
        : markMissing ? '<p class="seg-zh seg-zh-empty missing-translation">未译出</p>'
          : '<p class="seg-zh seg-zh-empty">（暂无译文）</p>';

      card.innerHTML = `
        <div class="seg-meta">
          <div class="seg-meta-left">
            <span class="seg-time">${formatTime(getSegSyncStart(seg))} - ${formatTime(getSegSyncEnd(seg))}</span>
            ${tags.join("")}
          </div>
          <div class="seg-meta-right">
            <button class="reveal-btn${isRevealed ? " active" : ""}" type="button" title="${isRevealed ? "重新遮罩本句" : "揭示本句内容"}" aria-pressed="${isRevealed ? "true" : "false"}" aria-label="揭示或遮罩">👁</button>
            <button class="star-btn${isStarred ? " starred" : ""}" type="button" title="收藏/取消收藏本句" aria-label="收藏">
              ${isStarred ? "★" : "☆"}
            </button>
          </div>
        </div>
        <div class="seg-body">
          ${enHtml}
          ${zhHtml}
        </div>
      `;

      const revealBtn = card.querySelector(".reveal-btn");
      revealBtn.addEventListener("click", (e) => {
        e.stopPropagation();
        toggleRevealSegment(seg.id, card, revealBtn);
      });

      const starBtn = card.querySelector(".star-btn");
      starBtn.addEventListener("click", (e) => {
        e.stopPropagation();
        toggleStarSegment(seg.id);
      });

      card.addEventListener("click", () => jumpToSegmentIndex(idx, true));

      state.segCardEls.set(idx, card);
      frag.appendChild(card);
      renderedCount++;
    });

    syncTranscriptSearchUI(renderedCount);
    updateSentenceProgressTag(state.activeSegIdx);

    if (renderedCount === 0) {
      let emptyMsg = "当前筛选条件下没有匹配的句子。";
      if (query) {
        emptyMsg = `未找到包含 “${escapeHtml(query)}” 的句子。`;
      } else if (state.starredOnly) {
        emptyMsg = "当前曲目还没有收藏的句子，点击任意句子右上角 ☆ 即可收藏。";
      } else if (state.hideDirections) {
        emptyMsg = "当前曲目没有可显示的正文句子（可尝试取消“隐藏说明”）。";
      }
      container.innerHTML = `<div class="empty-state"><p>${emptyMsg}</p></div>`;
      return;
    }

    inner.appendChild(frag);
    container.appendChild(inner);
    state.lastProgrammaticScrollTop = container.scrollTop;
    if (state.autoFollow && state.activeSegIdx >= 0 && state.segCardEls.has(state.activeSegIdx)) {
      scrollToSegmentIndex(state.activeSegIdx, true);
    }
  }

  function toggleRevealSegment(segId, card, revealBtn) {
    const nextState = !state.revealedIds.has(segId);
    if (nextState) {
      state.revealedIds.add(segId);
    } else {
      state.revealedIds.delete(segId);
    }
    if (card) {
      card.classList.toggle("revealed", nextState);
    }
    if (revealBtn) {
      revealBtn.classList.toggle("active", nextState);
      revealBtn.setAttribute("aria-pressed", nextState ? "true" : "false");
      revealBtn.title = nextState ? "重新遮罩本句" : "揭示本句内容";
    }
  }

  function toggleStarSegment(segId) {
    if (state.starredIds.has(segId)) {
      state.starredIds.delete(segId);
    } else {
      state.starredIds.add(segId);
    }
    if (state.currentSetId) {
      safeWriteJSON(STORAGE_KEYS.starsPrefix + state.currentSetId, Array.from(state.starredIds));
    }
    if (state.starredLoop) reconcileLoopTargets();
    updateStarredCountUI();
    if (state.starredOnly) {
      renderTranscript();
    } else {
      const card = els.transcriptContainer.querySelector(`.seg-card[data-id="${segId}"]`);
      if (card) {
        const btn = card.querySelector(".star-btn");
        const starred = state.starredIds.has(segId);
        btn.classList.toggle("starred", starred);
        btn.textContent = starred ? "★" : "☆";
      }
    }
  }

  function updateStarredCountUI() {
    els.starredCountBadge.textContent = String(state.starredIds.size);
  }

  // Exam Questions Q1-Q25
  function jumpToQuestion(qNum) {
    const targetNum = Number(qNum);
    let idx = state.segments.findIndex((s) => Number(s.question_num) === targetNum);
    const qObj = state.questions[String(targetNum)];
    if (idx < 0 && qObj && qObj.group) {
      idx = state.segments.findIndex((s) => s.group === qObj.group && !isSkippableDirection(s));
    }
    if (idx >= 0) {
      clearABIfOutside(getSegSyncStart(state.segments[idx]));
      jumpToSegmentIndex(idx, true);
    } else if (qObj && resolveEvidenceInfo(qObj).hasEvidence) {
      jumpToEvidence(qObj);
    } else {
      showToast(`未找到 Q${targetNum} 对应的音频时间点`);
    }
  }

  function resolveEvidenceInfo(q) {
    if (!q || typeof q !== "object") return { hasEvidence: false, segIdx: -1, time: null };
    let segIdx = -1;
    if (q.evidence_seg_id !== null && q.evidence_seg_id !== undefined) {
      segIdx = state.segments.findIndex((s) => Number(s.id) === Number(q.evidence_seg_id));
    }
    const rawTime = q.evidence_time;
    const hasExplicitTime = rawTime !== null && rawTime !== undefined && rawTime !== "" && Number.isFinite(Number(rawTime));
    let time = segIdx >= 0
      ? getSegSyncStart(state.segments[segIdx])
      : (hasExplicitTime ? Number(rawTime) : null);
    if (segIdx < 0 && time !== null) {
      segIdx = findNearestSegmentIndex(time);
    }
    return {
      hasEvidence: segIdx >= 0 || time !== null,
      segIdx,
      time,
    };
  }

  function pulseEvidenceCard(idx) {
    if (idx < 0) return;
    const card = state.segCardEls.get(idx) || els.transcriptContainer.querySelector(`.seg-card[data-idx="${idx}"]`);
    if (!card) return;
    card.classList.remove("evidence-pulse");
    void card.offsetWidth;
    card.classList.add("evidence-pulse");
    setTimeout(() => {
      card.classList.remove("evidence-pulse");
    }, 2400);
  }

  function jumpToEvidence(q) {
    const info = resolveEvidenceInfo(q);
    if (!info.hasEvidence) {
      showToast("本题暂无定位句坐标");
      return;
    }

    if (info.segIdx >= 0) {
      const seg = state.segments[info.segIdx];
      if (!isSegmentVisible(seg)) {
        if (state.starredOnly && !state.starredIds.has(seg.id)) {
          state.starredOnly = false;
          state.starredLoop = false;
          syncStarredFilterUI();
        }
        if (state.hideDirections && isSkippableDirection(seg)) {
          state.hideDirections = false;
          localStorage.setItem(STORAGE_KEYS.hideDirections, "0");
          syncHideDirectionsUI();
          renderOutline();
        }
        if (state.searchQuery.trim() && !segmentMatchesQuery(seg, state.searchQuery)) {
          state.searchQuery = "";
          syncTranscriptSearchUI();
        }
        renderTranscript();
      }
      if (state.singleLoop) {
        state.singleLoopSegIdx = info.segIdx;
      }
    }

    clearAutoFollowReturnTimers();
    state.autoFollow = true;
    els.backToCurrentBtn.classList.add("hidden");
    const targetTime = info.time !== null ? info.time : getSegSyncStart(state.segments[info.segIdx]);
    clearABIfOutside(targetTime);
    seekTo(Math.max(0, targetTime - 0.04), true, targetTime + 0.01, info.segIdx);
    if (info.segIdx >= 0) {
      scrollToSegmentIndex(info.segIdx, false);
      pulseEvidenceCard(info.segIdx);
    }
  }

  function formatMultilineHtml(str) {
    if (!str) return "";
    return escapeHtml(String(str).trim());
  }

  function hasExplanationContent(q) {
    if (!q || typeof q !== "object") return false;
    if (resolveEvidenceInfo(q).hasEvidence) return true;
    const exp = q.explanation;
    if (!exp || typeof exp !== "object") return false;
    return [
      "stem",
      "translation",
      "answer_detail",
      "analysis",
      "location",
      "signal",
      "paraphrase",
      "distractors",
    ].some((key) => Boolean(exp[key] && String(exp[key]).trim()));
  }

  function buildExplanationDrawer(q) {
    const drawer = document.createElement("div");
    drawer.className = "q-explanation-drawer";

    const exp = q.explanation && typeof q.explanation === "object" ? q.explanation : null;
    const ev = resolveEvidenceInfo(q);

    const fields = [
      { key: "stem", label: "题干", cls: "q-exp-en" },
      { key: "translation", label: "翻译", cls: "" },
      { key: "answer_detail", label: "答案", cls: "" },
      { key: "analysis", label: "解析", cls: "" },
      { key: "location", label: "定位", cls: "q-exp-location" },
      { key: "signal", label: "信号", cls: "" },
      { key: "paraphrase", label: "替换", cls: "" },
      { key: "distractors", label: "排除", cls: "" },
    ];

    let renderedFields = 0;
    if (exp) {
      fields.forEach(({ key, label, cls }) => {
        const val = exp[key];
        if (!val || !String(val).trim()) return;
        const row = document.createElement("div");
        row.className = "q-exp-row";
        row.innerHTML = `
          <span class="q-exp-label">${label}</span>
          <div class="q-exp-val ${cls}">${formatMultilineHtml(val)}</div>
        `;
        drawer.appendChild(row);
        renderedFields++;
      });
    }

    if (renderedFields === 0 && !ev.hasEvidence) {
      const emptyP = document.createElement("p");
      emptyP.className = "q-exp-empty";
      emptyP.textContent = "本题暂未附带解析数据。";
      drawer.appendChild(emptyP);
    }

    if (ev.hasEvidence) {
      const evBtn = document.createElement("button");
      evBtn.type = "button";
      evBtn.className = "q-evidence-jump-btn";
      evBtn.textContent = ev.time !== null ? `🎯 跳到定位句 (${formatTime(ev.time)})` : "🎯 跳到定位句";
      evBtn.addEventListener("click", () => jumpToEvidence(q));
      drawer.appendChild(evBtn);
    }

    return drawer;
  }

  function syncRightPanelVisibility(hasQuestionsOverride = null) {
    const hasQuestions = hasQuestionsOverride !== null
      ? Boolean(hasQuestionsOverride)
      : Object.keys(state.questions || {}).length > 0;
    const meta = state.sets.find((s) => s.set_id === state.currentSetId);
    const canAttachQuestions = Boolean(!state.isSwitchingSet && meta && meta.is_custom && meta.ready);

    if (els.outlineSectionTitle) {
      els.outlineSectionTitle.textContent = hasQuestions ? "结构与题号跳转" : "段落目录";
    }
    if (els.toolbarAddQuestionsBtn) {
      els.toolbarAddQuestionsBtn.classList.toggle("hidden", !(canAttachQuestions && !hasQuestions));
    }
    if (els.panelEditQuestionsBtn) {
      els.panelEditQuestionsBtn.classList.toggle("hidden", !(canAttachQuestions && hasQuestions));
    }
    if (!hasQuestions) {
      els.toggleRightBtn.classList.add("hidden");
      els.toggleRightBtn.classList.remove("active");
      els.workspace.classList.add("right-collapsed");
      return;
    }
    els.toggleRightBtn.classList.remove("hidden");
    els.workspace.classList.toggle("right-collapsed", state.userCollapsedRightPanel);
    els.toggleRightBtn.classList.toggle("active", !state.userCollapsedRightPanel);
  }

  function renderQuestionsPanel(resetScroll = false) {
    const container = els.questionsContainer;
    const prevScrollTop = resetScroll ? 0 : container.scrollTop;
    container.innerHTML = "";

    const keys = Object.keys(state.questions || {}).sort((a, b) => Number(a) - Number(b));
    const answerableKeys = keys.filter((k) => {
      const q = state.questions[k];
      return Boolean(q?.answer && q.options?.[q.answer]);
    });
    const hasAnswers = answerableKeys.length > 0;
    if (els.gradeBtn) {
      els.gradeBtn.textContent = state.graded ? "隐藏答案" : "核对答案";
      els.gradeBtn.classList.toggle("hidden", !hasAnswers);
    }
    if (els.resetAnswersBtn) {
      els.resetAnswersBtn.classList.toggle("hidden", keys.length === 0);
    }
    if (!keys.length) {
      els.examProgressTag.textContent = "0 / 0";
      if (els.scoreBanner) els.scoreBanner.classList.add("hidden");
      const setMeta = state.sets.find((s) => s.set_id === state.currentSetId);
      if (setMeta && setMeta.is_custom) {
        container.innerHTML = '<p class="empty-hint">该自定义音频暂无配套题卡，点击上方「+ 上传题目/解析」即可添加。</p>';
      } else {
        container.innerHTML = '<p class="empty-hint">当前曲目暂无配套题目数据</p>';
      }
      return;
    }

    const answeredCount = keys.filter((k) => Boolean(state.answers[k])).length;
    els.examProgressTag.textContent = `${answeredCount} / ${keys.length}`;

    if (els.scoreBanner) {
      if (hasAnswers && state.graded) {
        let correctCount = 0;
        answerableKeys.forEach((k) => {
          if (state.answers[k] && state.answers[k] === state.questions[k].answer) {
            correctCount++;
          }
        });
        const denom = answerableKeys.length || keys.length;
        const pct = Math.round((correctCount / denom) * 100);
        els.scoreBanner.innerHTML = `<span>得分：${correctCount} / ${denom}（${pct}%）</span><span>已答 ${answeredCount} 题</span>`;
        els.scoreBanner.classList.remove("hidden");
      } else {
        els.scoreBanner.classList.add("hidden");
      }
    }

    const frag = document.createDocumentFragment();
    let lastGroup = null;

    keys.forEach((qKey) => {
      const q = state.questions[qKey];
      const grpLabel = [q.section, q.group].filter(Boolean).join(" · ");
      if (grpLabel && grpLabel !== lastGroup) {
        lastGroup = grpLabel;
        const h = document.createElement("div");
        h.className = "q-group-header";
        h.textContent = grpLabel;
        frag.appendChild(h);
      }

      const card = document.createElement("div");
      card.className = "q-card";

      const chosen = state.answers[qKey] || null;
      const correctAns = q.answer && q.options?.[q.answer] ? q.answer : null;
      const ev = resolveEvidenceInfo(q);
      const showExplainBtn = hasExplanationContent(q);
      const isExpanded = showExplainBtn && state.expandedExplanations.has(qKey);

      let resultHtml = "";
      if (hasAnswers && state.graded && correctAns) {
        if (chosen === correctAns) {
          resultHtml = `<span class="q-result-badge ok">✓ 正确</span>`;
          card.classList.add("graded-ok");
        } else {
          resultHtml = `<span class="q-result-badge err">✗ 答案 ${escapeHtml(correctAns)}</span>`;
          card.classList.add("graded-err");
        }
      }

      const top = document.createElement("div");
      top.className = "q-card-top";
      const evChipHtml = ev.hasEvidence
        ? `<button class="q-evidence-chip" type="button" title="直接跳转到定位句${ev.time !== null ? ` (${formatTime(ev.time)})` : ""}">🎯 跳到定位句</button>`
        : "";
      const explainChipHtml = showExplainBtn
        ? `<button class="q-explain-toggle-btn${isExpanded ? " active" : ""}" type="button">${isExpanded ? "收起解析" : "查看解析"}</button>`
        : "";

      top.innerHTML = `
        <div class="q-card-top-left">
          <button class="q-jump-btn" type="button" title="点击跳转到 Q${escapeHtml(qKey)} 读题音频位置">Q${escapeHtml(qKey)}</button>
          ${evChipHtml}
          ${explainChipHtml}
        </div>
        ${resultHtml}
      `;

      top.querySelector(".q-jump-btn").addEventListener("click", () => jumpToQuestion(qKey));
      const evChip = top.querySelector(".q-evidence-chip");
      if (evChip) {
        evChip.addEventListener("click", () => jumpToEvidence(q));
      }
      const explainToggleBtn = top.querySelector(".q-explain-toggle-btn");
      if (explainToggleBtn) {
        explainToggleBtn.addEventListener("click", () => {
          if (state.expandedExplanations.has(qKey)) {
            state.expandedExplanations.delete(qKey);
          } else {
            state.expandedExplanations.add(qKey);
          }
          renderQuestionsPanel(false);
        });
      }
      card.appendChild(top);

      if (q.stem && String(q.stem).trim()) {
        const stemDiv = document.createElement("div");
        stemDiv.className = "q-stem";
        stemDiv.textContent = String(q.stem).trim();
        card.appendChild(stemDiv);
      }

      const optsWrap = document.createElement("div");
      optsWrap.className = "q-options";
      const options = q.options || {};
      const optionLetters = Object.keys(options)
        .filter((k) => options[k] !== null && options[k] !== undefined && String(options[k]).trim() !== "")
        .sort((a, b) => a.localeCompare(b));
      optionLetters.forEach((letter) => {
        const optBtn = document.createElement("button");
        optBtn.type = "button";
        optBtn.className = "opt-btn";

        if (hasAnswers && state.graded && correctAns) {
          if (letter === correctAns) {
            optBtn.classList.add("correct");
          } else if (chosen === letter && chosen !== correctAns) {
            optBtn.classList.add("wrong");
          }
        } else if (chosen === letter) {
          optBtn.classList.add("selected");
        }

        optBtn.innerHTML = `<span class="opt-letter">${escapeHtml(letter)}.</span><span>${escapeHtml(options[letter])}</span>`;
        optBtn.addEventListener("click", () => {
          state.answers[qKey] = letter;
          if (state.currentSetId) {
            safeWriteJSON(STORAGE_KEYS.answersPrefix + state.currentSetId, state.answers);
          }
          renderQuestionsPanel(false);
        });
        optsWrap.appendChild(optBtn);
      });

      card.appendChild(optsWrap);

      if (isExpanded) {
        card.appendChild(buildExplanationDrawer(q));
      }

      frag.appendChild(card);
    });

    container.appendChild(frag);
    container.scrollTop = prevScrollTop;
  }

  // Lazy-fetch acoustic boundaries if missing on a ready track with audio
  async function ensureAudioBoundaries(setId, reqSeq) {
    try {
      const res = await fetch(`/api/boundaries/${encodeURIComponent(setId)}`);
      if (!res.ok) return;
      const bdata = await res.json();
      if (state.selectSeq !== reqSeq || state.currentSetId !== setId) return;

      const byId = new Map();
      const segBounds = Array.isArray(bdata.segments) ? bdata.segments : [];
      segBounds.forEach((b) => {
        if (b && b.id != null) byId.set(Number(b.id), b);
      });
      if (byId.size > 0) {
        state.segments.forEach((seg) => {
          const b = byId.get(Number(seg.id));
          if (b) {
            if (Number.isFinite(Number(b.speech_start))) seg.speech_start = Number(b.speech_start);
            if (Number.isFinite(Number(b.speech_end))) seg.speech_end = Number(b.speech_end);
          }
        });
      }
      if (Array.isArray(bdata.pause_skips)) {
        state.pauseSkips = bdata.pause_skips;
        state.hasAcousticPauseSkips = true;
      }
      state.directionSkipRanges = buildDirectionSkipRanges(state.segments);
    } catch {
      // Optional enhancement; silently ignore on failure
    }
  }

  function resetTrackControls(restoreSavedPos = false) {
    setSentencePause(false);
    els.fillTranslationsBtn.classList.add("hidden");
    state.activeSegIdx = -1;
    state.lastSegIdx = -1;
    state.isSeeking = false;
    state.singleLoop = false;
    state.singleLoopSegIdx = -1;
    els.singleLoopBtn.classList.remove("active");
    clearABLoop(true);
    state.autoFollow = true;
    els.backToCurrentBtn.classList.add("hidden");
    state.lastSkippedKey = null;
    state.lastDirSkipKey = null;
    state.lastPosSaveAt = 0;
    state.pendingRestorePos = Boolean(restoreSavedPos);
    state.positionTouched = false;

    state.starredOnly = false;
    state.starredLoop = false;
    state.lastStarredSegId = null;
    state.searchQuery = "";
    state.revealedIds.clear();
    state.expandedExplanations.clear();
    syncStarredFilterUI();
    syncTranscriptSearchUI();
  }

  // Requirement #1: Load a listening set with instant progress/timer zeroing & zero cross-track leakage
  async function selectSet(setId, options = {}) {
    const { restoreSavedPos = false } = options;
    const meta = state.sets.find((s) => s.set_id === setId);
    if (!meta) return;

    // 1. Save outgoing track's position BEFORE switching state.currentSetId or pausing!
    if (state.currentSetId && state.currentSetId !== setId && state.loadedAudioSetId === state.currentSetId) {
      savePlaybackPosition(state.currentSetId);
    }

    // 2. Lock switching guard & bump sequence token
    const reqSeq = ++state.selectSeq;
    state.isSwitchingSet = true;
    state.loadedAudioSetId = null;

    // 3. Immediately stop playback, clear old audio src, and zero progress bar + timer!
    stopRafLoop();
    cancelScrollAnimation();
    clearAutoFollowReturnTimers();
    els.audio.pause();
    try {
      if (els.audio.readyState > 0) {
        els.audio.currentTime = 0;
      }
    } catch {
      // Ignore if unseekable
    }
    els.audio.removeAttribute("src");
    els.audio.load();
    resetAudioClockAnchor(0);
    resetTimelineUI(meta.duration || 0);
    els.seekSlider.disabled = true;

    // 4. Update active track state & UI immediately
    state.currentSetId = setId;
    localStorage.setItem(STORAGE_KEYS.lastSet, setId);
    els.currentSetBadge.textContent = meta.title;
    syncCurrentProjectBadge();
    state.currentSourceLang = meta.source_lang || "en";
    state.currentTargetLang = meta.target_lang || (meta.has_translation ? "zh" : "");
    renderSetsList();

    resetTrackControls(restoreSavedPos);

    // Load per-set persistence
    state.starredIds = new Set(safeReadJSON(STORAGE_KEYS.starsPrefix + setId, []));
    updateStarredCountUI();
    state.answers = safeReadJSON(STORAGE_KEYS.answersPrefix + setId, {});
    state.graded = localStorage.getItem(STORAGE_KEYS.gradedPrefix + setId) === "1";

    if (!meta.ready || (meta.is_custom && !(Number(meta.question_count || 0) > 0))) {
      syncRightPanelVisibility(false);
    }

    // SRT download link
    if (meta.has_srt) {
      els.srtDownloadLink.href = `/subtitles/${encodeURIComponent(setId)}.srt?download=1`;
      els.srtDownloadLink.classList.remove("disabled");
    } else {
      els.srtDownloadLink.href = "#";
      els.srtDownloadLink.classList.add("disabled");
    }

    // Load data JSON if ready
    state.currentData = null;
    state.segments = [];
    state.pauseSkips = [];
    state.hasAcousticPauseSkips = false;
    state.directionSkipRanges = [];
    state.questions = {};

    if (meta.ready) {
      try {
        const res = await fetch(`/api/data/${encodeURIComponent(setId)}.json`);
        if (state.selectSeq !== reqSeq) return; // Aborted by newer switch
        if (res.ok) {
          const data = await res.json();
          if (state.selectSeq !== reqSeq) return;
          state.currentData = data;
          state.segments = Array.isArray(data.segments) ? data.segments : [];
          state.hasAcousticPauseSkips = Array.isArray(data.pause_skips);
          state.pauseSkips = state.hasAcousticPauseSkips ? data.pause_skips : [];
          state.questions = data.questions && typeof data.questions === "object" ? data.questions : {};
          // Discard obsolete choices from older player versions on first load.
          const validAnswers = filterAnswers(state.answers, state.questions);
          if (Object.keys(validAnswers).length !== Object.keys(state.answers || {}).length) {
            state.answers = validAnswers;
            safeWriteJSON(STORAGE_KEYS.answersPrefix + setId, validAnswers);
            state.graded = false;
            localStorage.removeItem(STORAGE_KEYS.gradedPrefix + setId);
          }
          state.currentSourceLang = data.source_lang || meta.source_lang || "en";
          state.currentTargetLang = data.target_lang !== undefined
            ? (data.target_lang || "")
            : (meta.target_lang || (state.segments.some((s) => s.zh) ? "zh" : ""));
          state.directionSkipRanges = buildDirectionSkipRanges(state.segments);
        }
      } catch (err) {
        console.error("Failed to fetch set data:", err);
      }
    }

    if (state.selectSeq !== reqSeq) return;

    // Bind new audio source
    if (meta.audio_url) {
      els.audio.src = meta.audio_url;
      els.audio.load();
      state.loadedAudioSetId = setId;
      els.seekSlider.disabled = false;
      const savedSpeed = Number(localStorage.getItem(STORAGE_KEYS.speed) || "1");
      setSpeed(savedSpeed);
    } else {
      state.pendingRestorePos = false;
      state.loadedAudioSetId = null;
      els.seekSlider.disabled = true;
      if (meta.ready) {
        showToast("当前曲目未检测到本地音频文件（可浏览原文与解析，或点击「导入音频」导入自己的音频）", 3800);
      }
    }

    state.isSwitchingSet = false;
    resetTimelineUI(state.currentData?.duration || meta.duration || 0);
    updatePlayButtonUI();
    syncLanguageUI();
    renderOutline();
    renderTranscript();
    state.programmaticScrollUntil = performance.now() + 260;
    els.transcriptContainer.scrollTop = 0;
    state.lastProgrammaticScrollTop = els.transcriptContainer.scrollTop;
    syncRightPanelVisibility();
    renderQuestionsPanel(true);

    // If track has audio and segments but no acoustic boundaries yet, request lazily in background
    if (meta.audio_url && state.segments.length > 0 && !Array.isArray(state.currentData?.pause_skips)) {
      ensureAudioBoundaries(setId, reqSeq);
    }
  }

  async function fetchCatalog() {
    const res = await fetch("/api/sets");
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const payload = await res.json();
    state.sets = Array.isArray(payload) ? payload : (payload.sets || []);
    if (Array.isArray(payload.projects)) {
      state.projects = payload.projects;
    } else {
      const hasOfficial = state.sets.some((s) => !s.is_custom);
      state.projects = hasOfficial
        ? [{ id: "proj_cet6", name: "六级真题", track_count: state.sets.filter((s) => !s.is_custom).length }]
        : [];
      state.sets.forEach((s) => {
        if (s.project_id === undefined) {
          s.project_id = s.is_custom ? "" : "proj_cet6";
          s.project_name = s.is_custom ? "" : "六级真题";
        }
      });
    }
    if (
      state.activeProjectFilter !== "all" &&
      state.activeProjectFilter !== "unassigned" &&
      !state.projects.some((p) => p.id === state.activeProjectFilter)
    ) {
      state.activeProjectFilter = "all";
      localStorage.setItem(STORAGE_KEYS.projectFilter, "all");
    }
    renderProjectPickers();
    renderProjectFilterBar();
    renderSetsList();
    syncCurrentProjectBadge();
  }

  async function clearEmptyPlayerState() {
    // A response for the deleted track may still be in flight.
    ++state.selectSeq;
    state.isSwitchingSet = true;
    localStorage.removeItem(STORAGE_KEYS.lastSet);
    state.currentSetId = null;
    state.loadedAudioSetId = null;
    state.currentData = null;
    state.segments = [];
    state.pauseSkips = [];
    state.hasAcousticPauseSkips = false;
    state.directionSkipRanges = [];
    state.questions = {};
    state.currentSourceLang = "en";
    state.currentTargetLang = "";
    state.answers = {};
    state.graded = false;
    state.starredIds.clear();
    resetTrackControls();
    updateStarredCountUI();
    stopRafLoop();
    cancelScrollAnimation();
    clearAutoFollowReturnTimers();
    els.audio.pause();
    els.audio.removeAttribute("src");
    els.audio.load();
    resetAudioClockAnchor(0);
    resetTimelineUI(0);
    els.seekSlider.disabled = true;
    els.currentSetBadge.textContent = "暂无曲目";
    if (els.currentProjectBadge) els.currentProjectBadge.classList.add("hidden");
    els.srtDownloadLink.href = "#";
    els.srtDownloadLink.classList.add("disabled");
    state.isSwitchingSet = false;
    syncLanguageUI();
    updatePlayButtonUI();
    renderOutline();
    renderTranscript();
    syncRightPanelVisibility(false);
    renderQuestionsPanel(true);
  }

  function clearLocalSetStorage(setId) {
    [
      STORAGE_KEYS.starsPrefix + setId,
      STORAGE_KEYS.answersPrefix + setId,
      STORAGE_KEYS.gradedPrefix + setId,
      STORAGE_KEYS.posPrefix + setId,
    ].forEach((k) => {
      try {
        localStorage.removeItem(k);
      } catch {
        // Ignore
      }
    });
  }

  async function deleteSetsBatch(setIds, confirmText) {
    const cleanIds = Array.from(new Set((setIds || []).filter(Boolean)));
    if (!cleanIds.length) return;
    if (!window.confirm(confirmText)) return;

    try {
      const res = await fetch("/api/sets/delete", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ set_ids: cleanIds }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        showToast(data.error || `删除失败 (${res.status})`, 3000);
        return;
      }

      const deleted = Array.isArray(data.deleted) ? data.deleted : [];
      const failed = Array.isArray(data.failed) ? data.failed : [];
      deleted.forEach((id) => {
        clearLocalSetStorage(id);
        state.manageSelectedIds.delete(id);
      });

      const wasActiveDeleted = state.currentSetId && deleted.includes(state.currentSetId);
      if (wasActiveDeleted) {
        // Prevent selectSet from writing the deleted track's position back to localStorage
        state.loadedAudioSetId = null;
      }
      await fetchCatalog();

      if (wasActiveDeleted) {
        const nextSet = state.sets.find((s) => s.ready) || state.sets[0];
        if (nextSet) {
          await selectSet(nextSet.set_id, { restoreSavedPos: false });
        } else {
          await clearEmptyPlayerState();
        }
      }

      if (!els.manageModal.classList.contains("hidden")) {
        renderManageModal();
      }

      if (deleted.length && !failed.length) {
        showToast(`已删除 ${deleted.length} 项音频及字幕（释放 ${formatFileSize(Number(data.freed_bytes || 0))}）`, 3000);
      } else if (failed.length) {
        showToast(`成功删除 ${deleted.length} 项，失败 ${failed.length} 项：${failed[0].error || ""}`, 3500);
      }
    } catch (err) {
      showToast(`删除出错：${String(err)}`, 3000);
    }
  }

  async function deleteCustomSet(item) {
    if (!item || !item.is_custom) return;
    await deleteSetsBatch(
      [item.set_id],
      `确定要删除“${item.title}”及其音频文件和对应字幕吗？（删除后不可恢复）`
    );
  }

  function getFilteredManageSets() {
    return state.sets.filter((s) => {
      if (state.manageProjectFilter === "unassigned") return !s.project_id;
      if (state.manageProjectFilter !== "all") return s.project_id === state.manageProjectFilter;
      return true;
    });
  }

  function getSelectedManageSets(filtered = getFilteredManageSets()) {
    return filtered.filter((s) => state.manageSelectedIds.has(s.set_id));
  }

  function syncManageSelectionSummary(filtered) {
    // A row can leave this filter via its own project badge. Never retain hidden selections.
    const selectedSets = getSelectedManageSets(filtered);
    state.manageSelectedIds = new Set(selectedSets.map((s) => s.set_id));
    const selectedBytes = selectedSets.reduce((acc, s) => acc + Number(s.size_bytes || 0), 0);

    els.manageSelectedSummary.textContent = selectedSets.length
      ? `已选 ${selectedSets.length} 项（约 ${formatFileSize(selectedBytes)}）`
      : "未选择曲目";
    els.manageDeleteSelectedBtn.disabled = selectedSets.length === 0;
    renderManageMovePills();

    if (filtered.length === 0) {
      els.manageSelectAll.checked = false;
      els.manageSelectAll.indeterminate = false;
    } else {
      const checkedCount = selectedSets.length;
      els.manageSelectAll.checked = checkedCount === filtered.length;
      els.manageSelectAll.indeterminate = checkedCount > 0 && checkedCount < filtered.length;
    }
  }

  function renderManageModal() {
    renderManageFilterTabs();
    const filtered = getFilteredManageSets();
    const totalBytes = filtered.reduce((acc, s) => acc + Number(s.size_bytes || 0), 0);
    els.manageSummaryText.textContent = `当前筛选共 ${filtered.length} 项音频 · 音频与字幕共占用 ${formatFileSize(totalBytes)}（移动分类不影响文件；删除将移除音频和配套字幕）`;

    els.manageSetsList.innerHTML = "";
    if (!filtered.length) {
      els.manageSetsList.innerHTML = '<div class="empty-hint" style="padding:28px 12px;">当前筛选下暂无音频曲目</div>';
      syncManageSelectionSummary(filtered);
      return;
    }

    const frag = document.createDocumentFragment();
    filtered.forEach((item) => {
      const row = document.createElement("div");
      row.className = "manage-item";

      const cb = document.createElement("input");
      cb.type = "checkbox";
      cb.className = "manage-item-check";
      cb.checked = state.manageSelectedIds.has(item.set_id);
      cb.setAttribute("aria-label", `选择 ${item.title}`);
      cb.addEventListener("change", () => {
        if (cb.checked) {
          state.manageSelectedIds.add(item.set_id);
        } else {
          state.manageSelectedIds.delete(item.set_id);
        }
        syncManageSelectionSummary(filtered);
      });

      const main = document.createElement("div");
      main.className = "manage-item-main";
      const durText = item.duration ? formatTime(item.duration) : "--:--";
      const qCount = Number(item.question_count || 0);
      const segText = item.ready
        ? (item.is_custom && qCount > 0 ? `${item.segment_count} 句 · ${qCount} 题` : `${item.segment_count} 句`)
        : "未生成字幕";
      const sizeText = formatFileSize(Number(item.size_bytes || 0));
      const badgeCls = item.is_custom ? "manage-badge custom" : "manage-badge";
      const badgeText = item.is_custom ? "自定义" : "六级真题";
      const langText = formatLangPairBadge(item.source_lang || "en", item.target_lang || "", Boolean(item.has_translation ?? item.target_lang));
      const projLabel = item.project_name || "未分类";

      main.innerHTML = `
        <div class="manage-item-top">
          <span class="manage-item-title">${escapeHtml(item.title)}</span>
          <button type="button" class="manage-project-badge" title="点击移动到其他项目">${escapeHtml(projLabel)}</button>
          <span class="manage-badge">${escapeHtml(langText)}</span>
          <span class="${badgeCls}">${badgeText}</span>
        </div>
        <div class="manage-item-meta">
          <span>${escapeHtml(item.set_id)}</span>
          <span>${escapeHtml(segText)} · ${durText}</span>
          <span>占用 ${sizeText}</span>
        </div>
      `;

      const projBtn = main.querySelector(".manage-project-badge");
      projBtn.addEventListener("click", (e) => {
        e.stopPropagation();
        openTrackMoveMenu([item.set_id], item.project_id || "", projBtn, item.title);
      });

      const actionsWrap = document.createElement("div");
      actionsWrap.className = "manage-item-actions";

      if (item.is_custom && item.ready) {
        const qBtn = document.createElement("button");
        qBtn.type = "button";
        qBtn.className = "manage-item-q-btn";
        qBtn.textContent = qCount > 0 ? "更新题目" : "上传题目";
        qBtn.title = qCount > 0 ? `当前已有 ${qCount} 题，点击更新或清空` : "为该音频上传或粘贴配套题目与解析";
        qBtn.addEventListener("click", (e) => {
          e.stopPropagation();
          openQuestionsModal(item.set_id);
        });
        actionsWrap.appendChild(qBtn);
      }

      const delBtn = document.createElement("button");
      delBtn.type = "button";
      delBtn.className = "manage-item-del-btn";
      delBtn.textContent = "删除";
      delBtn.addEventListener("click", () => {
        const extraHint = item.is_custom ? "" : "\n注意：这是六级真题听力，仅删除音频与字幕文件，真题原卷 PDF 不受影响。";
        deleteSetsBatch(
          [item.set_id],
          `确定彻底删除“${item.title}”的音频文件及字幕吗？${extraHint}`
        );
      });
      actionsWrap.appendChild(delBtn);

      row.appendChild(cb);
      row.appendChild(main);
      row.appendChild(actionsWrap);
      frag.appendChild(row);
    });

    els.manageSetsList.appendChild(frag);
    syncManageSelectionSummary(filtered);
  }

  function toggleManageModal(force) {
    const isHidden = els.manageModal.classList.contains("hidden");
    const shouldShow = typeof force === "boolean" ? force : isHidden;
    if (shouldShow) {
      state.manageSelectedIds.clear();
      renderManageModal();
    }
    els.manageModal.classList.toggle("hidden", !shouldShow);
  }

  function formatFileSize(bytes) {
    if (!Number.isFinite(bytes) || bytes <= 0) return "0 B";
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  }

  function getFileExtension(name) {
    const m = String(name || "").toLowerCase().match(/(\.[^.]+)$/);
    return m ? m[1] : "";
  }

  function isSameExplicitLanguage() {
    const src = els.importSourceLang.value || "auto";
    const tgt = els.importTargetLang.value || "zh";
    return src !== "auto" && src === tgt;
  }

  // Import Modal logic (Requirement #3 & #7)
  function updateImportSubmitButton() {
    const skipAutoTranslate = Boolean(state.selectedTranslationFile) || isSameExplicitLanguage();
    const mode = skipAutoTranslate ? "none" : (els.importTranslateMode.value || "none");
    const blockedByLocalModel = !skipAutoTranslate && mode === "local" && !state.localModelCheck.ok;
    els.importSubmitBtn.disabled =
      !state.selectedImportFile ||
      state.isUploadingImport ||
      Boolean(state.activeJobId) ||
      blockedByLocalModel;
  }

  function hasImportQuestionsPayload() {
    if (state.importQuestionsMode === "paste") {
      return Boolean(els.importQuestionsTextarea && els.importQuestionsTextarea.value.trim());
    }
    return Boolean(state.selectedQuestionsFile);
  }

  function setImportQuestionsMode(mode) {
    state.importQuestionsMode = mode === "paste" ? "paste" : "file";
    const isPaste = state.importQuestionsMode === "paste";
    if (els.importQuestionsZone) els.importQuestionsZone.classList.toggle("hidden", isPaste);
    if (els.importQuestionsPasteWrap) els.importQuestionsPasteWrap.classList.toggle("hidden", !isPaste);
    if (els.importQuestionsModeBtn) {
      els.importQuestionsModeBtn.textContent = isPaste ? "改为上传文件" : "直接粘贴文本";
      els.importQuestionsModeBtn.classList.toggle("active", isPaste);
    }
    if (isPaste && els.importQuestionsTextarea) {
      requestAnimationFrame(() => els.importQuestionsTextarea.focus());
    }
    updateImportPipelineHint();
  }

  function setSelectedImportQuestionsFile(file) {
    if (!els.importQuestionsZone || !els.importQuestionsName || !els.importQuestionsClear || !els.importQuestionsInput) {
      return;
    }
    if (!file) {
      state.selectedQuestionsFile = null;
      els.importQuestionsZone.classList.remove("has-file");
      els.importQuestionsName.textContent = "点击或拖入 " + QUESTION_FORMATS;
      els.importQuestionsClear.classList.add("hidden");
      els.importQuestionsInput.value = "";
      updateImportPipelineHint();
      return;
    }

    const ext = getFileExtension(file.name);
    if (!QUESTION_EXTS.has(ext)) {
      setImportError(`题目文件请使用 ${QUESTION_FORMATS}。`);
      return;
    }
    if (file.size <= 0) {
      setImportError("所选题目/解析文件为空（0 字节），请检查文件内容。");
      return;
    }
    if (file.size > MAX_TEXT_BYTES) {
      setImportError("题目/解析文件超过 20 MB 上限，请检查文件是否正确。");
      return;
    }

    state.selectedQuestionsFile = file;
    els.importQuestionsZone.classList.add("has-file");
    els.importQuestionsName.textContent = `${file.name} (${formatFileSize(file.size)})`;
    els.importQuestionsClear.classList.remove("hidden");
    setImportError("");
    updateImportPipelineHint();
  }

  function updateImportPipelineHint() {
    const hasSrc = Boolean(state.selectedTranscriptFile);
    const hasTgt = Boolean(state.selectedTranslationFile);
    const hasQuestions = hasImportQuestionsPayload();
    const sameLang = isSameExplicitLanguage();
    const mode = els.importTranslateMode.value || "none";
    const srcExt = hasSrc ? getFileExtension(state.selectedTranscriptFile.name).toUpperCase().slice(1) : "";
    const tgtExt = hasTgt ? getFileExtension(state.selectedTranslationFile.name).toUpperCase().slice(1) : "";

    let hint = "";
    if (hasSrc && hasTgt) {
      hint = `音频 + 原文 (${srcExt}) + 译文 (${tgtExt})：自动完成音频时间轴对齐与双语匹配，无需调用翻译模型。`;
    } else if (hasSrc) {
      if (srcExt === "SRT" || srcExt === "VTT") {
        hint = `音频 + 字幕 (${srcExt})：解析现有时间轴并按实际语音边界校准（若含双语将自动拆分），缺译文时可按下方选项自动翻译。`;
      } else {
        hint = `音频 + 完整原文 (${srcExt})：识别语音并逐句对齐原文，可按下方选项自动翻译。`;
      }
    } else if (hasTgt) {
      hint = `音频 + 译文 (${tgtExt})：自动识别音频原文与时间轴，并将您提供的译文自动对齐匹配到时间轴。`;
    } else if (sameLang) {
      hint = "原文语种与目标译文语种相同：仅识别原文与时间轴，自动跳过重复翻译。";
    } else if (mode === "none") {
      hint = state.useDefaultTranslation && state.localModelCheck.checked && !state.localModelCheck.ok
        ? "未检测到可用本地模型，将仅生成原文和时间轴。切换为本地翻译可设置模型。"
        : "自动识别语音并生成时间轴，不进行翻译。";
    } else {
      hint = mode === "local" ? "在本机识别语音并生成双语字幕，已有译文会保留。"
        : "在本机识别语音，原文将发送给指定的翻译服务。";
    }
    if (hasQuestions) {
      hint += " 同时将解析配套题目、答案与解析并自动开启右侧「题目面板」。";
    }
    if (els.importPipelineHint) {
      els.importPipelineHint.textContent = hint;
    }
  }

  function applyLocalModelCheckResult(data, preserveInput = false) {
    const ok = Boolean(data && data.ok);
    const resolvedPath = (data && data.path) || "";
    state.localModelCheck = { checked: true, ok, path: resolvedPath };

    if (!preserveInput || !els.importLocalModelPath.value.trim()) {
      if (resolvedPath) els.importLocalModelPath.value = resolvedPath;
    }

    els.importLocalModelStatus.classList.remove("ok", "err", "checking");
    els.importLocalModelStatus.classList.add(ok ? "ok" : "err");
    els.importLocalModelStatus.textContent = ok ? "本地翻译已就绪，无需联网"
      : (data?.message || "未检测到可用翻译模型");
    if (!ok) els.modelSettings.open = true;

    if (ok && resolvedPath) {
      try {
        localStorage.setItem(STORAGE_KEYS.localModelPath, resolvedPath);
      } catch {
        // Ignore
      }
    }

    const candidates = (data && Array.isArray(data.candidates)) ? data.candidates : [];
    els.importModelCandidates.innerHTML = "";
    if (candidates.length > 0) {
      const lbl = document.createElement("span");
      lbl.className = "model-candidates-label";
      lbl.textContent = "已发现模型：";
      els.importModelCandidates.appendChild(lbl);

      candidates.forEach((cand) => {
        const chip = document.createElement("button");
        chip.type = "button";
        chip.className = "model-candidate-chip";
        if (cand.path && resolvedPath && cand.path.toLowerCase() === resolvedPath.toLowerCase()) {
          chip.classList.add("active");
        }
        chip.textContent = `${cand.name} (${Number(cand.size_gb || 0).toFixed(2)} GB)`;
        chip.title = cand.path;
        chip.addEventListener("click", () => {
          els.importLocalModelPath.value = cand.path;
          checkLocalTranslationModel(cand.path);
        });
        els.importModelCandidates.appendChild(chip);
      });
      els.importModelCandidates.classList.remove("hidden");
    } else {
      els.importModelCandidates.classList.add("hidden");
    }

    updateImportSubmitButton();
  }

  async function checkLocalTranslationModel(pathOverride = null) {
    if (state.modelCheckTimer) clearTimeout(state.modelCheckTimer);
    const seq = ++state.modelCheckSeq;
    const queryPath = (pathOverride !== null ? pathOverride : els.importLocalModelPath.value).trim();
    state.localModelCheck = { checked: false, ok: false, path: queryPath };
    els.importLocalModelStatus.classList.remove("ok", "err");
    els.importLocalModelStatus.classList.add("checking");
    els.importLocalModelStatus.textContent = "正在检测本地翻译模型...";
    updateImportSubmitButton();

    try {
      const params = new URLSearchParams();
      if (queryPath) params.set("path", queryPath);
      const res = await fetch(`/api/models/check?${params.toString()}`);
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
      if (seq !== state.modelCheckSeq) return;
      applyLocalModelCheckResult(data, Boolean(queryPath));
      if (!data.ok && state.useDefaultTranslation) {
        els.importTranslateMode.value = "none";
        syncImportModeFields();
      }
    } catch (err) {
      if (seq !== state.modelCheckSeq) return;
      state.localModelCheck = { checked: true, ok: false, path: queryPath };
      els.importLocalModelStatus.classList.remove("ok", "checking");
      els.importLocalModelStatus.classList.add("err");
      els.importLocalModelStatus.textContent = `检测失败：${String(err)}`;
      if (state.useDefaultTranslation) {
        els.importTranslateMode.value = "none";
        syncImportModeFields();
      } else {
        els.modelSettings.open = true;
        updateImportSubmitButton();
      }
    }
  }

  async function browseLocalTranslationModel() {
    const curPath = els.importLocalModelPath.value.trim();
    els.importBrowseModelBtn.disabled = true;
    try {
      const params = new URLSearchParams();
      if (curPath) params.set("initial_dir", curPath);
      const res = await fetch(`/api/models/browse?${params.toString()}`, { method: "POST" });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
      if (data.path) {
        ++state.modelCheckSeq;
        state.useDefaultTranslation = false;
        els.importLocalModelPath.value = data.path;
        if (data.check) {
          applyLocalModelCheckResult(data.check, false);
        } else {
          await checkLocalTranslationModel(data.path);
        }
      }
    } catch (err) {
      showToast(`打开目录选择器失败：${String(err)}`, 3000);
    } finally {
      els.importBrowseModelBtn.disabled = false;
    }
  }

  function syncImportModeFields() {
    const hasProvidedTrans = Boolean(state.selectedTranslationFile);
    const sameLang = isSameExplicitLanguage();
    const skipAutoTranslate = hasProvidedTrans || sameLang;
    const mode = skipAutoTranslate ? "none" : (els.importTranslateMode.value || "none");

    els.importTranslateSection.classList.toggle("hidden", skipAutoTranslate);
    els.importTranslationProvidedNote.classList.toggle("hidden", !skipAutoTranslate);
    if (skipAutoTranslate) {
      els.importTranslationProvidedNote.textContent = hasProvidedTrans
        ? "已选择译文文件，导入时将直接对齐您的译文，无需调用自动翻译模型。"
        : "原文语种与目标翻译语种相同，已自动跳过重复翻译。";
    }
    els.importLocalModelFields.classList.toggle("hidden", skipAutoTranslate || mode !== "local");
    els.importApiFields.classList.toggle("hidden", skipAutoTranslate || mode !== "openai");

    if (!skipAutoTranslate && mode === "local") {
      if (!els.importLocalModelPath.value.trim()) {
        const saved = state.useDefaultTranslation ? "" : (localStorage.getItem(STORAGE_KEYS.localModelPath) || "");
        if (saved) els.importLocalModelPath.value = saved;
      }
      const curPath = els.importLocalModelPath.value.trim();
      if (!state.localModelCheck.checked || state.localModelCheck.path !== curPath) {
        checkLocalTranslationModel(curPath);
      }
    }
    updateImportPipelineHint();
    updateImportSubmitButton();
  }

  function setImportError(msg) {
    if (msg) {
      els.importErrorMsg.textContent = msg;
      els.importErrorMsg.classList.remove("hidden");
    } else {
      els.importErrorMsg.textContent = "";
      els.importErrorMsg.classList.add("hidden");
    }
  }

  function setSelectedImportFile(file) {
    if (!file) return;
    const ext = getFileExtension(file.name);
    if (!AUDIO_EXTS.has(ext)) {
      setImportError(`不支持的音频格式 '${ext || "无后缀"}'，支持 MP3 / M4A / WAV / FLAC / OGG / AAC / MP4 / WEBM / OPUS。`);
      return;
    }
    if (file.size <= 0) {
      setImportError("所选音频文件为空（0 字节），请选择有效的音频文件。");
      return;
    }
    if (file.size > MAX_AUDIO_BYTES) {
      setImportError("音频文件超过 250 MB 上限，请选择更小的音频文件。");
      return;
    }
    state.selectedImportFile = file;
    els.importDropzone.classList.add("has-file");
    els.importFileLabel.textContent = file.name;
    els.importFileSub.textContent = `大小：${formatFileSize(file.size)} · 点击可更换音频`;
    const stem = file.name.replace(/\.[^/.]+$/, "").trim();
    const curTitle = els.importTitleInput.value.trim();
    if (!curTitle || curTitle === state.lastAutoTitle) {
      els.importTitleInput.value = stem || file.name;
    }
    state.lastAutoTitle = stem || file.name;
    setImportError("");
    updateImportSubmitButton();
  }

  function setSelectedSubFile(kind, file) {
    const isTranscript = kind === "transcript";
    const zoneEl = isTranscript ? els.importTranscriptZone : els.importTranslationZone;
    const nameEl = isTranscript ? els.importTranscriptName : els.importTranslationName;
    const clearBtn = isTranscript ? els.importTranscriptClear : els.importTranslationClear;
    const inputEl = isTranscript ? els.importTranscriptInput : els.importTranslationInput;

    if (!file) {
      if (isTranscript) state.selectedTranscriptFile = null;
      else state.selectedTranslationFile = null;
      zoneEl.classList.remove("has-file");
      nameEl.textContent = SUBTITLE_FORMATS;
      clearBtn.classList.add("hidden");
      inputEl.value = "";
      syncImportModeFields();
      return;
    }

    const ext = getFileExtension(file.name);
    if (!SUBTITLE_EXTS.has(ext)) {
      setImportError(`原文和译文请使用 ${SUBTITLE_FORMATS}。`);
      return;
    }
    if (file.size <= 0) {
      setImportError("所选文本/字幕文件为空（0 字节），请检查文件内容。");
      return;
    }
    if (file.size > MAX_TEXT_BYTES) {
      setImportError("文本/字幕文件超过 20 MB 上限，请检查文件是否正确。");
      return;
    }

    if (isTranscript) state.selectedTranscriptFile = file;
    else state.selectedTranslationFile = file;

    zoneEl.classList.add("has-file");
    nameEl.textContent = `${file.name} (${formatFileSize(file.size)})`;
    clearBtn.classList.remove("hidden");
    setImportError("");
    syncImportModeFields();
  }

  function resetImportFileSelections() {
    state.selectedImportFile = null;
    state.lastAutoTitle = "";
    els.importFileInput.value = "";
    els.importDropzone.classList.remove("has-file");
    els.importFileLabel.textContent = "点击或拖拽音频文件到此处（必选）";
    els.importFileSub.textContent = "支持 MP3 / M4A / WAV / FLAC / OGG / AAC / MP4（最大 250 MB）";
    els.importTitleInput.value = "";
    setSelectedSubFile("transcript", null);
    setSelectedSubFile("translation", null);
    if (els.importQuestionsTextarea) els.importQuestionsTextarea.value = "";
    if (els.importQuestionsSample) els.importQuestionsSample.classList.add("hidden");
    if (els.importQuestionsSampleBtn) els.importQuestionsSampleBtn.classList.remove("active");
    setSelectedImportQuestionsFile(null);
    setImportQuestionsMode("file");
  }

  function canFillTranslations() {
    return Boolean(state.currentSetId && state.currentTargetLang &&
      state.currentSourceLang !== state.currentTargetLang &&
      state.sets.some(s => s.set_id === state.currentSetId && s.is_custom));
  }

  function syncFillButton() {
    const btn = els.fillTranslationsBtn;
    const count = state.displayMode === "bilingual" && !state.isSwitchingSet && canFillTranslations()
      ? state.segments.filter(s => String(s.en || "").trim() && !String(s.zh || "").trim()).length : 0;
    btn.classList.toggle("hidden", !count);
    const job = state.fillJobs.get(state.currentSetId);
    btn.disabled = Boolean(job);
    btn.textContent = job ? `补译中 ${job.pct}%` : `本地补译 ${count} 句`;
  }

  async function submitTranslationFill() {
    const id = state.currentSetId;
    if (!canFillTranslations() || state.fillJobs.has(id) || state.isSwitchingSet) return;
    const pending = {pct: 0};
    state.fillJobs.set(id, pending);
    syncFillButton();
    try {
      const res = await fetch(`/api/sets/${encodeURIComponent(id)}/fill-translations`, {method: "POST"});
      const job = await res.json();
      if (!res.ok || !job.job_id || job.set_id !== id || job.kind !== "fill") {
        throw new Error(job.error || "补译任务提交失败，请稍后再试");
      }
      watchTranslationFill(job);
    } catch (err) {
      if (state.fillJobs.get(id) === pending) state.fillJobs.delete(id);
      syncFillButton();
      showToast(String(err.message || err), 5000);
    }
  }

  // Unlike a new import, a fill must never call selectSet, touch the audio clock
  // or replace questions. Only merge translations into the same live transcript.
  async function mergeTranslations(id) {
    if (id !== state.currentSetId) return;
    const seq = state.selectSeq;
    const res = await fetch(`/api/data/${encodeURIComponent(id)}.json`, {cache: "no-store"});
    if (!res.ok) throw new Error("补译已完成，请重新打开曲目查看译文");
    const data = await res.json();
    if (seq !== state.selectSeq || id !== state.currentSetId || data.set_id !== id) return;
    const byId = new Map(data.segments.map(s => [s.id, s]));
    for (const seg of state.segments) {
      const updated = byId.get(seg.id);
      if (updated && updated.en === seg.en && !String(seg.zh || "").trim() && updated.zh) {
        seg.zh = updated.zh;
      }
    }
    const scrollTop = els.transcriptContainer.scrollTop;
    syncLanguageUI();
    renderTranscript();
    if (state.autoFollow && state.activeSegIdx >= 0) scrollToSegmentIndex(state.activeSegIdx, false);
    else els.transcriptContainer.scrollTop = scrollTop;
  }

  function watchTranslationFill(job) {
    const id = job.set_id;
    if (state.fillJobs.get(id)?.id === job.job_id) return;
    const task = {id: job.job_id, pct: 0};
    state.fillJobs.set(id, task);
    syncFillButton();
    async function poll() {
      if (state.fillJobs.get(id) !== task) return;
      let result;
      try {
        const res = await fetch(`/api/jobs/${encodeURIComponent(task.id)}`);
        if (res.status === 404) result = {status: "error", error: "补译任务不存在，请重试"};
        else if (res.ok) result = await res.json();
      } catch { /* Retry a transient connection failure. */ }
      if (state.fillJobs.get(id) !== task) return;
      if (!result || result.status === "queued" || result.status === "running") {
        task.pct = Math.round(Number(result?.progress ?? task.pct));
        if (id === state.currentSetId) syncFillButton();
        setTimeout(poll, 1200);
        return;
      }
      try {
        if (result.status !== "done" || result.set_id !== id || result.kind !== "fill") {
          throw new Error(result.error || "本地补译未完成，请重试");
        }
        await mergeTranslations(id);
        const missing = Number(result.missing_translations || 0);
        const name = id === state.currentSetId ? "" : `《${job.title || id}》`;
        showToast(`${name}已补译 ${result.translated_count || 0} 句` +
          (missing ? `，仍有 ${missing} 句未译出` : ""), 4200);
      } catch (err) {
        showToast(String(err.message || err), 5000);
      } finally {
        if (state.fillJobs.get(id) === task) state.fillJobs.delete(id);
        syncFillButton();
      }
    }
    poll();
  }


  function updateImportJobUI(job) {
    const pct = Math.max(0, Math.min(100, Number(job.progress || 0)));
    const msg = job.message || "正在处理...";
    els.importProgressBox.classList.remove("hidden");
    els.importProgressPct.textContent = `${pct}%`;
    els.importProgressFill.style.width = `${pct}%`;
    els.importProgressMsg.textContent = msg;

    const isRunning = job.status === "queued" || job.status === "running";
    if (isRunning) {
      els.activeJobBanner.classList.remove("hidden");
      els.activeJobTitle.textContent = `导入：${job.title || job.set_id}`;
      els.activeJobPct.textContent = `${pct}%`;
      els.activeJobFill.style.width = `${pct}%`;
      els.activeJobMsg.textContent = msg;
    } else {
      els.activeJobBanner.classList.add("hidden");
    }
  }

  function stopJobPolling() {
    if (state.jobPollTimer !== null) {
      clearTimeout(state.jobPollTimer);
      state.jobPollTimer = null;
    }
  }

  async function pollJobStatus(jobId) {
    try {
      const res = await fetch(`/api/jobs/${encodeURIComponent(jobId)}`);
      if (jobId !== state.activeJobId) return;
      if (res.status === 404) {
        stopJobPolling();
        state.activeJobId = null;
        els.activeJobBanner.classList.add("hidden");
        updateImportSubmitButton();
        setImportError("后台任务记录不存在，请重新提交导入。");
        return;
      }
      if (!res.ok) return;
      const job = await res.json();
      if (jobId !== state.activeJobId) return;
      // Refresh before ending the poll so a transient catalog failure can be retried.
      if (job.status === "done") {
        await fetchCatalog();
        if (jobId !== state.activeJobId) return;
        if (!els.manageModal.classList.contains("hidden")) renderManageModal();
      }
      updateImportJobUI(job);

      if (job.status === "done") {
        stopJobPolling();
        state.activeJobId = null;
        // A dismissed or resumed job only updates the library. Reopening its progress
        // must not opt back into switching away from the user's current exercise.
        const foreground = state.importSelectionSeq === state.selectSeq &&
          !els.importModal.classList.contains("hidden");
        const catalogMeta = state.sets.find((s) => s.set_id === job.set_id);
        const finalQCount = Number(catalogMeta?.question_count ?? job.question_count ?? 0);
        resetImportFileSelections();
        updateImportSubmitButton();
        toggleImportModal(false);
        if (catalogMeta && (foreground || !state.currentSetId)) {
          const projectId = catalogMeta.project_id || "";
          if (state.collapsedProjects.delete(projectId || "__unassigned__")) saveCollapsedProjects();
          const targetFilterKey = projectId || "unassigned";
          if (state.activeProjectFilter !== "all" && state.activeProjectFilter !== targetFilterKey) {
            state.activeProjectFilter = targetFilterKey;
            localStorage.setItem(STORAGE_KEYS.projectFilter, targetFilterKey);
            renderProjectFilterBar();
          }
          if (finalQCount > 0 && state.userCollapsedRightPanel) {
            state.userCollapsedRightPanel = false;
            try {
              localStorage.setItem(STORAGE_KEYS.rightCollapsed, "0");
            } catch {
              // Ignore
            }
          }
          await selectSet(job.set_id, { restoreSavedPos: false });
        }
        const detLang = job.detected_lang || job.source_lang;
        const langInfo = getLangInfo(detLang);
        const langHint = langInfo ? `（${langInfo.name}）` : "";
        const qSuffix = finalQCount > 0 ? `，配套 ${finalQCount} 题` : "";
        const doneMsg = `导入完成${langHint}！已生成 ${job.segment_count || 0} 句同步字幕${qSuffix}`;
        const missing = Number(job.missing_translations || 0);
        const weakAlignment = typeof job.alignment_match_ratio === "number" && job.alignment_match_ratio < .45;
        const notes = (missing ? "。有 " + missing + " 句未译出，可在双语模式补译" : "")
          + (weakAlignment ? "。原文与录音匹配度低，请核对时间轴" : "");
        showToast(doneMsg + notes, notes ? 6500 : 3200);
      } else if (job.status === "error") {
        stopJobPolling();
        state.activeJobId = null;
        updateImportSubmitButton();
        setImportError(job.error || job.message || "生成失败");
        showToast("音频导入失败，请查看详情", 3000);
      }
    } catch {
      // Transient fetch error while server is busy; retry on next tick
    }
  }

  function startJobPolling(jobId) {
    stopJobPolling();
    state.activeJobId = jobId;
    els.importSubmitBtn.disabled = true;
    // Avoid overlapping completion handlers when the server is busy.
    const tick = async () => {
      await pollJobStatus(jobId);
      if (state.activeJobId === jobId) state.jobPollTimer = setTimeout(tick, 1200);
    };
    tick();
  }

  function submitImportJob() {
    if (!state.selectedImportFile || state.isUploadingImport || state.activeJobId) return;
    const file = state.selectedImportFile;
    const title = els.importTitleInput.value.trim() || file.name.replace(/\.[^/.]+$/, "");
    const skipAutoTranslate = Boolean(state.selectedTranslationFile) || isSameExplicitLanguage();
    const translateMode = skipAutoTranslate ? "none" : (els.importTranslateMode.value || "none");
    const sourceLang = els.importSourceLang.value || "auto";
    const targetLang = els.importTargetLang.value || "zh";
    const projectId = state.importProjectId || "";
    const localModelPath = els.importLocalModelPath.value.trim();
    const apiBase = els.importApiBase.value.trim();
    const apiKey = els.importApiKey.value.trim();
    const apiModel = els.importApiModel.value.trim() || "gpt-4o-mini";

    if (translateMode === "local" && !state.localModelCheck.ok) {
      setImportError("未检测到可用的本地翻译模型，请选择有效的模型目录或切换为“仅生成原文与时间轴”。");
      return;
    }
    if (translateMode === "openai" && (!apiBase || !apiKey)) {
      setImportError("使用 OpenAI 兼容 API 时请填写 API Base URL 和 API Key。");
      return;
    }

    try {
      localStorage.setItem(STORAGE_KEYS.importSourceLang, sourceLang);
      localStorage.setItem(STORAGE_KEYS.importTargetLang, targetLang);
      localStorage.setItem(STORAGE_KEYS.importProject, projectId);
    } catch {
      // Ignore
    }

    setImportError("");
    state.importSelectionSeq = state.selectSeq;
    state.isUploadingImport = true;
    els.importSubmitBtn.disabled = true;
    updateImportJobUI({
      status: "running",
      title,
      progress: 1,
      message: "正在上传文件...",
    });

    const formData = new FormData();
    formData.append("audio", file, file.name);
    if (state.selectedTranscriptFile) {
      formData.append("transcript_file", state.selectedTranscriptFile, state.selectedTranscriptFile.name);
    }
    if (state.selectedTranslationFile) {
      formData.append("translation_file", state.selectedTranslationFile, state.selectedTranslationFile.name);
    }
    if (state.importQuestionsMode === "file" && state.selectedQuestionsFile) {
      formData.append("questions_file", state.selectedQuestionsFile, state.selectedQuestionsFile.name);
    } else if (state.importQuestionsMode === "paste" && els.importQuestionsTextarea && els.importQuestionsTextarea.value.trim()) {
      const qBlob = new Blob([els.importQuestionsTextarea.value], { type: "text/plain;charset=utf-8" });
      formData.append("questions_file", qBlob, "pasted_questions.txt");
    }
    formData.append("title", title);
    formData.append("project_id", projectId);
    formData.append("source_lang", sourceLang);
    formData.append("target_lang", targetLang);
    formData.append("translate_mode", translateMode);
    if (translateMode === "local" && localModelPath) {
      formData.append("local_model_path", localModelPath);
    }
    if (translateMode === "openai") {
      formData.append("api_base", apiBase);
      formData.append("api_model", apiModel);
    }

    const xhr = new XMLHttpRequest();
    xhr.open("POST", "/api/import", true);
    if (translateMode === "openai") {
      xhr.setRequestHeader("X-Api-Base", apiBase);
      xhr.setRequestHeader("X-Api-Key", apiKey);
      xhr.setRequestHeader("X-Api-Model", apiModel);
    }

    xhr.upload.onprogress = (evt) => {
      if (evt.lengthComputable && evt.total > 0) {
        const upPct = Math.round((evt.loaded / evt.total) * 100);
        const barPct = Math.max(1, Math.min(5, Math.round((upPct / 100) * 5)));
        updateImportJobUI({
          status: "running",
          title,
          progress: barPct,
          message: `正在上传文件 (${upPct}%)...`,
        });
      }
    };

    xhr.onload = () => {
      state.isUploadingImport = false;
      let resp = {};
      try {
        resp = JSON.parse(xhr.responseText || "{}");
      } catch {
        resp = {};
      }
      if (xhr.status >= 200 && xhr.status < 300 && resp.job_id) {
        updateImportJobUI(resp);
        startJobPolling(resp.job_id);
      } else {
        els.activeJobBanner.classList.add("hidden");
        updateImportSubmitButton();
        setImportError(resp.error || `上传失败 (HTTP ${xhr.status})`);
      }
    };

    xhr.onerror = () => {
      state.isUploadingImport = false;
      els.activeJobBanner.classList.add("hidden");
      updateImportSubmitButton();
      setImportError("上传请求失败，请检查本地播放器服务是否正在运行。");
    };

    xhr.send(formData);
  }

  function toggleImportModal(force, projectIdOverride = null) {
    const isHidden = els.importModal.classList.contains("hidden");
    const shouldShow = typeof force === "boolean" ? force : isHidden;
    if (!shouldShow) {
      state.importSelectionSeq = null;
      if (els.importTranslateMode.value === "openai") {
        els.importTranslateMode.value = localStorage.getItem(STORAGE_KEYS.importTranslation) === "none" ? "none" : "local";
        els.importApiKey.value = "";
      }
    }
    if (shouldShow && !state.activeJobId && !state.isUploadingImport) {
      setImportError("");
      els.importProgressBox.classList.add("hidden");
      if (projectIdOverride !== null) {
        state.importProjectId = projectIdOverride;
      } else if (
        state.activeProjectFilter &&
        state.activeProjectFilter !== "all" &&
        state.activeProjectFilter !== "unassigned" &&
        state.projects.some((p) => p.id === state.activeProjectFilter)
      ) {
        state.importProjectId = state.activeProjectFilter;
      } else if (state.activeProjectFilter === "unassigned") {
        state.importProjectId = "";
      }
      renderImportProjectPills();
      syncImportModeFields();
    }
    els.importModal.classList.toggle("hidden", !shouldShow);
  }

  // Standalone Questions / Explanations Upload & Update Modal
  function setQuestionsModalError(msg) {
    if (!els.questionsModalError) return;
    if (msg) {
      els.questionsModalError.textContent = msg;
      els.questionsModalError.classList.remove("hidden");
    } else {
      els.questionsModalError.textContent = "";
      els.questionsModalError.classList.add("hidden");
    }
  }

  function resetQuestionsClearConfirm() {
    if (state.questionsClearConfirmTimer !== null) {
      clearTimeout(state.questionsClearConfirmTimer);
      state.questionsClearConfirmTimer = null;
    }
    state.questionsClearConfirmArmed = false;
    if (els.questionsClearBtn) {
      els.questionsClearBtn.textContent = "清空现有题目";
    }
  }

  function updateQuestionsSubmitButton() {
    if (!els.questionsSubmitBtn) return;
    const hasFile = state.questionsModalMode === "file" && Boolean(state.questionsModalFile);
    const hasText = state.questionsModalMode === "paste" && Boolean(els.questionsModalTextarea && els.questionsModalTextarea.value.trim());
    els.questionsSubmitBtn.disabled = state.isSavingQuestions || !state.questionsModalSetId || !(hasFile || hasText);
    if (els.questionsClearBtn) {
      els.questionsClearBtn.disabled = state.isSavingQuestions;
    }
  }

  function setQuestionsModalMode(mode) {
    state.questionsModalMode = mode === "paste" ? "paste" : "file";
    const isPaste = state.questionsModalMode === "paste";
    if (els.questionsModeFileBtn) {
      els.questionsModeFileBtn.classList.toggle("active", !isPaste);
      els.questionsModeFileBtn.setAttribute("aria-selected", isPaste ? "false" : "true");
    }
    if (els.questionsModePasteBtn) {
      els.questionsModePasteBtn.classList.toggle("active", isPaste);
      els.questionsModePasteBtn.setAttribute("aria-selected", isPaste ? "true" : "false");
    }
    if (els.questionsModalDropzone) els.questionsModalDropzone.classList.toggle("hidden", isPaste);
    if (els.questionsModalPasteWrap) els.questionsModalPasteWrap.classList.toggle("hidden", !isPaste);
    setQuestionsModalError("");
    updateQuestionsSubmitButton();
    if (isPaste && els.questionsModalTextarea) {
      requestAnimationFrame(() => els.questionsModalTextarea.focus());
    }
  }

  function setQuestionsModalFile(file) {
    if (!els.questionsModalDropzone || !els.questionsModalFileLabel || !els.questionsModalFileClear || !els.questionsModalFileInput) {
      return;
    }
    if (!file) {
      state.questionsModalFile = null;
      els.questionsModalDropzone.classList.remove("has-file");
      els.questionsModalFileLabel.textContent = "点击或拖拽题目/解析文件到此处";
      els.questionsModalFileSub.textContent = "Word（DOCX / DOC）、可复制文字的 PDF、TXT、MD 或 JSON，最多 20 MB";
      els.questionsModalFileClear.classList.add("hidden");
      els.questionsModalFileInput.value = "";
      updateQuestionsSubmitButton();
      return;
    }

    const ext = getFileExtension(file.name);
    if (!QUESTION_EXTS.has(ext)) {
      setQuestionsModalError(`题目文件请使用 ${QUESTION_FORMATS}。`);
      return;
    }
    if (file.size <= 0) {
      setQuestionsModalError("所选文件为空（0 字节），请检查文件内容。");
      return;
    }
    if (file.size > MAX_TEXT_BYTES) {
      setQuestionsModalError("文件超过 20 MB 上限，请检查文件是否正确。");
      return;
    }

    state.questionsModalFile = file;
    els.questionsModalDropzone.classList.add("has-file");
    els.questionsModalFileLabel.textContent = file.name;
    els.questionsModalFileSub.textContent = `大小：${formatFileSize(file.size)} · 点击可更换文件`;
    els.questionsModalFileClear.classList.remove("hidden");
    setQuestionsModalError("");
    updateQuestionsSubmitButton();
  }

  function toggleQuestionsModal(force) {
    if (!els.questionsModal) return;
    const isHidden = els.questionsModal.classList.contains("hidden");
    const shouldShow = typeof force === "boolean" ? force : isHidden;
    if (!shouldShow) {
      if (state.isSavingQuestions) return;
      state.questionsModalSetId = null;
      setQuestionsModalError("");
      resetQuestionsClearConfirm();
    }
    els.questionsModal.classList.toggle("hidden", !shouldShow);
  }

  function openQuestionsModal(setId = state.currentSetId) {
    closeFloatingMenu();
    const targetId = setId || state.currentSetId;
    const meta = state.sets.find((s) => s.set_id === targetId);
    if (!meta) {
      showToast("请先选择一首已就绪的自定义听力曲目");
      return;
    }
    if (!meta.is_custom) {
      showToast("内置六级真题已包含完整官方题目与解析");
      return;
    }
    if (!meta.ready) {
      showToast("请先等待该曲目完成字幕生成，再上传配套题目与解析");
      return;
    }

    state.questionsModalSetId = meta.set_id;
    resetQuestionsClearConfirm();
    setQuestionsModalError("");
    setQuestionsModalFile(null);
    if (els.questionsModalTextarea) els.questionsModalTextarea.value = "";
    if (els.questionsModalSample) els.questionsModalSample.classList.add("hidden");
    if (els.questionsModalSampleBtn) els.questionsModalSampleBtn.classList.remove("active");
    if (els.questionsSubmitBtn) els.questionsSubmitBtn.textContent = "保存并开启题目面板";

    const curCount = meta.set_id === state.currentSetId
      ? Object.keys(state.questions || {}).length
      : Number(meta.question_count || 0);

    if (els.questionsModalTitle) {
      els.questionsModalTitle.textContent = curCount > 0 ? "更新配套题目与解析" : "上传配套题目与解析";
    }
    if (els.questionsModalTrackInfo) {
      els.questionsModalTrackInfo.innerHTML = `
        <span>曲目：<strong>${escapeHtml(meta.title)}</strong></span>
        <span class="muted-tag">${curCount > 0 ? `当前已有 ${curCount} 题（保存将覆盖更新）` : "当前暂无配套题目"}</span>
      `;
    }
    if (els.questionsClearBtn) {
      els.questionsClearBtn.classList.toggle("hidden", curCount === 0);
    }

    setQuestionsModalMode("file");
    els.questionsModal.classList.remove("hidden");
  }

  function filterAnswers(answers, questions, unchanged = null) {
    return Object.fromEntries(Object.entries(answers || {}).filter(([key, choice]) =>
      (!unchanged || unchanged.has(key)) && Boolean(questions[key]?.options?.[choice])
    ));
  }

  function reconcileUpdatedAnswers(setId, data) {
    const storageKey = STORAGE_KEYS.answersPrefix + setId;
    const answers = state.currentSetId === setId ? state.answers : safeReadJSON(storageKey, {});
    const kept = filterAnswers(answers, data.questions, new Set(data.unchanged_question_ids || []));
    safeWriteJSON(storageKey, kept);
    localStorage.removeItem(STORAGE_KEYS.gradedPrefix + setId);
    if (state.currentSetId === setId) {
      state.answers = kept;
      state.graded = false;
    }
  }

  async function refreshCurrentSetQuestionsInPlace(setId, { expandPanel = true } = {}) {
    if (!setId || state.currentSetId !== setId) return;
    const prevScrollTop = els.transcriptContainer ? els.transcriptContainer.scrollTop : 0;
    const res = await fetch(`/api/data/${encodeURIComponent(setId)}.json`);
    if (!res.ok || state.currentSetId !== setId) return;
    const data = await res.json();
    if (state.currentSetId !== setId) return;

    state.currentData = data;
    state.segments = Array.isArray(data.segments) ? data.segments : state.segments;
    state.directionSkipRanges = buildDirectionSkipRanges(state.segments);
    state.questions = data.questions && typeof data.questions === "object" ? data.questions : {};

    state.answers = filterAnswers(safeReadJSON(STORAGE_KEYS.answersPrefix + setId, {}), state.questions);
    state.graded = false;
    state.expandedExplanations.clear();

    const hasQs = Object.keys(state.questions).length > 0;
    if (expandPanel && hasQs) {
      state.userCollapsedRightPanel = false;
      try {
        localStorage.setItem(STORAGE_KEYS.rightCollapsed, "0");
      } catch {
        // Ignore
      }
    }

    renderOutline();
    updateOutlineHighlight(state.activeSegIdx);
    renderTranscript();
    if ((!state.autoFollow || state.activeSegIdx < 0) && els.transcriptContainer) {
      state.programmaticScrollUntil = performance.now() + 260;
      els.transcriptContainer.scrollTop = prevScrollTop;
      state.lastProgrammaticScrollTop = els.transcriptContainer.scrollTop;
    }
    syncRightPanelVisibility();
    renderQuestionsPanel(true);
  }

  async function submitQuestionsModal() {
    const setId = state.questionsModalSetId;
    if (!setId || state.isSavingQuestions) return;

    const isPaste = state.questionsModalMode === "paste";
    const pasteText = els.questionsModalTextarea ? els.questionsModalTextarea.value.trim() : "";
    if (!isPaste && !state.questionsModalFile) {
      setQuestionsModalError("请先选择题目文件。");
      return;
    }
    if (isPaste && !pasteText) {
      setQuestionsModalError("请先粘贴题目、选项、答案或解析内容");
      return;
    }

    setQuestionsModalError("");
    resetQuestionsClearConfirm();
    state.isSavingQuestions = true;
    updateQuestionsSubmitButton();
    if (els.questionsSubmitBtn) els.questionsSubmitBtn.textContent = "解析并保存中...";

    try {
      let res;
      if (isPaste) {
        res = await fetch(`/api/sets/${encodeURIComponent(setId)}/questions`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            content: els.questionsModalTextarea.value,
            filename: "pasted_questions.txt",
          }),
        });
      } else {
        const fd = new FormData();
        fd.append("questions_file", state.questionsModalFile, state.questionsModalFile.name);
        res = await fetch(`/api/sets/${encodeURIComponent(setId)}/questions`, {
          method: "POST",
          body: fd,
        });
      }
      const data = await parseApiJson(res);
      if (!res.ok) {
        setQuestionsModalError(data.error || `保存失败 (HTTP ${res.status})`);
        return;
      }

      reconcileUpdatedAnswers(setId, data);
      state.isSavingQuestions = false;
      toggleQuestionsModal(false);
      await fetchCatalog();
      if (!els.manageModal.classList.contains("hidden")) {
        renderManageModal();
      }
      if (state.currentSetId === setId) {
        await refreshCurrentSetQuestionsInPlace(setId, { expandPanel: true });
      }
      const evCount = Number(data.evidence_count || 0);
      const evNote = evCount > 0 ? `（已自动关联 ${evCount} 处定位句）` : "";
      showToast(`已保存 ${data.question_count || 0} 道题目${evNote}`, 3000);
    } catch (err) {
      setQuestionsModalError(`请求失败：${String(err)}`);
    } finally {
      state.isSavingQuestions = false;
      if (els.questionsSubmitBtn) els.questionsSubmitBtn.textContent = "保存并开启题目面板";
      updateQuestionsSubmitButton();
    }
  }

  async function clearQuestionsFromModal() {
    const setId = state.questionsModalSetId;
    if (!setId || state.isSavingQuestions) return;
    if (!state.questionsClearConfirmArmed) {
      state.questionsClearConfirmArmed = true;
      if (els.questionsClearBtn) els.questionsClearBtn.textContent = "再次点击确认清空";
      state.questionsClearConfirmTimer = setTimeout(() => {
        resetQuestionsClearConfirm();
      }, 3500);
      return;
    }

    resetQuestionsClearConfirm();
    setQuestionsModalError("");
    state.isSavingQuestions = true;
    updateQuestionsSubmitButton();

    try {
      const res = await fetch(`/api/sets/${encodeURIComponent(setId)}/questions`, {
        method: "DELETE",
      });
      const data = await parseApiJson(res);
      if (!res.ok) {
        setQuestionsModalError(data.error || `清空失败 (HTTP ${res.status})`);
        return;
      }

      try {
        localStorage.removeItem(STORAGE_KEYS.answersPrefix + setId);
        localStorage.removeItem(STORAGE_KEYS.gradedPrefix + setId);
      } catch {
        // Ignore
      }
      state.isSavingQuestions = false;
      toggleQuestionsModal(false);
      await fetchCatalog();
      if (!els.manageModal.classList.contains("hidden")) {
        renderManageModal();
      }
      if (state.currentSetId === setId) {
        await refreshCurrentSetQuestionsInPlace(setId, { expandPanel: false });
      }
      showToast("已清空该曲目的配套题目", 2200);
    } catch (err) {
      setQuestionsModalError(`清空失败：${String(err)}`);
    } finally {
      state.isSavingQuestions = false;
      updateQuestionsSubmitButton();
    }
  }

  async function initCatalog() {
    await fetchLanguages();
    try {
      await fetchCatalog();
    } catch (err) {
      els.transcriptContainer.innerHTML = `<div class="empty-state"><p>加载曲库目录失败：${escapeHtml(String(err))}</p></div>`;
      return;
    }

    const savedSetId = localStorage.getItem(STORAGE_KEYS.lastSet);
    const savedValid = state.sets.find((s) => s.set_id === savedSetId);
    const firstReady = state.sets.find((s) => s.ready);
    const initial = (savedValid && (savedValid.ready || !firstReady)) ? savedValid : (firstReady || state.sets[0]);
    if (initial) {
      // On initial app launch only, optionally restore last saved position of the remembered track
      await selectSet(initial.set_id, { restoreSavedPos: Boolean(savedValid && initial.set_id === savedValid.set_id) });
    } else {
      await clearEmptyPlayerState();
    }

    // Resume live progress polling if any background import job is currently running
    try {
      const jobsRes = await fetch("/api/jobs");
      if (jobsRes.ok) {
        const jobsPayload = await jobsRes.json();
        const running = (jobsPayload.jobs || []).filter(j => j.status === "queued" || j.status === "running");
        running.filter(j => j.kind === "fill" && j.job_id && j.set_id).forEach(watchTranslationFill);
        const active = running.find(j => j.kind !== "fill");
        if (active && active.job_id && !state.activeJobId && !state.isUploadingImport) {
          state.importSelectionSeq = null;
          updateImportJobUI(active);
          startJobPolling(active.job_id);
        }
      }
    } catch {
      // Ignore
    }
  }

  function toggleShortcutModal(force) {
    const isHidden = els.shortcutModal.classList.contains("hidden");
    const shouldShow = typeof force === "boolean" ? force : isHidden;
    els.shortcutModal.classList.toggle("hidden", !shouldShow);
  }

  function bindSubfileDropzone(kind, zoneEl, inputEl, clearBtn) {
    zoneEl.addEventListener("click", (e) => {
      if (e.target === clearBtn) return;
      inputEl.click();
    });
    zoneEl.addEventListener("keydown", (e) => {
      if (e.target === clearBtn) return;
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        inputEl.click();
      }
    });
    inputEl.addEventListener("change", () => {
      const file = inputEl.files && inputEl.files[0];
      if (file) setSelectedSubFile(kind, file);
    });
    zoneEl.addEventListener("dragover", (e) => {
      e.preventDefault();
      zoneEl.classList.add("dragover");
    });
    zoneEl.addEventListener("dragleave", () => {
      zoneEl.classList.remove("dragover");
    });
    zoneEl.addEventListener("drop", (e) => {
      e.preventDefault();
      zoneEl.classList.remove("dragover");
      const file = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
      if (file) setSelectedSubFile(kind, file);
    });
    clearBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      setSelectedSubFile(kind, null);
    });
  }

  // Bind UI & Audio events
  function bindEvents() {
    els.toggleLeftBtn.addEventListener("click", () => {
      state.leftCollapsed = !state.leftCollapsed;
      els.workspace.classList.toggle("left-collapsed", state.leftCollapsed);
    });

    els.toggleRightBtn.addEventListener("click", () => {
      if (Object.keys(state.questions || {}).length === 0) return;
      state.userCollapsedRightPanel = !state.userCollapsedRightPanel;
      try {
        localStorage.setItem(STORAGE_KEYS.rightCollapsed, state.userCollapsedRightPanel ? "1" : "0");
      } catch {
        // Ignore
      }
      syncRightPanelVisibility(true);
    });

    els.themeToggleBtn.addEventListener("click", () => {
      const cur = document.documentElement.getAttribute("data-theme") || "light";
      applyTheme(cur === "dark" ? "light" : "dark");
    });

    els.shortcutHelpBtn.addEventListener("click", () => toggleShortcutModal());
    els.closeShortcutModalBtn.addEventListener("click", () => toggleShortcutModal(false));
    els.shortcutModal.addEventListener("click", (e) => {
      if (e.target === els.shortcutModal) toggleShortcutModal(false);
    });

    // Import modal & drag-and-drop events
    els.openImportBtn.addEventListener("click", () => toggleImportModal(true));
    els.openManageBtn.addEventListener("click", () => toggleManageModal(true));
    if (els.newProjectBtn) {
      els.newProjectBtn.addEventListener("click", () => openProjectModal({ mode: "create" }));
    }
    if (els.currentProjectBadge) {
      els.currentProjectBadge.addEventListener("click", (e) => {
        e.stopPropagation();
        const meta = state.sets.find((s) => s.set_id === state.currentSetId);
        if (meta) {
          openTrackMoveMenu([meta.set_id], meta.project_id || "", els.currentProjectBadge, meta.title);
        }
      });
    }
    els.activeJobBanner.addEventListener("click", () => toggleImportModal(true));
    els.closeImportModalBtn.addEventListener("click", () => toggleImportModal(false));
    els.importCancelBtn.addEventListener("click", () => toggleImportModal(false));
    els.importModal.addEventListener("click", (e) => {
      if (e.target === els.importModal) toggleImportModal(false);
    });

    // Project create/rename modal & floating context menu
    if (els.closeProjectModalBtn) {
      els.closeProjectModalBtn.addEventListener("click", () => toggleProjectModal(false));
    }
    if (els.projectCancelBtn) {
      els.projectCancelBtn.addEventListener("click", () => toggleProjectModal(false));
    }
    if (els.projectModal) {
      els.projectModal.addEventListener("click", (e) => {
        if (e.target === els.projectModal) toggleProjectModal(false);
      });
    }
    if (els.projectSubmitBtn) {
      els.projectSubmitBtn.addEventListener("click", submitProjectModal);
    }
    if (els.projectNameInput) {
      els.projectNameInput.addEventListener("keydown", (e) => {
        if (e.key === "Enter") {
          e.preventDefault();
          submitProjectModal();
        }
      });
    }
    document.addEventListener("pointerdown", (e) => {
      if (!els.floatingContextMenu || els.floatingContextMenu.classList.contains("hidden")) return;
      if (els.floatingContextMenu.contains(e.target)) return;
      if (state.floatingMenuAnchorEl && state.floatingMenuAnchorEl.contains(e.target)) return;
      closeFloatingMenu();
    });
    window.addEventListener("resize", closeFloatingMenu);
    els.setsList.addEventListener("scroll", closeFloatingMenu, { passive: true });
    els.manageSetsList.addEventListener("scroll", closeFloatingMenu, { passive: true });

    // Manage library modal events
    els.closeManageModalBtn.addEventListener("click", () => toggleManageModal(false));
    els.manageCloseBtn.addEventListener("click", () => toggleManageModal(false));
    els.manageModal.addEventListener("click", (e) => {
      if (e.target === els.manageModal) toggleManageModal(false);
    });
    els.manageSelectAll.addEventListener("change", () => {
      const filtered = getFilteredManageSets();
      if (els.manageSelectAll.checked) {
        filtered.forEach((s) => state.manageSelectedIds.add(s.set_id));
      } else {
        filtered.forEach((s) => state.manageSelectedIds.delete(s.set_id));
      }
      renderManageModal();
    });
    els.manageDeleteSelectedBtn.addEventListener("click", () => {
      const selected = getSelectedManageSets();
      if (!selected.length) return;
      const ids = selected.map((s) => s.set_id);
      const hasOfficial = selected.some((s) => !s.is_custom);
      const titles = selected.slice(0, 8).map((s) => "• " + (s.title || s.set_id)).join("\n");
      const more = selected.length > 8 ? `\n另有 ${selected.length - 8} 项` : "";
      const extraHint = hasOfficial ? "\n注意：包含六级真题项目，将删除对应音频与字幕，真题原卷 PDF 会保留。" : "";
      deleteSetsBatch(
        ids,
        `确定彻底删除选中的 ${ids.length} 项音频及对应字幕文件吗？\n${titles}${more}${extraHint}`
      );
    });

    els.importDropzone.addEventListener("click", () => els.importFileInput.click());
    els.importDropzone.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        els.importFileInput.click();
      }
    });
    els.importFileInput.addEventListener("change", () => {
      const file = els.importFileInput.files && els.importFileInput.files[0];
      if (file) setSelectedImportFile(file);
    });
    els.importDropzone.addEventListener("dragover", (e) => {
      e.preventDefault();
      els.importDropzone.classList.add("dragover");
    });
    els.importDropzone.addEventListener("dragleave", () => {
      els.importDropzone.classList.remove("dragover");
    });
    els.importDropzone.addEventListener("drop", (e) => {
      e.preventDefault();
      els.importDropzone.classList.remove("dragover");
      const file = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
      if (file) setSelectedImportFile(file);
    });

    bindSubfileDropzone("transcript", els.importTranscriptZone, els.importTranscriptInput, els.importTranscriptClear);
    bindSubfileDropzone("translation", els.importTranslationZone, els.importTranslationInput, els.importTranslationClear);

    const bindQuestionDropzone = (zoneEl, inputEl, clearBtn, onFile) => {
      if (!zoneEl || !inputEl) return;
      zoneEl.addEventListener("click", (e) => {
        if (clearBtn && e.target === clearBtn) return;
        inputEl.click();
      });
      zoneEl.addEventListener("keydown", (e) => {
        if (clearBtn && e.target === clearBtn) return;
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          inputEl.click();
        }
      });
      inputEl.addEventListener("change", () => {
        const file = inputEl.files && inputEl.files[0];
        if (file) onFile(file);
      });
      zoneEl.addEventListener("dragover", (e) => {
        e.preventDefault();
        zoneEl.classList.add("dragover");
      });
      zoneEl.addEventListener("dragleave", () => {
        zoneEl.classList.remove("dragover");
      });
      zoneEl.addEventListener("drop", (e) => {
        e.preventDefault();
        zoneEl.classList.remove("dragover");
        const file = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
        if (file) onFile(file);
      });
      if (clearBtn) {
        clearBtn.addEventListener("click", (e) => {
          e.stopPropagation();
          onFile(null);
        });
      }
    };

    if (els.importQuestionsSample) els.importQuestionsSample.textContent = QUESTIONS_FORMAT_SAMPLE;
    if (els.questionsModalSample) els.questionsModalSample.textContent = QUESTIONS_FORMAT_SAMPLE;

    if (els.importQuestionsModeBtn) {
      els.importQuestionsModeBtn.addEventListener("click", () => {
        setImportQuestionsMode(state.importQuestionsMode === "paste" ? "file" : "paste");
      });
    }
    if (els.importQuestionsSampleBtn && els.importQuestionsSample) {
      els.importQuestionsSampleBtn.addEventListener("click", () => {
        const isHidden = els.importQuestionsSample.classList.contains("hidden");
        els.importQuestionsSample.classList.toggle("hidden", !isHidden);
        els.importQuestionsSampleBtn.classList.toggle("active", isHidden);
      });
    }
    bindQuestionDropzone(
      els.importQuestionsZone,
      els.importQuestionsInput,
      els.importQuestionsClear,
      setSelectedImportQuestionsFile
    );
    if (els.importQuestionsTextarea) {
      els.importQuestionsTextarea.addEventListener("input", updateImportPipelineHint);
    }

    els.importTranslateMode.addEventListener("change", () => {
      state.useDefaultTranslation = false;
      ++state.modelCheckSeq;
      const choice = els.importTranslateMode.value;
      // Never persist an online service as the default for a future import.
      if (choice === "local" || choice === "none") localStorage.setItem(STORAGE_KEYS.importTranslation, choice);
      syncImportModeFields();
    });
    els.importSourceLang.addEventListener("change", syncImportModeFields);
    els.importTargetLang.addEventListener("change", syncImportModeFields);
    els.importCheckModelBtn.addEventListener("click", () => checkLocalTranslationModel());
    els.importBrowseModelBtn.addEventListener("click", browseLocalTranslationModel);
    els.importLocalModelPath.addEventListener("input", () => {
      state.useDefaultTranslation = false;
      ++state.modelCheckSeq;
      state.localModelCheck = {checked: false, ok: false, path: ""};
      updateImportSubmitButton();
      if (state.modelCheckTimer) clearTimeout(state.modelCheckTimer);
      state.modelCheckTimer = setTimeout(() => {
        if (els.importTranslateMode.value === "local") {
          checkLocalTranslationModel();
        }
      }, 450);
    });
    els.importLocalModelPath.addEventListener("change", () => {
      if (els.importTranslateMode.value === "local") {
        checkLocalTranslationModel();
      }
    });
    els.importSubmitBtn.addEventListener("click", submitImportJob);
    populateImportLanguageSelects(true);
    const preferred = localStorage.getItem(STORAGE_KEYS.importTranslation);
    state.useDefaultTranslation = preferred !== "local" && preferred !== "none";
    els.importTranslateMode.value = preferred === "none" ? "none" : "local";
    syncImportModeFields();

    // Transport & sentence navigation
    els.prevSegBtn.addEventListener("click", () => stepSentence(-1));
    els.rewindBtn.addEventListener("click", () => seekRelative(-5));
    els.playPauseBtn.addEventListener("click", togglePlayPause);
    els.forwardBtn.addEventListener("click", () => seekRelative(5));
    els.nextSegBtn.addEventListener("click", () => stepSentence(1));
    els.replaySegBtn.addEventListener("click", replayCurrentSentence);

    els.seekSlider.addEventListener("input", () => {
      if (state.isSwitchingSet || !els.audio.src) {
        resetTimelineUI(state.currentData?.duration || 0);
        return;
      }
      state.isSeeking = true;
      const val = Number(els.seekSlider.value);
      const max = Number(els.seekSlider.max) || 100;
      els.timeCurrent.textContent = formatTime(val);
      updateSeekProgressVisual(val, max);
    });
    els.seekSlider.addEventListener("change", () => {
      if (state.isSwitchingSet || !els.audio.src) {
        state.isSeeking = false;
        resetTimelineUI(state.currentData?.duration || 0);
        return;
      }
      state.isSeeking = false;
      seekTo(Number(els.seekSlider.value), false);
    });

    els.speedPills.forEach((btn) => {
      btn.addEventListener("click", () => setSpeed(Number(btn.dataset.speed)));
    });

    els.singleLoopBtn.addEventListener("click", toggleSingleLoop);
    els.sentencePauseBtn.addEventListener("click", () => {
      if (!state.segments.length || !els.audio.src) return showToast("请先选择有字幕的音频");
      const on = !state.sentencePause;
      if (on) stopOtherLoops();
      setSentencePause(on);
      if (on) showToast("每句播完自动暂停，按空格继续");
    });
    els.fillTranslationsBtn.addEventListener("click", submitTranslationFill);
    els.abSetABtn.addEventListener("click", setLoopPointA);
    els.abSetBBtn.addEventListener("click", setLoopPointB);
    els.abClearBtn.addEventListener("click", () => clearABLoop(false));

    els.skipPauseToggle.addEventListener("change", () => {
      state.skipPause = els.skipPauseToggle.checked;
      localStorage.setItem(STORAGE_KEYS.skipPause, state.skipPause ? "1" : "0");
    });

    // Requirement #2: Hide directions + auto-skip direction audio immediately if currently inside one
    els.hideDirectionsBtn.addEventListener("click", () => {
      state.hideDirections = !state.hideDirections;
      state.sentenceSeekIdx = -1;
      state.pauseBoundary = null;
      localStorage.setItem(STORAGE_KEYS.hideDirections, state.hideDirections ? "1" : "0");
      state.lastDirSkipKey = null;
      if (state.hideDirections) reconcileLoopTargets();
      syncHideDirectionsUI();
      renderOutline();
      renderTranscript();

      if (
        state.hideDirections &&
        els.audio.src &&
        state.directionSkipRanges.length > 0 &&
        !state.singleLoop &&
        !(state.starredOnly && state.starredLoop)
      ) {
        const curT = els.audio.currentTime || 0;
        const dirRange = findActiveDirectionSkipRange(curT);
        if (dirRange) {
          const abBlocks = state.abA !== null && state.abB !== null
            && state.abA <= dirRange.triggerEnd
            && (dirRange.jumpTo === null || state.abB < dirRange.jumpTo);
          if (!abBlocks) {
            if (dirRange.isTrailing || dirRange.jumpTo === null) {
              finishHiddenTail("正文播放完毕（已跳过末尾说明）");
            } else {
              const wasPlaying = !els.audio.paused && !els.audio.ended;
              const nextSeg = dirRange.nextPlayableIdx >= 0 ? state.segments[dirRange.nextPlayableIdx] : null;
              seekTo(dirRange.jumpTo, wasPlaying, nextSeg ? getSegSyncStart(nextSeg) + 0.01 : dirRange.jumpTo);
              state.lastDirSkipKey = dirRange.key;
              if (dirRange.nextPlayableIdx >= 0) {
                scrollToSegmentIndex(dirRange.nextPlayableIdx, false);
              }
              showToast(`已隐藏说明并跳至正文 (${formatTime(dirRange.jumpTo)})`, 1800);
            }
          }
        }
      }
    });

    els.modeBtns.forEach((btn) => {
      btn.addEventListener("click", () => setDisplayMode(btn.dataset.mode));
    });

    els.starredFilterBtn.addEventListener("click", () => {
      state.starredOnly = !state.starredOnly;
      if (!state.starredOnly) {
        state.starredLoop = false;
        state.lastStarredSegId = null;
      }
      syncStarredFilterUI();
      renderTranscript();
      if (!state.starredOnly && !state.autoFollow && !state.autoReturnAt) {
        resumeAutoFollow(false);
      }
    });

    els.starredLoopBtn.addEventListener("click", toggleStarredLoop);

    // Transcript search
    els.transcriptSearchInput.addEventListener("input", () => {
      state.searchQuery = els.transcriptSearchInput.value;
      renderTranscript();
      if (!state.searchQuery.trim() && !state.autoFollow && !state.autoReturnAt) {
        resumeAutoFollow(false);
      }
    });

    els.transcriptSearchClear.addEventListener("click", () => {
      state.searchQuery = "";
      syncTranscriptSearchUI();
      renderTranscript();
      if (!state.autoFollow && !state.autoReturnAt) {
        resumeAutoFollow(false);
      }
      els.transcriptSearchInput.focus();
    });

    els.backToCurrentBtn.addEventListener("click", () => resumeAutoFollow(false));

    // Requirement #5: Detect manual user scroll on transcript pane + 8s inactivity auto-return
    const handleManualTranscriptScroll = () => {
      if (!state.segments.length) return;
      const container = els.transcriptContainer;
      if (container.scrollHeight <= container.clientHeight + 8) return;
      cancelScrollAnimation();
      if (state.autoFollow) {
        state.autoFollow = false;
        els.backToCurrentBtn.classList.remove("hidden");
      }
      scheduleAutoFollowReturn();
    };
    els.transcriptContainer.addEventListener("wheel", handleManualTranscriptScroll, { passive: true });
    els.transcriptContainer.addEventListener("touchmove", handleManualTranscriptScroll, { passive: true });
    els.transcriptContainer.addEventListener("pointerdown", (e) => {
      const container = els.transcriptContainer;
      const rect = container.getBoundingClientRect();
      const onScrollbar = e.clientX >= rect.left + container.clientWidth;
      if (onScrollbar) {
        handleManualTranscriptScroll();
      } else if (!state.autoFollow && !e.target.closest(".seg-card")) {
        scheduleAutoFollowReturn();
      }
    });
    els.transcriptContainer.addEventListener("scroll", () => {
      const curTop = els.transcriptContainer.scrollTop;
      const matchesProgrammatic = state.lastProgrammaticScrollTop >= 0
        && Math.abs(curTop - state.lastProgrammaticScrollTop) <= 3;
      if (performance.now() > state.programmaticScrollUntil && !matchesProgrammatic) {
        handleManualTranscriptScroll();
      }
    }, { passive: true });

    // Exam panel actions
    if (els.gradeBtn) {
      els.gradeBtn.addEventListener("click", () => {
        state.graded = !state.graded;
        if (state.currentSetId) {
          if (state.graded) {
            localStorage.setItem(STORAGE_KEYS.gradedPrefix + state.currentSetId, "1");
          } else {
            localStorage.removeItem(STORAGE_KEYS.gradedPrefix + state.currentSetId);
          }
        }
        renderQuestionsPanel(false);
      });
    }

    const toggleResetConfirmModal = (force) => {
      if (!els.resetConfirmModal) return;
      const isHidden = els.resetConfirmModal.classList.contains("hidden");
      const shouldShow = typeof force === "boolean" ? force : isHidden;
      if (shouldShow) {
        const keys = Object.keys(state.questions || {});
        const answeredCount = keys.filter((k) => Boolean(state.answers[k])).length;
        if (els.resetConfirmMsg) {
          if (answeredCount > 0) {
            els.resetConfirmMsg.textContent = `确定要清空当前曲目已选择的 ${answeredCount} 道题记录吗？重置后不可恢复。`;
          } else if (state.graded) {
            els.resetConfirmMsg.textContent = "确定要隐藏答案核对并重置当前题目面板状态吗？";
          } else {
            els.resetConfirmMsg.textContent = "当前尚未选择任何选项，确定要重置当前题目面板状态吗？";
          }
        }
      }
      els.resetConfirmModal.classList.toggle("hidden", !shouldShow);
      if (shouldShow && els.resetConfirmBtn) {
        requestAnimationFrame(() => els.resetConfirmBtn.focus());
      }
    };

    const confirmResetAnswers = () => {
      state.answers = {};
      state.graded = false;
      state.expandedExplanations.clear();
      if (state.currentSetId) {
        localStorage.removeItem(STORAGE_KEYS.answersPrefix + state.currentSetId);
        localStorage.removeItem(STORAGE_KEYS.gradedPrefix + state.currentSetId);
      }
      toggleResetConfirmModal(false);
      renderQuestionsPanel(false);
      showToast("已重置当前题目记录", 1800);
    };

    els.resetAnswersBtn.addEventListener("click", () => toggleResetConfirmModal(true));
    if (els.closeResetConfirmBtn) {
      els.closeResetConfirmBtn.addEventListener("click", () => toggleResetConfirmModal(false));
    }
    if (els.resetCancelBtn) {
      els.resetCancelBtn.addEventListener("click", () => toggleResetConfirmModal(false));
    }
    if (els.resetConfirmModal) {
      els.resetConfirmModal.addEventListener("click", (e) => {
        if (e.target === els.resetConfirmModal) toggleResetConfirmModal(false);
      });
    }
    if (els.resetConfirmBtn) {
      els.resetConfirmBtn.addEventListener("click", confirmResetAnswers);
    }

    // Accompanying questions / explanations upload & update modal
    if (els.toolbarAddQuestionsBtn) {
      els.toolbarAddQuestionsBtn.addEventListener("click", () => openQuestionsModal(state.currentSetId));
    }
    if (els.panelEditQuestionsBtn) {
      els.panelEditQuestionsBtn.addEventListener("click", () => openQuestionsModal(state.currentSetId));
    }
    if (els.closeQuestionsModalBtn) {
      els.closeQuestionsModalBtn.addEventListener("click", () => toggleQuestionsModal(false));
    }
    if (els.questionsCancelBtn) {
      els.questionsCancelBtn.addEventListener("click", () => toggleQuestionsModal(false));
    }
    if (els.questionsModal) {
      els.questionsModal.addEventListener("click", (e) => {
        if (e.target === els.questionsModal) toggleQuestionsModal(false);
      });
    }
    if (els.questionsModeFileBtn) {
      els.questionsModeFileBtn.addEventListener("click", () => setQuestionsModalMode("file"));
    }
    if (els.questionsModePasteBtn) {
      els.questionsModePasteBtn.addEventListener("click", () => setQuestionsModalMode("paste"));
    }
    if (els.questionsModalSampleBtn && els.questionsModalSample) {
      els.questionsModalSampleBtn.addEventListener("click", () => {
        const isHidden = els.questionsModalSample.classList.contains("hidden");
        els.questionsModalSample.classList.toggle("hidden", !isHidden);
        els.questionsModalSampleBtn.classList.toggle("active", isHidden);
      });
    }
    bindQuestionDropzone(
      els.questionsModalDropzone,
      els.questionsModalFileInput,
      els.questionsModalFileClear,
      setQuestionsModalFile
    );
    if (els.questionsModalTextarea) {
      els.questionsModalTextarea.addEventListener("input", () => {
        setQuestionsModalError("");
        updateQuestionsSubmitButton();
      });
    }
    if (els.questionsSubmitBtn) {
      els.questionsSubmitBtn.addEventListener("click", submitQuestionsModal);
    }
    if (els.questionsClearBtn) {
      els.questionsClearBtn.addEventListener("click", clearQuestionsFromModal);
    }

    // Audio element events
    els.audio.addEventListener("loadedmetadata", () => {
      if (state.isSwitchingSet) return;
      const savedSpeed = Number(localStorage.getItem(STORAGE_KEYS.speed) || "1");
      setSpeed(savedSpeed);
      resetAudioClockAnchor(els.audio.currentTime || 0);

      if (state.pendingRestorePos && state.currentSetId && state.loadedAudioSetId === state.currentSetId) {
        state.pendingRestorePos = false;
        const savedPos = Number(localStorage.getItem(STORAGE_KEYS.posPrefix + state.currentSetId));
        const dur = els.audio.duration;
        if (Number.isFinite(savedPos) && Number.isFinite(dur) && savedPos > 3 && savedPos < dur - 2) {
          els.audio.currentTime = savedPos;
          resetAudioClockAnchor(savedPos);
          syncHighlight(savedPos);
          showToast(`已恢复上次进度 ${formatTime(savedPos)}`);
        }
      } else {
        state.pendingRestorePos = false;
      }
      updateTimelineUI();
      updateABUI();
    });

    els.audio.addEventListener("play", () => {
      resetAudioClockAnchor();
      updatePlayButtonUI();
      startRafLoop();
    });

    els.audio.addEventListener("playing", () => {
      state.positionTouched = true;
    });

    els.audio.addEventListener("pause", () => {
      if (!state.isSwitchingSet) {
        savePlaybackPosition();
      }
      resetAudioClockAnchor();
      updatePlayButtonUI();
      stopRafLoop();
    });

    els.audio.addEventListener("seeking", () => {
      state.pauseBoundary = null;
      state.pausedSentence = -1;
      resetAudioClockAnchor();
    });

    els.audio.addEventListener("seeked", () => {
      resetAudioClockAnchor();
      if (!state.isSwitchingSet) {
        const cur = els.audio.currentTime || 0;
        const playing = !els.audio.paused && !els.audio.ended;
        updateTimelineUI(cur);
        syncHighlight(playing ? cur + SYNC_LEAD_SEC : cur);
      }
    });

    els.audio.addEventListener("waiting", () => resetAudioClockAnchor());
    els.audio.addEventListener("stalled", () => resetAudioClockAnchor());
    els.audio.addEventListener("ratechange", () => resetAudioClockAnchor());

    els.audio.addEventListener("ended", () => {
      state.sentenceSeekIdx = -1;
      state.pauseBoundary = null;
      state.pausedSentence = -1;
      updatePlayButtonUI();
      stopRafLoop();
      // The last cue may end before its 60 ms loop padding can elapse.
      const loopSeg = state.singleLoop && state.segments[state.singleLoopSegIdx];
      if (loopSeg) {
        const start = getSegSyncStart(loopSeg);
        seekTo(start - 0.04, true, start + 0.01);
      } else if (state.starredOnly && state.starredLoop) {
        const starredSegs = playableStarredSegments();
        if (starredSegs.length > 0) {
          state.lastStarredSegId = starredSegs[0].id;
          seekTo(getSegSyncStart(starredSegs[0]), true);
        }
      }
    });

    els.audio.addEventListener("timeupdate", () => {
      if (!state.isSwitchingSet) {
        handlePlaybackTick();
      }
    });

    window.addEventListener("beforeunload", () => {
      savePlaybackPosition();
    });

    // Keyboard shortcuts
    document.addEventListener("keydown", (e) => {
      const target = e.target;
      const tag = (target && target.tagName) ? target.tagName.toUpperCase() : "";

      if (e.key === "Escape") {
        if (els.floatingContextMenu && !els.floatingContextMenu.classList.contains("hidden")) {
          closeFloatingMenu();
          return;
        }
        if (els.projectModal && !els.projectModal.classList.contains("hidden")) {
          toggleProjectModal(false);
          return;
        }
        if (els.resetConfirmModal && !els.resetConfirmModal.classList.contains("hidden")) {
          toggleResetConfirmModal(false);
          return;
        }
        if (els.questionsModal && !els.questionsModal.classList.contains("hidden")) {
          toggleQuestionsModal(false);
          return;
        }
        if (!els.manageModal.classList.contains("hidden")) {
          toggleManageModal(false);
          return;
        }
        if (!els.importModal.classList.contains("hidden")) {
          toggleImportModal(false);
          return;
        }
        if (!els.shortcutModal.classList.contains("hidden")) {
          toggleShortcutModal(false);
          return;
        }
        if (target === els.transcriptSearchInput) {
          if (state.searchQuery) {
            state.searchQuery = "";
            syncTranscriptSearchUI();
            renderTranscript();
          } else {
            els.transcriptSearchInput.blur();
          }
          return;
        }
        if (state.abA !== null || state.abB !== null) {
          clearABLoop(false);
          return;
        }
        if (state.searchQuery) {
          state.searchQuery = "";
          syncTranscriptSearchUI();
          renderTranscript();
        }
        return;
      }

      if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") {
        if (tag !== "INPUT" || target.type !== "range") return;
      }
      if (e.ctrlKey || e.metaKey || e.altKey) return;

      if (e.key === "?" || (e.shiftKey && e.key === "/")) {
        e.preventDefault();
        toggleShortcutModal();
        return;
      }

      if (isAnyModalOpen()) return;

      if (e.key === "/") {
        e.preventDefault();
        els.transcriptSearchInput.focus();
        els.transcriptSearchInput.select();
        return;
      }

      switch (e.key) {
        case " ":
          e.preventDefault();
          togglePlayPause();
          break;
        case "ArrowUp":
        case "k":
        case "K":
          e.preventDefault();
          stepSentence(-1);
          break;
        case "ArrowDown":
        case "j":
        case "J":
          e.preventDefault();
          stepSentence(1);
          break;
        case "e":
        case "E":
          e.preventDefault();
          replayCurrentSentence();
          break;
        case "ArrowLeft":
          e.preventDefault();
          seekRelative(-5);
          break;
        case "ArrowRight":
          e.preventDefault();
          seekRelative(5);
          break;
        case "[":
          e.preventDefault();
          stepSpeed(-1);
          break;
        case "]":
          e.preventDefault();
          stepSpeed(1);
          break;
        case "r":
        case "R":
          e.preventDefault();
          toggleSingleLoop();
          break;
        case "a":
        case "A":
          e.preventDefault();
          setLoopPointA();
          break;
        case "b":
        case "B":
          e.preventDefault();
          setLoopPointB();
          break;
        case "1":
          e.preventDefault();
          setDisplayMode("bilingual");
          break;
        case "2":
          e.preventDefault();
          setDisplayMode("en");
          break;
        case "3":
          e.preventDefault();
          setDisplayMode("zh");
          break;
        case "4":
          e.preventDefault();
          setDisplayMode("blind");
          break;
        default:
          break;
      }
    });
  }

  const CLIENT_ID = "c_" + Date.now().toString(36) + "_" + Math.random().toString(36).slice(2, 8);
  let clientLeaveSent = false;

  function sendClientPing() {
    clientLeaveSent = false;
    fetch(`/api/client/ping?cid=${encodeURIComponent(CLIENT_ID)}`, {
      method: "POST",
      keepalive: true,
    }).catch(() => {});
  }

  function sendClientLeave() {
    if (clientLeaveSent) return;
    clientLeaveSent = true;
    const url = `/api/client/leave?cid=${encodeURIComponent(CLIENT_ID)}`;
    if (navigator.sendBeacon) {
      navigator.sendBeacon(url);
    } else {
      fetch(url, { method: "POST", keepalive: true }).catch(() => {});
    }
  }

  function initClientLifecycle() {
    sendClientPing();
    setInterval(sendClientPing, 2500);
    document.addEventListener("visibilitychange", () => {
      if (document.visibilityState === "visible") sendClientPing();
    });
    window.addEventListener("pageshow", sendClientPing);
    window.addEventListener("pagehide", sendClientLeave);
    window.addEventListener("beforeunload", sendClientLeave);
  }

  function init() {
    initTheme();

    const savedCollapsed = safeReadJSON(STORAGE_KEYS.collapsedProjects, []);
    state.collapsedProjects = new Set(Array.isArray(savedCollapsed) ? savedCollapsed : []);

    const savedSkip = localStorage.getItem(STORAGE_KEYS.skipPause);
    state.skipPause = savedSkip !== "0";
    els.skipPauseToggle.checked = state.skipPause;

    state.hideDirections = localStorage.getItem(STORAGE_KEYS.hideDirections) === "1";
    syncHideDirectionsUI();

    const savedMode = localStorage.getItem(STORAGE_KEYS.mode) || "bilingual";
    setDisplayMode(MODES.includes(savedMode) ? savedMode : "bilingual");

    const savedSpeed = Number(localStorage.getItem(STORAGE_KEYS.speed) || "1");
    setSpeed(SPEEDS.includes(savedSpeed) ? savedSpeed : 1);

    bindEvents();
    syncRightPanelVisibility(false);
    initClientLifecycle();
    initCatalog();
  }

  init();
})();
