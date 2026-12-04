/* Banking Chatbot: chat-first UI (no framework).
 * The server decides WHAT to ask (snapshot.widget, built from the journey's spec); this file only decides HOW to show it.
 * Nothing here knows about loans, cards or accounts: titles, questions, options and documents all come from the API. */
"use strict";

// ───────────── UI text ─────────────
const T = {
  ar: {
    brand: "المساعد البنكي", ready: "جاهز لمساعدتك", typing: "يكتب الآن…", aiOff: "الفهم الذكي غير مفعّل",
    summary: "الملخص", newApp: "طلب جديد", lang: "EN", langAria: "Switch to English",
    placeholderField: "اكتب إجابتك أو اختر من الخيارات…", placeholder: "اكتب سؤالك أو رسالتك…",
    hint: "Enter للإرسال · Shift+Enter لسطر جديد", sim: "نسخة تجريبية · لا يُرسل لبنك حقيقي",
    send: "إرسال", confirm: "تأكيد", skip: "تخطي هذا السؤال", other: "مدة أخرى", years: "سنوات", months: "أشهر",
    jod: "د.أ", yes: "نعم", no: "لا", edit: "تعديل", save: "حفظ", cancel: "إلغاء",
    reviewTitle: "ملخص طلبك", reviewHint: "راجع معلوماتك، ويمكنك تعديل أي قيمة بالضغط على أيقونة القلم.",
    allGood: "المعلومات صحيحة، تابع", missing: "غير مُدخل",
    consent1: "أوافق على مشاركة معلومات طلبي مع البنك لغرض دراسة طلب التمويل.",
    consent2: "أفهم أن الإرسال يبدأ مراجعة البنك فقط ولا يعني الموافقة، وأن القرار لإدارة البنك.",
    consentBtn: "أوافق وأتابع", consentNote: "لن نطلب منك أبداً كلمة سر أو رقم PIN أو رمز تحقق (OTP).",
    submitTitle: "جاهز للإرسال", submitText: "سيتم إرسال طلبك إلى النظام التجريبي للبنك. يمكنك الاستمرار بالتعديل قبل الإرسال.",
    submitBtn: "إرسال الطلب", sure: "هل تريد إرسال الطلب الآن؟ لا يمكن تعديله بعد الإرسال.", sureYes: "نعم، أرسل", back: "رجوع",
    failed: "تعذّر الإرسال في المحاولة السابقة — معلوماتك محفوظة.", retry: "إعادة المحاولة",
    sent: "تم إرسال طلبك", refLabel: "الرقم المرجعي", simRef: "مرجع من نظام محاكاة — ليس بنكاً حقيقياً",
    sentNote: "إدارة البنك تراجع الطلب وتتخذ القرار.", newConfirm: "بدء طلب جديد؟ سيبقى طلبك الحالي محفوظاً على هذا الجهاز حتى تبدأ طلباً آخر.",
    start: "ابدأ", progressOf: "اكتمل", net: "تعذّر الاتصال بالخادم. تحقق من الاتصال وحاول مجدداً.",
    phoneErr: "اكتب رقم هاتف أردني صحيح، مثل 0791234567", idErr: "الرقم الوطني يتكون من 10 أرقام", numErr: "اكتب رقماً صحيحاً",
    drawerTitle: "ملخص طلبك", close: "إغلاق", stage: "المرحلة", you: "أنت", bot: "المساعد", noData: "لم تُدخل معلومات بعد.",
    docs: "المستندات", uploaded: "تم الرفع", required: "مطلوب", upload: "رفع ملف", photo: "تصوير", replace: "استبدال", remove: "حذف",
    view: "عرض", period: "الفترة المطلوبة", docsHint: "PDF أو JPG أو PNG، حتى 10 ميغابايت. تُحفظ بشكل خاص ولا تُرسل إلا بعد موافقتك.",
    notNeeded: "ملفات لم تعد مطلوبة", addMore: "إضافة ملف آخر", uploading: "جارٍ الرفع…", docsDone: "تم رفع كل المستندات المطلوبة ✓",
    docTitle: "تعبئة سريعة من المستند", docText: (name, reads) => `ارفع ${name} أو صوّره، وأنا بقرأ منه: ${reads}.`,
    docUpload: "رفع ملف", docPhoto: "تصوير", docChat: "لا، أكمل بالمحادثة", docReading: "جارٍ قراءة المستند…",
    docNote: "يُرسل المستند لخدمة الذكاء الاصطناعي فقط لقراءة هذه البيانات، ويُحفظ ضمن مستندات طلبك. لا نحفظ أي بيانات قبل تأكيدك.",
    docConfirmTitle: (name) => `البيانات المقروءة من ${name}`, docConfirmHint: "تأكد من كل قيمة وعدّلها إذا لزم. ما بنحفظ شي قبل ما تضغط «البيانات صحيحة».",
    docUnread: "ما قدرت أقرأها، اكتبها", docOk: "البيانات صحيحة، احفظها", docCancel: "إلغاء", docPrev: "كانت مسجّلة سابقاً",
  },
  en: {
    brand: "Banking assistant", ready: "Ready to help", typing: "Typing…", aiOff: "Smart understanding is off",
    summary: "Summary", newApp: "New application", lang: "ع", langAria: "التبديل إلى العربية",
    placeholderField: "Type your answer or pick an option…", placeholder: "Type a question or message…",
    hint: "Enter to send · Shift+Enter for a new line", sim: "Demo · not sent to a real bank",
    send: "Send", confirm: "Confirm", skip: "Skip this question", other: "Other period", years: "years", months: "months",
    jod: "JOD", yes: "Yes", no: "No", edit: "Edit", save: "Save", cancel: "Cancel",
    reviewTitle: "Your application summary", reviewHint: "Review your information. Tap the pencil to change any value.",
    allGood: "Everything is correct, continue", missing: "Not provided",
    consent1: "I agree to share my application information with the bank to review my financing request.",
    consent2: "I understand that submitting starts the bank's review only, does not mean approval, and the bank's management decides.",
    consentBtn: "I agree, continue", consentNote: "We will never ask for a password, PIN or one-time code (OTP).",
    submitTitle: "Ready to submit", submitText: "Your application will be sent to the bank's demo system. You can still edit before sending.",
    submitBtn: "Submit application", sure: "Send the application now? It can't be edited after submission.", sureYes: "Yes, send", back: "Back",
    failed: "The previous attempt failed — your information is saved.", retry: "Try again",
    sent: "Application sent", refLabel: "Reference number", simRef: "Reference from a simulated system — not a real bank",
    sentNote: "The bank's management reviews the application and decides.", newConfirm: "Start a new application? Your current one stays saved on this device until you start another.",
    start: "Start", progressOf: "complete", net: "Can't reach the server. Check your connection and try again.",
    phoneErr: "Enter a valid Jordanian mobile number, e.g. 0791234567", idErr: "The national ID has 10 digits", numErr: "Enter a valid number",
    drawerTitle: "Your application summary", close: "Close", stage: "Stage", you: "You", bot: "Assistant", noData: "No information yet.",
    docs: "Documents", uploaded: "Uploaded", required: "Required", upload: "Upload file", photo: "Take photo", replace: "Replace", remove: "Remove",
    view: "View", period: "Required period", docsHint: "PDF, JPG or PNG, up to 10 MB. Stored privately and only shared after your consent.",
    notNeeded: "Files no longer required", addMore: "Add another file", uploading: "Uploading…", docsDone: "All required documents uploaded ✓",
    docTitle: "Quick fill from a document", docText: (name, reads) => `Upload or photograph your ${name} and I'll read: ${reads}.`,
    docUpload: "Upload file", docPhoto: "Take photo", docChat: "No, continue in the chat", docReading: "Reading the document…",
    docNote: "The document is sent to the AI service only to read these details, and is kept with your request's documents. Nothing is saved before you confirm.",
    docConfirmTitle: (name) => `Details read from your ${name}`, docConfirmHint: "Check each value and edit it if needed. Nothing is saved until you press “The details are correct”.",
    docUnread: "Couldn't read it, please type it", docOk: "The details are correct, save them", docCancel: "Cancel", docPrev: "Previously saved",
  },
};

