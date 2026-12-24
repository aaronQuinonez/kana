// Las rutas indican qué pantalla se muestra. El estado académico vive en SQLite.
const main = document.querySelector("#main");
const message = document.querySelector("#message");
const preview = document.body.hasAttribute("data-preview");
const routes = {
  "/vocabulario": vocabulary, "/mis-palabras": myWords,
  "/": home, "/practica": practice, "/progreso": progress,
  "/ajustes": settings, "/nivel": placement, "/sesion": resume,
};
const groups = {
  base: "Básicos", dakuten: "Dakuten", handakuten: "Handakuten",
  yoon: "Yōon", "yoon-voiced": "Yōon sonoros", extended: "Extendidas",
};
const scripts = {hiragana: "Hiragana", katakana: "Katakana"};
const instructions = {
  V1: "Elige el significado de esta palabra.",
  V2: "Elige la lectura en kana.",
  V3: "Escribe la lectura en rōmaji.",
  recognize: "Elige el rōmaji de este kana.",
  recall: "Elige el kana que corresponde a este rōmaji.",
  write: "Escribe el rōmaji de este kana.",
};

// screen guarda la pregunta o el resultado que se ve en la sesión actual.
let chosenLesson = 1;
let screen = null;
let busy = false;             // Evita procesar dos clics en la misma acción.
let revision = 0;             // Permite descartar respuestas de una pantalla anterior.
let messageTimer = 0;         // Identificador del temporizador del aviso breve.

function el(tag, className = "", content = "") {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (content) element.textContent = content;
  return element;
}

function link(label, href, className = "") {
  const item = el("a", className, label);
  item.href = routeUrl(href);
  item.dataset.route = "";
  return item;
}

function button(label, action, className = "button primary") {
  const item = el("button", className, label);
  item.type = "button";
  item.addEventListener("click", action);
  return item;
}

function heading(title, description) {
  const section = el("div", "page-heading");
  section.append(el("h1", "", title), el("p", "muted", description));
  return section;
}

function kana(text, className = "") {
  const symbol = el("span", className, text);
  symbol.lang = "ja";
  return symbol;
}

function panel(title, className = "panel") {
  const element = el("section", className);
  element.append(el("h2", "", title));
  return element;
}

async function api(path, method = "GET", data = undefined) {
  if (preview) {
    const {previewRequest} = await import("../../demo/api.js");
    return previewRequest(path, method, data);
  }
  const response = await fetch(`/api${path}`, {
    method,
    headers: data === undefined ? {} : {"Content-Type": "application/json"},
    body: data === undefined ? undefined : JSON.stringify(data),
  });
  const body = await response.json();
  if (!response.ok) {
    const error = new Error(typeof body.detail === "string" ? body.detail : "Revisa los datos e inténtalo otra vez.");
    error.status = response.status;
    throw error;
  }
  return body;
}

function notify(text, error = false) {
  window.clearTimeout(messageTimer);
  message.hidden = false;
  message.setAttribute("role", error ? "alert" : "status");
  message.textContent = text;
  messageTimer = window.setTimeout(() => { message.hidden = true; }, 5000);
}

async function action(control, operation) {
  if (busy) return;
  busy = true;
  if (control) control.disabled = true;
  try {
    await operation();
  } catch (error) {
    notify(error.message || "No se pudo acceder al servidor local.", true);
    if (error.status === 409) await go("/");
  } finally {
    if (control) control.disabled = false;
    busy = false;
  }
}

function currentRoute() {
  if (!preview) return location.pathname;
  return location.hash.startsWith("#/") ? location.hash.slice(1) : "/";
}

function routeUrl(path) {
  return preview ? `#${path}` : path;
}

function routeFromLink(anchor) {
  return preview ? anchor.hash.slice(1) : anchor.pathname;
}

function syncNav() {
  for (const anchor of document.querySelectorAll("nav a")) {
    if (routeFromLink(anchor) === currentRoute()) anchor.setAttribute("aria-current", "page");
    else anchor.removeAttribute("aria-current");
  }
}

async function go(path, replace = false) {
  if (currentRoute() !== path) {
    if (replace) history.replaceState({}, "", routeUrl(path));
    else history.pushState({}, "", routeUrl(path));
  }
  await drawRoute();
}

