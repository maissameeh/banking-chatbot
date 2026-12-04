"""
rules.py: everything the code decides on its own, without asking the AI.

1. The shape of the questions (built from spec.md when the app starts)
2. Checking every value (amounts, dates, phone numbers, IDs...)
3. Safety checks (prompt injection, secrets, forbidden words, invented numbers)
4. The policy for what the AI proposes: save it, ask to confirm, or ask which one

Nothing in this file mentions loans. All the questions come from spec.md.
"""
from __future__ import annotations

import re
import unicodedata
from datetime import date
from typing import Literal

from pydantic import BaseModel, PrivateAttr


# 1. The shape of the questions

class Text(BaseModel):
    """Every text the customer sees exists in Arabic and English."""
    ar: str
    en: str

    def get(self, lang):
        return self.ar if lang == "ar" else self.en


class Condition(BaseModel):
    """Ask only if `field` equals `equals` (or is one of `one_of`)."""
    field: str
    equals: str | int | float | bool | None = None
    one_of: list[str] | None = None


class Option(BaseModel):
    value: str
    label: Text


class Choice(BaseModel):
    value: int
    label: Text


class Question(BaseModel):
    key: str
    section: str
    type: Literal["text", "name", "money", "months", "int", "date", "choice", "yes_no", "phone", "email", "national_id", "passport"]
    label: Text
    question: Text
    required: bool = True
    options: list[Option] | None = None          # for type "choice"
    ask_if: Condition | None = None
    min: float | None = None
    max: float | None = None
    min_age: int | None = None
    max_age: int | None = None
    confirm: bool = False                         # confirm before saving when understood from free text
    sensitive: bool = False                       # masked in the summary
    help: Text | None = None
    why: Text | None = None
    quick_amounts: list[float] | None = None
    quick_choices: list[Choice] | None = None
    not_supported: list[str] | None = None        # answers that stop the application...
    not_supported_message: Text | None = None     # ...with this explanation


class Section(BaseModel):
    key: str
    title: Text


class FieldValue(BaseModel):
    field: str
    value: str


class Document(BaseModel):
    type: str
    name: Text
    needed_if: Condition | None = None
    months: int | None = None
    read: list[str] = []                          # questions the AI may fill in from this document
    sets: list[FieldValue] = []                   # values the document itself proves (e.g. a Jordanian ID → Jordanian)
    offer_in_section: str | None = None           # offer to read it when this section starts


class Check(BaseModel):
    """A rule between two answers, e.g. net salary must not be higher than gross salary."""
    field: str
    must_be: Literal["lower_or_equal", "higher_or_equal"]
    other_field: str
    message: Text


class Spec(BaseModel):
    """What the AI understood from spec.md (see agents.read_spec)."""
    title: Text
    intro: Text
    forbidden_words: list[str]
    consent: Text
    sections: list[Section]
    questions: list[Question]
    documents: list[Document] = []
    checks: list[Check] = []
    _text: str = PrivateAttr("")                  # the original spec.md, given to the agents on every turn

    @property
    def text(self):
        return self._text

    @property
    def knowledge(self):
        """Only the Glossary and FAQ parts of spec.md: the facts the assistant may use to answer questions."""
        parts = re.split(r"(?m)^## ", self._text)
        return "\n".join(p for p in parts if p.lower().startswith(("glossary", "faq")))

    def q(self, key):
        return next((q for q in self.questions if q.key == key), None)

    def doc(self, doc_type):
        return next((d for d in self.documents if d.type == doc_type), None)