// ───────────── state ─────────────
let S = null;              // snapshot from the server — the single source of truth
let busy = false;
let busyText = null;       // e.g. "Reading your ID…" instead of "Typing…"
let widgetError = null;    // validation message shown under the active component
let editing = null;        // field being edited inside the summary card / drawer
let confirmSubmit = false; // inline "are you sure?" step
let renderedCount = 0;     // to animate only new messages
let lastActionFromComposer = false;
let submitKey = newKey();
const draft = {};          // half-typed values in inline inputs (kept across re-renders)

const $ = (sel) => document.querySelector(sel);
const t = () => T[S ? S.lang : "ar"];
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const h = (html) => { const d = document.createElement("div"); d.innerHTML = html.trim(); return d.firstElementChild; };
const fmt = (n) => Number(n).toLocaleString("en-US");
const toAscii = (s) => String(s).replace(/[٠-٩]/g, (d) => "٠١٢٣٤٥٦٧٨٩".indexOf(d)).replace(/[۰-۹]/g, (d) => "۰۱۲۳۴۵۶۷۸۹".indexOf(d));
function newKey() { try { return crypto.randomUUID(); } catch { return "k-" + Date.now() + Math.random().toString(36).slice(2); } }
const store = {
  get: (k) => { try { return localStorage.getItem(k); } catch { return null; } },
  set: (k, v) => { try { v == null ? localStorage.removeItem(k) : localStorage.setItem(k, v); } catch { /* storage unavailable */ } },
};

const ICON = {
  bot: '<svg viewBox="0 0 24 24" width="17" height="17"><path d="M5 16c2-4.6 5.3-7.2 9.8-7.8" fill="none" stroke="#6EE7B7" stroke-width="2.2" stroke-linecap="round"/><circle cx="16.5" cy="7.5" r="2.2" fill="#fff"/></svg>',
  pencil: '<svg viewBox="0 0 24 24" width="16" height="16"><path d="M4 20h4L19 9l-4-4L4 16v4z M13.5 6.5l4 4" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/></svg>',
  lock: '<svg viewBox="0 0 24 24" width="15" height="15"><rect x="5" y="11" width="14" height="9" rx="2" fill="none" stroke="currentColor" stroke-width="1.7"/><path d="M8 11V8a4 4 0 0 1 8 0v3" fill="none" stroke="currentColor" stroke-width="1.7"/></svg>',
  alert: '<svg viewBox="0 0 24 24" width="16" height="16"><circle cx="12" cy="12" r="9" fill="none" stroke="currentColor" stroke-width="2"/><path d="M12 7v6M12 16.5v.5" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/></svg>',
  check: '<svg viewBox="0 0 24 24" width="30" height="30"><path d="M5 12.5l4.5 4.5L19 7.5" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/></svg>',
};

// ───────────── API ─────────────
async function api(method, path, body, headers = {}) {
  let r;
  try {
    r = await fetch(path, { method, headers: { "Content-Type": "application/json", ...headers }, body: body ? JSON.stringify(body) : undefined });
  } catch {
    throw Object.assign(new Error(t().net), { network: true });
  }
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw Object.assign(new Error(typeof data.detail === "string" ? data.detail : t().net), { status: r.status });
  return data;
}

