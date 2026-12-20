// Respuestas de ejemplo para la vista de GitHub Pages. Todo vive en memoria.
let modelPromise;
let sequence = 0;

async function readJson(path) {
  const response = await fetch(new URL(path, import.meta.url));
  if (!response.ok) throw new Error("No se pudieron cargar los datos de la demostración.");
  return response.json();
}

function sample(catalog, config) {
  const cards = Object.entries(catalog).flatMap(([script, groups]) =>
    Object.values(groups).flat().map((row, index) => ({
      ...row, script, id: `kana-${script}-${Array.from(row.kana, char => char.codePointAt(0).toString(16).padStart(4, "0")).join("-")}`,
      box: row.group === "base" ? index % 6 : 0,
    })),
  );
  const byGlyph = new Map(cards.map(card => [card.kana, card]));
  const confusions = [["シ", "ツ", 3], ["ぬ", "め", 2]].map(([shown, answered, count]) => ({
    shown_id: byGlyph.get(shown).id, answered_id: byGlyph.get(answered).id, count,
  }));
  return {
    catalog, config, cards, confusions, session: null,
    due: cards.filter(card => card.box === 3).slice(0, 3),
    reviewed: new Set(), introduced: new Set(), placementSeen: new Set(), placementDone: false,
    failures: new Map(confusions.map(pair => [pair.shown_id, pair.count])),
    preferences: {
      new_per_day: config.new_per_day, session_size: config.session_size,
      new_max: config.new_per_day_max, session_max: config.session_size_max,
      day_starts_hour: config.day_starts_hour, backup_days: config.backup_interval_days,
      backup_keep: config.backup_keep,
    },
  };
}

function model() {
  if (!modelPromise) {
    modelPromise = Promise.all([readJson("../content/kana.json"), readJson("../config.json")])
      .then(([catalog, config]) => sample(catalog, config))
      .catch(error => { modelPromise = undefined; throw error; });
  }
  return modelPromise;
}

function planned(state) {
  const {preferences, cards} = state;
  const reviews = state.due.filter(card => !state.reviewed.has(card.id));
  const selectedReviews = reviews.slice(0, preferences.session_size);
  const freshLimit = Math.min(preferences.session_size - selectedReviews.length,
    Math.max(0, preferences.new_per_day - state.introduced.size));
  const fresh = cards.filter(card => card.group === "base" && card.box === 0 && !state.introduced.has(card.id))
    .slice(0, freshLimit);
  return {reviews: selectedReviews, fresh, due: reviews.length};
}

function home(state) {
  const plan = planned(state);
  const date = new Date();
  const day = [date.getFullYear(), date.getMonth() + 1, date.getDate()]
    .map(value => String(value).padStart(2, "0")).join("-");
  const placement = state.cards.filter(card => card.group === "base");
  return {day, new: plan.fresh.length, reviews: plan.reviews.length, due: plan.due,
    streak: 3, backlog: false, placement_done: state.placementDone,
    placement_seen: state.placementSeen.size, placement_total: placement.length};
}

function progress(state) {
  return {cards: state.cards, unlocked: ["hiragana:base", "katakana:base"], streak: 3,
    intervals: state.config.intervals_days, mastered_box: state.config.intervals_days.length - 1,
    top_failures: state.config.top_failures, confusions: state.confusions,
    failures: Array.from(state.failures, ([item_id, count]) => ({item_id, count}))
      .sort((a, b) => b.count - a.count).slice(0, state.config.top_failures)};
}

function choose(state, mode, data) {
  const plan = planned(state);
  if (mode === "today") return [...plan.reviews, ...plan.fresh];
  if (mode === "reviews") return plan.reviews;
  if (mode === "placement") {
    if (state.placementDone) throw new Error("La prueba de nivel ya se cerró.");
    return state.cards.filter(card => card.group === "base" && !state.placementSeen.has(card.id));
  }
  if (mode === "similar") {
    const ids = new Set(state.confusions.flatMap(pair => [pair.shown_id, pair.answered_id]));
    return state.cards.filter(card => ids.has(card.id)).slice(0, state.preferences.session_size);
  }
  if (!data.scripts?.length || !data.groups?.length) throw new Error("Elige al menos un silabario y un grupo.");
  return state.cards.filter(card => data.scripts.includes(card.script) && data.groups.includes(card.group))
    .slice(0, state.preferences.session_size);
}

function info(session) {
  return {session: session.id, mode: session.mode, total: session.total, done: session.seen.size};
}

function summary(session) {
  return {...info(session), stage: "summary", attempts: session.attempts, correct: session.correct,
    new: session.introduced, mistakes: Array.from(session.mistakes.values())};
}