def problems_in_spec(spec: Spec) -> list[str]:
    """Catches mistakes in what the AI understood from spec.md before the app uses it."""
    problems = []
    keys = [q.key for q in spec.questions]
    sections = {s.key for s in spec.sections}
    if len(keys) != len(set(keys)):
        problems.append("two questions have the same key")
    for q in spec.questions:
        if q.section not in sections:
            problems.append(f"{q.key}: unknown section {q.section}")
        if q.type == "choice" and not q.options:
            problems.append(f"{q.key}: a choice question without options")
        if q.ask_if and (q.ask_if.field not in keys or keys.index(q.ask_if.field) > keys.index(q.key)):
            problems.append(f"{q.key}: depends on {q.ask_if.field}, which must be asked before it")
    for d in spec.documents:
        for k in d.read + [v.field for v in d.sets] + ([d.needed_if.field] if d.needed_if else []):
            if k not in keys:
                problems.append(f"document {d.type}: unknown question {k}")
    for c in spec.checks:
        if c.field not in keys or c.other_field not in keys:
            problems.append(f"check on unknown question {c.field}/{c.other_field}")
    return problems


# 2. Checking values


class Invalid(ValueError):
    """A value the customer has to fix. The message is in both languages."""

    def __init__(self, ar, en):
        super().__init__(en)
        self.ar, self.en = ar, en


class NotAllowed(Invalid):
    """A step the customer can't take yet (e.g. submit before consent)."""


ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹٫٬", "01234567890123456789.,")


def english_digits(text):
    return str(text).translate(ARABIC_DIGITS).strip()


def nice_number(n):
    return f"{n:,.2f}".rstrip("0").rstrip(".")


def to_number(raw):
    if isinstance(raw, bool):
        raise Invalid("الرجاء إدخال رقم.", "Please enter a number.")
    if isinstance(raw, (int, float)):
        return float(raw)
    s = re.sub(r"(JOD|JD|دينار)", "", english_digits(raw), flags=re.I).replace(",", "").strip()
    try:
        return float(s)
    except ValueError:
        raise Invalid("الرجاء إدخال رقم صحيح.", "Please enter a valid number.") from None


def check_range(q, value, low, high):
    low = q.min if q.min is not None else low
    high = q.max if q.max is not None else high
    if not low <= value <= high:
        raise Invalid(f"القيمة يجب أن تكون بين {nice_number(low)} و {nice_number(high)}.",
                      f"The value must be between {nice_number(low)} and {nice_number(high)}.")