async function drawRoute() {
  const id = ++revision;
  screen = null;
  syncNav();
  const loading = el("p", "notice", "Cargando…");
  loading.setAttribute("role", "status");
  main.replaceChildren(loading);
  try {
    const view = await (routes[currentRoute()] || home)();
    if (id === revision) {
      main.replaceChildren(view);
      focusView();
    }
  } catch (error) {
    if (id !== revision) return;
    const block = panel("No se pudo cargar la pantalla");
    block.append(el("p", "muted", error.message), button("Reintentar", drawRoute));
    main.replaceChildren(block);
    focusView();
  }
}

function focusView() {
  const focus = main.querySelector("[data-focus]") || main.querySelector("h1") || main;
  if (!focus.matches("input, button, a, [tabindex]")) focus.tabIndex = -1;
  focus.focus();
}

async function start(mode, selection = {}) {
  const page = await api("/sessions", "POST", {mode, ...selection});
  if (currentRoute() !== "/sesion") history.pushState({}, "", routeUrl("/sesion"));
  ++revision;
  syncNav();
  showSession(page);
}

function tile(label, value, detail = "") {
  const item = el("div", "stat-tile");
  item.append(el("span", "stat-label", label), el("strong", "", String(value)));
  if (detail) item.append(el("span", "muted", detail));
  return item;
}

function dateLabel(value) {
  // La API entrega la fecha de estudio local. Usar medianoche local evita mover el día.
  return new Intl.DateTimeFormat("es", {weekday: "long", day: "numeric", month: "long"})
    .format(new Date(`${value}T00:00:00`));
}

async function home() {
  const data = await api("/home");
  const view = el("div", "stack");
  const hero = el("section", "hero");
  hero.append(el("p", "day-label", dateLabel(data.day)));
  hero.append(el("h1", "", "Tu sesión de hoy"));
  const description = data.reviews || data.new
    ? `${data.reviews} repasos + ${data.new} nuevas`
    : "No tienes tarjetas programadas para hoy.";
  hero.append(el("p", "hero-summary", description));
  const controls = el("div", "actions");
  controls.append(data.reviews || data.new
    ? button("Sesión de hoy  →", (event) => action(event.currentTarget, () => start("today")))
    : link("Ir a Práctica", "/practica", "button primary"));
  if (data.due) {
    controls.append(button("Solo repasos", (event) => action(event.currentTarget, () => start("reviews")), "button secondary"));
  }
  hero.append(controls);
  view.append(hero);

  if (data.backlog) {
    view.append(el("p", "notice warning", `Tienes ${data.due} repasos pendientes. Puedes empezar con una sesión solo de repasos.`));
  }
  if (!data.placement_done) {
    const level = panel("Prueba de nivel");
    level.append(el("p", "muted", "Coloca los kana básicos en el cajón que corresponde a tus respuestas."),
      link("Ir a la prueba", "/nivel", "button secondary"));
    view.append(level);
  }
  const stats = el("div", "stats-row");
  stats.append(tile("Racha", data.streak, data.streak === 1 ? "día seguido" : "días seguidos"),
    tile("Repasos pendientes", data.due),
    tile("Nuevas en esta sesión", data.new, (data.new - data.new_vocab) + " kana · " + data.new_vocab + " palabras"));
  view.append(stats);
  return view;
}

async function placement() {
  const data = await api("/home");
  const view = el("div", "narrow stack");
  view.append(heading("Prueba de nivel", "Hiragana y katakana básicos."));
  const card = panel(data.placement_done ? "Prueba cerrada" : `${data.placement_total} kana, en cualquier orden`);
  if (data.placement_done) {
    card.append(link("Ir a Inicio", "/", "button primary"));
  } else {
    card.append(el("p", "muted", "Escribe el rōmaji de cada kana. Si no lo sabes, puedes pasar a la siguiente pregunta."));
    if (data.placement_seen) card.append(el("p", "", `${data.placement_seen} ya respondidos.`));
    const controls = el("div", "actions");
    controls.append(
      button(data.placement_seen ? "Continuar la prueba" : "Empezar la prueba",
        (event) => action(event.currentTarget, () => start("placement"))),
      button("Saltar", (event) => action(event.currentTarget, async () => {
        await api("/placement/skip", "POST");
        await go("/");
      }), "button secondary"),
    );
    card.append(controls);
  }
  view.append(card);
  return view;
}

