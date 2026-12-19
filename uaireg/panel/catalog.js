// Public facts and account authority deliberately have separate views.
let vendor = "openai",
  vendorQuery = "",
  kind = "",
  search = "",
  operation = "",
  offset = 0,
  account = "",
  generation = 0;
const size = 8;
const brands = {
  openai: "AI",
  anthropic: "An",
  gemini: "G",
  openrouter: "OR",
  deepseek: "DS",
  mistral: "M",
  groq: "Gq",
  xai: "x",
  azure: "Az",
  bedrock: "AW",
  vertex: "V",
  cohere: "Co",
  nvidia: "N",
  qwen: "Q",
  huggingface: "HF",
  lmstudio: "LM",
  ollama: "Ol",
};
export async function renderDirectory(ctx) {
  const {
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
    go,
  } = ctx;
  const view = ++generation;
  const names = new Map(directory.providers.map((p) => [p.provider_id, p]));
  if (vendor && !names.has(vendor)) vendor = "openai";
  const count = (x) =>
    new Intl.NumberFormat(lang === "ar" ? "ar-EG" : "en-US").format(x);
  const fmt = (x) => (x === null || x === undefined ? "—" : count(x));
  const cost = (x) =>
    x === null || x === undefined
      ? "—"
      : "$" + x.toLocaleString("en-US", { maximumFractionDigits: 8 });
  const stamp = new Date(directory.fetched_at).toLocaleDateString(lang, {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
  const link = (url, key) =>
    url && /^https:\/\//.test(url)
      ? '<a target="_blank" rel="noopener noreferrer" href="' +
        esc(url) +
        '">' +
        t(key) +
        " ↗</a>"
      : "";
  const logo = (p) =>
    '<span dir="ltr" aria-hidden="true" class="monogram hue' +
    ((p.provider_id.charCodeAt(0) + p.provider_id.length) % 7) +
    '">' +
    esc(
      Object.hasOwn(brands, p.provider_id)
        ? brands[p.provider_id]
        : p.name.slice(0, 2).toUpperCase(),
    ) +
    "</span>";
  const accounts = (pid) => connections.filter((c) => c.provider === pid);
  const option = (key, v, selected) =>
    '<option value="' +
    esc(v) +
    '" ' +
    (v === selected ? "selected" : "") +
    ">" +
    esc(t(key)) +
    "</option>";
  const active = new Set(
    connections
      .filter((c) => c.provider !== "mock" && c.state === "active")
      .map((c) => c.provider),
  );
  function demoGuide() {
    modal(
      "useWorkspace",
      "<p>" +
        t("workspaceGuide") +
        '</p><code dir="ltr">Start-UAIREG.cmd</code><p>' +
        t("workspaceSteps") +
        "</p>" +
        btn("guideClose", "close", "", "primary"),
    );
    on("guideClose", () => $("dialog").close());
  }
  function review(p) {
    if (boot.simulation) return demoGuide();
    modal(
      "reviewEndpoint",
      "<p>" +
        t("reviewHint") +
        '</p><code dir="ltr">' +
        esc(p.candidate) +
        "</code><label>" +
        t("confirmAddress") +
        '<input type="url" required id="confirmURL" dir="ltr" autocomplete="off"></label>' +
        actions("approveAddress"),
      async () => {
        if ($("confirmURL").value !== p.candidate)
          throw Error("UNTRUSTED_DESTINATION");
        await api("catalog/" + p.provider_id + "/approve", "POST", {
          endpoint: p.candidate,
        });
        $("dialog").close();
        await load();
        notify("approvedAddress");
      },
    );
  }
  function editEndpoint(p, schema) {
    if (boot.simulation) return demoGuide();
    const current = schema.endpoint;
    const original = p.original_endpoint;
    modal(
      "editEndpoint",
      `
      <div class="endpoint-review">
        <div class="endpoint-title">${logo(p)}<div><strong dir="auto">${esc(p.name)}</strong>
        <small>${t("currentEndpoint")}</small></div></div>
        <code dir="ltr">${esc(current)}</code>
      </div>
      <label>${t("newEndpoint")}
        <input type="url" id="baseURL" required maxlength="300" dir="ltr" spellcheck="false" autocomplete="off" value="${esc(current)}">
      </label>
      <div class="endpoint-tools">${btn("restoreEndpoint", "originalEndpoint", "refresh")}
        <small>${t("endpointFormat")}</small></div>
      <label>${t("repeatEndpoint")}
        <input type="url" id="confirmURL" required maxlength="300" dir="ltr" spellcheck="false" autocomplete="off">
      </label>
      <small id="endpointMismatch" role="status" hidden>${t("ENDPOINT_MISMATCH")}</small>
      <p class="endpoint-hint" id="endpointImpact"></p>${actions("confirmAgain")}`,
      async () => {
        if (save.disabled) return;
        const endpoint = field.value.trim();
        if (endpoint !== confirmation.value.trim())
          throw Error("ENDPOINT_MISMATCH");
        save.disabled = true;
        try {
          const updated = await api(
            "catalog/" + p.provider_id + "/endpoint",
            "PUT",
            {
              endpoint,
              expected_endpoint: current,
              confirm_endpoint: confirmation.value.trim(),
            },
          );
          $("dialog").close();
          await load();
          notify(
            updated.endpoint === current ? "confirmedAgain" : "changedEndpoint",
          );
        } finally {
          save.disabled = false;
        }
      },
    );
    const field = $("baseURL"),
      confirmation = $("confirmURL"),
      save = $("modal").querySelector(".primary");
    function sync() {
      const value = field.value.trim(),
        repeat = confirmation.value.trim();
      const same = value === current;
      $("restoreEndpoint").disabled = value === original;
      $("endpointMismatch").hidden = !repeat || value === repeat;
      $("endpointImpact").textContent = t(
        same ? "reconfirmHint" : "endpointImpact",
      );
      save.textContent = t(same ? "confirmAgain" : "saveEndpoint");
      save.disabled = !value || value !== repeat;
    }
    on(
      "baseURL",
      () => {
        confirmation.value = "";
        sync();
      },
      "input",
    );
    on("confirmURL", sync, "input");
    on("restoreEndpoint", () => {
      field.value = original;
      confirmation.value = "";
      sync();
      confirmation.focus();
    });
    sync();
  }
  function moveAccount(c, schema) {
    if (boot.simulation) return demoGuide();
    modal(
      "moveEndpoint",
      `<strong dir="auto">${esc(c.name)}</strong>
      <div>${t("accountEndpoint")}<code dir="ltr">${esc(c.endpoint)}</code></div>
      <div>${t("currentEndpoint")}<code dir="ltr">${esc(schema.endpoint)}</code></div>
      <p class="endpoint-hint">${t("moveEndpointHint")}</p>
      <label>${t("keyForEndpoint")}<input type="password" autocomplete="new-password" dir="ltr" required maxlength="4096" id="moveKey"></label>
      ${actions("confirmMove")}`,
      async () => {
        const save = $("modal").querySelector(".primary");
        if (save.disabled) return;
        save.disabled = true;
        const api_key = $("moveKey").value;
        $("moveKey").value = "";
        try {
          await api("connections/" + c.id + "/rebind", "POST", {
            endpoint: schema.endpoint,
            version: c.version,
            api_key,
          });
          $("dialog").close();
          await load();
          notify("movedAccount");
        } finally {
          save.disabled = false;
        }
      },
    );
  }
  function add(p) {
    if (boot.simulation) return demoGuide();
    if (p.integration === "review") return review(p);
    if (p.integration !== "ready") return notify("referenceHint");
    connection(null, p.provider_id, async (c) => {
      account = c.id;
      await load();
      notify("savedAccount");
    });
  }
  function heading() {
    const stats = [
      ["catalog", "providerCount", directory.provider_count, ""],
      ["box", "modelEntries", directory.model_count, "purple"],
      ["ready", "readyCount", directory.ready_count, "green"],
      ["connections", "linkedProviders", active.size, "orange"],
    ];
    main.innerHTML =
      '<div class="heading directory-title"><div><h1>' +
      t("catalog") +
      "</h1><p>" +
      t("directoryIntro") +
      '</p></div><div class="actions">' +
      (boot.simulation
        ? btn("workspaceGuide", "useWorkspace", "key", "primary")
        : btn("sync", "refreshCatalog", "refresh", "primary")) +
      "</div></div>" +
      '<div class="stats directory-stats">' +
      stats
        .map(
          ([ic, key, n, color]) =>
            '<div class="stat">' +
            tile(ic, color) +
            "<div><small>" +
            t(key) +
            "</small><strong>" +
            count(n) +
            "</strong></div></div>",
        )
        .join("") +
      "</div>" +
      '<div class="explorer"><section class="card chooser"><div class="finder"><h2>' +
      t("providerCount") +
      '</h2><label class="control">' +
      icon("search") +
      '<input id="vendorQuery" type="search" aria-label="' +
      t("findProvider") +
      '" placeholder="' +
      t("findProvider") +
      '" value="' +
      esc(vendorQuery) +
      '"></label>' +
      '<select id="vendorKind" aria-label="' +
      t("integration") +
      '">' +
      [
        ["everyProvider", ""],
        ["readyCount", "ready"],
        ["review", "review"],
        ["reference", "reference"],
        ["linkedProviders", "linked"],
      ]
        .map(([label, v]) => option(label, v, kind))
        .join("") +
      "</select></div>" +
      '<button id="everyModel" class="every" type="button">' +
      icon("globe") +
      t("allModelsTab") +
      icon("next") +
      '</button><div id="vendors" class="vendor-list" aria-label="' +
      t("providerCount") +
      '"></div></section>' +
      '<section class="card catalog-right" id="vendorDetails"></section></div>' +
      '<div class="catalog-credit"><span>' +
      t("catalogSource") +
      ': <a href="https://models.dev/" target="_blank" rel="noreferrer">Models.dev</a> · ' +
      esc(stamp) +
      "</span><span>" +
      t("estimateNote") +
      "</span></div>";
    on("workspaceGuide", demoGuide);
    on("sync", async (e) => {
      const button = e.currentTarget;
      button.disabled = true;
      button.textContent = t("syncing");
      try {
        await api("catalog/refresh", "POST");
        offset = 0;
        await load();
        notify("catalogUpdated");
      } finally {
        button.disabled = false;
        button.innerHTML = icon("refresh") + t("refreshCatalog");
      }
    });
    on(
      "vendorQuery",
      () => {
        vendorQuery = $("vendorQuery").value;
        list(true);
      },
      "input",
    );
    on(
      "vendorKind",
      () => {
        kind = $("vendorKind").value;
        list(true);
      },
      "change",
    );
    on("everyModel", () => pick(""));
  }
  function list(reset = false) {
    const target = $("vendors");
    const y = reset ? 0 : target.scrollTop;
    const q = vendorQuery.trim().toLowerCase();
    const filtered = directory.providers.filter(
      (p) =>
        (!kind ||
          (kind === "linked"
            ? active.has(p.provider_id)
            : p.integration === kind)) &&
        [p.name, p.source_name, p.provider_id, p.source_id].some((v) =>
          v?.toLowerCase().includes(q),
        ),
    );
    target.innerHTML =
      filtered
        .map(
          (p) =>
            '<button type="button" aria-pressed="' +
            (vendor === p.provider_id) +
            '" data-vendor="' +
            esc(p.provider_id) +
            '">' +
            logo(p) +
            '<span class="vendor-name" dir="auto">' +
            esc(p.name) +
            "</span>" +
            (active.has(p.provider_id)
              ? '<span class="linked" title="' +
                t("linkedProviders") +
                '">' +
                icon("ready") +
                "</span>"
              : "") +
            '<span class="total">' +
            count(p.model_count) +
            "</span></button>",
        )
        .join("") || '<p class="empty">' + t("empty") + "</p>";
    target.scrollTop = y;
    $("everyModel").setAttribute("aria-pressed", String(!vendor));
    target.onclick = (e) => {
      const item = e.target.closest("[data-vendor]");
      if (item) pick(item.dataset.vendor).catch((x) => notify(x.message, true));
    };
  }
  async function pick(pid) {
    vendor = pid;
    account = "";
    search = "";
    operation = "";
    offset = 0;
    for (const el of $("vendors").children)
      el.setAttribute("aria-pressed", String(el.dataset.vendor === vendor));
    $("everyModel").setAttribute("aria-pressed", String(!vendor));
    await details();
  }
  let queryId = 0;
  async function details() {
    const p = names.get(vendor),
      schema = providers.find((x) => x.provider_id === vendor);
    const matches = accounts(vendor);
    if (!matches.some((c) => c.id === account)) account = matches[0]?.id || "";
    const c = matches.find((c) => c.id === account);
    const isReady = p?.integration === "ready";
    const editable = !!(
      isReady &&
      p.original_endpoint &&
      schema?.endpoint &&
      !boot.simulation
    );
    const mismatch = editable && c && c.endpoint !== schema.endpoint;
    const destination = editable
      ? `<div class="catalog-endpoint">
        <small>${t("currentEndpoint")}</small><bdi dir="ltr" id="approvedURL">${esc(schema.endpoint)}</bdi>
        </div>`
      : "";
    const accountNote = mismatch
      ? `<div class="endpoint-note"><div>
        <strong>${t("differentEndpoint")}</strong>
        <bdi dir="ltr" id="boundURL">${esc(c.endpoint)}</bdi></div>
        ${btn("accountMove", "moveEndpoint", "connections")}</div>`
      : "";
    const action =
      p?.integration === "review"
        ? "reviewEndpoint"
        : schema?.auth.fields.length
          ? "addKey"
          : "add";
    const canList = p?.discovery !== "manual";
    const identity = p
      ? '<div class="identity">' +
        logo(p) +
        '<div><h2 id="vendorTitle" dir="auto">' +
        esc(p.name) +
        '</h2><small dir="ltr">' +
        esc(p.provider_id) +
        " · " +
        count(p.model_count) +
        " " +
        t("models") +
        "</small></div></div>"
      : '<h2 id="vendorTitle">' + t("allModelsTab") + "</h2>";
    const status = p
      ? '<span class="pill ' +
        (isReady ? "good" : p.integration === "review" ? "orange" : "") +
        '">' +
        t(isReady ? "connectorReady" : p.integration) +
        "</span>"
      : "";
    let accountHtml = "";
    if (p && c) {
      const selector =
        '<select id="account" aria-label="' +
        t("connection") +
        '">' +
        matches
          .map(
            (x) =>
              '<option value="' +
              esc(x.id) +
              '" ' +
              (account === x.id ? "selected" : "") +
              ">" +
              esc(x.name) +
              "</option>",
          )
          .join("") +
        "</select>";
      accountHtml =
        '<div class="account-actions">' +
        selector +
        '<span class="pill ' +
        (c.state === "active" ? "good" : "") +
        '">' +
        esc(
          t(
            c.state === "active"
              ? c.has_key
                ? "stored"
                : "activeState"
              : c.state,
          ),
        ) +
        "</span>" +
        (c.state === "active" && canList
          ? btn("accountTest", "checkConnect", "connections") +
            btn("accountFetch", "fetch", "refresh")
          : "") +
        (c.has_key ? btn("accountRotate", "rotate", "key") : "") +
        btn("accountOpen", "accountModels", "registry") +
        "</div>";
    }
    const note = !p
      ? "globalHint"
      : p.integration === "reference"
        ? "referenceHint"
        : p.integration === "review"
          ? "candidateHint"
          : !canList
            ? "manualHint"
            : !p.model_count
              ? "localHint"
              : !c
                ? "publicHint"
                : "accountHint";
    $("vendorDetails").innerHTML =
      '<div class="catalog-head" data-id="' +
      esc(vendor) +
      '"><div class="vendor-top">' +
      identity +
      status +
      '<span class="grow"></span>' +
      (editable ? btn("editEndpoint", "editEndpoint", "edit") : "") +
      (p && p.integration !== "reference"
        ? btn("vendorAdd", action, isReady ? "add" : "connections", "primary")
        : "") +
      "</div>" +
      '<div class="catalog-links">' +
      link(schema?.docs_url, "documentation") +
      link(schema?.key_url, "getKey") +
      link(schema?.pricing_url, "pricing") +
      "</div>" +
      destination +
      '<p class="hint">' +
      t(note) +
      "</p>" +
      accountHtml +
      accountNote +
      "</div>" +
      '<div class="catalog-search"><label class="control">' +
      icon("search") +
      '<input type="search" id="modelQuery" value="' +
      esc(search) +
      '" aria-label="' +
      t("findModels") +
      '" placeholder="' +
      t("findModels") +
      '"></label>' +
      '<select id="modelOperation" aria-label="' +
      t("operation") +
      '">' +
      [
        "",
        "chat",
        "embeddings",
        "image",
        "video",
        "audio",
        "transcription",
        "unknown",
      ]
        .map((v) => option(v || "anyOperation", v, operation))
        .join("") +
      '</select></div><div id="modelList" aria-live="polite"></div>';
    on("vendorAdd", () => add(p));
    on("editEndpoint", () => editEndpoint(p, schema));
    on("accountMove", () => moveAccount(c, schema));
    on(
      "account",
      async () => {
        account = $("account").value;
        await details();
      },
      "change",
    );
    on("accountRotate", () =>
      connection(c, null, async () => {
        await load();
        notify("savedAccount");
      }),
    );
    on("accountTest", async (e) => {
      const b = e.currentTarget;
      b.disabled = true;
      try {
        const res = await api("connections/" + c.id + "/test", "POST");
        await load();
        notify(res.status);
      } finally {
        b.disabled = false;
      }
    });
    on("accountFetch", async (e) => {
      const b = e.currentTarget;
      b.disabled = true;
      try {
        const result = await api("connections/" + c.id + "/discover", "POST");
        if (result.complete && result.target_ids.length)
          await go("registry", result.target_ids);
        else {
          await load();
          notify(result.reason || "empty", true);
        }
      } finally {
        b.disabled = false;
      }
    });
    on("accountOpen", () => {
      const ids = rows
        .filter((r) => r.connection_id === c.id)
        .map((r) => r.target_id);
      return ids.length ? go("registry", ids) : notify("noLinked");
    });
    let debounce;
    on(
      "modelQuery",
      () => {
        search = $("modelQuery").value;
        offset = 0;
        clearTimeout(debounce);
        const seq = ++queryId;
        debounce = setTimeout(() => {
          if (generation === view && $("modelList") && seq === queryId)
            models().catch((e) => notify(e.message, true));
        }, 180);
      },
      "input",
    );
    on(
      "modelOperation",
      () => {
        operation = $("modelOperation").value;
        offset = 0;
        return models();
      },
      "change",
    );
    await models();
  }
  async function models() {
    const id = ++queryId;
    const params = new URLSearchParams({
      offset: String(offset),
      limit: String(size),
      q: search,
    });
    if (vendor) params.set("provider", vendor);
    if (operation) params.set("operation", operation);
    const result = await api("catalog/models?" + params);
    if (view !== generation || id !== queryId || !$("modelList")) return;
    const { items, total } = result;
    const display = (m, i) => {
      const owner = names.get(m.provider_id);
      const linked = rows.find(
        (r) => r.connection_id === account && r.model === m.model,
      );
      return (
        '<tr class="catalog-model"><td><button class="model-name" type="button" id="modelInfo' +
        i +
        '"><bdi>' +
        esc(m.display_name) +
        '</bdi></button><small dir="ltr">' +
        (vendor ? "" : esc(owner?.name) + " · ") +
        esc(m.model) +
        "</small>" +
        (linked
          ? '<small class="linked">' + esc(t(linked.use.status)) + "</small>"
          : "") +
        (m.status
          ? '<small class="muted">' + esc(t(m.status)) + "</small>"
          : "") +
        "</td><td>" +
        esc(t(m.operation)) +
        '</td><td dir="ltr">' +
        fmt(m.context) +
        '</td><td><span dir="ltr">' +
        cost(m.cost.input) +
        " / " +
        cost(m.cost.output) +
        '</span></td><td><button class="icon" id="detail' +
        i +
        '" title="' +
        t("details") +
        '" aria-label="' +
        t("details") +
        " " +
        esc(m.display_name) +
        '">' +
        icon("next") +
        "</button></td></tr>"
      );
    };
    $("modelList").innerHTML =
      (items.length
        ? '<div class="scroll"><table><thead><tr>' +
          ["model", "operation", "context", "inOut"]
            .map((k) => '<th scope="col">' + t(k) + "</th>")
            .join("") +
          "<th></th></tr></thead><tbody>" +
          items.map(display).join("") +
          "</tbody></table></div>"
        : '<p class="empty">' + t("empty") + "</p>") +
      '<div class="foot"><span>' +
      t("showing") +
      " " +
      count(items.length ? offset + 1 : 0) +
      "–" +
      count(offset + items.length) +
      " " +
      t("of") +
      " " +
      count(total) +
      '</span><div class="actions">' +
      btn("prevCatalog", "", "previous", "icon") +
      btn("nextCatalog", "", "next", "icon") +
      "</div></div>";
    $("prevCatalog").disabled = offset === 0;
    $("nextCatalog").disabled = offset + size >= total;
    $("prevCatalog").setAttribute("aria-label", t("previous"));
    $("nextCatalog").setAttribute("aria-label", t("next"));
    on("prevCatalog", () => {
      offset -= size;
      return models();
    });
    on("nextCatalog", () => {
      offset += size;
      return models();
    });
    items.forEach((m, i) => {
      on("modelInfo" + i, () => detail(m));
      on("detail" + i, () => detail(m));
    });
  }
  function detail(m) {
    const p = names.get(m.provider_id);
    const c = accounts(m.provider_id).find(
      (x) => x.id === account && x.state === "active",
    );
    const canImport = c && m.selectable && p.provider_id !== "azure";
    const mainAction = !vendor
      ? btn("focusVendor", "viewProvider", "catalog", "primary")
      : canImport
        ? btn("linkModel", "linkModel", "add", "primary")
        : !c && p.integration !== "reference"
          ? btn(
              "detailAdd",
              p.integration === "review" ? "reviewEndpoint" : "add",
              "add",
              "primary",
            )
          : "";
    const values = [
      ["provider", p.name],
      ["family", m.family],
      ["modelKind", t(m.kind)],
      ["canonicalId", m.canonical_id],
      ["inputs", m.inputs.map(t).join(", ")],
      ["outputs", m.outputs.map(t).join(", ")],
      ["context", fmt(m.context)],
      ["inputLimit", fmt(m.input_limit)],
      ["outputLimit", fmt(m.output_limit)],
      ["inputPrice", cost(m.cost.input)],
      ["outputPrice", cost(m.cost.output)],
      ["releaseDate", m.release_date],
      ["updated", m.updated],
      ...Object.entries(m.capabilities).map(([key, value]) => [
        key,
        t(value == null ? "unknown" : value ? "yes" : "no"),
      ]),
    ];
    modal(
      m.display_name,
      '<code dir="ltr">' +
        esc(m.model) +
        "</code>" +
        (m.description
          ? '<p dir="auto" class="model-description">' +
            esc(m.description) +
            "</p>"
          : "") +
        '<dl class="properties">' +
        values
          .map(
            ([k, v]) =>
              "<div><dt>" +
              esc(t(k)) +
              "</dt><dd>" +
              esc(v || "—") +
              "</dd></div>",
          )
          .join("") +
        "</dl>" +
        "<small>" +
        t("estimateNote") +
        "</small>" +
        (c
          ? "<p>" + t("connection") + ": <b>" + esc(c.name) + "</b></p>"
          : "") +
        (p.provider_id === "azure"
          ? "<p>" + t("deploymentHint") + "</p>"
          : "") +
        '<div class="actions">' +
        mainAction +
        (canImport && p.discovery !== "manual"
          ? btn("linkCheck", "linkCheck", "connections")
          : "") +
        "</div>",
    );
    on("focusVendor", async () => {
      $("dialog").close();
      vendorQuery = "";
      kind = "";
      $("vendorQuery").value = "";
      $("vendorKind").value = "";
      list();
      await pick(p.provider_id);
      $("vendors")
        .querySelector("[aria-pressed=true]")
        ?.scrollIntoView({ block: "nearest" });
    });
    on("detailAdd", () => {
      $("dialog").close();
      add(p);
    });
    async function bind(check) {
      const result = await api("connections/" + c.id + "/catalog", "POST", {
        provider: p.provider_id,
        model_ids: [m.model],
      });
      $("dialog").close();
      if (check) {
        const batch = await api(
          "checks",
          "POST",
          {
            mode: "connect",
            scope: { type: "model", target_id: result.target_ids[0] },
          },
          { "Idempotency-Key": crypto.randomUUID() },
        );
        await go("checks");
        notify(batch.state);
      } else await go("registry", result.target_ids);
    }
    on("linkModel", () => bind(false));
    on("linkCheck", () => bind(true));
  }
  heading();
  list();
  await details();
}