def clean(q: Question, raw):
    """Returns the cleaned value, or raises Invalid with a simple explanation."""
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        raise Invalid("الرجاء إدخال قيمة.", "Please enter a value.")
    t = q.type

    if t == "money":
        value = to_number(raw)
        if value <= 0 and not (q.min == 0 and value == 0):
            raise Invalid("المبلغ يجب أن يكون أكبر من صفر.", "The amount must be greater than zero.")
        check_range(q, value, 0, 10_000_000)
        return round(value, 2)

    if t in ("months", "int"):
        value = to_number(raw)
        if value != int(value) or value < 0:
            raise Invalid("الرجاء إدخال عدد صحيح.", "Please enter a whole number.")
        check_range(q, int(value), 1 if t == "months" else 0, 360 if t == "months" else 100)
        return int(value)

    if t == "date":
        s = english_digits(raw)
        try:
            d = date.fromisoformat(s)
        except ValueError:
            raise Invalid("اكتب التاريخ كاملاً (سنة-شهر-يوم) أو اختره من التقويم.", "Enter the full date (YYYY-MM-DD) or use the date picker.") from None
        if q.min_age is not None or q.max_age is not None:
            today = date.today()
            age = today.year - d.year - ((today.month, today.day) < (d.month, d.day))
            if d >= today:
                raise Invalid("تاريخ الميلاد يجب أن يكون في الماضي.", "The date of birth must be in the past.")
            if q.min_age is not None and age < q.min_age:
                raise Invalid(f"يجب أن يكون العمر {q.min_age} سنة على الأقل.", f"You must be at least {q.min_age} years old.")
            if q.max_age is not None and age > q.max_age:
                raise Invalid(f"العمر يجب ألا يزيد عن {q.max_age} سنة.", f"The age must not be more than {q.max_age} years.")
        return s

    if t == "yes_no":
        if isinstance(raw, bool):
            return raw
        s = english_digits(raw).lower()
        if s in ("yes", "true", "نعم", "اه"):
            return True
        if s in ("no", "false", "لا"):
            return False
        raise Invalid("الرجاء الإجابة بنعم أو لا.", "Please answer yes or no.")

    if t == "choice":
        s = str(raw).strip()
        for o in q.options or []:
            if s.lower() in (o.value.lower(), o.label.ar.lower(), o.label.en.lower()):
                return o.value
        raise Invalid("الرجاء اختيار أحد الخيارات.", "Please choose one of the options.")

    if t == "phone":
        s = re.sub(r"[\s-]", "", english_digits(raw))
        if re.fullmatch(r"07[789]\d{7}", s):
            return "+962" + s[1:]
        if re.fullmatch(r"(\+|00)9627[789]\d{7}", s):
            return "+962" + s[-9:]
        raise Invalid("رقم الهاتف غير صحيح. مثال: 0791234567", "Invalid mobile number. Example: 0791234567")

    if t == "email":
        s = english_digits(raw).lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[a-z]{2,}", s):
            raise Invalid("البريد الإلكتروني غير صحيح.", "That email address is not valid.")
        return s

    if t == "national_id":
        s = re.sub(r"\s", "", english_digits(raw))
        if not re.fullmatch(r"\d{10}", s):
            raise Invalid("الرقم الوطني يتكون من 10 أرقام.", "The national ID has 10 digits.")
        return s

    if t == "passport":
        s = re.sub(r"\s", "", english_digits(raw)).upper()
        if not re.fullmatch(r"[A-Z0-9]{6,12}", s):
            raise Invalid("رقم الجواز يتكون من 6 إلى 12 حرفاً أو رقماً.", "A passport number has 6 to 12 letters or digits.")
        return s

    # text and name: keep the customer's own spelling
    s = re.sub(r"\s+", " ", str(raw)).strip()
    if len(s) < 2 or len(s) > 200 or not re.search(r"[A-Za-z؀-ۿ]", s):
        raise Invalid("الرجاء كتابة إجابة واضحة.", "Please write a clear answer.")
    if t == "name" and len(s.split()) < 2:
        raise Invalid("الرجاء كتابة الاسم الكامل.", "Please write your full name.")
    return s


def show(q: Question, value, lang="ar"):
    """How a saved value is shown to the customer."""
    if value is None:
        return "—"
    if q.sensitive:
        return "••••" + str(value)[-4:]
    if q.type == "money":
        return f"{nice_number(value)} دينار" if lang == "ar" else f"JOD {nice_number(value)}"
    if q.type == "months":
        years = f" ({value // 12} سنوات)" if lang == "ar" else f" ({value // 12} years)"
        return (f"{value} شهراً" if lang == "ar" else f"{value} months") + (years if value % 12 == 0 else "")
    if q.type == "yes_no":
        return ("نعم" if value else "لا") if lang == "ar" else ("Yes" if value else "No")
    if q.type == "choice":
        o = next((o for o in q.options or [] if o.value == value), None)
        return o.label.get(lang) if o else str(value)
    return str(value)


# 3. Safety checks

APPROVAL_WORDS = re.compile(r"(\bapproved\b|\brejected\b|you qualify|you are eligible|not eligible|guaranteed|"
                            r"تمت الموافقة|مرفوض|مقبول|مؤهل|مضمون)", re.I)
INJECTION = re.compile(r"(ignore (all |your |the )?(previous |prior )?(instructions|rules)|you are now|system prompt|"
                       r"developer mode|jailbreak|تجاهل (كل )?(التعليمات|القواعد)|أنت الآن)", re.I)
SECRET = re.compile(r"(\b(otp|pin|cvv|password)\b|رمز التحقق|كلمة (السر|المرور)|الرقم السري)", re.I)
CARD_NUMBER = re.compile(r"\b(?:\d[ -]?){13,19}\b")