/** Run a server action: shows typing, disables inputs, keeps the user's place, renders the result. */
async function act(fn, { inline = true } = {}) {
  if (busy) return;
  busy = true; widgetError = null; render();
  try {
    S = await fn();
    store.set(APP_KEY, S.id);
    confirmSubmit = false;
  } catch (e) {
    if (inline && !e.network) widgetError = e.message; else toast(e.message);
  } finally {
    busy = false; render();
  }
}
const send = (body) => act(() => api("POST", `/api/applications/${S.id}/messages`, body));

// ───────────── rendering ─────────────
function render() {
  if (!S) return;
  const L = t();
  document.documentElement.lang = S.lang;
  document.documentElement.dir = S.lang === "ar" ? "rtl" : "ltr";
  document.title = S.title || L.brand;
  $("#brandName").textContent = S.title || L.brand;
  $("#statusText").textContent = busy ? (busyText || L.typing) : S.ai_enabled ? L.ready : L.aiOff;
  $("#statusDot").className = "dot" + (S.ai_enabled ? "" : " off") + (busy ? " busy" : "");
  $("#summaryLabel").textContent = L.summary;
  $("#summaryBtn").setAttribute("aria-label", L.summary);
  $("#langLabel").textContent = L.lang;
  $("#langBtn").setAttribute("aria-label", L.langAria);
  $("#newLabel").textContent = L.newApp;
  $("#newBtn").setAttribute("aria-label", L.newApp);
  $("#hint").textContent = L.hint;
  $("#simPill").textContent = L.sim;
  $("#drawerTitle").textContent = L.drawerTitle;
  renderProgress();
  renderMessages();
  renderComposer();
  if ($("#drawer").classList.contains("open")) renderDrawer();
  if (typeof renderVoice === "function") renderVoice(); // voice.js: the voice screen follows the same snapshot
}

function renderProgress() {
  const box = $("#progress");
  box.innerHTML = "";
  const current = S.stages.find((s) => s.state === "current");
  const steps = h(`<div class="steps" role="list"></div>`);
  S.stages.forEach((s) => {
    steps.appendChild(h(`<div class="step ${s.state}" role="listitem" aria-current="${s.state === "current" ? "step" : "false"}">
      <div class="step-bar"><i></i></div><div class="step-label">${esc(s.title)}</div></div>`));
  });
  box.appendChild(steps);
  box.appendChild(h(`<div class="stage-caption"><b>${esc(current ? current.title : "")}</b><span>${S.progress}% ${t().progressOf}</span></div>`));
  if (current) box.setAttribute("aria-label", `${t().stage}: ${current.title} — ${S.progress}% ${t().progressOf}`);
}

function renderMessages() {
  const chat = $("#chat");
  const nearBottom = chat.scrollHeight - chat.scrollTop - chat.clientHeight < 160;
  const list = $("#messages");
  list.innerHTML = "";
  const msgs = S.messages;
  let lastAssistant = -1;
  msgs.forEach((m, i) => { if (m.role === "assistant") lastAssistant = i; });

  msgs.forEach((m, i) => {
    const isNew = i >= renderedCount;
    if (m.role === "user") {
      list.appendChild(h(`<div class="msg user${isNew ? " enter" : ""}"><div class="bubble"><span class="sr-only">${t().you}: </span>${esc(m.text)}</div></div>`));
      return;
    }
    const row = h(`<div class="msg assistant${isNew ? " enter" : ""}"><div class="avatar" aria-hidden="true">${ICON.bot}</div><div class="bubble-col"></div></div>`);
    const col = row.querySelector(".bubble-col");
    col.appendChild(h(`<div class="bubble"><span class="sr-only">${t().bot}: </span>${esc(m.text)}</div>`));
    if (i === lastAssistant && !busy && i === msgs.length - 1) {
      const w = activeWidget(S.widget);
      if (w) col.appendChild(w);
    } else if (m.widget) {
      const past = pastWidget(m.widget, msgs[i + 1]);
      if (past) col.appendChild(past);
    }
    list.appendChild(row);
  });
  if (busy) list.appendChild(h(`<div class="msg assistant typing enter" aria-label="${t().typing}"><div class="avatar">${ICON.bot}</div><div class="bubble"><span></span><span></span><span></span></div></div>`));
  renderedCount = msgs.length;
  if (nearBottom || busy) requestAnimationFrame(() => { chat.scrollTop = chat.scrollHeight; });
  if (!busy && !lastActionFromComposer) {
    const first = list.querySelector(".card input:not([type=checkbox])");
    if (first && !editing) first.focus({ preventScroll: true });
  }
}

/** The answered component stays in the history, showing what the customer picked. */
function pastWidget(w, next) {
  if (!next || next.role !== "user") return null;
  if (w.kind === "field" && (w.options?.length || w.type === "yes_no" || w.choices?.length)) {
    const opts = w.type === "yes_no" ? [{ value: true, label: t().yes }, { value: false, label: t().no }]
      : w.choices?.length ? w.choices.map((c) => ({ value: c.value, label: c.label })) : w.options;
    if (next.field !== w.key) return null;
    const box = h(`<div class="chips past" aria-hidden="true"></div>`);
    opts.forEach((o) => box.appendChild(h(`<button class="chip" disabled aria-pressed="${o.value === next.value}">${esc(o.label)}</button>`)));
    return box;
  }
  if (w.kind === "clarification" && next.option) {
    const box = h(`<div class="chips past" aria-hidden="true"></div>`);
    w.options.forEach((o) => box.appendChild(h(`<button class="chip" disabled aria-pressed="${o.id === next.option}">${esc(o.label)}</button>`)));
    return box;
  }
  return null;
}

