// Respuestas de ejemplo para la vista de GitHub Pages. Todo vive en memoria.
let modelPromise;
let sequence = 0;

async function readJson(path) {
  const response = await fetch(new URL(path, import.meta.url));
  if (!response.ok) throw new Error("No se pudieron cargar los datos de la demostración.");
  return response.json();
}

// Muestras independientes. Los nombres de criaturas son ficticios.
const samples = {
  base: "あ:a い:i う:u え:e お:o か:ka き:ki く:ku け:ke こ:ko し:shi つ:tsu ぬ:nu め:me",
  dakuten: "が:ga ぎ:gi ぐ:gu げ:ge ご:go", handakuten: "ぱ:pa ぴ:pi ぷ:pu ぺ:pe ぽ:po",
  yoon: "きゃ:kya きゅ:kyu きょ:kyo", voiced: "ぎゃ:gya ぎゅ:gyu ぎょ:gyo",
};
function sampleKana() {
  const catalog = {hiragana: {}, katakana: {extended: [{kana: "ファ", romaji: "fa", group: "extended"}]}};
  for (const [key, text] of Object.entries(samples)) {
    const group = key === "voiced" ? "yoon-voiced" : key;
    catalog.hiragana[group] = text.split(" ").map(pair => {
      const [kana, romaji] = pair.split(":");
      return {kana, romaji, group};
    });
    catalog.katakana[group] = catalog.hiragana[group].map(row => ({
      ...row, kana: Array.from(row.kana, ch => String.fromCodePoint(ch.codePointAt(0) + 96)).join(""),
    }));
  }
  return catalog;
}

const categories = {sustantivo: "Sustantivo", expresión: "Expresión"};
function sampleWords() {
  const names = ["りも", "ぱの", "ぽる", "きぬ", "らぴ", "こむ", "ふに", "むろ", "ぴと", "ねぷ", "ろふ", "もな", "ちみ", "ゆぽ"];
  const traits = ["de nube", "de luna", "de hielo", "de luz", "de coral", "de tinta", "de arena",
    "de niebla", "de bruma", "de miel", "de fuego", "de jade", "de río", "de nieve"];
  return [1, 2].flatMap(lesson => names.map((name, i) => ({
    id: "demo-" + lesson + "-" + i, reading: name + (lesson === 1 ? "るぽ" : "みぷ"),
    es: (lesson === 1 ? "dragón " : "duende ") + traits[i], lesson, box: 0,
    label: "Sustantivo", pos: "sustantivo", note: "",
  })));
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
    catalog, config, cards, confusions, session: null, words: sampleWords(), suggest: true,
    due: cards.filter(card => card.box === 3).slice(0, 3),
    reviewed: new Set(), introduced: new Set(), placementSeen: new Set(), placementDone: false,
    failures: new Map(confusions.map(pair => [pair.shown_id, pair.count])),
    preferences: {
      new_per_day_vocab: config.new_per_day_vocab, stuck_threshold: config.stuck_threshold,
      new_per_day: config.new_per_day, session_size: config.session_size,
      new_max: config.new_per_day_max, session_max: config.session_size_max,
      day_starts_hour: config.day_starts_hour, backup_days: config.backup_interval_days,
      backup_keep: config.backup_keep,
    },
  };
}

function model() {
  if (!modelPromise) {
    modelPromise = readJson("../config.json")
      .then(config => sample(sampleKana(), config))
      .catch(error => { modelPromise = undefined; throw error; });
  }
  return modelPromise;
}

function planned(state) {
  const {preferences, cards} = state;
  const reviews = state.due.filter(card => !state.reviewed.has(card.id));
  const selectedReviews = reviews.slice(0, preferences.session_size);
  const kanaUsed = state.cards.filter(card => state.introduced.has(card.id)).length;
  const freshLimit = Math.min(preferences.session_size - selectedReviews.length,
    Math.max(0, preferences.new_per_day - kanaUsed));
  const fresh = cards.filter(card => card.group === "base" && card.box === 0 && !state.introduced.has(card.id))
    .slice(0, freshLimit);
  const used = state.words.filter(word => state.introduced.has(word.id)).length;
  const capacity = Math.min(preferences.session_size - selectedReviews.length - fresh.length,
    Math.max(0, preferences.new_per_day_vocab - used));
  const words = state.words.filter(word => !word.box && word.lesson <= 1)
    .sort((a, b) => a.lesson - b.lesson).slice(0, capacity);
  return {reviews: selectedReviews, fresh: [...fresh, ...words], due: reviews.length, new_vocab: words.length};
}

function home(state) {
  const plan = planned(state);
  const date = new Date();
  const day = [date.getFullYear(), date.getMonth() + 1, date.getDate()]
    .map(value => String(value).padStart(2, "0")).join("-");
  const placement = state.cards.filter(card => card.group === "base");
  return {day, new_vocab: plan.new_vocab, new: plan.fresh.length, reviews: plan.reviews.length, due: plan.due,
    streak: 3, backlog: false, placement_done: state.placementDone,
    placement_seen: state.placementSeen.size, placement_total: placement.length};
}

function lessons(state) {
  return [1, 2].map(lesson => {
    const words = state.words.filter(word => word.lesson === lesson);
    return {lesson, total: words.length, passed: words.filter(word => word.box >= 2).length, unlocked: lesson === 1};
  });
}

function isStuck(state, card) {
  return (state.failures.get(card.id) || 0) >= state.preferences.stuck_threshold;
}

function describe(card) {
  return card.reading ? {word: card} : {kana: card.kana, romaji: card.romaji};
}

