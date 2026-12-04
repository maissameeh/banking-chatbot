/* voice.js: voice mode. A big circle that talks and listens. No text on the screen.
 * Read app.js first: this file uses its snapshot (S), render() and toast().
 *
 * One voice turn:  the circle reads the question + its options (/speech)
 *                  → listens → the customer stops talking (silence) → the recording goes to /voice
 *                  → the server turns it into text and runs the SAME graph as a typed message → read the reply...
 *
 * Nothing here decides anything about the application: it only listens, plays and follows the snapshot. */
"use strict";

// How the end of a sentence is detected (milliseconds)
const SILENCE_MS = 1200;   // this much quiet after speaking = the customer finished
const IDLE_MS = 20000;     // nobody spoke: start a fresh recording (keeps files small)
const MAX_TURN_MS = 30000; // one answer can't be longer than this

// Steps that need a tap on the screen (upload, review, consent, submit): voice mode reads the message, then goes back to the chat.
const TAP_STEPS = ["documents", "doc_confirm", "review", "consent", "submit", "submitted"];

const V = {
  on: false,
  state: "off",        // listening | sending | preparing | speaking
  turn: 0,             // changes whenever something interrupts, so late answers are ignored
  spokenUpTo: -1,      // index of the last assistant message already read aloud
  failures: 0,         // problems in a row (no sound, server error...)
  stream: null, ctx: null, micAnalyser: null, outAnalyser: null,
  recorder: null, source: null,
  speechStarted: false, speechFrames: 0, lastVoiceAt: 0, listenStartedAt: 0, noise: 0.01,
};

// ───────────── open / close the voice page ─────────────
async function enterVoice() {
  if (!S || V.on || busy) return;
  try {
    V.ctx = V.ctx || new (window.AudioContext || window.webkitAudioContext)();
    await V.ctx.resume(); // allowed now because the customer just clicked
    V.stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
  } catch {
    toast(S.lang === "ar" ? "لازم تسمح للمتصفح يستخدم المايكروفون." : "Please allow the browser to use the microphone.");
    return;
  }
  V.micAnalyser = V.ctx.createAnalyser();
  V.micAnalyser.fftSize = 1024;
  V.ctx.createMediaStreamSource(V.stream).connect(V.micAnalyser);
  V.outAnalyser = V.ctx.createAnalyser();
  V.outAnalyser.fftSize = 1024;
  V.outAnalyser.connect(V.ctx.destination);

  V.on = true;
  V.failures = 0;
  V.spokenUpTo = lastAssistant() - 1; // read the current question aloud first
  $("#voice").hidden = false;
  $("#app").inert = true;
  history.pushState({ voice: true }, ""); // the phone's back button closes the voice page
  requestAnimationFrame(loop);
  next();
}

function exitVoice(fromBackButton = false) {
  if (!V.on) return;
  V.on = false;
  stopListening(false);
  stopSpeaking();
  V.stream?.getTracks().forEach((track) => track.stop()); // the browser's "mic in use" sign goes away
  V.stream = null;
  V.state = "off";
  $("#voice").hidden = true;
  $("#app").inert = false;
  if (!fromBackButton) history.back();
  render(); // the normal chat, same application: everything said is there
}

/** What to do next: read a new reply aloud, otherwise listen. */
function next() {
  if (!V.on) return;
  const i = lastAssistant();
  if (i > V.spokenUpTo) {
    V.spokenUpTo = i;
    speakReply();
  } else {
    listen();
  }
}

function lastAssistant() {
  let last = -1;
  S.messages.forEach((m, i) => { if (m.role === "assistant") last = i; });
  return last;
}

/** Something went wrong (not heard, server error): repeat the question. Three times in a row → back to the chat. */
function problem() {
  if (!V.on) return;
  if (++V.failures >= 3) {
    exitVoice();
    toast(t().net);
    return;
  }
  V.spokenUpTo = lastAssistant() - 1;
  next();
}

// ───────────── listening ─────────────
function listen() {
  if (!V.on) return;
  const my = ++V.turn;
  const type = ["audio/webm;codecs=opus", "audio/webm", "audio/mp4"].find((x) => window.MediaRecorder?.isTypeSupported?.(x)) || "";
  const rec = new MediaRecorder(V.stream, type ? { mimeType: type } : undefined);
  const chunks = [];
  rec.ondataavailable = (e) => { if (e.data.size) chunks.push(e.data); };
  rec.onstop = () => { if (rec.sendIt && my === V.turn) sendRecording(new Blob(chunks, { type: rec.mimeType || type || "audio/webm" })); };
  rec.start(250);
  V.recorder = rec;
  V.speechStarted = false;
  V.speechFrames = 0;
  V.listenStartedAt = performance.now();
  setState("listening");
}

function stopListening(sendIt) {
  const rec = V.recorder;
  V.recorder = null;
  if (!rec) return;
  rec.sendIt = sendIt;
  if (sendIt) setState("sending");
  else V.turn++;
  try { rec.stop(); } catch { /* already stopped */ }
}