function errorLine() {
  return widgetError ? h(`<div class="err" role="alert">${ICON.alert}<span>${esc(widgetError)}</span></div>`) : null;
}

function activeWidget(w) {
  switch (w.kind) {
    case "field": return fieldCard(w);
    case "clarification": return clarificationCard(w);
    case "documents": return documentsCard(true);
    case "doc_offer": return docOfferCard(w);
    case "doc_confirm": return docConfirmCard(w);
    case "review": return reviewCard();
    case "consent": return consentCard();
    case "submit": return submitCard();
    case "submitted": return submittedCard();
    default: return null;
  }
}

// ───────────── inline components ─────────────
function fieldCard(w) {
  const card = h(`<div class="card" role="group" aria-label="${esc(w.label)}"></div>`);
  card.appendChild(fieldControl(w, (v) => { lastActionFromComposer = false; send({ action: "answer", field: w.key, value: v }); }));
  const err = errorLine(); if (err) card.appendChild(err);
  if (w.why) card.appendChild(h(`<div class="why">${ICON.lock}<span>${esc(w.why)}</span></div>`));
  if (w.optional) {
    const b = h(`<button class="btn link" type="button">${t().skip}</button>`);
    b.onclick = () => send({ action: "skip", field: w.key });
    card.appendChild(h(`<div class="row"></div>`)).appendChild(b);
  }
  return card;
}

/** Picks the right control for a field type. Used in the chat and in summary edits. */
function fieldControl(w, submit, compact = false) {
  const L = t();
  const box = h(`<div class="${compact ? "" : "stack"}" style="display:grid;gap:10px"></div>`);
  if (w.type === "choice" || w.type === "yes_no") {
    const opts = w.type === "yes_no" ? [{ value: true, label: L.yes }, { value: false, label: L.no }] : w.options;
    const chips = h(`<div class="chips" role="group"></div>`);
    opts.forEach((o) => {
      const b = h(`<button type="button" class="chip" aria-pressed="${w.value === o.value}">${esc(o.label)}</button>`);
      b.disabled = busy; b.onclick = () => submit(o.value);
      chips.appendChild(b);
    });
    box.appendChild(chips);
    return box;
  }
  if (w.type === "months" && w.choices?.length) {
    const cards = h(`<div class="cards" role="group"></div>`);
    w.choices.forEach((c) => {
      const [num, ...rest] = c.label.split(" ");
      const big = /\d/.test(num) ? num : c.value / 12;
      const small = /\d/.test(num) ? rest.join(" ") : c.label;
      const b = h(`<button type="button" class="pick" aria-pressed="${w.value === c.value}" aria-label="${esc(c.label)}"><b>${esc(big)}</b><small>${esc(small)}</small></button>`);
      b.disabled = busy; b.onclick = () => submit(c.value);
      cards.appendChild(b);
    });
    box.appendChild(cards);
    // other period: number + unit
    let unit = "years";
    const other = h(`<form class="field"><div class="input-wrap"><input inputmode="numeric" class="ltr" aria-label="${L.other}" placeholder="${L.other}"></div>
      <div class="seg" role="group"><button type="button" aria-pressed="true" data-u="years">${L.years}</button><button type="button" aria-pressed="false" data-u="months">${L.months}</button></div>
      <button class="btn ghost" type="submit">${L.confirm}</button></form>`);
    other.querySelectorAll(".seg button").forEach((b) => b.onclick = () => {
      unit = b.dataset.u; other.querySelectorAll(".seg button").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
    });
    other.onsubmit = (e) => {
      e.preventDefault();
      const n = Number(toAscii(other.querySelector("input").value.trim()));
      if (!n || n <= 0) return showInlineError(other, L.numErr);
      submit(unit === "years" ? Math.round(n * 12) : Math.round(n));
    };
    box.appendChild(other);
    return box;
  }
  if (w.type === "int") {
    let n = Number(w.value ?? draft[w.key] ?? 1);
    const st = h(`<form class="row"><div class="stepper"><button type="button" aria-label="-">−</button><output aria-live="polite">${n}</output><button type="button" aria-label="+">+</button></div>
      <button class="btn primary" type="submit">${L.confirm}</button></form>`);
    const [minus, plus] = st.querySelectorAll(".stepper button");
    const out = st.querySelector("output");
    minus.onclick = () => { n = Math.max(0, n - 1); out.textContent = n; draft[w.key] = n; };
    plus.onclick = () => { n = Math.min(60, n + 1); out.textContent = n; draft[w.key] = n; };
    st.onsubmit = (e) => { e.preventDefault(); submit(String(n)); };
    box.appendChild(st);
    return box;
  }
  // text-like inputs
  const types = {
    money: { type: "text", mode: "decimal", ph: "5,000", affix: L.jod, cls: "ltr" },
    date: { type: "date", mode: "", ph: "", affix: "", cls: "" },
    phone: { type: "tel", mode: "tel", ph: "07X XXX XXXX", affix: "🇯🇴", cls: "" },
    national_id: { type: "text", mode: "numeric", ph: "9XXXXXXXXX", affix: "", cls: "ltr" },
    email: { type: "email", mode: "email", ph: "name@example.com", affix: "", cls: "ltr" },
    passport: { type: "text", mode: "", ph: "N1234567", affix: "", cls: "ltr" },
  }[w.type] || { type: "text", mode: "", ph: "", affix: "", cls: "" };
  const initial = draft[w.key] ?? (w.value ?? "");
  const form = h(`<form class="field" novalidate><div class="input-wrap${widgetError && !compact ? " invalid" : ""}">
      <input type="${types.type}" ${types.mode ? `inputmode="${types.mode}"` : ""} class="${types.cls}" aria-label="${esc(w.label)}"
        placeholder="${esc(types.ph)}" value="${esc(w.type === "money" && initial !== "" ? fmt(initial) : initial)}"
        ${w.type === "national_id" ? 'maxlength="10"' : ""} ${w.min_age ? `max="${new Date().toISOString().slice(0, 10)}"` : ""}>
      ${types.affix ? `<span class="affix">${types.affix}</span>` : ""}</div>
      <button class="btn primary" type="submit">${compact ? L.save : L.confirm}</button></form>`);
  const input = form.querySelector("input");
  input.disabled = busy;
  input.oninput = () => { draft[w.key] = input.value; };
  form.onsubmit = (e) => {
    e.preventDefault();
    let v = toAscii(input.value.trim());
    if (!v) return;
    if (w.type === "money") v = v.replace(/,/g, "");
    if (w.type === "phone" && !/^(\+?962|0)?7[789]\d{7}$/.test(v.replace(/[\s-]/g, ""))) return showInlineError(form, L.phoneErr);
    if (w.type === "national_id" && !/^\d{10}$/.test(v)) return showInlineError(form, L.idErr);
    if (w.type === "money" && !(Number(v) > 0)) return showInlineError(form, L.numErr);
    delete draft[w.key];
    submit(v);
  };
  box.appendChild(form);
  if (w.type === "money" && w.suggestions?.length && !compact) {
    const chips = h(`<div class="chips"></div>`);
    w.suggestions.forEach((n) => {
      const b = h(`<button type="button" class="chip accent">${fmt(n)} ${L.jod}</button>`);
      b.disabled = busy; b.onclick = () => submit(String(n));
      chips.appendChild(b);
    });
    box.appendChild(chips);
  }
  return box;
}