function filters(title, values, selected) {
  const field = el("fieldset", "filter-field");
  field.append(el("legend", "", title));
  for (const [value, label] of Object.entries(values)) {
    const wrapper = el("label", "filter");
    const input = el("input");
    input.type = "checkbox";
    input.value = value;
    input.checked = selected.includes(value);
    wrapper.append(input, el("span", "", label));
    field.append(wrapper);
  }
  return field;
}

function checked(field) {
  return Array.from(field.querySelectorAll("input:checked"), (input) => input.value);
}

async function practice() {
  const data = await api("/progress");
  const view = el("div", "stack");
  view.append(heading("Práctica libre", "Puedes practicar incluso las lecciones bloqueadas. Cada respuesta cuenta para el repaso."));
  const regular = panel("Elige los grupos");
  const scriptField = filters("Silabarios", scripts, Object.keys(scripts));
  const groupField = filters("Grupos", groups, ["base"]);
  const types = el("div", "actions");
  const lessonNames = Object.fromEntries(data.lessons.map(row => [row.lesson, lessonLabel(row.lesson)]));
  const lessonField = filters("Lecciones", { ...lessonNames, 0: "Mis palabras" }, ["1"]);
  const stuck = filters("Filtrar", {stuck: "Solo atascadas"}, []);
  const typeButtons = new Map();
  let kind;
  function selectType(value) {
    kind = value;
    scriptField.hidden = groupField.hidden = value !== "kana";
    lessonField.hidden = value !== "vocab";
    for (const [key, control] of typeButtons) {
      control.className = key === value ? "button primary" : "button secondary";
      control.setAttribute("aria-pressed", String(key === value));
    }
  }
  for (const [key, label] of [["kana", "Kana"], ["vocab", "Vocabulario"]]) {
    const control = button(label, () => selectType(key));
    typeButtons.set(key, control);
    types.append(control);
  }
  selectType("kana");
  regular.append(types, scriptField, groupField, lessonField, stuck,
    button("Empezar práctica", (event) => action(event.currentTarget, () => start("practice", {
      kind, scripts: checked(scriptField), groups: checked(groupField),
      lessons: checked(lessonField).map(Number), stuck: checked(stuck).length > 0,
    }))));
  const paired = panel("Parecidas");
  paired.append(el("p", "muted", data.confusions.length
    ? `${data.confusions.length} pares registrados en Mis confusiones.`
    : "Aquí aparecerán los kana que confundas al responder."));
  const practicePairs = button("Practicar mis confusiones", (event) => action(event.currentTarget, () => start("similar")), "button secondary");
  practicePairs.disabled = data.confusions.length === 0;
  paired.append(practicePairs);
  const columns = el("div", "two-columns");
  columns.append(regular, paired);
  view.append(columns);
  return view;
}

async function resume() {
  const state = await api("/sessions/current");
  if (state) return sessionView(state);
  const view = panel("Sesión de repaso");
  view.append(el("p", "muted", "Empieza una sesión desde Inicio o Práctica."), link("Ir a Inicio", "/", "button primary"));
  return view;
}

function sessionView(state) {
  screen = state;
  const wrapper = el("div", "narrow stack");
  if (state.stage === "summary") return summaryView(state);
  const header = el("div", "session-header");
  const name = ({placement: "Prueba de nivel", quiz: "Prueba rápida"})[state.mode] || "Sesión de repaso";
  header.append(el("h1", "", name), button("Terminar", (event) => sessionAction(event, "finish"), "button text"));
  const track = el("progress");
  track.max = state.total;
  track.value = state.done;
  track.setAttribute("aria-label", "Tarjetas respondidas");
  const marker = el("div", "progress-label", `${state.done} de ${state.total}`);
  if (state.retry) marker.append(el("span", "muted", " · Reintento"));
  wrapper.append(header, track, marker);

  const card = el("section", "study-card");
  if (state.stage === "intro") {
    card.append(el("p", "study-instruction", "Tarjeta nueva"));
    reveal(card, state);
    card.append(continueButton("Practicar", "present"));
  } else if (state.stage === "feedback") {
    const result = el("p", state.correct ? "result good" : "result bad", state.correct ? "Correcto" : "Incorrecto");
    result.setAttribute("role", "status");
    card.append(result);
    reveal(card, state);
    if (state.mode !== "placement") card.append(el("p", "muted", `Cajón ${state.box}`));
    card.append(continueButton(state.is_last ? "Ver resumen" : "Continuar", "next"));
  } else {
    card.append(el("p", "study-instruction", instructions[state.exercise]));
    if (state.exercise === "V1") card.append(kana(state.prompt, "word-glyph"));
    else if (["V2", "V3"].includes(state.exercise)) card.append(el("div", "meaning", state.prompt));
    else card.append(state.exercise === "recall" ? el("div", "glyph latin", state.prompt) : kana(state.prompt, "glyph"));
    if (state.options.length) card.append(optionButtons(state));
    else card.append(answerForm());
    card.append(button("No sé", (event) => submitAnswer(event.currentTarget, null), "button text"));
  }
  wrapper.append(card);
  return wrapper;
}

