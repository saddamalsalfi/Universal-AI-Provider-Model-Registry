// Smart group counts, membership and action scope all come from the registry snapshot.
const sections = {
  provider: "globe",
  company: "workspace",
  type: "registry",
  price: "price",
  connection: "connections",
  active: "ready",
  personal: "favorite",
  capability: "box",
  health: "active",
  account: "key",
  custom: "groups",
};
export function displayGroup(g, lang) {
  return g.label?.[lang] || g.id;
}
export function groupOptions(groups, selected, lang, t, esc) {
  return Object.keys(sections)
    .map((category) => {
      const subset = groups.filter((g) => g.category === category);
      if (!subset.length) return "";
      return (
        '<optgroup label="' +
        esc(t("section_" + category)) +
        '">' +
        subset
          .map(
            (g) =>
              '<option value="' +
              esc(g.id) +
              '" ' +
              (g.id === selected ? "selected" : "") +
              ">" +
              esc(displayGroup(g, lang)) +
              " (" +
              g.count +
              ")</option>",
          )
          .join("") +
        "</optgroup>"
      );
    })
    .join("");
}
export function renderGroups({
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
  open,
}) {
  const title = (g) => esc(displayGroup(g, lang));
  const count = (n) => n.toLocaleString(lang);
  let category = "all";
  const shortcuts = [
    ["auto.connection.reachable", "connections", "green"],
    ["auto.active.ready", "ready", ""],
    ["auto.active.system", "workspace", "purple"],
    ["auto.personal.favorite", "favorite", "rose"],
  ];
  const cards = shortcuts
    .map(([id, ic, c]) => {
      const g = groups.find((g) => g.automatic && g.key === id);
      return !g
        ? ""
        : '<button class="stat" data-open="' +
            esc(g.id) +
            '">' +
            tile(ic, c) +
            "<span><small>" +
            title(g) +
            "</small><strong>" +
            count(g.count) +
            "</strong></span>" +
            icon("next") +
            "</button>";
    })
    .join("");
  main.innerHTML =
    '<div class="heading"><div><h1>' +
    t("groups") +
    "</h1><p>" +
    t("groupsHint") +
    '</p></div><div class="actions">' +
    btn("refresh", "refresh", "refresh") +
    btn("create", "create", "add", "primary") +
    "</div></div>" +
    '<div class="stats group-summary">' +
    cards +
    '</div><div class="groups-layout">' +
    '<section class="card group-nav" aria-label="' +
    t("categories") +
    '"><h2>' +
    t("categories") +
    '</h2><div id="families"></div></section>' +
    '<section class="card group-content"><div class="bar"><label class="control">' +
    icon("search") +
    '<input id="groupSearch" type="search" aria-label="' +
    t("findGroup") +
    '" placeholder="' +
    t("findGroup") +
    '"></label>' +
    '<label class="hide-empty"><input type="checkbox" id="hideEmpty">' +
    t("hideEmpty") +
    '</label><small id="groupCount" aria-live="polite"></small></div><div id="directoryGroups"></div></section></div>';
  function draw() {
    const query = $("groupSearch").value.trim().toLocaleLowerCase();
    const matches = groups.filter(
      (g) =>
        (!$("hideEmpty").checked || g.count) &&
        [g.id, g.label.en, g.label.ar, t("section_" + g.category)].some((v) =>
          v.toLocaleLowerCase().includes(query),
        ),
    );
    const visible = matches.filter(
      (g) => category === "all" || g.category === category,
    );
    $("groupCount").textContent = t("groups") + ": " + count(visible.length);
    $("families").innerHTML = Object.entries({ all: "groups", ...sections })
      .map(([id, ic]) => {
        const n = matches.filter(
          (g) => id === "all" || id === g.category,
        ).length;
        return (
          '<button data-section="' +
          id +
          '" aria-pressed="' +
          (category === id) +
          '">' +
          icon(ic) +
          t("section_" + id) +
          "<span>" +
          count(n) +
          "</span></button>"
        );
      })
      .join("");
    $("directoryGroups").innerHTML =
      Object.keys(sections)
        .map((id) => {
          const members = visible.filter((g) => g.category === id);
          if (!members.length) return "";
          const note = t("info_" + id);
          return (
            '<section class="group-block"><h2>' +
            t("section_" + id) +
            "</h2>" +
            (note === "info_" + id ? "" : "<p>" + esc(note) + "</p>") +
            '<div class="group-tiles">' +
            members
              .map(
                (g) =>
                  '<div class="group-item">' +
                  '<button type="button" data-open="' +
                  esc(g.id) +
                  '" title="' +
                  esc(g.id) +
                  '">' +
                  "<bdi>" +
                  title(g) +
                  '</bdi><span class="group-total ' +
                  (g.count ? "populated" : "") +
                  '">' +
                  count(g.count) +
                  "</span>" +
                  icon("next") +
                  "</button>" +
                  (g.automatic
                    ? ""
                    : '<button class="remove-group" data-remove="' +
                      esc(g.id) +
                      '">' +
                      t("remove") +
                      "</button>") +
                  "</div>",
              )
              .join("") +
            "</div></section>"
          );
        })
        .join("") || '<div class="empty">' + t("empty") + "</div>";
  }
  on("families", (e) => {
    const chosen = e.target.closest("[data-section]");
    if (!chosen) return;
    category = chosen.dataset.section;
    draw();
    if ($("directoryGroups").getBoundingClientRect().top < 0)
      $("directoryGroups").closest(".card").scrollIntoView();
    $("families")
      .querySelector("[aria-pressed=true]")
      .focus({ preventScroll: true });
  });
  const click = async (e) => {
    const link = e.target.closest("[data-open]");
    if (link) return open(link.dataset.open);
    const remove = e.target.closest("[data-remove]");
    if (remove && confirm(t("remove") + " " + remove.dataset.remove + "?")) {
      await api(
        "groups/" + encodeURIComponent(remove.dataset.remove),
        "DELETE",
      );
      await load();
    }
  };
  main.querySelector(".group-summary").id = "shortcuts";
  on("shortcuts", click);
  on("directoryGroups", click);
  on("groupSearch", draw, "input");
  on("hideEmpty", draw, "change");
  on("refresh", load);
  on("create", () =>
    modal(
      "create",
      field(
        "newGroup",
        "text",
        "newGroup",
        'required maxlength="80" pattern="[A-Za-z0-9][A-Za-z0-9_.\\-]*"',
      ) +
        '<div class="custom-members">' +
        rows
          .map(
            (r, i) =>
              '<label><input type="checkbox" id="member' +
              i +
              '" ' +
              (selected.has(r.target_id) ? "checked" : "") +
              "><bdi>" +
              esc(r.model) +
              " · " +
              esc(r.connection) +
              "</bdi></label>",
          )
          .join("") +
        "</div>" +
        actions(),
      async () => {
        const ids = rows
          .filter((r, i) => $("member" + i).checked)
          .map((r) => r.target_id);
        if (!ids.length) throw Error("pick");
        await api("groups", "POST", {
          name: $("newGroup").value,
          selected: ids,
        });
        dialog.close();
        await load();
      },
    ),
  );
  draw();
}
