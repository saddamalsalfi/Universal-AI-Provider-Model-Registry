import { renderIntegrations } from "./integrations.js";
import { displayGroup, groupOptions, renderGroups } from "./groups.js";
import { renderDirectory } from "./catalog.js";
const $ = (s) => document.getElementById(s),
  main = $("main"),
  dialog = $("dialog");
const locale = await fetch("/panel/locale.json").then((r) => r.json());
const boot = await fetch("/bootstrap", {
  headers: { "X-UAIREG-Panel": "1" },
}).then((r) => r.json());
let token = boot.token,
  lang =
    (new URLSearchParams(location.search).get("lang") ?? boot.language) === "ar"
      ? "ar"
      : "en";
const t = (k) => locale[lang][k] ?? k;
const esc = (s) =>
  String(s ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const icons = {
  edit: "M14 5l5 5M4 15l-1 6 6-1L21 8a2 2 0 0 0 0-3l-2-2a2 2 0 0 0-3 0z",
  favorite:
    "M20.7 5.9a5.5 5.5 0 0 0-7.8 0L12 6.8l-.9-.9a5.5 5.5 0 0 0-7.8 7.8L12 22l8.7-8.3a5.5 5.5 0 0 0 0-7.8Z",
  later: "M6 3h12v18l-6-4-6 4z",
  price: "M12 2v20m5-16h-7a3.5 3.5 0 1 0 0 7h4a3 3 0 0 1 0 6H6",
  catalog: "M3 4h18v16H3zM3 9h18M9 9v11M6 6.5h.1M9 6.5h.1",
  key: "M15 3a6 6 0 0 0-5.8 7.6L2 18v4h4v-3h3v-3l3.2-1.8A6 6 0 1 0 15 3ZM16 7h.1",
  registry: "M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
  connections:
    "M9 15l6-6M8 9l-3 3a5 5 0 0 0 7 7l3-3M16 15l3-3a5 5 0 0 0-7-7L9 8",
  checks: "M3 11a9 9 0 1 1 2 7M3 5v6h6M12 7v5l4 2",
  integrations: "M7 7l-5 5 5 5M17 7l5 5-5 5M14 4l-4 16",
  groups: "M3 6h7l2 3h9v11H3zM3 10h18",
  audit: "M5 3h14v18H5zM9 8h6M9 12h6M9 16h3",
  box: "M12 2 3 7v10l9 5 9-5V7zM3 7l9 5 9-5M12 12v10M7 5l9 5",
  add: "M5 12h14M12 5v14",
  exit: "M9 4H4v16h5M14 7l5 5-5 5M8 12h11",
  ready: "M21 12a9 9 0 1 1-9-9 9 9 0 0 1 9 9M8 12l3 3 5-6",
  active: "M3 12h4l3-9 4 18 3-9h4",
  attention: "M12 3 2 20h20ZM12 9v4M12 16v.1",
  search: "M17 10A7 7 0 1 1 3 10a7 7 0 0 1 14 0M15 15l6 6",
  globe: "M21 12a9 9 0 1 1-9-9 9 9 0 0 1 9 9M3 12h18M12 3q-8 9 0 18 8-9 0-18",
  star: "m12 2 3 6 7 1-5 5 1.2 7-6.2-3.3L5.8 21 7 14 2 9l7-1z",
  chat: "M5 4h14a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2h-9l-6 4v-4a2 2 0 0 1-1-2V6a2 2 0 0 1 2-2ZM7 10h10M7 14h6",
  embeddings: "M12 2 2 7l10 5 10-5ZM2 12l10 5 10-5M2 17l10 5 10-5",
  vision: "M2 12q10-16 20 0-10 16-20 0M15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0",
  next: "m9 6 6 6-6 6",
  previous: "m15 6-6 6 6 6",
  close: "M6 6l12 12M6 18 18 6",
  use: "M8 4h8M10 4v6l-6 9q-1 2 2 2h12q3 0 2-2l-6-9V4M7 15h10",
  both: "M7 4v16l13-8Z",
  save: "m4 12 5 5 11-11",
  refresh:
    "M4 10a8 8 0 0 1 15-2l1 2m0-6v6h-6M20 14a8 8 0 0 1-15 2l-1-2m0 6v-6h6",
  sort: "M8 4v16l-4-4M16 20V4l4 4",
  workspace: "M4 20V4h11v16M15 10h5v10H2M8 8h3M8 12h3M8 16h3",
};
const icon = (k) =>
  '<svg aria-hidden="true" viewBox="0 0 24 24" class="' +
  (["next", "previous"].includes(k) ? "flip" : "") +
  '"><path d="' +
  (icons[k] || icons.box) +
  '"/></svg>';
const tile = (i, c = "") =>
  '<span class="tile ' + c + '">' + icon(i) + "</span>";
const btn = (id, label, i = "", cls = "") =>
  '<button type="button" id="' +
  id +
  '" class="' +
  cls +
  '">' +
  (i ? icon(i) : "") +
  esc(t(label)) +
  "</button>";
const date = (s) => (s ? new Date(s).toLocaleString(lang) : "—");
const pill = (s) =>
  '<span class="pill ' +
  (["usable", "reachable", "completed", "activeState"].includes(s)
    ? "good"
    : ["denied", "auth_failed", "unreachable"].includes(s)
      ? "bad"
      : [
            "quota_exhausted",
            "pending",
            "rate_limited",
            "expired",
            "skipped",
            "output_limit",
          ].includes(s)
        ? "orange"
        : "") +
  '">' +
  esc(t(s)) +
  "</span>";
const opts = (keys, v) =>
  keys
    .map(
      (k) =>
        '<option value="' +
        esc(k) +
        '" ' +
        (v === k ? "selected" : "") +
        ">" +
        esc(t(k)) +
        "</option>",
    )
    .join("");
const field = (key, type = "text", id = key, extra = "required") =>
  "<label>" +
  esc(t(key)) +
  '<input id="' +
  id +
  '" type="' +
  type +
  '" ' +
  extra +
  ' autocomplete="off"></label>';
const actions = (label = "confirm") =>
  '<div class="actions">' +
  btn("cancel", "cancel") +
  '<button class="primary">' +
  esc(t(label)) +
  "</button></div>";
let page = "catalog",
  directory = null,
  rows = [],
  revision = 0,
  app = "portal",
  groups = [],
  providers = [],
  connections = [],
  runs = [],
  selected = new Set(),
  pending = new Map(),
  offset = 0,
  order = 0,
  filter = "",
  q = "",
  scope = "all",
  group = "",
  viewGroup = "",
  operation = "auto",
  noticeTimer,
  activeRun;
const channels = ["system", "chat"],
  limit = 8;
function notify(msg, err = false) {
  const el = dialog.open ? $("message") : $("notice");
  if (!el) return;
  el.textContent = t(msg);
  el.hidden = false;
  el.setAttribute("role", err ? "alert" : "status");
  clearTimeout(noticeTimer);
  noticeTimer = setTimeout(() => {
    el.hidden = true;
  }, 4500);
}
function on(id, fn, event = "click") {
  if ($(id))
    $(id)["on" + event] = async (e) => {
      try {
        await fn(e);
      } catch (x) {
        notify(x.message || "REQUEST_FAILED", true);
      }
    };
}
async function api(route, method = "GET", body = null, headers = {}) {
  const res = await fetch("/v1/" + route, {
    method,
    headers: {
      "Content-Type": "application/json",
      Authorization: "Bearer " + token,
      ...headers,
    },
    body: body ? JSON.stringify(body) : null,
    redirect: "error",
  });
  const data = await res.json();
  if (!res.ok) throw Error(data.error?.code || "REQUEST_FAILED");
  return data;
}
function modal(title, html, submit) {
  dialog.innerHTML =
    '<div class="heading"><h2 id="heading">' +
    esc(t(title)) +
    "</h2>" +
    btn("close", "", "close", "icon") +
    '</div><form id="modal">' +
    html +
    '<div id="message" role="alert" class="warning" hidden></div></form>';
  $("close").setAttribute("aria-label", t("close"));
  on("cancel", () => dialog.close());
  on("close", () => dialog.close());
  on(
    "modal",
    async (e) => {
      e.preventDefault();
      if (submit) await submit();
    },
    "submit",
  );
  if (!dialog.open) dialog.showModal();
}
dialog.onclose = () => {
  if (!dialog.open) dialog.replaceChildren();
};
function chrome() {
  document.documentElement.lang = lang;
  document.documentElement.dir = lang === "ar" ? "rtl" : "ltr";
  document.title = "UAIREG · " + t(page);
  $("space").innerHTML =
    tile("workspace") +
    "<div><small>" +
    t("workspace") +
    '</small><b dir="auto">' +
    esc(app) +
    "</b></div>";
  $("env").textContent = t(boot.simulation ? "simulation" : "live");
  $("lang").innerHTML = icon("globe") + (lang === "ar" ? "English" : "العربية");
  $("exit").hidden = boot.simulation || !token;
  $("exit").innerHTML = icon("exit");
  $("exit").title = t("logout");
  $("crumb").innerHTML =
    t("workspace") + icon("next") + "<b>" + t(page) + "</b>";
  const pages = [
    "catalog",
    "registry",
    "connections",
    "groups",
    "integrations",
    "checks",
    "audit",
  ];
  $("nav").innerHTML = token
    ? pages
        .map((k) => btn("nav-" + k, k, k, page === k ? "current" : ""))
        .join("")
    : "";
  pages.forEach((k) =>
    on("nav-" + k, async () => {
      if (pending.size && !confirm(t("discard") + "?")) return;
      pending.clear();
      page = k;
      await load();
    }),
  );
  on("lang", () => {
    lang = lang === "ar" ? "en" : "ar";
    chrome();
    if (token) render();
    else login();
  });
  on("exit", () => {
    token = null;
    location.reload();
  });
}
function login() {
  chrome();
  main.innerHTML =
    '<form class="login card" id="login"><div><h2>' +
    t("login") +
    "</h2><p>" +
    t(boot.local_login ? "panelLogin" : "loginIntro") +
    "</p></div>" +
    field(boot.local_login ? "panelPassword" : "token", "password", "token") +
    '<button class="primary">' +
    t("signIn") +
    "</button></form>";
  on(
    "login",
    async (e) => {
      e.preventDefault();
      token = $("token").value;
      $("token").value = "";
      try {
        if (boot.local_login) {
          const password = token;
          token = null;
          const res = await fetch("/local/session", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ password }),
            redirect: "error",
          });
          const reply = await res.json();
          if (!res.ok) throw Error(reply.error?.code || "UNAUTHENTICATED");
          token = reply.token;
        }
        await load();
      } catch (x) {
        token = null;
        login();
        throw x;
      }
    },
    "submit",
  );
}
async function load() {
  const [data, cs, ps, rs, catalog] = await Promise.all(
    ["activations", "connections", "providers", "checks", "catalog"].map((k) =>
      api(k),
    ),
  );
  rows = data.targets;
  revision = data.revision;
  connections = cs;
  providers = ps.filter((p) => p.adapter !== "catalog");
  directory = catalog;
  groups = data.groups;
  if (group && !groups.some((g) => g.id === group)) {
    group = viewGroup = "";
    if (scope === "group") scope = "selected";
  }
  runs = rs;
  selected = new Set(
    [...selected].filter((id) => rows.some((r) => r.target_id === id)),
  );
  pending.clear();
  chrome();
  await render();
}
const head = (k, button = "") =>
  '<div class="heading"><div><h1>' +
  t(k) +
  "</h1>" +
  (k === "registry" ? "<p>" + t("intro") + "</p>" : "") +
  "</div>" +
  button +
  "</div>";