function optionButtons(state) {
  const grid = el("div", "option-grid");
  for (const [index, label] of state.options.entries()) {
    const control = button("", (event) => submitAnswer(event.currentTarget, label), "option");
    control.dataset.option = String(index + 1);
    control.append(el("kbd", "", String(index + 1)));
    control.append(["recall", "V2"].includes(state.exercise) ? kana(label, "option-label") : el("span", "", label));
    grid.append(control);
  }
  return grid;
}

function answerForm() {
  const form = el("form", "answer-form");
  const label = el("label", "input-label", "Tu respuesta");
  const input = el("input");
  input.type = "text";
  input.name = "romaji";
  input.required = true;
  input.autocomplete = "off";
  input.autocapitalize = "none";
  input.spellcheck = false;
  input.maxLength = 500;
  input.dataset.focus = "";
  input.placeholder = "Rōmaji";
  const send = el("button", "button primary", "Comprobar");
  send.type = "submit";
  label.append(input);
  form.append(label, send);
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    if (input.value.trim()) submitAnswer(send, input.value.trim());
  });
  return form;
}

function continueButton(label, command) {
  const control = button(label, (event) => sessionAction(event, command));
  control.dataset.continue = "";
  control.dataset.focus = "";
  return control;
}

function showSession(state) {
  main.replaceChildren(sessionView(state));
  focusView();
}

function sessionAction(event, command) {
  return action(event.currentTarget, async () => {
    const state = await api(`/sessions/${screen.session}/${command}`, "POST");
    if (currentRoute() === "/sesion") showSession(state);
  });
}

function submitAnswer(control, answer) {
  return action(control, async () => {
    const state = await api(`/sessions/${screen.session}/answer`, "POST", {token: screen.token, answer});
    if (currentRoute() === "/sesion") showSession(state);
  });
}

function summaryView(state) {
  const view = el("div", "narrow stack");
  view.append(heading(state.attempts ? "Sesión terminada" : "Sesión sin respuestas",
    state.total ? `${state.done} de ${state.total} tarjetas respondidas.` : "No hay tarjetas para esta selección."));
  const stats = el("div", "stats-row");
  stats.append(tile("Aciertos", state.correct, `de ${state.attempts} respuestas`),
    tile("Tarjetas nuevas", state.new), tile("Errores", state.attempts - state.correct));
  view.append(stats);
  if (state.mode === "quiz") {
    if (state.inferred) view.append(el("p", "notice", state.inferred + " palabras adicionales han pasado al cajón " + state.quiz_slow_box + "."));
    view.append(link("Volver a Vocabulario", "/vocabulario", "button secondary fit"));
  }
  if (state.mistakes.length) {
    const mistakes = panel("Lo que más falló");
    const list = el("ul", "record-list");
    for (const row of state.mistakes) {
      const item = el("li");
      item.append(kana(row.word?.reading || row.kana, "record-glyph"), el("span", "", row.word?.es || row.romaji),
        el("strong", "", String(row.count)));
      list.append(item);
    }
    mistakes.append(list);
    view.append(mistakes);
  }
  view.append(link("Volver a Inicio", "/", "button primary fit"));
  return view;
}

function boxLegend(intervals) {
  const legend = el("ul", "legend");
  for (const [box, days] of intervals.entries()) {
    const label = box === 0 ? "Nuevo" : box === intervals.length - 1 ? `Dominado · ${days} d` : `Cajón ${box} · ${days} d`;
    const item = el("li");
    const swatch = el("span", `swatch box-${box}`, String(box));
    swatch.setAttribute("aria-hidden", "true");
    item.append(swatch, el("span", "", label));
    legend.append(item);
  }
  return legend;
}