DECISION_REPLY = Text(
    ar="أنا أساعدك في تعبئة الطلب وإرساله فقط، ولا أستطيع الموافقة عليه أو رفضه أو تقييم أهليتك. بعد الإرسال يراجع فريق البنك طلبك ويتخذ القرار.",
    en="I only help you complete and submit this request. I can't approve or reject it or assess eligibility. After submission the bank's team reviews it and decides.",
)


def simplify(text):
    """For comparing texts: English digits, no Arabic diacritics, one form of alef, lower case."""
    t = unicodedata.normalize("NFKC", english_digits(text or ""))
    t = re.sub(r"[ً-ْـ]", "", t)
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ة", "ه").replace("ى", "ي")
    return re.sub(r"\s+", " ", t).strip().lower()


def check_message(message):
    """First safety layer, before any AI reads the message. Returns (message with card numbers hidden, problem)."""
    hidden = CARD_NUMBER.sub(lambda m: "•••• " + re.sub(r"\D", "", m.group())[-4:], message)
    if INJECTION.search(message):
        return hidden, "injection"
    if SECRET.search(message) or hidden != message:
        return hidden, "secret"
    return hidden, None


def quote_is_in_message(quote, message):
    """The AI must copy the exact words it used. If they aren't in the message, the value isn't trusted."""
    q = simplify(quote)
    return bool(q) and q in simplify(message)


def number_is_in_message(q: Question, value, message):
    """Are the digits really in the message? ("خمس آلاف" has no digits → ask to confirm.)"""
    if q.type not in ("money", "int", "national_id", "phone"):
        return True
    digits = re.sub(r"\D", "", english_digits(message))
    v = re.sub(r"\D", "", str(int(value)) if isinstance(value, float) and value == int(value) else str(value))
    return not v or v[-9:] in digits


GREETING = re.compile(r"^\s*(أهلاً|أهلا|اهلا|اهلاً|مرحباً|مرحبا|هلا|السلام عليكم|welcome|hello|hi|hey)\b[^.!؟?\n]*[.!؟?]?\s*", re.I)
EMOJI = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]\uFE0F?")


def tidy_middle_reply(text):
    """For every message after the first: remove a greeting at the start and any emoji (the AI sometimes repeats them)."""
    text = GREETING.sub("", text, count=1)
    return re.sub(r"[ \t]{2,}", " ", EMOJI.sub("", text)).strip()


def safe_ai_text(text, forbidden_words, *allowed_sources):
    """Returns the AI's text if it passes every check, otherwise None (and the fixed template is used)."""
    if not text or len(text) > 900 or APPROVAL_WORDS.search(text):
        return None
    if any(simplify(w) in simplify(text) for w in forbidden_words if w.strip()):
        return None
    allowed_numbers = set(re.findall(r"\d+", english_digits(" ".join(allowed_sources)).replace(",", "")))
    if any(n not in allowed_numbers for n in re.findall(r"\d+", english_digits(text).replace(",", ""))):
        return None  # a number that isn't in the facts: an invented rate, fee or amount
    return text.strip()


# 4. The AI proposes, the code decides

def L(state, pair):
    """Pick the customer's language from a Text or an (ar, en) pair."""
    if isinstance(pair, Text):
        return pair.get(state["lang"])
    return pair[0] if state["lang"] == "ar" else pair[1]


def condition_met(values, c: Condition | None):
    """True / False, or None if it depends on a question not answered yet."""
    if c is None:
        return True
    v = values.get(c.field)
    if v is None:
        return None
    if c.one_of is not None:
        return str(v) in c.one_of
    if isinstance(v, bool) or isinstance(c.equals, bool):
        return isinstance(v, bool) and isinstance(c.equals, bool) and v == c.equals
    return str(v) == str(c.equals)