/** Runs ~60 times a second while listening: did the customer start talking? did they stop? */
function detectTurnEnd(level) {
  const now = performance.now();
  const threshold = Math.max(0.02, V.noise * 3); // louder than the room's background noise
  if (level > threshold) {
    V.speechFrames++;
    V.lastVoiceAt = now;
    if (V.speechFrames > 6) V.speechStarted = true; // ~0.1 s of real sound, not a click
  } else {
    V.speechFrames = Math.max(0, V.speechFrames - 1);
    if (!V.speechStarted) V.noise = V.noise * 0.95 + level * 0.05; // learn the background noise
  }
  if (V.speechStarted && (now - V.lastVoiceAt > SILENCE_MS || now - V.listenStartedAt > MAX_TURN_MS)) {
    stopListening(true);
  } else if (!V.speechStarted && now - V.listenStartedAt > IDLE_MS) {
    stopListening(false);
    listen();
  }
}

/** The recording goes to the server; the answer is the new snapshot, exactly like after typing. */
async function sendRecording(blob) {
  if (blob.size < 2000) return listen(); // too short to be words
  const ext = blob.type.includes("mp4") ? "m4a" : blob.type.includes("ogg") ? "ogg" : "webm";
  const fd = new FormData();
  fd.append("audio", blob, "voice." + ext);
  setState("sending");
  busy = true;
  try {
    const r = await fetch(`/api/applications/${S.id}/voice`, { method: "POST", body: fd });
    if (!r.ok) throw new Error(String(r.status));
    S = await r.json();
    V.failures = 0;
  } catch {
    busy = false;
    return problem(); // e.g. nothing was heard: the circle asks the question again
  }
  busy = false;
  render(); // the chat and the summary behind are updated too
  next();
}

// ───────────── speaking ─────────────
async function speakReply() {
  const my = ++V.turn;
  setState("preparing");
  try {
    const r = await fetch(`/api/applications/${S.id}/speech`, { method: "POST" });
    if (!r.ok) throw new Error(String(r.status));
    const audio = await V.ctx.decodeAudioData(await r.arrayBuffer());
    if (!V.on || my !== V.turn) return;
    const src = V.ctx.createBufferSource();
    src.buffer = audio;
    src.connect(V.outAnalyser);
    src.onended = () => { if (V.source === src) { V.source = null; afterSpeaking(); } };
    V.source = src;
    src.start();
    setState("speaking");
  } catch {
    if (!V.on || my !== V.turn) return;
    exitVoice(); // no voice available: back to the chat, where the reply is written
  }
}

/** After the reply: listen, or go back to the chat if the next step needs a tap (review, consent, upload...). */
function afterSpeaking() {
  if (S.submission || TAP_STEPS.includes(S.widget.kind)) exitVoice();
  else listen();
}

function stopSpeaking() {
  V.turn++;
  const src = V.source;
  V.source = null;
  if (src) try { src.stop(); } catch { /* already ended */ }
}

// ───────────── the circle ─────────────
const levelBuffer = new Float32Array(1024);
function loudness(analyser) {
  analyser.getFloatTimeDomainData(levelBuffer);
  let sum = 0;
  for (const x of levelBuffer) sum += x * x;
  return Math.sqrt(sum / levelBuffer.length);
}

function loop() {
  if (!V.on) return;
  const analyser = V.state === "speaking" ? V.outAnalyser : V.state === "listening" ? V.micAnalyser : null;
  const level = analyser ? loudness(analyser) : 0;
  $("#orb").style.setProperty("--lvl", Math.min(1, level * 6).toFixed(3));
  if (V.state === "listening" && V.recorder) detectTurnEnd(level);
  requestAnimationFrame(loop);
}

function setState(state) {
  V.state = state;
  $("#orb").dataset.state = state === "sending" || state === "preparing" ? "thinking" : state;
}

/** Called by app.js render(): shows the microphone button only when voice can work. */
function renderVoice() {
  if (!S) return;
  const ar = S.lang === "ar";
  $("#voiceBtn").hidden = !S.ai_enabled || !!S.submission; // voice needs the AI key
  $("#voiceBtn").disabled = busy;
  $("#voiceBtn").setAttribute("aria-label", ar ? "المساعد الصوتي" : "Voice assistant");
  $("#orb").setAttribute("aria-label", ar ? "المساعد الصوتي" : "Voice assistant");
  $("#vClose").setAttribute("aria-label", ar ? "إغلاق" : "Close");
}

// ───────────── buttons ─────────────
$("#voiceBtn").onclick = enterVoice;
$("#vClose").onclick = () => exitVoice();
window.addEventListener("popstate", () => exitVoice(true));

// Tap the circle: interrupt it while it talks, or say "I'm done" without waiting for the silence
$("#orb").onclick = () => {
  if (V.state === "speaking") { stopSpeaking(); listen(); }
  else if (V.state === "listening" && V.speechStarted) stopListening(true);
};