function kanaGrid(cards, unlocked, script) {
  const section = panel(scripts[script]);
  for (const [group, label] of Object.entries(groups)) {
    const rows = cards.filter((row) => row.script === script && row.group === group);
    if (!rows.length) continue;
    const title = el("h3", "group-title", label);
    if (!unlocked.includes(`${script}:${group}`)) {
      title.append(el("span", "lock-label", " · Nuevas bloqueadas"));
    }
    const grid = el("ul", "kana-grid");
    for (const row of rows) {
      const item = el("li", `kana-cell box-${row.box}`);
      item.title = `${row.kana} · ${row.romaji} · Cajón ${row.box}`;
      item.append(kana(row.kana, "cell-symbol"), el("span", "cell-romaji", row.romaji),
        el("span", "sr-only", `Cajón ${row.box}`));
      grid.append(item);
    }
    section.append(title, grid);
  }
  return section;
}

function progressRecords(data, glyphs) {
  const columns = el("div", "two-columns");
  const failed = panel(`Top ${data.top_failures} más fallados`);
  const pairs = panel("Mis confusiones");
  const count = new Intl.NumberFormat("es");
  const attempts = el("ul", "record-list");
  for (const failure of data.failures) {
    const card = glyphs.get(failure.item_id);
    if (!card) continue;
    const row = el("li");
    row.append(kana(card.kana, "record-glyph"), el("span", "", card.romaji),
      el("strong", "", count.format(failure.count)));
    attempts.append(row);
  }
  failed.append(attempts.childElementCount ? attempts : el("p", "muted", "Todavía no hay errores registrados."));
  const table = el("table");
  const caption = el("caption", "sr-only", "Pares de kana confundidos");
  const head = el("thead");
  const titles = el("tr");
  for (const title of ["Mostrado", "Respondí", "Veces"]) {
    const cell = el("th", "", title);
    cell.scope = "col";
    titles.append(cell);
  }
  head.append(titles);
  const body = el("tbody");
  for (const confusion of data.confusions) {
    const shown = glyphs.get(confusion.shown_id);
    const answered = glyphs.get(confusion.answered_id);
    if (!shown || !answered) continue;
    const row = el("tr");
    for (const item of [shown, answered]) {
      const cell = el("td");
      cell.append(kana(item.kana, "record-glyph"), el("span", "muted", item.romaji));
      row.append(cell);
    }
    row.append(el("td", "", count.format(confusion.count)));
    body.append(row);
  }
  table.append(caption, head, body);
  pairs.append(body.childElementCount ? table : el("p", "muted", "Todavía no hay confusiones registradas."));
  columns.append(failed, pairs);
  return columns;
}

async function progress() {
  const data = await api("/progress");
  const view = el("div", "stack");
  view.append(heading("Progreso", "Los colores indican el cajón de cada kana."));
  const stats = el("div", "stats-row");
  for (const [key, name] of Object.entries(scripts)) {
    const rows = data.cards.filter((row) => row.script === key);
    const mastered = rows.filter((row) => row.box === data.mastered_box).length;
    stats.append(tile(name, `${Math.round(mastered / rows.length * 100)} %`, `${mastered} de ${rows.length} dominados`));
  }
  stats.append(tile("Racha", data.streak, data.streak === 1 ? "día seguido" : "días seguidos"));
  const totals = el("div", "stats-row");
  totals.append(tile("Kana dominados", data.cards.filter(row => row.box === data.mastered_box).length, "de " + data.cards.length),
    tile("Palabras dominadas", data.vocab_mastered, "de " + data.vocab_total),
    tile("Atascadas", data.stuck.length));
  view.append(totals, vocabularyProgress(data), stats, boxLegend(data.intervals));
  for (const key of Object.keys(scripts)) view.append(kanaGrid(data.cards, data.unlocked, key));
  view.append(progressRecords(data, new Map(data.cards.map((row) => [row.id, row]))));
  return view;
}

function numberField(labelText, value, minimum, maximum) {
  const label = el("label", "input-label", labelText);
  const input = el("input");
  input.type = "number";
  input.required = true;
  input.value = value;
  input.min = minimum;
  input.max = maximum;
  label.append(input);
  return {label, input};
}