function openTurn(state, session) {
  if (session.cursor >= session.queue.length) {
    session.finished = true;
    if (session.mode === "placement") state.placementDone = true;
    return summary(session);
  }
  const {card, retry} = session.queue[session.cursor];
  const introduced = card.box === 0 && session.mode !== "placement" && !retry;
  const exercise = session.mode === "placement" ? "write"
    : introduced ? "recognize" : card.box >= 3 ? (session.cursor % 2 ? "write" : "recall")
      : (session.cursor % 2 ? "recall" : "recognize");
  const field = exercise === "recall" ? "kana" : "romaji";
  const answer = card[field];
  const options = exercise === "write" ? [] : [...new Set(state.cards
    .filter(item => item.script === card.script).map(item => item[field]))]
    .filter(label => label !== answer).slice(0, 3);
  if (exercise !== "write") options.splice(session.cursor % 4, 0, answer);
  session.turn = {card, retry, introduced, exercise, answer, options,
    token: `${session.id}-${session.cursor}`, stage: introduced ? "intro" : "question"};
  return page(session);
}

function page(session) {
  if (session.finished) return summary(session);
  const turn = session.turn;
  const {card, token, retry, stage} = turn;
  const base = {...info(session), token, retry, stage};
  if (stage === "intro") return {...base, kana: card.kana, romaji: card.romaji};
  if (stage === "feedback") return {...base, kana: card.kana, romaji: card.romaji,
    correct: turn.correct, box: card.box, is_last: session.cursor + 1 === session.queue.length};
  return {...base, exercise: turn.exercise, prompt: turn.exercise === "recall" ? card.romaji : card.kana,
    script: card.script, options: turn.options};
}

function start(state, data) {
  const cards = choose(state, data.mode, data);
  const session = {id: `demo-${++sequence}`, mode: data.mode, total: cards.length,
    queue: cards.map(card => ({card, retry: false})), cursor: 0, seen: new Set(),
    attempts: 0, correct: 0, introduced: 0, mistakes: new Map(), finished: false};
  state.session = session;
  return openTurn(state, session);
}

function answer(state, session, data) {
  const turn = session.turn;
  if (turn.token !== data.token || turn.stage !== "question") throw new Error("La pregunta ya no está activa.");
  const {card, introduced, retry} = turn;
  const normalize = value => String(value ?? "").normalize("NFKC").trim().toLowerCase();
  const correct = normalize(data.answer) === normalize(turn.answer);
  session.attempts++;
  session.correct += Number(correct);
  session.seen.add(card.id);
  if (introduced) {
    session.introduced++;
    state.introduced.add(card.id);
  }
  if (session.mode === "placement") {
    state.placementSeen.add(card.id);
    card.box = correct ? 4 : 0;
  } else {
    state.reviewed.add(card.id);
    if (!retry) card.box = correct ? Math.min(card.box + 1, 5) : 1;
    if (!correct && !retry) session.queue.push({card, retry: true});
  }
  if (!correct) {
    state.failures.set(card.id, (state.failures.get(card.id) || 0) + 1);
    const previous = session.mistakes.get(card.id);
    session.mistakes.set(card.id, {kana: card.kana, romaji: card.romaji, count: (previous?.count || 0) + 1});
  }
  turn.correct = correct;
  turn.stage = "feedback";
  return page(session);
}

export async function previewRequest(path, method, data) {
  const state = await model();
  if (path === "/home") return home(state);
  if (path === "/progress") return progress(state);
  if (path === "/settings") {
    if (method === "PUT") Object.assign(state.preferences, data);
    return state.preferences;
  }
  if (path === "/placement/skip") { state.placementDone = true; return {}; }
  if (path === "/reset") {
    modelPromise = Promise.resolve(sample(state.catalog, state.config));
    return {};
  }
  if (path === "/sessions/current") return state.session?.finished || !state.session ? null : page(state.session);
  if (path === "/sessions") return start(state, data);
  const [, id, command] = path.match(/^\/sessions\/([^/]+)\/([^/]+)$/) || [];
  const session = state.session;
  if (!session || id !== session.id) {
    const error = new Error("La sesión de ejemplo ya se cerró. Vuelve a Inicio.");
    error.status = 409;
    throw error;
  }
  if (command === "finish") { session.finished = true; return summary(session); }
  if (command === "present") { session.turn.stage = "question"; return page(session); }
  if (command === "answer") return answer(state, session, data);
  if (command === "next") { session.cursor++; return openTurn(state, session); }
  throw new Error("Acción de demostración no disponible.");
}
