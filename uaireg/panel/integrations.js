import { formats, requestFor, snippet } from "./snippets.js";

let tab = "appsTab",
  chosen = "",
  language = "cURL",
  operation = "models";
const tabs = ["appsTab", "restTab", "compatTab", "kitsTab", "statsTab"];
export async function renderIntegrations({
  main,
  $,
  api,
  on,
  modal,
  actions,
  notify,
  esc,
  t,
  btn,
  tile,
  lang,
  rows,
  groups,
  connections,
  dialog,
  download,
  activate,
  boot,
}) {
  const slot = document.createElement("section");
  slot.id = "integrationHub";
  main.replaceChildren(slot);
  let apps = await api("integrations");
  if (!slot.isConnected) return;
  const select = (id, title, html) =>
    `<label>${t(title)}<select id="${id}">${html}</select></label>`;
  const opt = (val, label, sel) =>
    `<option value="${esc(val)}" ${val === sel ? "selected" : ""}>${esc(label)}</option>`;
  const input = (id, label, val = "", more = "") =>
    `<label>${t(label)}<input autocomplete="off" required id="${id}" value="${esc(val)}" ${more}></label>`;
  const num = (id, k, val, max, min = 1, step = 1) =>
    input(
      id,
      k,
      val,
      `type="number" dir="ltr" min="${min}" step="${step}" max="${max}"`,
    );
  const check = (id, label, yes, extra = "") =>
    `<label class="hub-check"><input type="checkbox" ${yes ? "checked" : ""} id="${id}" ${extra}><span>${esc(label)}</span></label>`;
  const line = (k, v) =>
    `<div><small>${t(k)}</small><strong dir="auto">${esc(v)}</strong></div>`;
  const date = (d) => (d ? new Date(d).toLocaleDateString(lang) : "—");
  const metric = (k, n, ic, c) =>
    `<div class="stat">${tile(ic, c)}${line(k, n)}</div>`;
  const primary = (id, k, ic = "") => btn(id, k, ic, "primary");
  const picked = () => apps.find((a) => a.id === chosen);
  const picker = () =>
    select(
      "hubApp",
      "chooseApp",
      apps.length
        ? apps.map((a) => opt(a.id, a.name + " · " + a.id, chosen)).join("")
        : opt("", "portal", ""),
    );
  const money = (v) => Number(Number(v).toFixed(9)).toString();
  const copy = async (value) => {
    try {
      await navigator.clipboard.writeText(value);
      notify("copiedIt");
    } catch {
      notify("copyHint", true);
    }
  };
  const submit = (fn) => async () => {
    const submitter = $("modal").querySelector(".primary");
    if (submitter.disabled) return;
    submitter.disabled = true;
    try {
      await fn();
    } finally {
      submitter.disabled = false;
    }
  };
  async function refresh() {
    apps = await api("integrations");
    if (slot.isConnected) draw();
  }
  function draw() {
    if (!picked()) chosen = apps[0]?.id || "";
    slot.innerHTML = `<div class="heading"><div><h1>${t("integrations")}</h1><p>${t("hubIntro")}</p></div>
    <div class="actions">${btn("hubRefresh", "refresh", "refresh")}${primary("hubNew", "newApp", "add")}</div></div>
    ${boot.simulation ? `<p class="hub-tip">${t("simApp")}</p>` : ""}
    <div class="hub-tabs">${tabs.map((k) => `<button type="button" id="${k}" aria-pressed="${k === tab}">${t(k)}</button>`).join("")}</div>
    <section id="hubBody"></section>`;
    on("hubNew", () => editor());
    on("hubRefresh", refresh);
    for (const k of tabs)
      on(k, () => {
        tab = k;
        draw();
      });
    if (tab === "appsTab") applications();
    else if (tab === "kitsTab") kits().catch((e) => notify(e.message, true));
    else if (tab === "statsTab") stats();
    else connect(tab === "compatTab");
  }
  function applications() {
    const sum = (f) => apps.reduce((n, a) => n + f(a), 0);
    $("hubBody").innerHTML = `<div class="stats">
    ${metric("liveApps", apps.filter((a) => a.enabled).length, "workspace", "")}
    ${metric(
      "keyCount",
      sum((a) => a.keys.filter((k) => k.active).length),
      "key",
      "purple",
    )}
    ${metric(
      "callsDay",
      sum((a) => a.stats.today.requests),
      "active",
      "green",
    )}
    ${metric("reservedDay", "$" + money(sum((a) => Number(a.stats.today.usd))), "price", "orange")}
    </div><div class="card">
    <div class="bar"><h2>${t("appsTab")} · ${apps.length}</h2><div class="actions">${btn("pricing", "managePrice", "price")}<a href="/docs" target="_blank" rel="noopener">${t("swagger")} ↗</a></div></div>
    ${
      apps.length
        ? apps
            .map(
              (a, i) => `<article class="hub-row">
      <div class="hub-row-head">${tile("integrations", "green")}<div><h2 dir="auto">${esc(a.name)}</h2><code>${esc(a.id)}</code></div>
      <span class="pill ${a.enabled ? "good" : "orange"}">${t(a.enabled ? "activeState" : "pausedApp")}</span>
      <div class="actions">${btn("editApp" + i, "editApp")}${btn("switch" + i, a.enabled ? "pauseApp" : "resumeApp")}</div></div>
      <div class="hub-counters">${line("channelApp", a.channels.map(t).join(" / "))}${line("effectiveCount", a.effective.length)}${line("keyCount", a.keys.filter((k) => k.active).length)}${line("callsDay", a.stats.today.requests + " / " + a.daily_requests)}${line("reservedDay", money(a.stats.today.usd) + " / " + a.daily_usd)}</div>
      ${a.effective.length ? "" : `<p class="hub-tip">${t("noEligible")}</p>`}
      <div class="actions">${primary("keys" + i, "accessKeys", "key")}${btn("activate" + i, "activateApp", "registry")}${btn("testApp" + i, "testApp", "use")}${btn("code" + i, "viewCode", "integrations")}${btn("stats" + i, "statsTab", "active")}</div>
    </article>`,
            )
            .join("")
        : `<div class="hub-empty">${tile("integrations", "green")}<h2>${t("onboardTitle")}</h2><p>${t("onboardBody")}</p>${primary("startApp", "newApp", "add")}</div>`
    }
    </div>`;
    on("startApp", () => editor());
    on("pricing", pricing);
    apps.forEach((a, i) => {
      on("editApp" + i, () => editor(a));
      on("activate" + i, () => activate(a.id));
      on("switch" + i, async () => {
        if (a.enabled && !confirm(t("pauseAsk"))) return;
        await api("integrations/" + a.id, "PATCH", { enabled: !a.enabled });
        await refresh();
      });
      on("keys" + i, () => keys(a));
      on("testApp" + i, () => test(a));
      for (const [prefix, k] of [
        ["code", "restTab"],
        ["stats", "statsTab"],
      ])
        on(prefix + i, () => {
          chosen = a.id;
          tab = k;
          draw();
        });
    });
  }
  function editor(a) {
    const pool = groups.filter((g) => g.category !== "personal");
    modal(
      a ? "editApp" : "newApp",
      `<div class="hub-form">
      ${input("appID", "idApp", a?.id || "", `dir="ltr" maxlength="80" placeholder="portal" ${a ? "readonly" : ""}`)}
      ${input("appTitle", "nameApp", a?.name || "", 'maxlength="100"')}
      </div><div class="actions hub-channels">${["chat", "system"].map((k) => check("allow" + k, t(k), a ? a.channels.includes(k) : k === "chat")).join("")}</div>
      <div class="hub-form three">${num("rpm", "quotaMinute", a?.rpm ?? 30, 10000)}${num("daily", "quotaDay", a?.daily_requests ?? 1000, 10000000)}${num("cap", "budgetDay", a?.daily_usd ?? 0, 10000, 0, "any")}</div>
      <small>${t("quotaHint")}</small>
      <div><b>${t("allowedApp")}</b><p>${t("scopeApp")}</p></div>
      <input type="search" id="accessSearch" autocomplete="off" placeholder="${t("search")}" aria-label="${t("search")}">
      <div class="hub-access"><strong>${t("groups")}</strong>${pool.map((g, i) => check("grantG" + i, g.label[lang] + " · " + g.count, a?.groups.includes(g.id))).join("")}
      <strong>${t("models")}</strong>${rows.map((r, i) => check("grantT" + i, r.model + " · " + r.connection, a?.targets.includes(r.target_id))).join("") || t("noTargets")}</div>${actions("confirm")}`,
      submit(async () => {
        const id = $("appID").value.trim();
        if (!/^[A-Za-z0-9][A-Za-z0-9_.-]{0,79}$/.test(id))
          throw Error("INVALID_INPUT");
        const data = {
          id,
          name: $("appTitle").value.trim(),
          channels: ["chat", "system"].filter((k) => $("allow" + k).checked),
          targets: rows
            .filter((r, i) => $("grantT" + i).checked)
            .map((r) => r.target_id),
          groups: pool
            .filter((g, i) => $("grantG" + i).checked)
            .map((g) => g.id),
          rpm: +$("rpm").value,
          daily_requests: +$("daily").value,
          daily_usd: $("cap").value,
          enabled: a?.enabled ?? true,
        };
        await api(
          "integrations" + (a ? "/" + id : ""),
          a ? "PUT" : "POST",
          data,
        );
        dialog.close();
        chosen = id;
        tab = "appsTab";
        await refresh();
        notify("updated");
      }),
    );
    on(
      "accessSearch",
      () => {
        const val = $("accessSearch").value.trim().toLowerCase();
        for (const label of dialog.querySelectorAll(".hub-access label"))
          label.hidden = !label.textContent.toLowerCase().includes(val);
      },
      "input",
    );
  }
  function keys(a) {
    modal(
      "accessKeys",
      `<bdi>${esc(a.name)} · ${esc(a.id)}</bdi>
      ${
        a.keys
          .map(
            (
              k,
              i,
            ) => `<div class="hub-key"><strong>${esc(k.label)}</strong><code dir="ltr">${esc(k.id)}</code>
        <small>${k.active ? t("expires") + ": " + date(k.expires) : t(k.revoked ? "keyRevoked" : "expired")}</small>
        ${k.active ? `<div class="actions">${btn("rotateK" + i, "rotateKey")}${btn("revokeK" + i, "revokeKey")}</div>` : ""}</div>`,
          )
          .join("") || t("noKeys")
      }
      <div class="actions">${primary("issue", "issueKey", "add")}</div>`,
    );
    on("issue", () => issue(a));
    a.keys.forEach((k, i) => {
      on("rotateK" + i, () => issue(a, k));
      on("revokeK" + i, async () => {
        if (!confirm(t("revokeAsk"))) return;
        await api("integrations/" + a.id + "/keys/" + k.id, "DELETE");
        dialog.close();
        await refresh();
        notify("keyRevoked");
      });
    });
  }
  function issue(a, k) {
    modal(
      k ? "rotateKey" : "issueKey",
      `<bdi>${esc(a.id)}</bdi>${input("keyLabel", "keyLabel", k?.label || "server", 'maxlength="60"')}${num("validDays", "validDays", 90, 365)}
      ${k ? `<p class="warning">${t("replaced")}</p>` : ""}${actions("confirm")}`,
      submit(async () => {
        const result = await api("integrations/" + a.id + "/keys", "POST", {
          label: $("keyLabel").value,
          days: +$("validDays").value,
          replace: k?.id,
        });
        modal(
          "keyOnce",
          `<p>${t("oneTime")}</p><input id="newSecret" type="password" autocomplete="off" readonly dir="ltr" aria-label="API key">
      <div class="actions">${btn("showSecret", "view")}${btn("copySecret", "copyKey", "key")}${primary("keyDone", "close")}</div>`,
        );
        $("newSecret").value = result.api_key;
        result.api_key = null;
        on("showSecret", () => {
          $("newSecret").type =
            $("newSecret").type === "password" ? "text" : "password";
        });
        on("copySecret", () => copy($("newSecret").value));
        on("keyDone", () => dialog.close());
        await refresh();
      }),
    );
  }
  async function pricing() {
    const p = await api("integration-policy");
    const cs = connections.filter(
      (c) => c.state === "active" && c.provider !== "mock",
    );
    if (!cs.length) throw Error("noTargets");
    modal(
      "managePrice",
      `<p class="hub-tip">${t("priceHint")}</p>
     ${select("rateConn", "connection", cs.map((c) => opt(c.name, c.name)).join(""))}
     ${select("rateOp", "operation", ["chat", "embeddings"].map((k) => opt(k, t(k))).join(""))}
     ${num("rateAmount", "ratePrice", "", 10000, 0, "any")}${num("rateCap", "rateBudget", p.runtime_budget_usd, 10000, 0, "any")}${num("rateTokens", "tokenMax", p.max_tokens, 512)}
     ${actions("confirm")}`,
      submit(async () => {
        await api("integration-policy", "PUT", {
          connection: $("rateConn").value,
          operation: $("rateOp").value,
          estimate_usd: $("rateAmount").value,
          runtime_budget_usd: $("rateCap").value,
          max_tokens: +$("rateTokens").value,
        });
        dialog.close();
        notify("updated");
      }),
    );
    const sync = () => {
      $("rateAmount").value =
        p.prices[$("rateConn").value]?.[$("rateOp").value] ?? "";
    };
    on("rateConn", sync, "change");
    on("rateOp", sync, "change");
    sync();
  }

  function test(a) {
    const enabled = a.effective.filter(
      (m) => m.operation === "chat" || m.operation === "embeddings",
    );
    modal(
      "testApp",
      `<bdi>${esc(a.name)} · ${esc(a.id)}</bdi><p>${t("testNote")}</p>
    ${input("trialKey", "appKey", "", 'type="password" dir="ltr" maxlength="128"')}
    <div class="actions">${select("trialChannel", "channelApp", a.channels.map((k) => opt(k, t(k))).join(""))}${btn("listTrial", "appTestModels", "registry")}</div>
    ${
      enabled.length
        ? `${select("trialTarget", "model", enabled.map((m, i) => opt(i, m.model + " · " + t(m.channel) + " · " + t(m.operation))).join(""))}
    ${input("trialText", "testPrompt", "Hello", 'maxlength="8192"')}
    ${check("consentTest", t("testConsent"), false)}<div class="actions">${primary("runTrial", "askApp", "use")}</div>`
        : `<small>${t("noEligible")}</small>`
    }
    <pre id="trialResult" dir="ltr" class="hub-code" aria-live="polite" hidden></pre>`,
    );
    let busy = false;
    async function send(run) {
      if (busy) return;
      const secret = $("trialKey").value.trim(),
        out = $("trialResult");
      if (
        !secret.startsWith("uai_key_") ||
        !a.keys.some((k) => k.active && secret.startsWith("uai_" + k.id + "."))
      )
        throw Error("APP_KEY_MISMATCH");
      if (run && !$("consentTest").checked) throw Error("testConsent");
      let route =
        "runtime/models?app=" +
        encodeURIComponent(a.id) +
        "&channel=" +
        $("trialChannel").value;
      let body = null;
      if (run) {
        const { target_id, channel, operation } =
          enabled[+$("trialTarget").value];
        route = "runtime/invoke";
        body = {
          app: a.id,
          channel,
          operation,
          target_id,
          text: $("trialText").value,
        };
        $("consentTest").checked = false;
      }
      busy = true;
      out.hidden = false;
      out.textContent = "…";
      try {
        const data = await api(route, run ? "POST" : "GET", body, {
          Authorization: "Bearer " + secret,
        });
        out.textContent = JSON.stringify(data, null, 2);
      } catch (e) {
        out.textContent = t(e.message);
      } finally {
        busy = false;
        if (run) await refresh();
      }
    }
    on("listTrial", () => send(false));
    on("runTrial", () => send(true));
  }
  async function kits() {
    const node = $("hubBody"),
      list = await api("kits");
    if (!node.isConnected) return;
    node.innerHTML = `<div class="card"><div class="hub-row"><p>${t("kitIntro")}</p><div class="actions">
    <input type="search" id="kitSearch" placeholder="${t("findKit")}" aria-label="${t("findKit")}">
    <select id="kitFilter" aria-label="${t("allKits")}">${opt("", t("allKits"))}${[...new Set(list.map((k) => k.tech))].map((k) => opt(k, k)).join("")}</select>
    <strong id="kitCount" aria-live="polite"></strong></div></div></div>
    <div class="hub-grid" id="kitList"></div>`;
    const filter = () => {
      const term = $("kitSearch").value.trim().toLowerCase();
      const tech = $("kitFilter").value;
      const matches = list.filter(
        (k) =>
          (!tech || k.tech === tech) &&
          [k.id, k.name, k.tech, t("kit_" + k.level)]
            .join(" ")
            .toLowerCase()
            .includes(term),
      );
      $("kitCount").textContent = matches.length + " / " + list.length;
      $("kitList").innerHTML =
        matches
          .map(
            (k) => `<article class="card hub-kit">
        <div class="hub-row-head">${tile(k.level === "contract" ? "integrations" : "box", k.level === "host" ? "purple" : k.level === "client" ? "green" : "")}
        <div><small>${t("kit_" + k.level)}</small><h2 dir="ltr">${esc(k.name)}</h2></div></div>
        <div class="actions">${btn("download-" + k.id, "kitDownload")}<small dir="ltr">${esc(k.tech)} · ${(k.size / 1024).toFixed(1)} KB</small></div>
        <details><summary>SHA-256</summary><code dir="ltr">${esc(k.sha256)}</code></details>
      </article>`,
          )
          .join("") || `<p>${t("empty")}</p>`;
      matches.forEach((k) => on("download-" + k.id, () => download(k)));
    };
    on("kitSearch", filter, "input");
    on("kitFilter", filter, "change");
    filter();
  }
  function stats() {
    const a = picked();
    if (!a) {
      $("hubBody").innerHTML = `<p class="hub-tip">${t("appsEmpty")}</p>`;
      return;
    }
    const s = a.stats,
      total = s.total,
      completed = total.succeeded + total.failed;
    const meter = (k, v, max) =>
      `<div>${line(k, v + " / " + max)}<progress aria-label="${t(k)}" max="${max || 1}" value="${v}"></progress></div>`;
    const days = Array.from({ length: 7 }, (_, i) =>
      new Date(Date.now() - i * 86400000).toISOString().slice(0, 10),
    );
    const breakdown = (
      k,
      data,
    ) => `<section class="card"><div class="bar"><h2>${t(k)}</h2></div>
    <div class="scroll"><table><thead><tr>${[k === "perTarget" ? "model" : "UTC", "totalReq", "okRequests", "failRequests", "usedBudget"].map((x) => `<th scope="col">${t(x)}</th>`).join("")}</tr></thead>
    <tbody>${data.map(([id, x]) => `<tr><td dir="ltr">${esc(id)}</td><td>${x?.requests || 0}</td><td>${x?.succeeded || 0}</td><td>${x?.failed || 0}</td><td>${money(x?.usd || 0)}</td></tr>`).join("") || `<tr><td colspan="5">${t("empty")}</td></tr>`}</tbody></table></div></section>`;
    const byModel = Object.entries(s.by_target).map(([tid, x]) => [
      (rows.find((r) => r.target_id === tid)?.model || "") + " · " + tid,
      x,
    ]);
    $("hubBody").innerHTML =
      `<div class="card"><div class="bar">${picker()}<p>${t("statIntro")}</p></div>
      <div class="hub-row"><div class="hub-form three">${meter("callsDay", s.today.requests, a.daily_requests)}
      ${meter("reservedDay", money(s.today.usd), +a.daily_usd)}${line("lastActivity", s.last ? new Date(s.last).toLocaleString(lang) : "—")}</div></div>
      </div><div class="stats">
      ${metric("totalReq", total.requests, "active", "")}${metric("okRequests", total.succeeded, "ready", "green")}
      ${metric("failRequests", total.failed, "attention", "orange")}${metric("avgLatency", completed ? Math.round(total.latency_ms / completed) + " ms" : "—", "checks", "purple")}</div>
      ${breakdown("perTarget", byModel)}${breakdown(
        "dailyBreakdown",
        days.map((d) => [d, s.days[d]]),
      )}`;
    on(
      "hubApp",
      () => {
        chosen = $("hubApp").value;
        stats();
      },
      "change",
    );
  }
  function connect(openai) {
    const a = picked(),
      id = a?.id || "portal";
    const opts = [
      ["models", openai ? "listCompat" : "appTestModels"],
      ["chat", "chat"],
      ["embeddings", "embeddings"],
    ];
    $("hubBody").innerHTML =
      `<section class="card"><div class="bar"><h2>${t("apiSettings")}</h2>
      <div class="actions">${btn("getRest", "kitDownload", "box")}<a href="/docs" target="_blank" rel="noopener">${t("swagger")} ↗</a></div></div>
      <div class="hub-row"><p>${t(openai ? "adapterHint" : "nativeHint")}</p>
      <div class="hub-form">${picker()}${select("hubLang", "chooseLanguage", formats.map((f) => opt(f, f, language)).join(""))}
      ${select("hubOp", "operation", opts.map(([v, k]) => opt(v, t(k), operation)).join(""))}
      ${!openai && operation !== "embeddings" ? select("hubChannel", "channelApp", (a?.channels || ["chat", "system"]).map((k) => opt(k, t(k))).join("")) : ""}
      <div id="modelPicker"></div></div>
      <p>${t("backendOnly")}</p>
      <pre class="hub-code" dir="ltr">UAIREG_URL=${esc(location.origin)}
UAIREG_APP_ID=${esc(id)}
UAIREG_API_KEY=&lt;application-key&gt;</pre><small>${t("gatewayInfo")}</small></div></section>
      <section class="card"><div class="bar"><h2>${t("snippet")} · <code id="verb" dir="ltr"></code></h2>
      <div class="actions">${a ? btn("exampleTest", "testApp", "use") : ""}${primary("copyExample", "copyCode")}</div></div>
      <pre class="hub-code hub-snippet" id="example" dir="ltr"></pre></section>`;
    const update = () => {
      const req = requestFor(
        id,
        operation,
        $("hubTarget")?.value,
        openai,
        $("hubChannel")?.value,
      );
      $("example").textContent = snippet(language, req);
      $("verb").textContent = req.method + " " + req.path;
    };
    const modelOptions = () => {
      const channel =
        $("hubChannel")?.value ||
        (operation === "embeddings" ? "system" : "chat");
      const available = (a?.effective || []).filter(
        (m) => m.operation === operation && m.channel === channel,
      );
      $("modelPicker").innerHTML =
        operation === "models"
          ? ""
          : select(
              "hubTarget",
              "model",
              opt("", t("modelDefault")) +
                available
                  .map((m) => opt(m.target_id, m.model + " · " + m.target_id))
                  .join(""),
            ) +
            (a && !available.length
              ? `<small>${t("NO_ACTIVE_MODEL")}</small>`
              : "");
      if (
        $("hubTarget") &&
        available.length &&
        !available.some((m) => m.default)
      )
        $("hubTarget").value = available[0].target_id;
      on("hubTarget", update, "change");
      update();
    };
    on(
      "hubApp",
      () => {
        chosen = $("hubApp").value;
        connect(openai);
      },
      "change",
    );
    on("hubChannel", modelOptions, "change");
    on(
      "hubLang",
      () => {
        language = $("hubLang").value;
        update();
      },
      "change",
    );
    on(
      "hubOp",
      () => {
        operation = $("hubOp").value;
        connect(openai);
      },
      "change",
    );
    on("copyExample", () => copy($("example").textContent));
    on("getRest", async () =>
      download(
        (await api("kits")).find((k) => k.id === (openai ? "openai" : "rest")),
      ),
    );
    on("exampleTest", () => test(a));
    modelOptions();
  }
  draw();
}
