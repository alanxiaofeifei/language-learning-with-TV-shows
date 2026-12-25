// Only server-generated nonce and base64url digest enter the markup. Addresses arrive via JSON.
// Security invariants: strict CSP with fresh nonce, zero innerHTML usage, no real emails in markup.
export function inviteesPage(nonce, csrfToken) {
  return `<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>受邀人管理</title>
<style nonce="${nonce}">
  :root { color-scheme: light; --bg: #efe8dc; --surface: #fffaf3; --ink: #171c19; --muted: #5a645e; --line: #ddd4c6; --accent: #b4442c; --accent-deep: #7a2a1a; --green: #2a6a4c; }
  *, *::before, *::after { box-sizing: border-box; }
  body { margin: 0; padding: 24px 16px 64px; background: var(--bg); color: var(--ink); font: 16px/1.6 system-ui, -apple-system, "PingFang SC", "Microsoft YaHei", sans-serif; }
  main { max-width: 44rem; margin: 0 auto; }
  .panel { background: var(--surface); border: 1px solid var(--line); border-radius: 18px; padding: 20px; margin: 16px 0; box-shadow: 0 8px 24px rgba(23,28,25,.05); }
  .topbar { display: flex; align-items: baseline; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
  h1 { margin: 0; font-size: 26px; }
  h2 { margin: 0 0 10px; font-size: 19px; }
  .muted { color: var(--muted); font-size: 14px; margin: 4px 0; }
  a { color: var(--accent); }
  fieldset { margin: 0; padding: 0; border: 0; min-width: 0; }
  .group-box { border: 1px solid var(--line); border-radius: 12px; padding: 10px 14px; margin: 12px 0; }
  .group-box legend { font-size: 14px; font-weight: 600; padding: 0 6px; }
  .form-row { display: flex; gap: 8px; flex-wrap: wrap; margin-top: 6px; align-items: center; }
  label { font-weight: 600; font-size: 14px; }
  .inline-opt { font-weight: 400; display: inline-flex; gap: 6px; align-items: center; margin-right: 12px; margin-bottom: 6px; min-height: 36px; cursor: pointer; }
  .inline-opt input { accent-color: var(--accent); width: 16px; height: 16px; margin: 0; }
  input[type="email"], input[type="url"], textarea {
    font: inherit; padding: 10px 12px; border: 1px solid #8a8275; border-radius: 10px; background: #fff; color: var(--ink); min-height: 44px;
  }
  input[type="email"] { flex: 1 1 240px; }
  input[type="url"], textarea { width: 100%; }
  textarea { resize: vertical; min-height: 120px; }
  button {
    font: inherit; padding: 9px 16px; border-radius: 999px; border: 1px solid var(--line); background: #fff; color: var(--ink); cursor: pointer; min-height: 44px;
  }
  button:hover:not(:disabled) { border-color: var(--accent); }
  button:disabled { opacity: .6; cursor: not-allowed; }
  button.primary { background: var(--accent); color: #fff; border-color: var(--accent); }
  button.primary:hover:not(:disabled) { background: var(--accent-deep); border-color: var(--accent-deep); }
  button.danger { color: var(--accent-deep); border-color: #d9b5ab; }
  button:focus-visible, input:focus-visible, textarea:focus-visible, a:focus-visible { outline: 3px solid #236fb2; outline-offset: 2px; }
  .actions { display: flex; gap: 8px; flex-wrap: wrap; margin-top: 10px; }
  ul { list-style: none; padding: 0; margin: 0; }
  li { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 10px 0; border-bottom: 1px solid var(--line); overflow-wrap: anywhere; }
  li:last-child { border-bottom: 0; }
  .badge { display: inline-block; font-size: 12px; font-weight: 700; padding: 2px 8px; border-radius: 999px; background: #f8e6df; color: var(--accent-deep); margin-left: 8px; }
  .status { min-height: 1.5em; font-size: 14px; color: var(--green); margin: 8px 0 0; }
  .status.is-error { color: var(--accent-deep); }
  dialog.confirm-dialog { width: min(28rem, calc(100% - 24px)); border: 1px solid var(--line); border-radius: 18px; padding: 22px; background: var(--surface); color: var(--ink); box-shadow: 0 20px 50px rgba(23,28,25,.22); }
  dialog.confirm-dialog:modal { overscroll-behavior: contain; }
  dialog.confirm-dialog::backdrop { overflow: hidden; overscroll-behavior: contain; background: rgba(23,28,25,.45); }
  dialog.confirm-dialog h1 { font-size: 20px; margin: 0 0 8px; }
  .dialog-actions { display: flex; gap: 8px; justify-content: flex-end; margin-top: 16px; }
</style>
</head>
<body><main>
  <div class="topbar">
    <h1>受邀人管理</h1>
    <a href="/">← 返回学习网站</a>
  </div>
  <p class="muted">此名单直接读取并更新 Cloudflare Access 策略，仅允许名单内的 Google 账户访问私有内容。</p>

  <section class="panel">
    <fieldset id="controls" disabled>
      <form id="add-form">
        <label for="email">新增受邀人邮箱</label>
        <div class="form-row">
          <input id="email" name="email" type="email" required maxlength="254" autocomplete="email" autocorrect="off" autocapitalize="none" spellcheck="false" enterkeyhint="done" placeholder="输入对方的 Google 账户邮箱">
          <button type="submit" class="primary">添加</button>
        </div>
      </form>
      <h2 id="count" style="margin-top:18px">受邀人名单</h2>
      <ul id="invitees"></ul>
    </fieldset>
    <p id="status" class="status" role="status" aria-live="polite">正在读取名单…</p>
  </section>

  <section class="panel" aria-labelledby="helper-title">
    <h2 id="helper-title">快速上手邀请链接 &amp; 欢迎文案</h2>
    <p class="muted">受邀人打开此链接后，界面、讲解语言与默认语种会自动预设好，无需再单独修改服务器配置（他们也可以在网页右上角随时自行调整）。</p>
    <fieldset class="group-box">
      <legend>选择受邀人常用语言</legend>
      <label class="inline-opt"><input type="radio" name="preset" value="vi" checked> 越南语（Tiếng Việt）</label>
      <label class="inline-opt"><input type="radio" name="preset" value="zh"> 简体中文</label>
      <label class="inline-opt"><input type="radio" name="preset" value="zh-Hant"> 繁體中文（台灣/港澳）</label>
      <label class="inline-opt"><input type="radio" name="preset" value="en"> English / 其他国家</label>
    </fieldset>
    <fieldset class="group-box">
      <legend>首页默认显示语种（不勾选 = 显示全部 7 种）</legend>
      <label class="inline-opt"><input type="checkbox" name="showlang" value="zh" checked> 中文</label>
      <label class="inline-opt"><input type="checkbox" name="showlang" value="en" checked> 英语</label>
      <label class="inline-opt"><input type="checkbox" name="showlang" value="vi"> 越南语</label>
      <label class="inline-opt"><input type="checkbox" name="showlang" value="yue"> 粤语</label>
      <label class="inline-opt"><input type="checkbox" name="showlang" value="ja"> 日语</label>
      <label class="inline-opt"><input type="checkbox" name="showlang" value="fr"> 法语</label>
      <label class="inline-opt"><input type="checkbox" name="showlang" value="es"> 西班牙语</label>
    </fieldset>
    <div style="margin-top:10px">
      <label for="invite-url">专属邀请链接</label>
      <input id="invite-url" type="url" readonly>
    </div>
    <div style="margin-top:10px">
      <label for="invite-msg">可直接复制发送的欢迎文案</label>
      <textarea id="invite-msg" readonly></textarea>
    </div>
    <div class="actions">
      <button id="copy-msg" type="button" class="primary">复制邀请文案</button>
      <button id="copy-url" type="button">仅复制链接</button>
    </div>
    <p id="copy-status" class="status" role="status" aria-live="polite"></p>
  </section>
</main>

<dialog id="confirm-dialog" class="confirm-dialog" aria-labelledby="confirm-title">
  <h1 id="confirm-title">确认操作</h1>
  <p id="confirm-body"></p>
  <form method="dialog" class="dialog-actions">
    <button value="cancel" autofocus>取消</button>
    <button id="confirm-ok" value="ok" class="primary">确认</button>
  </form>
</dialog>

<script nonce="${nonce}">
  const csrfToken = "${csrfToken}";
  const controls = document.querySelector("#controls");
  const input = document.querySelector("#email");
  const statusLine = document.querySelector("#status");
  const list = document.querySelector("#invitees");
  const confirmDialog = document.querySelector("#confirm-dialog");
  const confirmTitle = document.querySelector("#confirm-title");
  const confirmBody = document.querySelector("#confirm-body");
  const confirmOk = document.querySelector("#confirm-ok");
  const inviteUrlInput = document.querySelector("#invite-url");
  const inviteMsgInput = document.querySelector("#invite-msg");
  const copyStatus = document.querySelector("#copy-status");

  const PRESETS = {
    vi: { ui: "vi", explain: "vi", showVi: "1", defaultLangs: ["zh", "en"] },
    zh: { ui: "zh", explain: "zh", showVi: "", defaultLangs: [] },
    "zh-Hant": { ui: "zh-Hant", explain: "zh", showVi: "", defaultLangs: [] },
    en: { ui: "en", explain: "en", showVi: "", defaultLangs: [] },
  };

  function askConfirm(title, body, okLabel, isDanger) {
    confirmTitle.textContent = title;
    confirmBody.textContent = body;
    confirmOk.textContent = okLabel;
    confirmOk.className = isDanger ? "danger" : "primary";
    return new Promise((resolve) => {
      const onClose = () => {
        confirmDialog.removeEventListener("close", onClose);
        const accepted = confirmDialog.returnValue === "ok";
        confirmDialog.returnValue = "";
        resolve(accepted);
      };
      confirmDialog.addEventListener("close", onClose);
      confirmDialog.showModal();
    });
  }

  function showList(data) {
    list.replaceChildren();
    document.querySelector("#count").textContent = "受邀人名单（" + data.count + " / 50）";
    for (const person of data.invitees) {
      const row = document.createElement("li");
      const label = document.createElement("span");
      label.textContent = person.email;
      if (person.isAdmin) {
        const badge = document.createElement("span");
        badge.className = "badge";
        badge.textContent = "你（管理员）";
        label.append(badge);
      }
      row.append(label);
      if (!person.isAdmin) {
        const button = document.createElement("button");
        button.type = "button";
        button.className = "danger";
        button.textContent = "删除";
        button.setAttribute("aria-label", "删除 " + person.email);
        button.addEventListener("click", async () => {
          const ok = await askConfirm(
            "确认删除受邀人？",
            "将从名单中移除 " + person.email + "，移除后该 Google 账户无法再访问私有学习内容。",
            "确认删除",
            true
          );
          if (ok) update("remove", { email: person.email, confirm: person.email });
        });
        row.append(button);
      }
      list.append(row);
    }
  }

  async function update(action, body) {
    controls.disabled = true;
    statusLine.classList.remove("is-error");
    statusLine.textContent = body ? "正在保存…" : "正在读取名单…";
    const options = { cache: "no-store", redirect: "error" };
    if (body) {
      options.method = "POST";
      options.headers = { "Content-Type": "application/json", "X-CSRF-Token": csrfToken };
      options.body = JSON.stringify(body);
    }
    try {
      const res = await fetch("/admin/invitees/" + action, options);
      const data = await res.json();
      if (!res.ok) {
        statusLine.classList.add("is-error");
        statusLine.textContent = data.message || "无法确认 Cloudflare 名单，请刷新页面后核对。";
        return;
      }
      showList(data);
      if (action === "add") {
        input.value = "";
        statusLine.textContent = "已添加 " + body.email + "。可在下方复制对应语言的邀请文案发给对方。";
      } else if (action === "remove") {
        statusLine.textContent = "已删除 " + body.email;
      } else {
        statusLine.textContent = "";
      }
    } catch {
      statusLine.classList.add("is-error");
      statusLine.textContent = "请求未完成，请刷新页面并核对名单。";
    } finally {
      controls.disabled = false;
    }
  }

  function currentPresetKey() {
    return document.querySelector('input[name="preset"]:checked')?.value || "vi";
  }

  function buildWelcome(key, url) {
    if (key === "vi") {
      return "Chào bạn! Mình đã mở quyền truy cập trang học ngoại ngữ qua phim cho Google account của bạn:\\n"
        + url + "\\n\\n"
        + "1. Bấm “Đăng nhập bằng Google” bằng đúng tài khoản đã cấp quyền.\\n"
        + "2. Giao diện và giải thích tiếng Việt sẽ tự bật (có thể đổi ở menu góc trên bên phải).\\n"
        + "3. Lưu ý: tiến độ học chỉ lưu trên trình duyệt hiện tại. Khi đổi thiết bị, hãy dùng nút “Xuất / nhập tiến độ” để sao lưu nhé.";
    }
    if (key === "zh-Hant") {
      return "你好！我已為你的 Google 帳戶開通「看劇學語言」網站權限：\\n"
        + url + "\\n\\n"
        + "1. 打開連結後，用已開通的 Google 帳戶登入即可看到全部台詞、字幕與原聲片段。\\n"
        + "2. 介面已預設為繁體中文，隨時可在右上角選單調整語言。\\n"
        + "3. 提醒：學習進度僅保存在目前瀏覽器，換裝置前記得用「進度備份 / 匯入匯出」保存紀錄。";
    }
    if (key === "en") {
      return "Hi! I've granted your Google account access to the TV-show language learning site:\\n"
        + url + "\\n\\n"
        + "1. Sign in with your authorized Google account to unlock transcripts, subtitles, and audio clips.\\n"
        + "2. The interface is set to English (you can switch languages anytime from the top-right menu).\\n"
        + "3. Note: study progress is stored locally in your browser. Use 'Export / Import' to transfer progress when switching devices.";
    }
    return "你好！我已为你的 Google 账户开通「看剧学语言」网站权限：\\n"
      + url + "\\n\\n"
      + "1. 打开链接后，点击「用 Google 登录」，使用已开通的 Google 账户即可查看台词、字幕和原声片段。\\n"
      + "2. 右上角菜单可随时切换界面语言、讲解语言和翻译显示。\\n"
      + "3. 提醒：学习进度仅保存在当前浏览器，换设备前请点「备份 / 导入导出」保存记录。";
  }

  function renderInviteHelper() {
    const key = currentPresetKey();
    const p = PRESETS[key] || PRESETS.vi;
    const params = new URLSearchParams();
    params.set("ui", p.ui);
    params.set("explain", p.explain);
    if (p.showVi) params.set("showVi", p.showVi);
    const chosen = [...document.querySelectorAll('input[name="showlang"]:checked')].map((el) => el.value);
    if (chosen.length > 0 && chosen.length < 7) params.set("langs", chosen.join(","));
    const url = location.origin + "/?" + params.toString();
    inviteUrlInput.value = url;
    inviteMsgInput.value = buildWelcome(key, url);
  }

  function applyPresetLangs(key) {
    const defaults = new Set((PRESETS[key] || PRESETS.vi).defaultLangs);
    for (const box of document.querySelectorAll('input[name="showlang"]')) {
      box.checked = defaults.has(box.value);
    }
    renderInviteHelper();
  }

  async function copyText(text, okLabel) {
    copyStatus.classList.remove("is-error");
    try {
      await navigator.clipboard.writeText(text);
      copyStatus.textContent = okLabel;
    } catch {
      copyStatus.classList.add("is-error");
      copyStatus.textContent = "自动复制失败，请手动选中文本框复制。";
    }
  }

  for (const r of document.querySelectorAll('input[name="preset"]')) {
    r.addEventListener("change", () => applyPresetLangs(r.value));
  }
  for (const c of document.querySelectorAll('input[name="showlang"]')) {
    c.addEventListener("change", renderInviteHelper);
  }
  document.querySelector("#copy-msg").addEventListener("click", () => copyText(inviteMsgInput.value, "已复制欢迎文案。"));
  document.querySelector("#copy-url").addEventListener("click", () => copyText(inviteUrlInput.value, "已复制邀请链接。"));

  document.querySelector("#add-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const email = input.value.trim().toLowerCase();
    const ok = await askConfirm(
      "确认添加受邀人？",
      "将允许 " + email + " 使用 Google 账户登录并访问私有学习内容。",
      "确认添加",
      false
    );
    if (ok) update("add", { email });
  });

  renderInviteHelper();
  update("list");
</script></body></html>`;
}