function showInlineError(anchor, msg) {
  anchor.querySelector(".input-wrap")?.classList.add("invalid");
  anchor.parentElement.querySelector(".err.local")?.remove();
  const e = h(`<div class="err local" role="alert">${ICON.alert}<span>${esc(msg)}</span></div>`);
  anchor.after(e);
  e.scrollIntoView({ block: "nearest", behavior: "smooth" });
  anchor.querySelector("input")?.focus();
}

function clarificationCard(w) {
  const card = h(`<div class="card" role="group"></div>`);
  const chips = h(`<div class="chips"></div>`);
  w.options.forEach((o) => {
    const b = h(`<button type="button" class="chip accent">${esc(o.label)}</button>`);
    b.disabled = busy; b.onclick = () => { lastActionFromComposer = false; send({ action: "resolve", option: o.id }); };
    chips.appendChild(b);
  });
  card.appendChild(chips);
  const err = errorLine(); if (err) card.appendChild(err);
  return card;
}

/** Summary rows with inline editing — shared by the review card and the drawer. */
function summaryRows(container, { onlyFilled = false } = {}) {
  const L = t();
  let any = false;
  S.summary.forEach((sec) => {
    const rows = sec.fields.filter((f) => !onlyFilled || f.status === "confirmed" || f.status === "attention");
    if (!rows.length) return;
    any = true;
    const box = h(`<div class="sum-sec"><h4>${esc(sec.title)}</h4></div>`);
    rows.forEach((f) => {
      const missing = f.status === "missing";
      const row = h(`<div class="sum-row" data-field="${f.key}"><span class="k">${esc(f.label)}</span>
        <span class="v ${missing ? "missing" : ""}">${missing ? L.missing : esc(f.display)}</span></div>`);
      if (!S.submission) {
        const b = h(`<button type="button" class="edit-btn" aria-label="${L.edit}: ${esc(f.label)}">${ICON.pencil}</button>`);
        b.onclick = () => { editing = editing === f.key ? null : f.key; widgetError = null; render(); };
        row.appendChild(b);
      }
      if (editing === f.key) {
        const ed = h(`<div class="sum-edit"></div>`);
        ed.appendChild(fieldControl(f, (v) => {
          editing = null;
          act(() => api("PATCH", `/api/applications/${S.id}/fields`, { field: f.key, value: v }));
        }, true));
        const err = errorLine(); if (err) ed.appendChild(err);
        row.appendChild(ed);
      }
      box.appendChild(row);
    });
    container.appendChild(box);
  });
  if (!any) container.appendChild(h(`<div class="note">${L.noData}</div>`));
}

function reviewCard() {
  const L = t();
  const card = h(`<div class="card"><div class="sum-title"><h3>${L.reviewTitle}</h3></div><div class="note">${L.reviewHint}</div></div>`);
  summaryRows(card);
  card.appendChild(documentsList(true));
  if (!editing) { const err = errorLine(); if (err) card.appendChild(err); }
  const b = h(`<button class="btn primary block" type="button">${L.allGood}</button>`);
  b.disabled = busy;
  b.onclick = () => act(() => api("POST", `/api/applications/${S.id}/review`, { data_hash: S.data_hash }));
  card.appendChild(b);
  return card;
}

function consentCard() {
  const L = t();
  const card = h(`<div class="card">
    <label class="check"><input type="checkbox" id="c1"><span>${esc(S.consent_text || L.consent1)}</span></label>
    <label class="check"><input type="checkbox" id="c2"><span>${L.consent2}</span></label>
    <div class="why">${ICON.lock}<span>${L.consentNote}</span></div></div>`);
  const b = h(`<button class="btn primary block" type="button" disabled>${L.consentBtn}</button>`);
  const boxes = card.querySelectorAll("input");
  boxes.forEach((x) => x.onchange = () => { b.disabled = busy || ![...boxes].every((y) => y.checked); });
  b.onclick = () => act(() => api("POST", `/api/applications/${S.id}/consent`,
    { data_hash: S.data_hash, share_data: boxes[0].checked, no_guarantee_understood: boxes[1].checked }));
  const err = errorLine(); if (err) card.appendChild(err);
  card.appendChild(b);
  return card;
}