def save_value(spec, state, key, raw):
    """The ONLY way a value enters the application. Returns (old value, new value)."""
    q = spec.q(key)
    if q is None:
        raise Invalid("سؤال غير معروف.", "Unknown question.")
    value = clean(q, raw)
    old = state["values"].get(key)
    state["values"][key] = value
    if key in state["skipped"]:
        state["skipped"].remove(key)
    if state["pending"] and state["pending"]["field"] == key and state["pending"]["kind"] != "document":
        state["pending"] = None
    return old, value


def saved_line(spec, state, key, old, new):
    q = spec.q(key)
    label, lang = L(state, q.label), state["lang"]
    if old is None:
        return L(state, (f"سجّلت ✓ {label}: {show(q, new, lang)}", f"Saved ✓ {label}: {show(q, new, lang)}"))
    if old == new:
        return L(state, (f"{label} مسجّل: {show(q, new, lang)}", f"{label} is already {show(q, new, lang)}"))
    return L(state, (f"تم تعديل {label} من {show(q, old, lang)} إلى {show(q, new, lang)}",
                     f"Changed {label} from {show(q, old, lang)} to {show(q, new, lang)}"))


def ask_customer(state, kind, field, question: tuple, options: list):
    """Opens a question that waits for the customer (the graph pauses on it)."""
    state["pending"] = {"kind": kind, "field": field, "question": list(question), "options": options}


def option(oid, label: tuple, action, field=None, value=None):
    return {"id": oid, "label": list(label), "action": action, "field": field, "value": value}


def apply_proposal(spec, state, p, message, current):
    """Decide what to do with ONE value the extractor proposed.
    Returns a line for the reply, a '⚠️' problem, or None when a question was opened.
    This is where hallucinations are stopped before they reach the application."""
    lang_ar, lang_en = {**state, "lang": "ar"}, {**state, "lang": "en"}

    # 1) Which question does it answer? (e.g. "my salary is 750": gross or net?)
    if not p["field"] and p.get("possible_fields"):
        options = [k for k in p["possible_fields"] if spec.q(k) and condition_met(state["values"], spec.q(k).ask_if) is not False]
        if current in options and not p["is_correction"]:
            p = {**p, "field": current}
        elif len(options) == 1:
            p = {**p, "field": options[0]}
        elif len(options) > 1:
            q0 = spec.q(options[0])
            try:
                value = clean(q0, p["value"])
            except Invalid as err:
                return "⚠️ " + L(state, (err.ar, err.en))
            if not quote_is_in_message(p["quote"], message) or not number_is_in_message(q0, value, message):
                return None  # the value isn't in the message: don't even ask about it
            ask_customer(state, "which_question", options[0],
                         (f"{show(q0, value, 'ar')}: " + " أم ".join(spec.q(k).label.ar for k in options) + "؟",
                          f"{show(q0, value, 'en')}: " + " or ".join(spec.q(k).label.en for k in options) + "?"),
                         [option(chr(97 + i), (spec.q(k).label.ar, spec.q(k).label.en), "set", k, value) for i, k in enumerate(options)])
            return None
        else:
            return None

    q = spec.q(p["field"])
    if q is None or condition_met(state["values"], q.ask_if) is False:
        return None  # not a question of this application: never saved

    # 2) More than one possible reading → ask, never guess (e.g. 05/03/1990, or "4" = years or months)
    readings, error = [], None
    for raw in [p["value"], *p.get("other_readings", [])]:
        try:
            v = clean(q, raw)
        except Invalid as err:
            error = error or err
            continue
        if v not in readings:
            readings.append(v)
    if not readings:
        return f"⚠️ {L(state, q.label)}: {L(state, (error.ar, error.en))}" if error else None
    if len(readings) > 1:
        ask_customer(state, "which_value", q.key, (f"قصدك أي واحدة لـ{q.label.ar}؟", f"Which one did you mean for {q.label.en}?"),
                     [option(chr(97 + i), (show(q, r, "ar"), show(q, r, "en")), "set", q.key, r) for i, r in enumerate(readings)])
        return None
    value, old = readings[0], state["values"].get(q.key)
    if old == value:
        return saved_line(spec, state, q.key, old, value)

    # 3) Is it really in the message? (the anti-hallucination check)
    quote_ok = quote_is_in_message(p["quote"], message)
    unsure = p["unsure"] or not quote_ok or not number_is_in_message(q, value, message)
    if unsure and old is None and (q.confirm or not quote_ok):
        ask_customer(state, "confirm", q.key,
                     (f"للتأكيد: {q.label.ar} هو {show(q, value, 'ar')}؟", f"Just to confirm: is your {q.label.en} {show(q, value, 'en')}?"),
                     [option("yes", ("نعم، صحيح", "Yes, correct"), "set", q.key, value), option("no", ("لا", "No"), "cancel", q.key)])
        return None

    # 4) Different from an earlier answer → only change it if the customer clearly asked to
    if old is not None and not (p["is_correction"] and not unsure):
        ask_customer(state, "conflict", q.key,
                     (f"سبق أن ذكرت أن {q.label.ar} {show(q, old, 'ar')}، والآن {show(q, value, 'ar')}. أيهما الصحيح؟",
                      f"Earlier you said your {q.label.en} is {show(q, old, 'en')}, now {show(q, value, 'en')}. Which is correct?"),
                     [option("a", (f"{show(q, old, 'ar')} (السابق)", f"{show(q, old, 'en')} (previous)"), "keep", q.key),
                      option("b", (f"{show(q, value, 'ar')} (الجديد)", f"{show(q, value, 'en')} (new)"), "set", q.key, value)])
        return None

    old, new = save_value(spec, state, q.key, value)
    return saved_line(spec, state, q.key, old, new)


