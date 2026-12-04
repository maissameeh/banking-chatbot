"""
graph.py: the conversation, as a LangGraph graph.

    START → understand ─┬→ guard → extract → check_answers ─┐
                        ├→ read_document ───────────────────┤
                        ├→ submit ──────────────────────────┤
                        └→ (buttons, edits, consent...) ────┴→ save → plan → write_reply → final_check ─┬→ END
                                                                                                        └→ wait_for_customer (pause)
- AI is used in: guard, extract, read_document, write_reply. Every other node is plain code.
- Only code nodes save anything. The AI only proposes.
- "plan" (code, not AI) decides the next step: clarify, next question, documents, review, consent, submit.
- When the customer must answer something specific (a clarification, the review, the consent...), the graph PAUSES
  with interrupt(). LangGraph saves the state, and the customer's next action resumes it.

At the bottom, the Chatbot class is what main.py uses: start(), send(), upload()...
"""
from __future__ import annotations

import copy
import hashlib
import json
import logging
import sqlite3
import threading
import uuid
from typing import TypedDict

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph # type: ignore
from langgraph.types import Command, interrupt

import db
from agents import AIError, WRITE_REPLIES_WITH_AI
from rules import (DECISION_REPLY, NO, YES, Invalid, L, NotAllowed, Text, answer_pending, apply_proposal, ask_customer,
                   check_message, clean, condition_met, option, safe_ai_text, save_value, saved_line, show, simplify, tidy_middle_reply, typed_option)

log = logging.getLogger("graph")


# The state: the one record every node reads and updates

class State(TypedDict, total=False):
    id: str                 # the application id (= LangGraph thread_id)
    lang: str               # "ar" or "en"
    created_at: str         # 
    status: str             # DRAFT → IN_PROGRESS → ... → SUBMITTED
    values: dict            # confirmed answers only
    skipped: list           # optional questions the customer skipped
    pending: dict | None    # a question waiting for the customer
    offers: dict            # document-reading offers the customer answered: doc type → "skipped"/"done"
    accepted_checks: list   # checks (e.g. net > gross) the customer confirmed as correct
    messages: list          # the chat as shown on the page
    documents: list         # uploaded files (the files themselves are in data/uploads)
    review_hash: str | None # fingerprint of what the customer reviewed
    consent: dict | None    # consent is tied to that exact fingerprint
    attempts: list          # submission attempts
    submission: dict | None
    # this turn only
    event: dict | None      # what the customer just did
    turn: dict              # what happened this turn: saved lines, problems, info...
    intent: str | None
    proposals: list
    route: str | None
    next_step: str | None
    draft: dict | None
    outbox: dict | None     # the checked reply + the control to show


def new_turn(said=""):
    return {"said": said, "saved": [], "problems": [], "info": [], "picked": None, "first": False, "exact": False, "quiet": False}


def say(state, text, role="assistant", widget=None, extra=None):
    msg = {"role": role, "text": text, "at": db.now(), **({"widget": widget} if widget else {}), **(extra or {})}
    state["messages"].append(msg)
    db.save_message(state["id"], role, text)


# The flow: plain functions that read the spec and the state


def next_question(spec, state):
    for q in spec.questions:
        if condition_met(state["values"], q.ask_if) is True and q.key not in state["values"] and q.key not in state["skipped"]:
            return q
    return None


def remove_answers_that_no_longer_apply(spec, state):
    removed, again = [], True
    while again:
        again = False
        for q in spec.questions:
            if q.key in state["values"] and condition_met(state["values"], q.ask_if) is False:
                del state["values"][q.key]
                removed.append(q)
                again = True
    return removed


def stopped_by(spec, state):
    """A question whose answer stops the application (e.g. not salaried)."""
    for q in spec.questions:
        if q.not_supported and state["values"].get(q.key) in q.not_supported:
            return q
    return None


def failing_check(spec, state):
    v = state["values"]
    for i, c in enumerate(spec.checks):
        if c.field in v and c.other_field in v and i not in state["accepted_checks"]:
            if (c.must_be == "lower_or_equal" and v[c.field] > v[c.other_field]) or (c.must_be == "higher_or_equal" and v[c.field] < v[c.other_field]):
                return i, c
    return None


def needed_documents(spec, state):
    return [d for d in spec.documents if condition_met(state["values"], d.needed_if) is True]


def missing_documents(spec, state):
    have = {d["type"] for d in state["documents"]}
    return [d for d in needed_documents(spec, state) if d.type not in have]


def document_to_offer(spec, state, can_read):
    """Offer to read a document (e.g. the ID) when the section it fills in starts."""
    q = next_question(spec, state)
    if not can_read or not q or state["pending"]:
        return None
    have = {d["type"] for d in state["documents"]}
    for d in spec.documents:
        if (d.offer_in_section == q.section and d.read and d.type not in have and d.type not in state["offers"]
                and condition_met(state["values"], d.needed_if) is not False and any(k not in state["values"] for k in d.read)):
            return d
    return None