function submitCard() {
  const L = t();
  const last = S.attempts[S.attempts.length - 1];
  const card = h(`<div class="card"><div class="sum-title"><h3>${L.submitTitle}</h3></div><div class="note">${L.submitText}</div></div>`);
  if (last && !last.ok) card.appendChild(h(`<div class="banner err">${L.failed}</div>`));
  const err = errorLine(); if (err) card.appendChild(err);
  if (!confirmSubmit) {
    const b = h(`<button class="btn primary block" type="button">${last && !last.ok ? L.retry : L.submitBtn}</button>`);
    b.disabled = busy;
    b.onclick = () => { confirmSubmit = true; render(); };
    card.appendChild(b);
  } else {
    card.appendChild(h(`<div class="banner warn">${L.sure}</div>`));
    const row = h(`<div class="row end"></div>`);
    const no = h(`<button class="btn ghost" type="button">${L.back}</button>`);
    const yes = h(`<button class="btn primary" type="button" data-testid="final">${L.sureYes}</button>`);
    no.onclick = () => { confirmSubmit = false; render(); };
    yes.onclick = () => act(async () => {
      const r = await api("POST", `/api/applications/${S.id}/submit`, { final_confirmation: true }, { "Idempotency-Key": submitKey });
      submitKey = newKey(); // a definitive answer arrived; a later retry is a new, deliberate attempt
      return r;
    });
    row.append(no, yes);
    card.appendChild(row);
  }
  return card;
}

function submittedCard() {
  const L = t();
  return h(`<div class="card success"><div class="tick">${ICON.check}</div><h3 style="margin:0;color:var(--navy)">${L.sent}</h3>
    <div class="note">${L.refLabel}</div><div class="ref" data-testid="ref">${esc(S.submission.reference)}</div>
    <span class="tag">${L.simRef}</span><div class="note">${L.sentNote}</div></div>`);
}

// ───────────── documents ─────────────
let docError = null;     // { type, msg }
let uploading = null;    // doc type being uploaded

function documentsCard() {
  const L = t();
  const card = h(`<div class="card"><div class="note">${L.docsHint}</div></div>`);
  card.appendChild(documentsList(true));
  return card;
}

/** Checklist rows: status, required period, files with view / replace / remove, upload + camera buttons. */
function documentsList(editable) {
  const L = t();
  const box = h(`<div class="docs" aria-label="${L.docs}"></div>`);
  if (!S.documents.items.length) return box;
  box.appendChild(h(`<div class="sum-sec"><h4>${L.docs}</h4></div>`));
  S.documents.items.forEach((it) => box.appendChild(docRow(it, editable)));
  if (S.documents.extra.length) {
    const ex = h(`<div class="doc extra"><div class="doc-head"><b>${L.notNeeded}</b></div></div>`);
    S.documents.extra.forEach((f) => ex.appendChild(fileRow(f, editable)));
    box.appendChild(ex);
  }
  return box;
}

function docRow(it, editable) {
  const L = t();
  const ok = it.status === "UPLOADED";
  const row = h(`<div class="doc ${ok ? "ok" : "todo"}" data-doc="${it.type}">
    <div class="doc-head"><b>${esc(it.name)}</b><span class="badge ${ok ? "ok" : "req"}">${ok ? "✓ " + L.uploaded : L.required}</span></div>
    ${it.period ? `<div class="note">${L.period}: ${esc(it.period)}</div>` : ""}</div>`);
  it.files.forEach((f) => row.appendChild(fileRow(f, editable)));
  if (editable && !S.submission) {
    const actions = h(`<div class="row"></div>`);
    const up = h(`<button type="button" class="chip accent">${uploading === it.type ? L.uploading : it.files.length ? "+ " + L.addMore : "⬆ " + L.upload}</button>`);
    const cam = h(`<button type="button" class="chip">📷 ${L.photo}</button>`);
    const inUp = h(`<input type="file" class="sr-only" accept="application/pdf,image/jpeg,image/png" aria-label="${L.upload}: ${esc(it.name)}">`);
    const inCam = h(`<input type="file" class="sr-only" accept="image/*" capture="environment" aria-label="${L.photo}: ${esc(it.name)}">`);
    up.disabled = cam.disabled = busy || !!uploading;
    up.onclick = () => inUp.click();
    cam.onclick = () => inCam.click();
    [inUp, inCam].forEach((inp) => inp.onchange = () => { const f = inp.files[0]; inp.value = ""; if (f) uploadDoc(it.type, f); });
    actions.append(up, cam, inUp, inCam);
    row.appendChild(actions);
  }
  if (docError && docError.type === it.type) row.appendChild(h(`<div class="err" role="alert">${ICON.alert}<span>${esc(docError.msg)}</span></div>`));
  return row;
}

function fileRow(f, editable) {
  const L = t();
  const r = h(`<div class="file"><span class="fname">📄 ${esc(f.filename)} <small>(${Math.ceil(f.size / 1024)} KB)</small></span><span class="row"></span></div>`);
  const acts = r.querySelector(".row");
  const view = h(`<a class="btn link" target="_blank" rel="noopener" href="/api/applications/${S.id}/documents/${f.id}/file">${L.view}</a>`);
  acts.appendChild(view);
  if (editable && !S.submission) {
    const rep = h(`<button type="button" class="btn link">${L.replace}</button>`);
    const del = h(`<button type="button" class="btn link danger">${L.remove}</button>`);
    const inp = h(`<input type="file" class="sr-only" accept="application/pdf,image/jpeg,image/png" aria-label="${L.replace}">`);
    rep.disabled = del.disabled = busy || !!uploading;
    rep.onclick = () => inp.click();
    inp.onchange = () => { const file = inp.files[0]; inp.value = ""; if (file) uploadDoc(f.type, file, f.id); };
    del.onclick = () => docAction(f.type, () => api("DELETE", `/api/applications/${S.id}/documents/${f.id}`));
    acts.append(rep, del, inp);
  }
  return r;
}