const table = (cols, body) =>
  '<div class="scroll"><table><thead><tr>' +
  cols.map((k) => '<th scope="col">' + esc(t(k)) + "</th>").join("") +
  "</tr></thead><tbody>" +
  body +
  "</tbody></table></div>";
const empty = () =>
  '<div class="empty">' + icon("box") + "<div>" + t("empty") + "</div></div>";
const tr = (cols) =>
  "<tr>" + cols.map((v) => "<td>" + v + "</td>").join("") + "</tr>";
async function download(kit) {
  const response = await fetch("/v1/kits/" + encodeURIComponent(kit.id), {
    headers: { Authorization: "Bearer " + token },
    redirect: "error",
  });
  if (!response.ok) throw Error("REQUEST_FAILED");
  const buf = await response.arrayBuffer();
  const hash = await crypto.subtle.digest("SHA-256", buf);
  const hex = Array.from(new Uint8Array(hash), (b) =>
    b.toString(16).padStart(2, "0"),
  ).join("");
  if (hex !== kit.sha256.toLowerCase()) throw Error("kitFailed");
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([buf], { type: "application/zip" }));
  link.download = "uaireg-" + kit.id + ".zip";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 30000);
}
async function render() {
  if (page === "integrations")
    return renderIntegrations({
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
      boot,
      download,
      activate: (id) => {
        app = id;
        page = "registry";
        q = filter = group = viewGroup = "";
        selected.clear();
        scope = "all";
        offset = 0;
        operation = "auto";
        chrome();
        registry();
      },
    });
  if (page === "catalog")
    return renderDirectory({
      main,
      $,
      api,
      on,
      modal,
      actions,
      notify,
      esc,
      t,
      icon,
      btn,
      tile,
      boot,
      lang,
      directory,
      providers,
      connections,
      rows,
      connection,
      load,
      go: async (name, ids = []) => {
        page = name;
        if (name === "registry") {
          selected = new Set(ids);
          group = viewGroup = "";
          offset = 0;
          scope = ids.length ? "selected" : "all";
          q = "";
          filter = "";
          operation = "auto";
        }
        await load();
      },
    });
  if (page === "registry") return registry();
  let html = "";
  if (page === "connections") {
    html = connections
      .map((c, i) =>
        tr([
          "<strong>" +
            esc(c.name) +
            "</strong><small>" +
            esc(c.provider) +
            "</small>",
          pill(c.state === "active" ? "activeState" : c.state),
          t(c.has_key ? "stored" : "absent") + " · v" + c.version,
          '<div class="actions">' +
            ["test", "fetch", "fetchCheck", "manual", "rotate", "disable"]
              .map((a) => btn(a + i, a))
              .join("") +
            "</div>",
        ]),
      )
      .join("");
    main.innerHTML =
      head(page, btn("add", "add", "add", "primary")) +
      '<div class="card">' +
      (html
        ? table(["name", "state", "credentials", "action"], html)
        : empty()) +
      "</div>";
    on("add", () => connection());
    connections.forEach((c, i) => {
      on("rotate" + i, () => connection(c));
      on("manual" + i, () =>
        modal(
          "manual",
          field("model") +
            '<select aria-label="' +
            t("operation") +
            '" id="manualOp">' +
            opts(["chat", "embeddings", "vision", "text"]) +
            "</select>" +
            actions(),
          async () => {
            await api("connections/" + c.id + "/manual", "POST", {
              model: $("model").value,
              operation: $("manualOp").value,
            });
            dialog.close();
            await load();
          },
        ),
      );
      for (const a of ["test", "fetch", "fetchCheck", "disable"])
        on(a + i, async () => {
          if (a === "disable" && !confirm(t(a) + "?")) return;
          const body = a === "fetchCheck" ? { then_check: "both" } : {};
          const res = await api(
            "connections/" +
              c.id +
              "/" +
              (a.startsWith("fetch") ? "discover" : a),
            "POST",
            body,
          );
          if (a.startsWith("fetch") && res.complete) page = "registry";
          await load();
          notify(res.reason || res.status || "updated");
        });
    });
  } else if (page === "groups") {
    renderGroups({
      main,
      $,
      t,
      esc,
      icon,
      tile,
      btn,
      groups,
      rows,
      selected,
      api,
      load,
      modal,
      actions,
      field,
      dialog,
      on,
      lang,
      open: async (id) => {
        page = "registry";
        scope = "group";
        group = viewGroup = id;
        window.scrollTo(0, 0);
        q = filter = "";
        operation = "auto";
        offset = 0;
        selected.clear();
        await load();
      },
    });
  } else if (page === "checks") {
    html = runs
      .map((r, i) =>
        tr([
          date(r.started),
          pill(r.state),
          r.summary.success + " / " + r.summary.targeted,
          r.requests,
          esc(r.reserved_usd),
          btn("view" + i, "view") +
            (r.state === "cancelled" ? btn("resume" + i, "resume") : ""),
        ]),
      )
      .join("");
    main.innerHTML =
      head(page, btn("refresh", "refresh", "refresh")) +
      '<div class="card">' +
      (html
        ? table(["time", "state", "ready", "request", "cost", "results"], html)
        : empty()) +
      "</div>";
    on("refresh", load);
    runs.forEach((r, i) => {
      on("view" + i, async () => {
        const data = await api("checks/" + r.id);
        modal(
          "results",
          "<small>" +
            esc(r.id) +
            "</small>" +
            table(
              ["model", "operation", "state", "reason"],
              data.results
                .map((x) =>
                  tr([
                    esc(x.model),
                    t(x.stage),
                    pill(x.status),
                    esc(t(x.reason)),
                  ]),
                )
                .join(""),
            ),
        );
      });
      on("resume" + i, async () => {
        await api("checks/" + r.id + "/resume", "POST");
        await progress(r.id);
      });
    });
  } else {
    const events = await api("audit");
    main.innerHTML =
      head(page) +
      '<div class="card">' +
      table(
        ["time", "actor", "action", "resource", "reason"],
        events
          .reverse()
          .map((e) =>
            tr([
              date(e.at),
              esc(e.actor),
              esc(e.action),
              esc(e.resource),
              esc(e.reason),
            ]),
          )
          .join(""),
      ) +
      "</div>";
  }
}
function connection(existing, preselect = null, afterSave = null) {
  modal(
    existing ? "rotate" : "add",
    (existing
      ? "<b>" + esc(existing.name) + "</b>"
      : field("name") +
        "<label>" +
        t("provider") +
        '<select id="provider">' +
        providers
          .filter((p) =>
            boot.simulation
              ? p.provider_id === "mock"
              : p.provider_id !== "mock",
          )
          .map(
            (p) =>
              '<option value="' +
              esc(p.provider_id) +
              '">' +
              esc(p.provider_id === "mock" ? t("mock") : p.name) +
              "</option>",
          )
          .join("") +
        "</select></label>") +
      '<div id="fields"></div>' +
      actions(),
    async () => {
      const p = get(),
        input = $("secret"),
        data = {};
      if (p.source === "owner-confirmed")
        data.expected_endpoint = existing?.endpoint ?? p.endpoint;
      if (input) {
        data.api_key = input.value;
        input.value = "";
      }
      if (!existing) {
        data.name = $("name").value;
        data.provider = p.provider_id;
        data.options = Object.fromEntries(
          p.options
            .filter((k) => $("opt-" + k).value)
            .map((k) => [k, $("opt-" + k).value]),
        );
      }
      const saved = await api(
        existing ? "connections/" + existing.id + "/rotate" : "connections",
        "POST",
        data,
      );
      dialog.close();
      if (afterSave) return afterSave(saved);
      page = "connections";
      await load();
    },
  );
  function get() {
    return providers.find(
      (p) => p.provider_id === (existing?.provider || $("provider").value),
    );
  }
  function fields() {
    const p = get();
    $("fields").innerHTML =
      ((existing?.endpoint || p.endpoint) && p.provider_id !== "mock"
        ? '<small class="destination" dir="ltr">' +
          esc(existing?.endpoint || p.endpoint) +
          "</small>"
        : "") +
      (existing
        ? ""
        : p.options
            .map((k) =>
              field(
                k,
                "text",
                "opt-" + k,
                p.provider_id === "openai" ? "" : "required",
              ),
            )
            .join("")) +
      p.auth.fields.map((f) => field("key", f.input, "secret")).join("");
  }
  if (!existing && preselect) {
    $("provider").value = preselect;
    $("provider").disabled = true;
    let base = preselect,
      n = 2;
    while (connections.some((c) => c.name === base))
      base = preselect + "-" + n++;
    $("name").value = base;
  }
  fields();
  on("provider", fields, "change");
}
function registry() {
  const stats = [
    ["allModels", rows.length, "box", ""],
    ["ready", rows.filter((r) => !r.blocked).length, "ready", "green"],
    [
      "active",
      rows.filter((r) =>
        r.activations.some((a) => a.app === app && a.effective),
      ).length,
      "active",
      "purple",
    ],
    [
      "attention",
      rows.filter(
        (r) =>
          r.blocked &&
          (r.blocked !== "not_checked" || useFor(r).status === "skipped"),
      ).length,
      "attention",
      "orange",
    ],
  ];
  main.innerHTML =
    head(page, btn("add", "add", "add", "primary")) +
    '<div class="stats">' +
    stats
      .map(
        ([k, n, i, c]) =>
          '<div class="stat">' +
          tile(i, c) +
          "<div><small>" +
          t(k) +
          "</small><strong>" +
          n +
          "</strong></div></div>",
      )
      .join("") +
    "</div>" +
    '<section class="card"><div class="bar"><h2>' +
    t("models") +
    '</h2><div class="actions"><label class="control">' +
    icon("search") +
    '<input type="search" id="search" value="' +
    esc(q) +
    '" placeholder="' +
    t("search") +
    '" aria-label="' +
    t("search") +
    '"></label><select id="status" aria-label="' +
    t("state") +
    '"><option value="">' +
    t("allStatus") +
    "</option>" +
    opts([...new Set(rows.map((r) => useFor(r).status))], filter) +
    '</select><label class="control">' +
    icon("workspace") +
    '<input id="app" aria-label="' +
    t("app") +
    '" value="' +
    esc(app) +
    '" maxlength="80"></label>' +
    btn("refresh", "", "refresh", "icon") +
    "</div></div>" +
    '<div class="bar controls"><div class="actions"><select id="scope" aria-label="' +
    t("scope") +
    '">' +
    opts(["all", "group", "selected", "model"], scope) +
    '</select><select id="group" aria-label="' +
    t("group") +
    '" ' +
    (scope === "group" ? "" : "hidden") +
    '><option value="">' +
    t("choose") +
    "</option>" +
    groupOptions(groups, group, lang, t, esc) +
    '</select><select aria-label="' +
    t("operation") +
    '" id="op">' +
    opts(["auto", "chat", "embeddings", "vision", "text", "video"], operation) +
    '</select><small id="count"></small></div><div class="actions">' +
    btn("connect", "checkConnect", "connections") +
    btn("use", "checkUse", "use") +
    btn("both", "both", "both", "primary") +
    '</div></div><div id="groupBanner"></div><div id="grid"></div></section>' +
    '<div class="savebar"><small id="summary"></small><div class="actions">' +
    btn("discard", "discard") +
    btn("save", "save", "save", "primary") +
    "</div></div>";
  $("refresh").title = t("refresh");
  on("refresh", load);
  on("add", () => connection());
  on(
    "app",
    () => {
      if (!/^[\w.-]{1,80}$/.test($("app").value)) throw Error("INVALID_INPUT");
      app = $("app").value;
      pending.clear();
      chrome();
      registry();
    },
    "change",
  );
  on(
    "search",
    () => {
      q = $("search").value;
      offset = 0;
      grid();
    },
    "input",
  );
  on(
    "status",
    () => {
      filter = $("status").value;
      offset = 0;
      grid();
    },
    "change",
  );
  on(
    "scope",
    () => {
      scope = $("scope").value;
      $("group").hidden = scope !== "group";
      viewGroup = scope === "group" ? group : "";
      offset = 0;
      grid();
    },
    "change",
  );
  on(
    "group",
    () => {
      viewGroup = group = $("group").value;
      offset = 0;
      grid();
    },
    "change",
  );
  on(
    "op",
    () => {
      operation = $("op").value;
      filter = "";
      offset = 0;
      registry();
    },
    "change",
  );
  for (const k of ["both", "connect", "use"]) on(k, () => preview(k));
  on("discard", () => {
    pending.clear();
    grid();
  });
  on("save", async () => {
    await api("activations", "PUT", {
      changes: [...pending.values()],
      revision,
    });
    await load();
    notify("saved");
  });
  grid();
}
const opFor = (r) => (operation === "auto" ? r.operation : operation);
const getA = (r, ch) =>
  pending.get(r.target_id + ch + opFor(r)) ||
  r.activations.find(
    (a) => a.app === app && a.channel === ch && a.operation === opFor(r),
  ) ||
  {};