function progress(state) {
  return {cards: state.cards, lessons: lessons(state), min_box: state.config.unlock_min_box,
    vocab_total: state.words.length, vocab_mastered: state.words.filter(word => word.box === 5).length,
    stuck: [...state.cards, ...state.words].filter(card => isStuck(state, card))
      .map(card => ({...describe(card), count: state.failures.get(card.id)})),
    word_failures: state.words.filter(word => state.failures.has(word.id))
      .map(word => ({word, count: state.failures.get(word.id)})),
    unlocked: ["hiragana:base", "katakana:base"], streak: 3,
    intervals: state.config.intervals_days, mastered_box: state.config.intervals_days.length - 1,
    top_failures: state.config.top_failures, confusions: state.confusions,
    failures: Array.from(state.failures, ([item_id, count]) => ({item_id, count}))
      .sort((a, b) => b.count - a.count).slice(0, state.config.top_failures)};
}

function choose(state, mode, data) {
  const plan = planned(state);
  if (mode === "quiz") return state.words.filter(word => data.lessons.includes(word.lesson)).slice(0, state.config.quiz_size);
  if (mode === "stuck") return [...state.cards, ...state.words].filter(card => isStuck(state, card)).slice(0, state.preferences.session_size);
  if (mode === "practice" && data.kind === "vocab") {
    return state.words.filter(word => data.lessons.includes(word.lesson) && (!data.stuck || isStuck(state, word)))
      .slice(0, state.preferences.session_size);
  }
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
  return state.cards.filter(card => data.scripts.includes(card.script) && data.groups.includes(card.group) && (!data.stuck || isStuck(state, card)))
    .slice(0, state.preferences.session_size);
}

function info(session) {
  return {session: session.id, mode: session.mode, total: session.total, done: session.seen.size};
}

function summary(session) {
  return {...info(session), stage: "summary", attempts: session.attempts, correct: session.correct,
    new: session.introduced, inferred: session.inferred, quiz_slow_box: session.quiz_slow_box,
    mistakes: Array.from(session.mistakes.values())};
}

function openTurn(state, session) {
  if (session.cursor >= session.queue.length) {
    session.finished = true;
    if (session.mode === "placement") state.placementDone = true;
    return summary(session);
  }
  const {card, retry} = session.queue[session.cursor];
  const introduced = card.box === 0 && !["placement", "quiz"].includes(session.mode) && !retry;
  if (card.reading) {
    const exercise = session.mode === "quiz" || card.box === 0 ? "V1" : "V2";
    const field = exercise === "V1" ? "es" : "reading";
    const answer = card[field];
    const options = [...new Set(state.words.map(word => word[field]))].filter(value => value !== answer).slice(0, 3);
    options.splice(session.cursor % 4, 0, answer);
    session.turn = {card, retry, introduced, exercise, answer, options,
      token: session.id + "-" + session.cursor, stage: introduced ? "intro" : "question"};
    return page(session);
  }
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
  if (stage === "intro") return {...base, ...describe(card)};
  if (stage === "feedback") return {...base, ...describe(card),
    correct: turn.correct, box: card.box, is_last: session.cursor + 1 === session.queue.length};
  if (card.reading) return {...base, exercise: turn.exercise,
    prompt: turn.exercise === "V1" ? card.reading : card.es, options: turn.options};
  return {...base, exercise: turn.exercise, prompt: turn.exercise === "recall" ? card.romaji : card.kana,
    script: card.script, options: turn.options};
}

function start(state, data) {
  const cards = choose(state, data.mode, data);
  const session = {id: `demo-${++sequence}`, mode: data.mode, total: cards.length,
    inferred: 0, quiz_slow_box: state.config.quiz_slow_box,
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
  if (session.mode === "quiz") {
    card.box = correct ? state.config.quiz_fast_box : 0;
    if (session.attempts === session.total && session.correct >= state.config.quiz_pass) {
      for (const word of state.words) {
        if (word.lesson === card.lesson && !session.seen.has(word.id) && !word.box) {
          word.box = state.config.quiz_slow_box;
          session.inferred++;
        }
      }
    }
  } else if (session.mode === "placement") {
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
    session.mistakes.set(card.id, {...describe(card), count: (previous?.count || 0) + 1});
  }
  turn.correct = correct;
  turn.stage = "feedback";
  return page(session);
}

export async function previewRequest(path, method, data) {
  const state = await model();
  if (path === "/vocabulary/visited") {
    state.suggest = false;
    return {};
  }
  if (path.startsWith("/vocabulary?")) {
    const number = Number(new URLSearchParams(path.split("?")[1]).get("lesson"));
    return {lessons: lessons(state), words: state.words.filter(word => word.lesson === number),
      pos: categories, suggest: state.suggest, quiz_size: state.config.quiz_size, quiz_pass: state.config.quiz_pass,
      quiz_slow_box: state.config.quiz_slow_box};
  }
  if (path.startsWith("/words") || path.startsWith("/notes/")) {
    const key = path.split("/")[2];
    if (method === "DELETE") {
      state.words = state.words.filter(word => word.id !== key);
      state.failures.delete(key);
      state.session = null;
      return {};
    }
    const word = key ? state.words.find(row => row.id === key) : {lesson: 0, id: "u-" + ++sequence, box: 0};
    if (path.startsWith("/words")) {
      if (!/^[ぁ-ゖァ-ヺー]+$/.test(data.reading) || !data.es.trim()) throw new Error("Revisa la lectura y el significado.");
      Object.assign(word, {reading: data.reading, es: data.es, pos: data.pos, label: categories[data.pos] || "Sin categoría"});
      if (!key) state.words.unshift(word);
      state.session = null;
    }
    word.note = data.note;
    return {id: word.id};
  }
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