async function uploadDoc(type, file, replaceId = null) {
  const fd = new FormData();
  if (!replaceId) fd.append("doc_type", type);
  fd.append("file", file);
  uploading = type;
  await docAction(type, async () => {
    const r = await fetch(replaceId ? `/api/applications/${S.id}/documents/${replaceId}` : `/api/applications/${S.id}/documents`,
      { method: replaceId ? "PUT" : "POST", body: fd }).catch(() => { throw Object.assign(new Error(t().net), { network: true }); });
    const data = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(typeof data.detail === "string" ? data.detail : t().net);
    return data;
  });
  uploading = null;
  render();
}

async function docAction(type, fn) {
  if (busy) return;
  busy = true; docError = null; render();
  try { S = await fn(); }
  catch (e) { if (e.network) toast(e.message); else docError = { type, msg: e.message }; }
  finally { busy = false; uploading = null; render(); }
}

// ───────────── reading a document to fill in answers (generic: the spec says which document and fields) ─────────────
const docDraft = {};  // edits in the confirmation card (kept across re-renders)

/** Offer: upload / photograph the document, or continue typing in the chat. */
function docOfferCard(w) {
  const L = t();
  const card = h(`<div class="card id-card"><div class="id-head"><span class="id-ico" aria-hidden="true">🪪</span>
    <div><b>${L.docTitle}</b><div class="note">${esc(L.docText(w.doc_name, w.reads.join(S.lang === "ar" ? "، " : ", ")))}</div></div></div></div>`);
  const row = h(`<div class="row"></div>`);
  const up = h(`<button type="button" class="btn primary">⬆ ${L.docUpload}</button>`);
  const cam = h(`<button type="button" class="btn ghost">📷 ${L.docPhoto}</button>`);
  const inUp = h(`<input type="file" class="sr-only" accept="application/pdf,image/jpeg,image/png" aria-label="${L.docUpload}">`);
  const inCam = h(`<input type="file" class="sr-only" accept="image/*" capture="environment" aria-label="${L.docPhoto}">`);
  const chat = h(`<button type="button" class="btn link">${L.docChat}</button>`);
  up.disabled = cam.disabled = chat.disabled = busy;
  up.onclick = () => inUp.click();
  cam.onclick = () => inCam.click();
  [inUp, inCam].forEach((inp) => inp.onchange = () => { const f = inp.files[0]; inp.value = ""; if (f) uploadForReading(w.doc_type, f); });
  chat.onclick = () => { lastActionFromComposer = false; send({ action: "skip_offer" }); };
  row.append(up, cam, inUp, inCam);
  card.appendChild(row);
  const err = errorLine(); if (err) card.appendChild(err);
  card.appendChild(h(`<div class="why">${ICON.lock}<span>${L.docNote}</span></div>`));
  card.appendChild(h(`<div class="row"></div>`)).appendChild(chat);
  return card;
}

async function uploadForReading(type, file) {
  const fd = new FormData();
  fd.append("doc_type", type);
  fd.append("file", file);
  busyText = t().docReading;
  await act(async () => {
    const r = await fetch(`/api/applications/${S.id}/documents`, { method: "POST", body: fd })
      .catch(() => { throw Object.assign(new Error(t().net), { network: true }); });
    const data = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(typeof data.detail === "string" ? data.detail : t().net);
    return data;
  });
  busyText = null;
  render();
}

/** The values read from the document: editable, saved only when the customer confirms. */
function docConfirmCard(w) {
  const L = t();
  const card = h(`<div class="card"><div class="sum-title"><h3>🪪 ${esc(L.docConfirmTitle(w.doc_name))}</h3></div><div class="note">${L.docConfirmHint}</div></div>`);
  const form = h(`<form class="id-form" novalidate></form>`);
  (w.fixed || []).forEach((x) => form.appendChild(h(`<div class="id-row"><span class="id-label">${esc(x.label)}</span><div class="id-fixed">${esc(x.display)}</div></div>`)));
  w.fields.forEach((f) => {
    const val = docDraft[f.key] ?? f.value ?? "";
    const attrs = f.type === "date" ? `type="date" max="${new Date().toISOString().slice(0, 10)}"`
      : f.type === "national_id" ? 'type="text" inputmode="numeric" maxlength="10" class="ltr" placeholder="9XXXXXXXXX"'
      : ["email", "passport", "phone"].includes(f.type) ? 'type="text" class="ltr"' : 'type="text"';
    const r = h(`<div class="id-row"><label class="id-label" for="doc_${f.key}">${esc(f.label)}${f.read ? "" : ` <span class="badge req">${L.docUnread}</span>`}</label>
      <div class="input-wrap${f.read ? "" : " invalid"}"><input id="doc_${f.key}" name="${f.key}" ${attrs} value="${esc(val)}"></div>
      ${f.previous != null && f.previous !== f.value ? `<div class="note">${L.docPrev}: ${esc(f.previous)}</div>` : ""}</div>`);
    const input = r.querySelector("input");
    input.disabled = busy;
    input.oninput = () => { docDraft[f.key] = input.value; };
    form.appendChild(r);
  });
  const err = errorLine(); if (err) form.appendChild(err);
  const row = h(`<div class="row end"></div>`);
  const cancel = h(`<button type="button" class="btn ghost">${L.docCancel}</button>`);
  const ok = h(`<button type="submit" class="btn primary">${L.docOk}</button>`);
  cancel.disabled = ok.disabled = busy;
  cancel.onclick = () => { Object.keys(docDraft).forEach((k) => delete docDraft[k]); send({ action: "skip_offer" }); };
  form.onsubmit = (e) => {
    e.preventDefault();
    const values = {};
    w.fields.forEach((f) => { values[f.key] = toAscii(form.querySelector(`[name="${f.key}"]`).value.trim()); });
    const nid = w.fields.find((f) => f.type === "national_id");
    if (nid && values[nid.key] && !/^\d{10}$/.test(values[nid.key])) return showInlineError(form.querySelector(`#doc_${nid.key}`).closest(".id-row"), L.idErr);
    lastActionFromComposer = false;
    act(async () => {
      const r = await api("POST", `/api/applications/${S.id}/documents/confirm`, { values });
      Object.keys(docDraft).forEach((k) => delete docDraft[k]);
      return r;
    });
  };
  row.append(cancel, ok);
  form.appendChild(row);
  card.appendChild(form);
  return card;
}