const useFor = (r) =>
  r.operations[opFor(r)] ||
  r.last_skips?.[opFor(r)] || { status: "not_checked" };
function counts() {
  const n =
    scope === "all"
      ? rows.length
      : scope === "group"
        ? rows.filter((r) => r.groups.includes(group)).length
        : selected.size;
  $("count").textContent = n + " " + t("models");
  for (const k of ["both", "connect", "use"])
    $(k).disabled = scope === "group" && !n;
  $("summary").textContent = pending.size
    ? t("changes") + ": " + pending.size
    : t("instructions");
  $("save").disabled = $("discard").disabled = !pending.size;
}
function grid() {
  const viewed = groups.find((g) => g.id === viewGroup);
  $("groupBanner").innerHTML = viewed
    ? '<div class="group-scope">' +
      btn("backGroups", "backGroups", "previous", "plain") +
      "<bdi>" +
      esc(displayGroup(viewed, lang)) +
      " · " +
      viewed.count +
      "</bdi>" +
      btn("clearGroup", "clearGroup", "close", "plain") +
      "</div>"
    : "";
  on("backGroups", () => $("nav-groups").click());
  on("clearGroup", () => {
    viewGroup = group = "";
    offset = 0;
    if (scope === "group") scope = "selected";
    registry();
  });
  let visible = rows.filter(
    (r) =>
      (!viewGroup || r.groups.includes(viewGroup)) &&
      (
        r.model +
        " " +
        (r.display_name || "") +
        " " +
        r.provider +
        " " +
        r.connection
      )
        .toLowerCase()
        .includes(q.toLowerCase()) &&
      (!filter || useFor(r).status === filter),
  );
  if (order) visible.sort((a, b) => order * a.model.localeCompare(b.model));
  if (offset >= visible.length)
    offset = Math.max(0, Math.floor((visible.length - 1) / limit) * limit);
  const batch = visible.slice(offset, offset + limit);
  const check = (id, checked, label) =>
    '<input type="checkbox" aria-label="' +
    esc(label) +
    '" id="' +
    id +
    '" ' +
    (checked ? "checked" : "") +
    ">";
  let html =
    '<div class="scroll"><table><thead><tr><th>' +
    check(
      "selectAll",
      batch.length && batch.every((r) => selected.has(r.target_id)),
      t("selectAll"),
    ) +
    "</th><th>" +
    btn("sort", "model", "sort", "plain") +
    "</th>" +
    ["operation", "connect", "use", "system", "chat"]
      .map((k) => "<th>" + t(k) + "</th>")
      .join("") +
    "<th></th></tr></thead><tbody>";
  batch.forEach((r, i) => {
    const op = opFor(r),
      use = useFor(r),
      id = r.target_id,
      sel = selected.has(id);
    const toggle = (ch) => {
      if (ch === "chat" && op !== "chat") return "—";
      const a = getA(r, ch),
        locked =
          !a.enabled &&
          (use.status !== "usable" || (r.blocked && r.operation === op));
      const label = esc(r.model + " " + t(ch));
      return (
        '<div class="pair"><button class="toggle" role="switch" aria-label="' +
        label +
        '" aria-checked="' +
        !!a.enabled +
        '" id="' +
        ch +
        i +
        '" ' +
        (locked ? "disabled" : "") +
        '></button><button class="star" title="' +
        t("star") +
        '" aria-label="' +
        t("star") +
        " " +
        label +
        '" aria-pressed="' +
        !!a.default +
        '" id="star' +
        ch +
        i +
        '" ' +
        (!a.enabled ? "disabled" : "") +
        ">" +
        icon("star") +
        "</button></div>"
      );
    };
    const data = [
      ["target_id", id],
      ["model", r.model],
      ["context", r.context ?? "—"],
      ["outputLimit", r.output_limit ?? "—"],
      [
        "groups",
        r.groups
          .map((id) => {
            const g = groups.find((g) => g.id === id);
            return g ? displayGroup(g, lang) : id;
          })
          .join(lang === "ar" ? "، " : ", "),
      ],
      ["last", date(use.ended)],
      [
        "latency",
        use.latency_ms == null ? "—" : use.latency_ms + " " + t("ms"),
      ],
      [
        "reason",
        t(
          use.status === "skipped"
            ? use.reason
            : r.blocked || use.reason || "—",
        ),
      ],
      ["probeLast", t(r.last_skips?.[op]?.reason || use.reason || "—")],
      ["expires", date(use.expires)],
      ["success", date(use.last_success)],
      ["evidence", t(use.evidence || "—")],
    ];
    html +=
      '<tr class="data ' +
      (sel ? "selected" : "") +
      '" data-id="' +
      id +
      '"><td>' +
      check("row" + i, sel, r.model) +
      '</td><td><div class="identity">' +
      tile(
        op,
        op === "embeddings"
          ? "purple"
          : op === "vision"
            ? "orange"
            : op === "chat"
              ? "green"
              : "",
      ) +
      '<div><strong dir="auto">' +
      esc(r.display_name || r.model) +
      '</strong><span class="pref-pair">' +
      ["favorite", "later"]
        .map(
          (k) =>
            '<button class="plain" type="button" id="' +
            k +
            i +
            '" data-kind="' +
            k +
            '" title="' +
            esc(t(k)) +
            '" aria-label="' +
            esc(t(k) + " · " + r.model) +
            '" aria-pressed="' +
            !!r.preferences[k] +
            '">' +
            icon(k) +
            "</button>",
        )
        .join("") +
      '</span><small dir="auto">' +
      esc(
        (r.display_name && r.display_name !== r.model ? r.model + " · " : "") +
          r.provider +
          " · " +
          r.connection,
      ) +
      "</small></div></div></td><td>" +
      esc(t(op)) +
      "</td><td>" +
      pill(r.connect.status) +
      "</td><td>" +
      pill(use.status) +
      (use.reason && use.reason !== use.status
        ? '<small class="probe-reason">' + esc(t(use.reason)) + "</small>"
        : "") +
      (use.status === "skipped" &&
      [
        "price_unknown",
        "budget_exceeded",
        "connect_required",
        "approval_expired",
      ].includes(use.reason)
        ? btn("probe" + i, "probeRetry", "", "plain probe-retry")
        : "") +
      (r.blocked && use.status === "usable"
        ? '<small class="warning">' + esc(t(r.blocked)) + "</small>"
        : "") +
      "</td><td>" +
      toggle("system") +
      "</td><td>" +
      toggle("chat") +
      '</td><td><button class="icon" aria-expanded="false" aria-label="' +
      t("details") +
      '" id="details' +
      i +
      '">' +
      icon("next") +
      '</button></td></tr><tr hidden class="extra" id="extra' +
      i +
      '"><td colspan="8">' +
      data
        .map(([k, v]) => "<p>" + t(k) + "<b>" + esc(v || "—") + "</b></p>")
        .join("") +
      "</td></tr>";
  });
  $("grid").innerHTML =
    html +
    "</tbody></table></div>" +
    (!batch.length
      ? viewed && !viewed.count
        ? '<div class="empty">' + t("groupEmpty") + "</div>"
        : empty()
      : "") +
    '<div class="foot"><span>' +
    t("showing") +
    " " +
    (batch.length ? offset + 1 : 0) +
    "–" +
    (offset + batch.length) +
    " " +
    t("of") +
    " " +
    visible.length +
    '</span><div class="actions">' +
    btn("prev", "", "previous", "icon") +
    btn("next", "", "next", "icon") +
    "</div></div>";
  $("prev").disabled = !offset;
  $("next").disabled = offset + limit >= visible.length;
  $("prev").title = t("previous");
  $("next").title = t("next");
  on("prev", () => {
    offset -= limit;
    grid();
  });
  on("next", () => {
    offset += limit;
    grid();
  });
  on("sort", () => {
    order = order === 1 ? -1 : 1;
    grid();
  });
  function select(items, enable) {
    if (viewGroup)
      selected = new Set(
        rows
          .filter(
            (r) => selected.has(r.target_id) && r.groups.includes(viewGroup),
          )
          .map((r) => r.target_id),
      );
    for (const r of items) selected[enable ? "add" : "delete"](r.target_id);
    scope = selected.size
      ? scope === "model"
        ? "model"
        : "selected"
      : "selected";
    $("scope").value = scope;
    $("group").hidden = true;
    grid();
  }
  on("selectAll", (e) => select(batch, e.target.checked), "change");
  batch.forEach((r, i) => {
    on(
      "row" + i,
      (e) => {
        select([r], e.target.checked);
        $("row" + i).focus();
      },
      "change",
    );
    for (const kind of ["favorite", "later"])
      on(kind + i, async (e) => {
        const button = e.currentTarget;
        button.disabled = true;
        const enabled = !r.preferences[kind];
        try {
          await api("targets/" + r.target_id + "/preferences", "PUT", {
            kind,
            enabled,
          });
          if (page !== "registry" || !rows.includes(r)) return;
          r.preferences[kind] = enabled;
          const g = groups.find(
            (g) => g.automatic && g.key === "auto.personal." + kind,
          );
          if (g) {
            if (enabled && !r.groups.includes(g.id)) {
              r.groups.push(g.id);
              g.count++;
            }
            if (!enabled && r.groups.includes(g.id)) {
              r.groups = r.groups.filter((id) => id !== g.id);
              g.count--;
            }
            $("group").innerHTML =
              '<option value="">' +
              t("choose") +
              "</option>" +
              groupOptions(groups, group, lang, t, esc);
          }
          if (page === "registry") {
            grid();
            $(kind + i)?.focus({ preventScroll: true });
          }
        } finally {
          button.disabled = false;
        }
      });
    on("probe" + i, () => preview("both", r.target_id));
    on("details" + i, () => {
      const row = $("extra" + i);
      row.hidden = !row.hidden;
      $("details" + i).setAttribute("aria-expanded", String(!row.hidden));
    });
    for (const ch of channels)
      for (const star of [false, true]) {
        const id = (star ? "star" : "") + ch + i;
        on(id, () => {
          const a = getA(r, ch),
            op = opFor(r),
            key = r.target_id + ch + op;
          const save = (x, enabled, def) =>
            pending.set(x.target_id + ch + op, {
              target_id: x.target_id,
              app,
              operation: op,
              channel: ch,
              enabled,
              default: def,
            });
          if (star && !a.default)
            for (const x of rows)
              if (opFor(x) === op && x !== r && getA(x, ch).default)
                save(x, true, false);
          save(r, star ? true : !a.enabled, star ? !a.default : false);
          const old = r.activations.find(
            (x) => x.app === app && x.channel === ch && x.operation === op,
          );
          if (
            !!old?.enabled === pending.get(key).enabled &&
            !!old?.default === pending.get(key).default
          )
            pending.delete(key);
          grid();
          $(id)?.focus();
        });
      }
  });
  counts();
}
async function preview(mode, targetId = null) {
  const scopeType = targetId ? "model" : scope;
  const s = { type: scopeType };
  if (scopeType === "group") {
    s.group_id = group;
    s.expected = rows
      .filter((r) => r.groups.includes(group))
      .map((r) => r.target_id);
    if (!s.expected.length) throw Error("EMPTY_SCOPE");
  }
  if (scopeType === "selected") s.target_ids = [...selected];
  if (scopeType === "model") s.target_id = targetId || [...selected][0];
  if (
    !targetId &&
    ((scope === "selected" && !selected.size) ||
      (scope === "model" && selected.size !== 1))
  )
    throw Error("pick");
  if (pending.size) throw Error("changes");
  const body = { scope: s, mode, operation };
  const plan = await api("checks", "POST", { ...body, dry_run: true });
  const offer = plan.approval_offer,
    cap = Number(plan.policy_budget_usd);
  const limited =
    mode !== "connect" &&
    (plan.unknown_prices > 0 || (!cap && Number(plan.known_usd) > 0));
  const list =
    '<div class="flex">' +
    pill(mode) +
    "<b>" +
    t("models") +
    ": " +
    plan.count +
    '</b></div><div class="scroll probe-list">' +
    table(
      ["model", "connection", "operation"],
      plan.plan
        .map((x) => tr([esc(x.model), esc(x.connection), esc(t(x.operation))]))
        .join(""),
    ) +
    "</div>";
  const issue = plan.blocked_reason;
  if (issue) {
    const reconnect =
      mode === "use" &&
      ["connect_required", "connection_failed"].includes(issue);
    modal(
      "preview",
      list +
        '<p class="warning">' +
        esc(t(issue)) +
        "</p>" +
        (reconnect
          ? "<p>" + t("probeRecheck") + "</p>"
          : issue === "choose_operation"
            ? "<p>" + t("probeOp") + "</p>"
            : "") +
        '<div class="actions">' +
        btn("cancel", "close") +
        (reconnect ? btn("recheck", "both", "both", "primary") : "") +
        "</div>",
    );
    on("recheck", () => preview("both", plan.plan[0].target_id));
    return;
  }
  let fees;
  if (offer) {
    const note = offer.from_policy
      ? t("probePolicy")
      : offer.estimate_usd
        ? t("probePublic").replace("{n}", offer.max_tokens)
        : t("probeManual");
    fees =
      '<section class="probe-fees">' +
      field(
        "probeEstimate",
        "number",
        "budget",
        'dir="ltr" min="0.000000001" step="any" max="' +
          esc(cap || 10000) +
          '" value="' +
          esc(offer.estimate_usd) +
          '" required ' +
          (offer.from_policy ? "readonly" : ""),
      ) +
      "<small>" +
      esc(note) +
      "</small>" +
      (cap
        ? "<small>" +
          t("probeCap") +
          ": <bdi>" +
          esc(plan.policy_budget_usd) +
          "</bdi></small>"
        : "") +
      '</section><label class="probe-consent"><input type="checkbox" id="approveOnce" required autocomplete="off"><span>' +
      t("probeAgree") +
      "</span></label><small>" +
      t("probeNote") +
      "</small>";
  } else {
    fees =
      "<div>" +
      t("cost") +
      ": <bdi>" +
      esc(plan.known_usd) +
      "</bdi> · " +
      t("unknownPrices") +
      ": " +
      plan.unknown_prices +
      "</div>" +
      (limited
        ? '<div class="probe-help">' +
          t(plan.owner && plan.count > 1 ? "probeSingle" : "probeOwner") +
          "</div>"
        : "") +
      field(
        "budget",
        "number",
        "budget",
        'dir="ltr" min="0" step="any" value="0" required',
      ) +
      (cap && mode !== "connect"
        ? "<small>" +
          t("probeCap") +
          ": <bdi>" +
          esc(plan.policy_budget_usd) +
          "</bdi></small>"
        : "");
  }
  const key = crypto.randomUUID();
  modal(
    offer ? "probeTitle" : "preview",
    list + fees + actions(offer ? "probeNow" : "run"),
    async () => {
      const amount = $("budget").value;
      const request = { ...body, limits: { budget_usd: amount } };
      if (offer) {
        if (!$("approveOnce").checked || !(Number(amount) > 0))
          throw Error("INVALID_APPROVAL");
        request.approval = { plan_id: offer.plan_id, estimate_usd: amount };
      } else if (
        mode !== "connect" &&
        Number(plan.known_usd) > 0 &&
        (Number(amount) <= 0 || !cap)
      )
        throw Error("budget_exceeded");
      const submit = $("modal").querySelector(".primary");
      if (submit.disabled) return;
      submit.disabled = true;
      $("cancel").disabled = true;
      $("close").disabled = true;
      try {
        const run = await api("checks", "POST", request, {
          "Idempotency-Key": key,
        });
        await progress(run.id);
      } finally {
        if (submit.isConnected) {
          submit.disabled = false;
          $("close").disabled = $("cancel").disabled = false;
        }
      }
    },
  );
  if (offer) {
    const submit = $("modal").querySelector(".primary");
    const sync = () => {
      submit.disabled =
        !$("approveOnce").checked || !$("budget").checkValidity();
    };
    $("budget").oninput = () => {
      $("approveOnce").checked = false;
      sync();
    };
    $("approveOnce").onchange = sync;
    sync();
  }
}
function reportCheck(run) {
  if (run.state !== "completed") return notify(run.state);
  const last = run.results.at(-1);
  if (run.count === 1 && last?.stage === "use") {
    if (last.stale) return notify("stale_connection", true);
    if (last.status === "usable") return notify("probeUnlock");
    return notify(
      t(last.status) +
        (last.reason !== last.status ? " · " + t(last.reason) : ""),
      true,
    );
  }
  const fields = {
    success: "probeSuccess",
    failed: "probeFailed",
    skipped: "skipped",
    pending: "pending",
    cancelled: "cancelled",
  };
  const counts = Object.entries(fields)
    .filter(([k]) => k === "success" || run.summary[k])
    .map(([k, label]) => t(label) + ": " + run.summary[k])
    .join(" · ");
  notify(counts, run.summary.success !== run.count);
}
async function progress(id) {
  activeRun = id;
  modal(
    "progress",
    '<progress id="progress"></progress><span id="counter"></span>' +
      btn("stop", "cancel"),
  );
  on("stop", () => api("checks/" + id + "/cancel", "POST"));
  while (activeRun === id) {
    const r = await api("checks/" + id);
    if (!["running", "queued"].includes(r.state)) {
      activeRun = null;
      const current = $("progress");
      if (
        r.count === 1 &&
        r.results.at(-1)?.status === "usable" &&
        filter &&
        filter !== "usable"
      ) {
        filter = "";
        offset = 0;
      }
      try {
        await load();
      } finally {
        if (current && current === $("progress") && dialog.open) dialog.close();
      }
      reportCheck(r);
      return;
    }
    const total = r.count * (r.input.mode === "both" ? 2 : 1);
    if ($("progress")) {
      $("progress").max = total;
      $("progress").value = r.results.length;
      $("counter").textContent = r.results.length + " / " + total;
    }
    await new Promise((resolve) => setTimeout(resolve, 350));
  }
}
if (token) {
  try {
    await load();
  } catch (e) {
    notify(e.message, true);
  }
} else login();
