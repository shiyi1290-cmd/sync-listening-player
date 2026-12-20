/* The WebView only loads packaged resources. Each file token is issued by Android's system picker. */
(() => {
  "use strict";
  let sequence = 0;
  const pending = new Map();
  const selections = new WeakMap();
  const byId = id => document.getElementById(id);
  document.addEventListener("change", event => {
    const el = event.target;
    if (el.type === "file" && el.files.length) selections.set(el.files[0], Device.selection());
  }, true);
  window.deviceReply = (id, status, raw) => {
    const resolve = pending.get(id);
    if (!resolve) return;
    pending.delete(id);
    resolve(new Response(raw, {status, headers:{"Content-Type":"application/json"}}));
  };
  function request(path, method, body) {
    return new Promise((resolve, reject) => {
      const id = ++sequence;
      pending.set(id, resolve);
      try { Device.request(id, method, path.split("?")[0], JSON.stringify(body)); }
      catch (err) { pending.delete(id); reject(err); }
    });
  }
  function picked(file) {
    const token = selections.get(file);
    if (!file || !token) throw Error("请重新选择文件。");
    return {name:file.name, token};
  }
  window.deviceFetch = async (path, options = {}) => {
    if (path.startsWith("/api/data/")) return fetch(path, options);
    if (path.startsWith("/api/client/")) return new Response("{}");
    const body = options.body instanceof FormData
      ? {questions_file:picked(options.body.get("questions_file"))}
      : JSON.parse(options.body || "{}");
    return request(path, options.method || "GET", body);
  };
  window.deviceImport = async (form, key, paste) => {
    const data = {};
    for (const [field, value] of form) {
      if (typeof value === "string") data[field] = value;
      else if (field === "questions_file" && paste) data.questions = await value.text();
      else data[field] = picked(value);
    }
    if (data.translate_mode === "openai") data.api_key = key;
    return request("/api/import", "POST", data);
  };
  byId("model-settings").hidden = true;
  byId("srt-download-link").addEventListener("click", e => {
    e.preventDefault();
    const link = e.currentTarget;
    if (link.classList.contains("disabled")) return;
    const id = new URL(link.href).pathname.split("/").pop().replace(/\.srt$/, "");
    Device.exportSrt(id);
  });
  function localChoice() {
    const src = byId("import-source-lang").value, dst = byId("import-target-lang").value;
    const select = byId("import-translate-mode");
    const option = select.querySelector('[value="local"]');
    const enZh = ["en","auto"].includes(src) && dst === "zh";
    option.disabled = !enZh;
    option.textContent = enZh ? "离线英译中 · 生成双语字幕" : "离线翻译仅支持英语 → 中文";
    if (!enZh && select.value === "local") select.value = "none";
    else if (enZh && select.value === "none" && localStorage.getItem("cet6_player_import_translation") !== "none")
      select.value = "local";
  }
  for (const id of ["import-source-lang", "import-target-lang"]) byId(id).addEventListener("change",localChoice,true);
  window.addEventListener("DOMContentLoaded", () => {
    localChoice();
    byId("import-source-lang").dispatchEvent(new Event("change"));
  });

  // An older imported track may contain both user-supplied and automatic translations.
  // Show the proposed change before writing this one sentence, never a whole-track rewrite.
  window.attachReview = (card, track, index, seg, onSaved) => {
    const button = document.createElement("button");
    button.className = "review-segment";
    button.type = "button";
    button.textContent = "校译";
    button.setAttribute("aria-label","校对本句译文");
    card.querySelector(".seg-meta-right").prepend(button);
    button.addEventListener("click", event => {
      event.stopPropagation();
      if (byId("phone-review")) return;
      const box = document.createElement("div");
      box.className = "modal-backdrop";
      box.id = "phone-review";
      box.setAttribute("role","dialog");
      box.setAttribute("aria-modal","true");
      box.setAttribute("aria-label","校对本句译文");
      box.innerHTML = '<div class="modal-card"><div class="modal-header"><h3>校对本句译文</h3>' +
        '<button class="icon-btn dismiss" aria-label="取消" type="button">×</button></div>' +
        '<p class="seg-en"></p><p class="seg-zh"></p>' +
        '<textarea aria-label="新译文" class="questions-textarea" rows="3" maxlength="4096"></textarea>' +
        '<div class="review-note" role="status">可直接修改，或点“离线重译”预览。保存后只更新这一句。</div>' +
        '<div class="review-buttons"><button class="ghost-sm-btn retry" type="button">离线重译</button>' +
        '<button class="primary-sm-btn save" type="button" disabled>保存译文</button></div></div>';
      const find = sel => box.querySelector(sel);
      const text = find("textarea"), save = find(".save"), retry = find(".retry"), note = find(".review-note");
      const original = seg.zh || "";
      find(".seg-en").textContent = seg.en;
      find(".seg-zh").textContent = original ? ("原译：" + original) : "原译：（暂无译文）";
      text.value = original;
      const update = () => { const v = text.value.trim(); save.disabled = !v || v === original; };
      const close = () => box.remove();
      find(".dismiss").onclick = close;
      box.addEventListener("click", e => { if (e.target === box) close(); });
      text.oninput = update;
      async function submit(commit) {
        const input = { index, en:seg.en, previous:original };
        if (commit) input.replacement = text.value.trim();
        retry.disabled = save.disabled = text.disabled = true;
        note.textContent = commit ? "正在保存…" : "手机正在重译…";
        try {
          const response = await request("/api/review/" + track, "POST", input);
          const data = await response.json();
          if (!response.ok) throw Error(data.error || "操作失败，请重试。");
          if (commit) {
            onSaved(input.replacement, !box.isConnected);
            if (box.isConnected) close();
            return;
          }
          if (!box.isConnected) return;
          if (!data.translation) throw Error("没有生成译文，请手动修改。");
          text.value = data.translation;
          note.textContent = text.value === original ? "新旧译文相同，可手动修改。" : "请核对新译文，满意后再保存。";
        } catch (error) {
          if (!box.isConnected) return;
          note.textContent = error.message;
        } finally {
          if (!box.isConnected) return;
          text.disabled = retry.disabled = false;
          update();
        }
      }
      retry.onclick = () => submit(false);
      save.onclick = () => submit(true);
      document.body.append(box);
    });
  };

})();