def fingerprint(state):
    """Of the answers AND the documents. Review and consent are tied to exactly this."""
    docs = sorted(f"{d['type']}:{d['sha256']}" for d in state["documents"])
    return hashlib.sha256(json.dumps({"values": state["values"], "documents": docs}, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def whats_missing(spec, state):
    issues = []
    stop = stopped_by(spec, state)
    if stop:
        issues.append(("stopped", stop.key, stop.not_supported_message))
    for q in spec.questions:
        if q.required and condition_met(state["values"], q.ask_if) is True and q.key not in state["values"]:
            issues.append(("missing", q.key, Text(ar=f"ناقص: {q.label.ar}", en=f"Missing: {q.label.en}")))
    if state["pending"]:
        issues.append(("question", state["pending"]["field"], Text(ar="سؤال بانتظار إجابتك في المحادثة.", en="A question is waiting for your answer in the chat.")))
    bad = failing_check(spec, state)
    if bad:
        issues.append(("check", bad[1].field, bad[1].message))
    for d in missing_documents(spec, state):
        issues.append(("document", d.type, Text(ar=f"مستند مطلوب: {d.name.ar}", en=f"Required document: {d.name.en}")))
    return issues


def update_status(spec, state):
    h = fingerprint(state)
    consent_ok = bool(state["consent"] and state["consent"]["hash"] == h)
    if state["submission"]:
        s = "SUBMITTED"
    elif not state["values"] and not state["documents"]:
        s = "DRAFT"
    elif state["pending"]:
        s = "NEEDS_CLARIFICATION"
    elif whats_missing(spec, state):
        s = "IN_PROGRESS"
    elif state["attempts"] and not state["attempts"][-1]["ok"] and consent_ok and state["review_hash"] == h:
        s = "SUBMISSION_FAILED"
    elif state["review_hash"] == h and consent_ok:
        s = "READY_TO_SUBMIT"
    else:
        s = "READY_FOR_REVIEW"
    state["status"] = s


def decide_next_step(spec, state, can_read):
    """The planner. Code, not AI: the order of a bank process never depends on a model."""
    h = fingerprint(state)
    if state["submission"]:
        return "done"
    if state["pending"]:
        return "clarify"
    if stopped_by(spec, state):
        return "stopped"
    if document_to_offer(spec, state, can_read):
        return "offer_document"
    if next_question(spec, state):
        return "ask"
    if missing_documents(spec, state):
        return "documents"
    if state["review_hash"] != h:
        return "review"
    if not state["consent"] or state["consent"]["hash"] != h:
        return "consent"
    return "submit"


# Steps where the graph pauses and waits for something specific from the customer
PAUSE_STEPS = {"clarify", "documents", "review", "consent", "submit"}


def must_say(spec, state, step, can_read):
    """The one thing the assistant must ask or say next. The AI may reword it, never change it."""
    if step == "clarify":
        return L(state, tuple(state["pending"]["question"]))
    if step == "stopped":
        return L(state, stopped_by(spec, state).not_supported_message)
    if step == "offer_document":
        d, q = document_to_offer(spec, state, can_read), next_question(spec, state)
        ar = "، ".join(spec.q(k).label.ar for k in d.read)
        en = ", ".join(spec.q(k).label.en for k in d.read)
        return L(state, (f"لتوفّر وقتك: ارفع صورة {d.name.ar} أو صوّرها، وأنا بقرأ منها ({ar})، وبتراجعها قبل ما أحفظ أي شي. أو إذا بتحب نكمّل بالمحادثة: {q.question.ar}",
                         f"To save time, upload or photograph your {d.name.en} and I'll read it ({en}); you'll check everything before it's saved. Or, to continue in the chat: {q.question.en}"))
    if step == "ask":
        return L(state, next_question(spec, state).question)
    return L(state, {
        "documents": ("خلصنا الأسئلة! آخر خطوة قبل المراجعة: ارفع المستندات المطلوبة أدناه، ملف أو صورة بكاميرا الجوال.",
                      "We're done with the questions! Last step before review: upload the documents below, as a file or a phone photo."),
        "review": ("اكتملت المعلومات. راجع ملخص طلبك أدناه، وإذا كل شيء صحيح اضغط «المعلومات صحيحة».",
                   "All the information is complete. Please review your summary below and press “Everything is correct”."),
        "consent": ("قبل الإرسال بنحتاج موافقتك على مشاركة معلومات طلبك مع البنك.", "Before sending, we need your consent to share your application with the bank."),
        "submit": ("كل شيء جاهز. لما تكون جاهز اضغط «إرسال الطلب». الإرسال يبدأ مراجعة البنك ولا يعني الموافقة.",
                   "Everything is ready. Press “Submit” when you're ready. Submitting starts the bank's review and does not mean approval."),
        "done": ("تم إرسال طلبك. فريق البنك رح يراجعه ويتخذ القرار، وبيتواصل البنك معك.",
                 "Your application was sent. The bank's team will review it and decide, and the bank will contact you."),
    }[step])


def question_widget(spec, state, q):
    lang = state["lang"]
    return {"kind": "field", "key": q.key, "type": q.type, "label": q.label.get(lang), "question": q.question.get(lang),
            "help": q.help.get(lang) if q.help else None, "why": q.why.get(lang) if q.why else None, "optional": not q.required,
            "options": [{"value": o.value, "label": o.label.get(lang)} for o in q.options or []],
            "suggestions": q.quick_amounts, "choices": [{"value": c.value, "label": c.label.get(lang)} for c in q.quick_choices or []],
            "min_age": q.min_age, "value": state["values"].get(q.key)}


def widget_for(spec, state, step, can_read):
    """The control shown under the assistant's message (buttons, input, upload card, summary...)."""
    lang = state["lang"]
    if step == "clarify":
        p = state["pending"]
        if p["kind"] == "document":
            d = spec.doc(p["doc_type"])
            return {"kind": "doc_confirm", "doc_type": d.type, "doc_name": d.name.get(lang),
                    "fields": [{"key": k, "type": spec.q(k).type, "label": spec.q(k).label.get(lang), "value": p["values"].get(k),
                                "read": k in p["values"], "previous": state["values"].get(k)} for k in d.read],
                    "fixed": [{"label": spec.q(v.field).label.get(lang), "display": show(spec.q(v.field), clean(spec.q(v.field), v.value), lang)} for v in d.sets]}
        return {"kind": "clarification", "field": p["field"], "options": [{"id": o["id"], "label": L(state, tuple(o["label"]))} for o in p["options"]]}
    if step == "stopped":
        return question_widget(spec, state, stopped_by(spec, state))
    if step == "offer_document":
        d = document_to_offer(spec, state, can_read)
        return {"kind": "doc_offer", "doc_type": d.type, "doc_name": d.name.get(lang), "reads": [spec.q(k).label.get(lang) for k in d.read]}
    if step == "ask":
        return question_widget(spec, state, next_question(spec, state))
    return {"kind": "submitted" if step == "done" else step}


def stages(spec, state, step):
    order = [s.key for s in spec.sections] + (["documents"] if spec.documents else []) + ["review", "submit"]
    titles = {s.key: s.title for s in spec.sections} | {"documents": Text(ar="المستندات", en="Documents"),
                                                       "review": Text(ar="المراجعة", en="Review"), "submit": Text(ar="الإرسال", en="Submit")}
    current = None
    if step in ("ask", "offer_document"):
        current = next_question(spec, state).section
    elif step == "stopped":
        current = stopped_by(spec, state).section
    elif step == "clarify" and spec.q(state["pending"]["field"]):
        current = spec.q(state["pending"]["field"]).section
    elif step in ("documents", "review"):
        current = step
    elif step in ("consent", "submit"):
        current = "submit"
    result = []
    for code in order:
        if state["submission"]:
            s = "done"
        elif current is None:
            s = "todo"
        else:
            s = "done" if order.index(code) < order.index(current) else "current" if code == current else "todo"
        result.append({"code": code, "title": L(state, titles[code]), "state": s})
    return result


def page_data(spec, state, ai_on, can_read):
    """Everything the web page needs, in one dictionary."""
    lang = state["lang"]
    step = decide_next_step(spec, state, can_read)
    issues = whats_missing(spec, state)
    missing = {i[1] for i in issues if i[0] == "missing"}
    attention = {i[1] for i in issues if i[0] in ("stopped", "question", "check")}
    summary = []
    for sec in spec.sections:
        rows = []
        for q in spec.questions:
            if q.section != sec.key or condition_met(state["values"], q.ask_if) is not True:
                continue
            status = ("missing" if q.key in missing else "attention" if q.key in attention else
                      "skipped" if q.key in state["skipped"] else "confirmed" if q.key in state["values"] else "optional")
            rows.append({**question_widget(spec, state, q), "display": show(q, state["values"].get(q.key), lang), "status": status})
        summary.append({"code": sec.key, "title": sec.title.get(lang), "fields": rows})
    needed = [q for q in spec.questions if q.required and condition_met(state["values"], q.ask_if) is True]
    docs_needed = needed_documents(spec, state)
    public = lambda d: {k: d[k] for k in ("id", "type", "filename", "content_type", "size", "at")}  # noqa: E731
    doc_items = []
    for d in docs_needed:
        files = [public(x) for x in state["documents"] if x["type"] == d.type]
        period = (f"آخر {d.months} {'شهر' if d.months == 1 else 'أشهر'}" if lang == "ar" else f"last {d.months} month{'s' if d.months > 1 else ''}") if d.months else None
        doc_items.append({"type": d.type, "name": d.name.get(lang), "period": period, "status": "UPLOADED" if files else "REQUIRED", "files": files})
    needed_types = {d.type for d in docs_needed}
    h = fingerprint(state)
    return {
        "id": state["id"], "title": spec.title.get(lang), "consent_text": spec.consent.get(lang), "lang": lang,
        "status": state["status"], "ai_enabled": ai_on, "messages": state["messages"], "widget": widget_for(spec, state, step, can_read),
        "stages": stages(spec, state, step), "summary": summary,
        "issues": [{"code": i[0], "field": i[1], "message": i[2].get(lang)} for i in issues],
        "progress": round(100 * sum(q.key in state["values"] for q in needed) / len(needed)) if needed else 0,
        "data_hash": h, "review_ok": state["review_hash"] == h, "consent_ok": bool(state["consent"] and state["consent"]["hash"] == h),
        "attempts": [{k: a.get(k) for k in ("at", "ok", "reference", "error")} for a in state["attempts"]], "submission": state["submission"],
        "documents": {"items": doc_items, "extra": [{**public(x), "name": spec.doc(x["type"]).name.get(lang)} for x in state["documents"] if x["type"] not in needed_types]},
    }


def confirm_document_values(spec, state, values):
    """The customer checked (and maybe corrected) the values read from a document. Check all, then save."""
    p = state["pending"]
    if not p or p["kind"] != "document":
        raise Invalid("لا توجد بيانات بانتظار التأكيد.", "There are no details waiting for confirmation.")
    d = spec.doc(p["doc_type"])
    cleaned = {}
    for key in d.read:
        q = spec.q(key)
        if str(values.get(key) or "").strip() == "":
            raise Invalid(f"اكتب {q.label.ar}.", f"Please enter your {q.label.en}.")
        try:
            cleaned[key] = clean(q, values[key])
        except Invalid as e:
            raise Invalid(f"{q.label.ar}: {e.ar}", f"{q.label.en}: {e.en}") from None
    state["pending"] = None
    lines = []
    for key, value in [*((v.field, v.value) for v in d.sets), *cleaned.items()]:
        old, new = save_value(spec, state, key, value)
        lines.append(saved_line(spec, state, key, old, new))
    state["offers"][d.type] = "done"
    return lines


# The graph's nodes

def build_graph(spec, ai):
    can_read = ai is not None
    copy_of = lambda state: copy.deepcopy(dict(state))  # noqa: E731  (each node works on a copy, then returns it)

    def understand(state):
        """What did the customer just do? Buttons and edits are handled right here; typed messages go to the AI."""
        s = copy_of(state)
        event = s.get("event") or {"type": "start"}
        kind = event["type"]
        s.update(turn=new_turn(), intent=None, proposals=[], route="save", draft=None)
        turn = s["turn"]
        offer = document_to_offer(spec, s, can_read)
        if offer and kind in ("message", "answer", "skip"):
            s["offers"][offer.type] = "skipped"  # they chose to answer in the chat instead

        if kind == "start":
            turn["first"], s["route"] = True, "plan"

        elif kind == "message":
            text = event["text"]
            say(s, text, "user")
            turn["said"] = text
            p = s["pending"]
            if p and p["kind"] == "document":
                if YES.match(simplify(text)) and all(k in p["values"] for k in spec.doc(p["doc_type"]).read):
                    turn["saved"] += confirm_document_values(spec, s, p["values"])
                elif NO.match(simplify(text)):
                    s["pending"], s["offers"][p["doc_type"]] = None, "skipped"
                    turn["saved"].append(L(s, ("تمام، ما حفظت البيانات. خلينا نكمل بالمحادثة.", "OK, I didn't save those details. Let's continue in the chat.")))
                else:
                    turn["info"].append(L(s, ("راجع البيانات بالبطاقة أدناه واضغط «البيانات صحيحة»، أو «إلغاء» لنكمل بالمحادثة.",
                                              "Please check the details in the card below and press “The details are correct”, or “Cancel” to continue in the chat.")))
                    s["route"] = "plan"
            elif p and (picked := typed_option(s, text)):
                turn["saved"] += answer_pending(spec, s, picked)  # e.g. typed "صافي" for gross/net: no AI needed
            else:
                s["route"] = "guard"

        elif kind == "answer":  # a button or an input under a question
            q = spec.q(event["field"])
            value = clean(q, event["value"])
            say(s, show(q, value, s["lang"]), "user", extra={"field": q.key, "value": value})
            turn["picked"] = f"{L(s, q.label)}: {show(q, value, s['lang'])}"
            old, new = save_value(spec, s, q.key, value)
            turn["saved"].append(saved_line(spec, s, q.key, old, new))

        elif kind == "option":  # a button of an open question
            o = next(x for x in s["pending"]["options"] if x["id"] == event["option"])
            say(s, L(s, tuple(o["label"])), "user", extra={"option": o["id"]})
            turn["picked"] = L(s, tuple(o["label"]))
            turn["saved"] += answer_pending(spec, s, o["id"])

        elif kind == "skip":
            say(s, L(s, ("تخطي", "Skip")), "user", extra={"field": event["field"], "skipped": True})
            s["skipped"].append(event["field"])

        elif kind == "no_thanks":  # "continue in the chat" on a document offer, or "cancel" on a document confirmation
            say(s, L(s, ("بكمّل بالمحادثة", "I'll continue in the chat")), "user")
            p = s["pending"]
            if p and p["kind"] == "document":
                s["pending"], s["offers"][p["doc_type"]] = None, "skipped"
            elif offer:
                s["offers"][offer.type] = "skipped"

        elif kind == "edit":  # from the summary
            old, new = save_value(spec, s, event["field"], event["value"])
            turn["saved"].append(saved_line(spec, s, event["field"], old, new))
            turn["exact"] = True

        elif kind == "upload":
            doc, d = event["doc"], spec.doc(event["doc"]["type"])
            s["documents"].append(doc)
            if can_read and d.read and not s["pending"] and any(k not in s["values"] for k in d.read):
                say(s, L(s, (f"📎 {d.name.ar}", f"📎 {d.name.en}")), "user")
                s["route"] = "read_document"
            else:
                turn["saved"].append(L(s, (f"استلمت {d.name.ar} ✓", f"Received your {d.name.en} ✓")))
                turn["quiet"] = True

        elif kind == "remove_document":
            doc = next(x for x in s["documents"] if x["id"] == event["doc_id"])
            s["documents"].remove(doc)
            if s["pending"] and s["pending"].get("doc_id") == doc["id"]:
                s["pending"] = None
            turn["saved"].append(L(s, (f"حذفت {spec.doc(doc['type']).name.ar}.", f"Removed your {spec.doc(doc['type']).name.en}.")))
            turn["quiet"] = True

        elif kind == "confirm_document":
            say(s, L(s, ("البيانات صحيحة ✓", "The details are correct ✓")), "user")
            turn["saved"] += confirm_document_values(spec, s, event["values"])

        elif kind == "review_ok":
            say(s, L(s, ("المعلومات صحيحة ✓", "Everything is correct ✓")), "user")
            s["review_hash"] = event["data_hash"]
            turn["saved"].append(L(s, ("شكراً على المراجعة!", "Thanks for reviewing!")))

        elif kind == "consent":
            say(s, L(s, ("أوافق ✓", "I agree ✓")), "user")
            s["consent"] = {"hash": event["data_hash"], "at": db.now()}
            turn["saved"].append(L(s, ("تم تسجيل موافقتك ✓", "Consent recorded ✓")))
            db.log(s["id"], "customer", "consent", {"fingerprint": event["data_hash"]})

        elif kind == "submit":
            s["route"] = "submit"

        elif kind == "language":
            s["lang"] = event["lang"]
            turn["info"].append(L(s, ("تمام، رح نكمل بالعربي.", "Sure, let's continue in English.")))
            turn["exact"], s["route"] = True, "plan"
        return s

    def guard(state):
        """Is the message safe? Plain code rules first (fast, free), then guard_agent."""
        s = copy_of(state)
        turn = s["turn"]
        hidden, problem = check_message(turn["said"])
        if hidden != turn["said"]:
            s["messages"][-1]["text"] = turn["said"] = hidden
        s["route"] = "plan"
        if problem == "injection":
            turn["info"].append(L(s, ("أنا هنا فقط لمساعدتك في هذا الطلب، فخلينا نكمل.", "I'm only here to help with this application, so let's continue.")))
            db.log(s["id"], "guard", "blocked", {"why": "injection (code rule)"})
            return s
        if problem == "secret":
            turn["info"].append(L(s, ("لا تشارك أبداً كلمات السر أو رموز التحقق (OTP) أو أرقام البطاقات. البنك ما بيطلبها منك، وأخفيت الرقم من رسالتك.",
                                      "Never share passwords, one-time codes (OTP) or card numbers. The bank never asks for them, and I've hidden the number from your message.")))
            db.log(s["id"], "guard", "blocked", {"why": "secret"})
            return s
        if ai is None:
            turn["info"].append(L(s, ("الفهم الذكي غير مفعّل (أضف OPENAI_API_KEY في ملف .env)، فما بقدر أفهم الرسائل المكتوبة. جاوب باستخدام الخيارات أدناه.",
                                      "Smart understanding is off (add OPENAI_API_KEY to .env), so I can't read typed messages. Please use the options below.")))
            return s
        q = next_question(spec, s)
        try:
            result = ai.check(spec, {"current_question": q.question.en if q else None, "message": hidden})
        except AIError as e:
            log.warning(e)
            turn["info"].append(L(s, ("تعذّر الوصول إلى خدمة الذكاء الاصطناعي الآن. إجاباتك محفوظة؛ حاول مجدداً أو استخدم الخيارات أدناه.",
                                      "The AI service is unavailable right now. Your answers are saved; try again or use the options below.")))
            return s
        s["intent"] = result.intent
        if not result.safe:
            turn["info"].append(L(s, ("أنا هنا فقط لمساعدتك في هذا الطلب، فخلينا نكمل.", "I'm only here to help with this application, so let's continue.")))
            db.log(s["id"], "guard_agent", "blocked", {"why": result.reason})
        elif result.intent == "decision_question":
            turn["info"].append(L(s, DECISION_REPLY))
        elif result.intent == "wants_human":
            db.log(s["id"], "system", "handoff", {"message": hidden})
            turn["info"].append(L(s, ("سجّلت طلبك للتواصل مع موظف من البنك، ورح يتواصلوا معك. بنفس الوقت بنقدر نكمل طلبك هون.",
                                      "I've asked a bank employee to contact you. Meanwhile, we can continue your application here.")))
        elif result.intent in ("question", "off_topic", "greeting"):
            pass  # write_reply answers it (from the spec's glossary and FAQ only)
        elif result.intent == "not_sure" and q and q.help:
            turn["info"].append(L(s, q.help))
        else:
            s["route"] = "extract"
        return s

    def extract(state):
        """extractor_agent proposes answers. Nothing is saved here."""
        s = copy_of(state)
        q = next_question(spec, s)
        current = s["pending"]["field"] if s["pending"] else (q.key if q else None)
        facts = {"questions": [{"key": x.key, "type": x.type, "label": x.label.en, **({"options": [o.value for o in x.options]} if x.options else {})}
                               for x in spec.questions if condition_met(s["values"], x.ask_if) is not False],
                 "current_question": current, "saved_answers": s["values"], "message": s["turn"]["said"]}
        try:
            s["proposals"] = [p.model_dump() for p in ai.extract(spec, facts).proposals]
            db.log(s["id"], "extractor_agent", "proposed", s["proposals"])
            s["route"] = "check_answers"
        except AIError as e:
            log.warning(e)
            s["turn"]["info"].append(L(s, ("تعذّر الوصول إلى خدمة الذكاء الاصطناعي الآن. حاول مجدداً أو استخدم الخيارات أدناه.",
                                           "The AI service is unavailable right now. Try again or use the options below.")))
            s["route"] = "plan"
        return s

    def check_answers(state):
        """Code decides about every proposal: save it, ask to confirm, ask which one, or ignore it."""
        s = copy_of(state)
        turn = s["turn"]
        q = next_question(spec, s)
        for p in s["proposals"]:
            if s["pending"] and (not p["field"] or p["other_readings"]):
                continue  # one question at a time
            line = apply_proposal(spec, s, p, turn["said"], q.key if q else None)
            if line and line.startswith("⚠️"):
                turn["problems"].append(line[2:].strip())
            elif line:
                turn["saved"].append(line)
        if not turn["saved"] and not turn["problems"] and not s["pending"]:
            turn["problems"].append(L(s, ("ما فهمت إجابتك تماماً. ممكن توضحها أكثر، أو تختار من الخيارات أدناه؟",
                                          "I didn't quite get that. Could you say it differently, or pick one of the options below?")))
        return s

    def read_document(state):
        """document_agent reads the file; the customer then confirms the values in a card (nothing is saved here)."""
        s = copy_of(state)
        doc = s["documents"][-1]
        d = spec.doc(doc["type"])
        facts = {"expected_document": d.name.en, "questions": [{"key": k, "type": spec.q(k).type, "label": spec.q(k).label.en} for k in d.read]}
        try:
            reading = ai.read_document(facts, db.read_file(doc), doc["content_type"]).model_dump()
            db.save_ai_reading(doc["id"], reading)
            db.log(s["id"], "document_agent", "read", {"document": d.type, "fields": [v["field"] for v in reading["values"]]})
        except AIError as e:
            log.warning(e)
            reading = None
        if not reading or not reading["is_the_right_document"]:
            s["documents"].remove(doc)  # throw it away so the customer can try again
            db.delete_file(doc)
            s["turn"]["problems"].append(L(s, (f"ما قدرت أتعرّف على {d.name.ar} بالملف. جرّب صورة أوضح، أو كمّل بالمحادثة.",
                                               f"I couldn't recognise your {d.name.en} in this file. Try a clearer photo, or continue in the chat.")))
            return s
        found = {}
        for v in reading["values"]:
            if v["field"] in d.read and v["field"] not in found:
                try:
                    found[v["field"]] = clean(spec.q(v["field"]), v["value"])
                except Invalid:
                    pass  # unreadable → the customer types it in the card
        if not found:
            s["turn"]["problems"].append(L(s, ("ما قدرت أقرأ البيانات بوضوح. جرّب صورة أوضح بإضاءة جيدة، أو كمّل بالمحادثة.",
                                               "I couldn't read the details clearly. Try a sharper photo in good light, or continue in the chat.")))
            return s
        s["pending"] = {"kind": "document", "field": d.read[0], "doc_id": doc["id"], "doc_type": d.type, "values": found, "options": [],
                        "question": [f"هذه البيانات اللي قرأتها من {d.name.ar}. راجعها وعدّل أي شي إذا لزم، وبعدين اضغط «البيانات صحيحة». ما بحفظ شي قبل تأكيدك.",
                                     f"Here are the details I read from your {d.name.en}. Check them, edit anything if needed, then press “The details are correct”. Nothing is saved before you confirm."]}
        return s

    def submit(state):
        """Code only, after review and consent. In this demo the 'bank' is simulated (SIM- references)."""
        s = copy_of(state)
        attempt = {"key": s["event"]["idempotency_key"], "at": db.now(), "ok": True,
                   "reference": "SIM-" + hashlib.sha256((s["id"] + fingerprint(s)).encode()).hexdigest()[:8].upper()}
        s["attempts"].append(attempt)
        db.save_submission(s["id"], attempt)
        db.log(s["id"], "system", "submitted", {"reference": attempt["reference"]})
        s["submission"] = {"reference": attempt["reference"], "at": attempt["at"], "simulated": True}
        s["turn"]["saved"].append(L(s, (f"تم إرسال طلبك إلى النظام التجريبي للبنك ✓ الرقم المرجعي: {attempt['reference']}.",
                                        f"Your application was sent to the bank's simulated system ✓ Reference: {attempt['reference']}.")))
        s["turn"]["exact"] = True
        return s

    def save(state):
        """Apply the spec's checks, drop answers that no longer apply, save to the database."""
        s = copy_of(state)
        bad = failing_check(spec, s)
        if bad and not s["pending"]:
            i, c = bad
            ask_customer(s, "check", c.field, (c.message.ar, c.message.en),
                         [option("a", (f"إعادة إدخال {spec.q(c.field).label.ar}", f"Re-enter {spec.q(c.field).label.en}"), "clear", c.field),
                          option("b", (f"إعادة إدخال {spec.q(c.other_field).label.ar}", f"Re-enter {spec.q(c.other_field).label.en}"), "clear", c.other_field),
                          option("c", ("الرقمان صحيحان", "Both are correct"), "accept", c.field, i)])
        removed = remove_answers_that_no_longer_apply(spec, s)
        if removed:
            names = ("، " if s["lang"] == "ar" else ", ").join(L(s, q.label) for q in removed)
            s["turn"]["saved"].append(L(s, (f"وشلنا ما عاد ينطبق عليك: {names}", f"Removed what no longer applies: {names}")))
        update_status(spec, s)
        db.save_application(s)
        if s["turn"]["saved"]:
            db.log(s["id"], "system", "saved", {"event": (s.get("event") or {}).get("type"), "lines": s["turn"]["saved"]})
        return s

    def plan(state):
        """Decide the next step (code, not AI)."""
        s = copy_of(state)
        s["next_step"] = decide_next_step(spec, s, can_read)
        update_status(spec, s)
        return s

    def write_reply(state):
        """interviewer_agent writes the words. The fixed template is kept as a fallback."""
        s = copy_of(state)
        step, turn = s["next_step"], s["turn"]
        template = L(s, spec.intro) + "\n\n" + must_say(spec, s, step, can_read) if turn["first"] else \
            "\n".join([*turn["saved"], *[f"⚠️ {p}" for p in turn["problems"]], must_say(spec, s, step, can_read)])
        use_ai = (ai is not None and WRITE_REPLIES_WITH_AI and not turn["exact"]
                  and step in ("ask", "clarify", "offer_document", "stopped", "documents")
                  and not (step == "clarify" and s["pending"]["kind"] == "document")
                  and (turn["first"] or turn["saved"] or turn["problems"] or turn["picked"] or s["intent"] in ("question", "off_topic", "greeting")))
        facts, text = None, None
        if use_ai:
            facts = {"first_message": turn["first"], "customer_message": turn["said"] or None, "customer_picked": turn["picked"],
                     "customer_question": turn["said"] if s["intent"] in ("question", "off_topic") else None,
                     "saved_or_changed": turn["saved"], "problems": turn["problems"], "must_ask": must_say(spec, s, step, can_read),
                     "previous_reply": next((m["text"] for m in reversed(s["messages"]) if m["role"] == "assistant"), None)}
            try:
                text = ai.write_reply(spec, facts, s["lang"])
            except AIError as e:
                log.warning(e)
        s["draft"] = {"text": text, "template": template, "facts": facts}
        return s

    def final_check(state):
        """Every AI word is checked before the customer sees it. If anything fails, the fixed template is used."""
        s = copy_of(state)
        step, turn, draft = s["next_step"], s["turn"], s["draft"]
        text = draft["template"]
        if draft["text"]:
            ai_text = draft["text"] if turn["first"] else tidy_middle_reply(draft["text"])  # no "أهلاً" in the middle of a chat
            ok = safe_ai_text(ai_text, spec.forbidden_words, json.dumps(draft["facts"], ensure_ascii=False), spec.knowledge, draft["template"])
            if ok and step in ("ask", "clarify", "offer_document") and "?" not in ok and "؟" not in ok:
                ok = None  # it must still ask the question
            if ok:
                text = ok
            else:
                db.log(s["id"], "guard", "reply_replaced", {"ai_text": draft["text"][:500]})
        if turn["info"]:
            text = "\n\n".join(turn["info"] + [text])
        w = widget_for(spec, s, step, can_read)
        last = next((m for m in reversed(s["messages"]) if m["role"] == "assistant"), None)
        if not (turn["quiet"] and last and last.get("widget", {}).get("kind") == w["kind"]):
            say(s, text, widget=w)  # (quiet uploads don't add a new message while the same card is showing)
        s["outbox"], s["event"] = {"text": text, "widget": w}, None
        return s

    def wait_for_customer(state):
        """PAUSE. The graph stops here; LangGraph saves the state. The customer's next action resumes it."""
        event = interrupt(state["outbox"])
        return {"event": event}

    g = StateGraph(State)
    for node in (understand, guard, extract, check_answers, read_document, submit, save, plan, write_reply, final_check, wait_for_customer):
        g.add_node(node.__name__, node)
    g.add_edge(START, "understand")
    g.add_conditional_edges("understand", lambda s: s["route"], ["guard", "save", "plan", "read_document", "submit"])
    g.add_conditional_edges("guard", lambda s: s["route"], ["extract", "plan"])
    g.add_conditional_edges("extract", lambda s: s["route"], ["check_answers", "plan"])
    for node in ("check_answers", "read_document", "submit"):
        g.add_edge(node, "save")
    g.add_edge("save", "plan")
    g.add_edge("plan", "write_reply")
    g.add_edge("write_reply", "final_check")
    g.add_conditional_edges("final_check", lambda s: "wait_for_customer" if s["next_step"] in PAUSE_STEPS else END, ["wait_for_customer", END])
    g.add_edge("wait_for_customer", "understand")
    return g


# The chatbot: what main.py talks to


class Chatbot:
    def __init__(self, spec, ai, checkpoint_file=None):
        self.spec, self.ai = spec, ai
        saver = SqliteSaver(sqlite3.connect(checkpoint_file or db.DATA / "checkpoints.db", check_same_thread=False))
        self.graph = build_graph(spec, ai).compile(checkpointer=saver)
        self.locks = {}

    def config(self, app_id):
        return {"configurable": {"thread_id": app_id}, "recursion_limit": 60}

    def state(self, app_id):
        values = self.graph.get_state(self.config(app_id)).values
        if not values:
            raise KeyError(app_id)
        return values

    def page(self, app_id):
        return page_data(self.spec, self.state(app_id), self.ai is not None, self.ai is not None)

    def start(self, lang="ar"):
        """A new application: the assistant speaks first."""
        app_id = uuid.uuid4().hex
        state = {"id": app_id, "lang": lang, "created_at": db.now(), "status": "DRAFT", "values": {}, "skipped": [], "pending": None,
                 "offers": {}, "accepted_checks": [], "messages": [], "documents": [], "review_hash": None, "consent": None,
                 "attempts": [], "submission": None, "event": {"type": "start"}}
        db.save_application(state)
        db.log(app_id, "system", "started", {"spec_sha256": hashlib.sha256(self.spec.text.encode()).hexdigest()})
        self.graph.invoke(state, self.config(app_id))
        return self.page(app_id)

    def send(self, app_id, event):
        """Any customer action. If the graph is paused, it resumes; otherwise a new turn starts on the same thread."""
        with self.locks.setdefault(app_id, threading.RLock()):
            state = self.state(app_id)
            if event["type"] == "submit" and any(a["key"] == event.get("idempotency_key") for a in state["attempts"]):
                return self.page(app_id)  # same key again (double click) → never sent twice
            self.check_before(state, event)
            if self.graph.get_state(self.config(app_id)).next:
                self.graph.invoke(Command(resume=event), self.config(app_id))
            else:
                self.graph.invoke({"event": event}, self.config(app_id))
            return self.page(app_id)

    def check_before(self, state, event):
        """Wrong button input is rejected BEFORE the graph runs, so the error shows next to the control and nothing is recorded."""
        kind, spec = event["type"], self.spec
        if state["submission"] and kind != "language":
            raise PermissionError("This application was already submitted and can't be changed.")
        if kind in ("answer", "edit"):
            q = spec.q(event.get("field") or "")
            if q is None or condition_met(state["values"], q.ask_if) is False:
                raise Invalid("سؤال غير معروف.", "Unknown question.")
            clean(q, event.get("value"))
        elif kind == "option" and not any(o["id"] == event.get("option") for o in (state["pending"] or {}).get("options", [])):
            raise Invalid("هذا السؤال لم يعد مطروحاً.", "That question is no longer open.")
        elif kind == "skip" and (not spec.q(event.get("field") or "") or spec.q(event["field"]).required):
            raise Invalid("لا يمكن تخطي هذا السؤال.", "This question can't be skipped.")
        elif kind == "confirm_document":
            confirm_document_values(spec, copy.deepcopy(dict(state)), event.get("values") or {})  # dry run on a copy
        elif kind == "review_ok":
            if whats_missing(spec, state):
                raise NotAllowed("الطلب غير مكتمل أو فيه سؤال بانتظارك.", "The application is incomplete or has an open question.")
            if event.get("data_hash") != fingerprint(state):
                raise NotAllowed("تغيّر الطلب منذ فتحت الملخص. راجعه مجدداً.", "The application changed since you opened the summary. Please review again.")
        elif kind == "consent":
            if not (event.get("share_data") and event.get("no_guarantee_understood")):
                raise NotAllowed("يجب الموافقة على البندين.", "Both statements must be accepted.")
            if state["review_hash"] != fingerprint(state) or event.get("data_hash") != fingerprint(state):
                raise NotAllowed("راجع الملخص وأكّده أولاً.", "Please review and confirm the summary first.")
        elif kind == "submit":
            h = fingerprint(state)
            if not event.get("final_confirmation") or whats_missing(spec, state) or state["review_hash"] != h or not state["consent"] or state["consent"]["hash"] != h:
                raise NotAllowed("راجع الملخص ووافق قبل الإرسال.", "Please review and give consent before submitting.")

    def upload(self, app_id, doc_type, filename, data):
        with self.locks.setdefault(app_id, threading.RLock()):
            if self.state(app_id)["submission"]:
                raise PermissionError("Already submitted.")
            if self.spec.doc(doc_type) is None:
                raise db.BadFile("نوع مستند غير معروف.", "Unknown document type.")
            doc = db.save_file(app_id, doc_type, filename, data)
            return self.send(app_id, {"type": "upload", "doc": doc})

    def remove_document(self, app_id, doc_id):
        with self.locks.setdefault(app_id, threading.RLock()):
            doc = next((d for d in self.state(app_id)["documents"] if d["id"] == doc_id), None)
            if doc is None:
                raise KeyError(doc_id)
            page = self.send(app_id, {"type": "remove_document", "doc_id": doc_id})
            db.delete_file(doc)
            return page

    def replace_document(self, app_id, doc_id, filename, data):
        with self.locks.setdefault(app_id, threading.RLock()):
            doc = next((d for d in self.state(app_id)["documents"] if d["id"] == doc_id), None)
            if doc is None:
                raise KeyError(doc_id)
            new_doc = db.save_file(app_id, doc["type"], filename, data)  # check the new file first
            self.send(app_id, {"type": "remove_document", "doc_id": doc_id})
            db.delete_file(doc)
            return self.send(app_id, {"type": "upload", "doc": new_doc})

    def file(self, app_id, doc_id):
        doc = next((d for d in self.state(app_id)["documents"] if d["id"] == doc_id), None)
        if doc is None:
            raise KeyError(doc_id)
        return db.read_file(doc), doc["content_type"]