async function settings() {
  const data = await api("/settings");
  const view = el("div", "stack");
  view.append(heading("Ajustes", "Configura tus sesiones y las copias de tu progreso."));
  const preferences = panel("Sesiones");
  const form = el("form", "settings-form");
  const fresh = numberField("Kana nuevos por día", data.new_per_day, 0, data.new_max);
  const size = numberField("Tamaño de sesión", data.session_size, 1, data.session_max);
  const words = numberField("Palabras nuevas por día", data.new_per_day_vocab, 0, data.new_max);
  const threshold = numberField("Fallos para marcar atascada", data.stuck_threshold, 1, Number.MAX_SAFE_INTEGER);
  const save = el("button", "button primary", "Guardar ajustes");
  save.type = "submit";
  form.append(fresh.label, words.label, size.label, threshold.label, save);
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    action(save, async () => {
      await api("/settings", "PUT", {new_per_day: fresh.input.valueAsNumber, session_size: size.input.valueAsNumber,
        new_per_day_vocab: words.input.valueAsNumber, stuck_threshold: threshold.input.valueAsNumber});
      notify(preview ? "Ajustes aplicados a la demostración." : "Ajustes guardados.");
    });
  });
  preferences.append(form, el("p", "muted", `El día de estudio empieza a las ${String(data.day_starts_hour).padStart(2, "0")}:00.`));
  const backups = panel("Copias de progreso");
  if (!preview) backups.append(el("p", "muted", `Copia local cada ${data.backup_days} días en data/backups/. Se conservan ${data.backup_keep}.`));
  const controls = el("div", "actions");
  const exportLink = el("a", "button secondary", "Exportar JSON");
  exportLink.href = "/api/export";
  const filePicker = el("input");
  filePicker.type = "file";
  filePicker.accept = ".json,application/json";
  filePicker.hidden = true;
  const importButton = button("Importar JSON", () => filePicker.click(), "button secondary");
  filePicker.addEventListener("change", () => action(importButton, async () => {
    const file = filePicker.files[0];
    if (!file) return;
    filePicker.value = "";
    let snapshot;
    try {
      snapshot = JSON.parse(await file.text());
    } catch {
      throw new Error("El archivo seleccionado no contiene JSON válido.");
    }
    if (!window.confirm("¿Reemplazar el progreso, las palabras propias, las notas y los ajustes con esta copia?")) return;
    await api("/import", "POST", snapshot);
    await drawRoute();
    notify("Progreso importado.");
  }));
  if (preview) {
    const exportExample = button("Exportar JSON", () => {}, "button secondary");
    exportExample.disabled = true;
    importButton.disabled = true;
    controls.append(exportExample, importButton);
    if (!preview) backups.append(el("p", "muted", "Las copias se gestionan en la aplicación local."));
  } else {
    controls.append(exportLink, importButton, filePicker);
  }
  backups.append(controls);
  const resetTitle = preview ? "Reiniciar demostración" : "Reiniciar progreso";
  const reset = panel(resetTitle);
  reset.append(el("p", "muted", preview ? "Restaura los datos de ejemplo." : "Vuelve a empezar con los cajones vacíos y la prueba de nivel disponible."),
    button(resetTitle, (event) => action(event.currentTarget, async () => {
      if (!window.confirm(preview ? "¿Restaurar los datos de ejemplo de la demostración?" : "¿Borrar tu progreso, historial, confusiones, palabras propias y notas personales?")) return;
      await api("/reset", "POST", {confirm: true});
      await go(preview ? "/" : "/nivel");
      notify(preview ? "Demostración reiniciada." : "Progreso reiniciado.");
    }), "button danger"));
  view.append(preferences, backups, reset);
  return view;
}

document.addEventListener("click", (event) => {
  if (preview && event.target.closest(".skip-link")) {
    event.preventDefault();
    main.focus();
    return;
  }
  const anchor = event.target.closest("a[data-route]");
  if (!anchor || event.button !== 0 || event.ctrlKey || event.metaKey || event.altKey || event.shiftKey) return;
  event.preventDefault();
  go(routeFromLink(anchor));
});

