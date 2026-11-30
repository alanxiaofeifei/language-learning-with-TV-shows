// Only server-generated nonce and base64url digest enter the markup. Addresses arrive via JSON.
export function inviteesPage(nonce, csrfToken) {
  return `<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>受邀人管理</title>
<style nonce="${nonce}">
  body { max-width: 36rem; margin: 3rem auto; padding: 0 1rem; font: 1rem/1.6 system-ui, sans-serif; }
  fieldset { margin: 0; padding: 0; border: 0; min-width: 0; }
  input, button { font: inherit; padding: .25rem .5rem; }
  label { display: block; }
  ul { list-style: none; padding: 0; }
  li { display: flex; align-items: center; justify-content: space-between; gap: 1rem; padding: .6rem 0; border-bottom: 1px solid #ccc; overflow-wrap: anywhere; }
</style>
</head>
<body><main>
<h1>受邀人管理</h1>
<fieldset id="controls" disabled>
<form id="add-form">
<label for="email">新增受邀人邮箱</label>
<input id="email" type="email" required maxlength="254" autocomplete="off">
<button type="submit">添加</button>
</form>
<h2 id="count">受邀人名单</h2>
<ul id="invitees"></ul>
</fieldset>
<p id="status" role="status">正在读取名单…</p>
</main>
<script nonce="${nonce}">
  const csrfToken = "${csrfToken}";
  const controls = document.querySelector("#controls");
  const input = document.querySelector("#email");
  const statusLine = document.querySelector("#status");
  const list = document.querySelector("#invitees");

  function showList(data) {
    list.replaceChildren();
    document.querySelector("#count").textContent = "受邀人名单（" + data.count + "）";
    for (const person of data.invitees) {
      const row = document.createElement("li");
      const label = document.createElement("span");
      label.textContent = person.email + (person.isAdmin ? "　你（管理员）" : "");
      row.append(label);
      if (!person.isAdmin) {
        const button = document.createElement("button");
        button.type = "button";
        button.textContent = "删除";
        button.setAttribute("aria-label", "删除 " + person.email);
        button.addEventListener("click", () => {
          if (window.confirm("确认删除 " + person.email + "？")) {
            update("remove", { email: person.email, confirm: person.email });
          }
        });
        row.append(button);
      }
      list.append(row);
    }
  }

  async function update(action, body) {
    controls.disabled = true;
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
        statusLine.textContent = data.message || "无法确认 Cloudflare 名单，请刷新页面后核对。";
        return;
      }
      showList(data);
      if (action === "add") input.value = "";
      statusLine.textContent = action === "list" ? "" : (action === "add" ? "已添加 " : "已删除 ") + body.email;
    } catch {
      statusLine.textContent = "请求未完成，请刷新页面并核对名单。";
    } finally {
      controls.disabled = false;
    }
  }

  document.querySelector("#add-form").addEventListener("submit", (event) => {
    event.preventDefault();
    const email = input.value.trim().toLowerCase();
    if (window.confirm("确认添加 " + email + "？")) update("add", { email });
  });
  update("list");
</script></body></html>`;
}