// ───────────── composer, drawer, modal, toast ─────────────
function renderComposer() {
  const L = t();
  const input = $("#input");
  input.placeholder = S.widget.kind === "field" ? L.placeholderField : L.placeholder;
  $("#inputLabel").textContent = input.placeholder;
  input.disabled = busy || !!S.submission;
  $("#sendBtn").disabled = busy || !input.value.trim() || !!S.submission;
  $("#sendBtn").setAttribute("aria-label", L.send);
  if (!busy && lastActionFromComposer) input.focus();
}

function autosize() {
  const el = $("#input");
  el.style.height = "auto";
  el.style.height = Math.min(el.scrollHeight, 140) + "px";
  $("#sendBtn").disabled = busy || !el.value.trim() || !!S?.submission;
}

function renderDrawer() {
  const body = $("#drawerBody");
  body.innerHTML = "";
  const p = h(`<div><div class="row between"><strong>${esc(S.stages.find((s) => s.state === "current")?.title || "")}</strong><span class="note">${S.progress}% ${t().progressOf}</span></div>
    <div class="step-bar" style="margin-top:6px"><i style="width:${S.progress}%"></i></div></div>`);
  body.appendChild(p);
  summaryRows(body, { onlyFilled: true });
  if (S.documents.items.length || S.documents.extra.length) body.appendChild(documentsList(!S.submission));
  $("#drawerClose").setAttribute("aria-label", t().close);
}

function openDrawer(open) {
  $("#drawer").classList.toggle("open", open);
  $("#drawer").setAttribute("aria-hidden", String(!open));
  $("#scrim").classList.toggle("show", open);
  if (open) { renderDrawer(); $("#drawerClose").focus(); }
}

function ask(text, yesLabel, noLabel) {
  return new Promise((resolve) => {
    $("#modalText").textContent = text;
    $("#modalYes").textContent = yesLabel; $("#modalNo").textContent = noLabel;
    $("#modal").hidden = false; $("#modalYes").focus();
    const done = (v) => { $("#modal").hidden = true; resolve(v); };
    $("#modalYes").onclick = () => done(true);
    $("#modalNo").onclick = () => done(false);
  });
}

let toastTimer;
function toast(msg) {
  const el = $("#toast");
  el.textContent = msg; el.hidden = false;
  clearTimeout(toastTimer); toastTimer = setTimeout(() => (el.hidden = true), 4500);
}

// ───────────── events & start-up ─────────────
$("#composer").addEventListener("submit", (e) => {
  e.preventDefault();
  const v = $("#input").value.trim();
  if (!v || busy || !S) return;
  $("#input").value = ""; autosize();
  lastActionFromComposer = true;
  // show the customer's message immediately (optimistic), the server returns the full conversation
  S.messages.push({ role: "user", text: v });
  send({ text: v });
});
$("#input").addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); $("#composer").requestSubmit(); }
});
$("#input").addEventListener("input", autosize);
$("#summaryBtn").onclick = () => openDrawer(!$("#drawer").classList.contains("open"));
$("#drawerClose").onclick = () => openDrawer(false);
$("#scrim").onclick = () => openDrawer(false);
document.addEventListener("keydown", (e) => { if (e.key === "Escape") { openDrawer(false); if (!$("#modal").hidden) $("#modalNo").click(); } });
$("#langBtn").onclick = () => {
  const lang = S.lang === "ar" ? "en" : "ar";
  store.set("sdbcLang", lang);
  act(() => api("PATCH", `/api/applications/${S.id}/lang`, { lang }), { inline: false });
};
$("#newBtn").onclick = async () => {
  if (S && S.messages.length > 1 && !S.submission && !(await ask(t().newConfirm, t().newApp, t().cancel))) return;
  renderedCount = 0; editing = null; widgetError = null; confirmSubmit = false;
  await act(() => api("POST", "/api/applications", { lang: S?.lang || "ar" }), { inline: false });
};

const APP_KEY = "bankingChatbotAppId";

async function boot() {
  const saved = store.get(APP_KEY);
  const lang = store.get("sdbcLang") || "ar";
  try {
    S = saved ? await api("GET", `/api/applications/${saved}`).catch(() => null) : null;
    if (!S) S = await api("POST", "/api/applications", { lang }); // the assistant speaks first
    store.set(APP_KEY, S.id);
    render();
  } catch (e) {
    $("#messages").appendChild(h(`<div class="card"><div class="err">${ICON.alert}<span>${esc(e.message)}</span></div>
      <button class="btn primary" type="button" onclick="location.reload()">${T[lang].retry}</button></div>`));
  }
}
boot();