document.addEventListener("keydown", (event) => {
  if (currentRoute() !== "/sesion" || event.repeat || busy || !screen) return;
  if (event.target.matches("input, textarea, select")) return;
  if (screen.stage === "question" && /^[1-4]$/.test(event.key)) {
    const choice = main.querySelector(`[data-option="${event.key}"]`);
    if (choice) {
      event.preventDefault();
      choice.click();
    }
  }
  if (event.key === "Enter" && !event.target.closest("a, button")) {
    const control = main.querySelector("[data-continue]");
    if (control) {
      event.preventDefault();
      control.click();
    }
  }
});

window.addEventListener("popstate", drawRoute);

// Primer arranque. Si el servidor no responde, la pantalla muestra cómo reintentar.
if (!preview && currentRoute() === "/" && !sessionStorage.getItem("kana.welcome")) {
  try {
    const initial = await api("/home");
    sessionStorage.setItem("kana.welcome", "seen");
    if (!initial.placement_done) history.replaceState({}, "", "/nivel");
  } catch {
    // drawRoute muestra un aviso recuperable en la página.
  }
}
await drawRoute();

function lessonLabel(number) {
  return number ? "L" + String(number).padStart(2, "0") : "Mis palabras";
}

function reveal(card, state) {
  if (!state.word) {
    card.append(kana(state.kana, "glyph"), el("p", "romanization", state.romaji));
    return;
  }
  const word = state.word;
  card.append(kana(word.reading, "word-glyph"), el("p", "meaning", word.es),
    el("p", "muted", word.label + " · " + lessonLabel(word.lesson)));
  if (word.note) card.append(el("p", "personal-note", word.note));
}

function vocabularyProgress(data) {
  const section = el("section", "stack");
  const bars = panel("Vocabulario por lección");
  bars.append(el("p", "muted", "Palabras en el cajón " + data.min_box + " o superior"));
  const grid = el("div", "lesson-grid");
  for (const row of data.lessons) {
    const label = el("label", "lesson-bar");
    const bar = el("progress");
    bar.value = row.passed;
    bar.max = row.total;
    const percent = Math.round(100 * row.passed / row.total);
    label.append(el("strong", "", lessonLabel(row.lesson)), bar, el("span", "", percent + " %"));
    grid.append(label);
  }
  bars.append(grid);
  const columns = el("div", "two-columns");
  for (const [title, entries] of [["Atascadas", data.stuck], ["Palabras más falladas", data.word_failures]]) {
    const group = panel(title);
    if (!entries.length) group.append(el("p", "muted", "Todavía no hay fichas en esta lista."));
    if (entries === data.stuck && entries.length) {
      group.append(button("Practicar atascadas", event => action(event.currentTarget, () => start("stuck"))));
    }
    const list = el("ul", "record-list");
    for (const row of entries) {
      const entry = el("li");
      entry.append(kana(row.word?.reading || row.kana, "record-glyph"), el("span", "", row.word?.es || row.romaji),
        el("strong", "", String(row.count)));
      list.append(entry);
    }
    group.append(list);
    columns.append(group);
  }
  section.append(bars, columns);
  return section;
}

function field(form, title, name, value = "", tag = "input") {
  const label = el("label", "input-label", title);
  const input = el(tag);
  input.name = name;
  input.value = value;
  label.append(input);
  form.append(label);
  return input;
}

function wordForm(categories, word, own, refresh) {
  const form = el("form", "word-form");
  if (own) {
    const reading = field(form, "Lectura en kana", "reading", word?.reading);
    reading.required = true;
    reading.lang = "ja";
    reading.maxLength = 100;
    const meaning = field(form, "Significado en español", "es", word?.es);
    meaning.required = true;
    meaning.maxLength = 300;
    const pos = field(form, "Categoría", "pos", "", "select");
    pos.add(new Option("Sin categoría", ""));
    for (const [key, label] of Object.entries(categories)) pos.add(new Option(label, key));
    pos.value = word?.pos || "";
    const original = field(form, "Forma original opcional (oculta)", "jp");
    original.type = "password";
    original.autocomplete = "off";
    original.placeholder = word ? "En blanco para conservarla" : "Por defecto se usa la lectura";
  }
  field(form, "Nota personal", "note", word?.note, "textarea");
  const save = el("button", "button primary fit", own ? (word ? "Guardar cambios" : "Añadir palabra") : "Guardar nota");
  save.type = "submit";
  form.append(save);
  form.addEventListener("submit", event => {
    event.preventDefault();
    action(save, async () => {
      const path = own ? "/words" : "/notes";
      const values = Object.fromEntries(new FormData(form));
      await api(word ? path + "/" + word.id : path, word ? "PUT" : "POST", values);
      if (!word) form.reset();
      await refresh();
      notify(own ? "Palabra guardada." : "Nota guardada.");
    });
  });
  if (own && word) {
    form.append(button("Borrar palabra", event => action(event.currentTarget, async () => {
      if (!window.confirm("¿Borrar esta palabra, su nota y su historial?")) return;
      await api("/words/" + word.id, "DELETE");
      await refresh();
      notify("Palabra eliminada.");
    }), "button danger fit"));
  }
  return form;
}