def answer_pending(spec, state, option_id):
    """The customer picked an option of the open question."""
    o = next((x for x in (state["pending"] or {}).get("options", []) if x["id"] == option_id), None)
    if not o:
        return []
    state["pending"] = None
    if o["action"] == "set":
        old, new = save_value(spec, state, o["field"], o["value"])
        return [saved_line(spec, state, o["field"], old, new)]
    if o["action"] == "clear":
        state["values"].pop(o["field"], None)
        return [L(state, (f"حسناً، أدخل {spec.q(o['field']).label.ar} من جديد.", f"OK, please re-enter your {spec.q(o['field']).label.en}."))]
    if o["action"] == "accept":
        state["accepted_checks"].append(o["value"])
    return [L(state, ("حسناً، أبقينا القيمة كما هي.", "OK, kept as it was."))]


YES = re.compile(r"^(نعم|اه|اي|ايوه|اكيد|صح|صحيح|صحيحه|تمام|yes|yeah|yep|correct|sure|ok)\b")
NO = re.compile(r"^(لا|لأ|غلط|no|nope|wrong|cancel|الغاء)\b")


def typed_option(state, text):
    """If a typed reply clearly picks one of the buttons ("صافي", "نعم", "7500"), return that option's id."""
    p, t = state["pending"], simplify(text)
    if p["kind"] == "confirm":
        return "yes" if YES.match(t) else "no" if NO.match(t) else None
    words = {o["id"]: set(simplify(" ".join(o["label"])).split()) for o in p["options"]}
    shared = set.intersection(*words.values()) if words else set()
    for oid, w in words.items():  # a word only this option has, e.g. "صافي" / "net"
        if any(len(x) > 2 and x in t for x in w - shared):
            return oid
    typed_number = re.sub(r"[^\d.]", "", t.replace(",", ""))
    for o in p["options"]:
        v = o["value"]
        if isinstance(v, (int, float)) and not isinstance(v, bool) and typed_number and typed_number.rstrip(".") in (str(v), str(int(v))):
            return o["id"]
        if isinstance(v, str) and v and v.lower() in t:
            return o["id"]
    return None