function wordList(data, own, refresh) {
  const list = el("div", "words");
  if (!data.words.length) list.append(el("p", "muted", "Añade tu primera palabra para practicarla hoy."));
  for (const word of data.words) {
    const entry = el("details", "word-row");
    const summary = el("summary");
    summary.append(kana(word.reading, "record-glyph"), el("strong", "", word.es),
      el("span", "muted", word.label + " · Cajón " + word.box),
      el("span", "word-action", own ? "Editar" : word.note ? "Ver nota" : "Añadir nota"));
    entry.append(summary);
    entry.addEventListener("toggle", () => {
      if (entry.open && !entry.querySelector("form")) entry.append(wordForm(data.pos, word, own, refresh));
    });
    list.append(entry);
  }
  return list;
}


async function vocabulary() {
  const view = el("div", "stack");
  const data = await api("/vocabulary?lesson=" + chosenLesson);
  const header = el("div", "session-header");
  header.append(heading("Vocabulario", "Consulta las palabras y añade tus notas."),
    link("Mis palabras", "/mis-palabras", "button secondary"));
  view.append(header);
  const picker = panel("Probar una lección");
  picker.append(el("p", "muted", "Responde " + data.quiz_size + " preguntas. Con " + data.quiz_pass +
    " aciertos, las demás palabras nuevas de la lección pasan al cajón " + data.quiz_slow_box + "."));
  if (data.suggest) {
    picker.append(el("p", "notice", "¿Ya conoces algunas palabras? Empieza por las pruebas de L01 y L02."));
    await api("/vocabulary/visited", "POST");
  }
  const controls = el("div", "actions");
  const select = el("select");
  select.setAttribute("aria-label", "Lección");
  for (const row of data.lessons) {
    select.add(new Option(lessonLabel(row.lesson) + " · " + row.total + " palabras" +
      (row.unlocked ? "" : " · Bloqueada para hoy"), row.lesson));
  }
  select.value = String(chosenLesson);
  const words = panel("Palabras de " + lessonLabel(chosenLesson));
  async function refresh() {
    const number = Number(select.value);
    const current = await api("/vocabulary?lesson=" + number);
    if (Number(select.value) !== number) return;
    chosenLesson = number;
    words.replaceChildren(el("h2", "", "Palabras de " + lessonLabel(number)), wordList(current, false, refresh));
  }
  select.addEventListener("change", () => action(select, refresh));
  controls.append(select, button("Probar una lección", event => action(event.currentTarget,
    () => start("quiz", {lessons: [Number(select.value)]}))),
    button("Practicar lección", event => action(event.currentTarget,
      () => start("practice", {kind: "vocab", lessons: [Number(select.value)]})), "button secondary"));
  picker.append(controls);
  words.append(wordList(data, false, refresh));
  view.append(picker, words);
  return view;
}

async function myWords() {
  const data = await api("/vocabulary?lesson=0");
  const view = el("div", "stack");
  const editor = panel("Nueva palabra");
  const saved = panel("Mis fichas");
  async function refresh() {
    const current = await api("/vocabulary?lesson=0");
    saved.replaceChildren(el("h2", "", "Mis fichas"), wordList(current, true, refresh));
  }
  editor.append(wordForm(data.pos, null, true, refresh));
  saved.append(wordList(data, true, refresh));
  view.append(link("← Vocabulario", "/vocabulario", "fit"),
    heading("Mis palabras", "Tus palabras entran en la sesión de hoy según el cupo de vocabulario."), editor, saved);
  return view;
}
