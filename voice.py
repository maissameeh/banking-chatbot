"""
voice.py: the voice assistant's ears and mouth. It has NO brain of its own.

- transcribe(): the customer's voice → text. The text then goes through the SAME graph as a typed message.
- spoken_text(): what the assistant says = its last (already checked) reply + the options, built by CODE.
- speak(): text → voice (mp3).

Nothing here decides anything: the graph, the agents and the checks are exactly the same as in the chat.
"""
import os
import re

from openai import OpenAI

from agents import AI_ON

STT_MODEL = os.getenv("STT_MODEL", "gpt-4o-mini-transcribe")  # voice → text
TTS_MODEL = os.getenv("TTS_MODEL", "gpt-4o-mini-tts")          # text → voice
TTS_VOICE = os.getenv("TTS_VOICE", "coral")
MAX_AUDIO = 10 * 1024 * 1024                                   # 10 MB is far more than one answer

# helps the model with dialect, banking words and numbers. It is a hint only, never added to the text.
HEARING_HINT = ("محادثة مع بنك في الأردن عن طلب تمويل أو فتح حساب. اللهجة أردنية وقد يخلط العميل عربي وإنجليزي. "
                "A Jordanian bank application: amounts in JOD, months, salary, employer names, ID and phone numbers.")

SPEAKING_STYLE = {
    "ar": "Speak clear, warm Arabic with a natural Jordanian accent, like a friendly professional bank employee. Calm pace. Read numbers clearly.",
    "en": "Speak clear, warm English like a friendly professional bank employee. Calm pace. Read numbers clearly.",
}

_client = None


class VoiceError(Exception):
    pass


def client():
    global _client
    if not AI_ON:
        raise VoiceError("The voice assistant needs OPENAI_API_KEY in .env")
    if _client is None:
        _client = OpenAI()  # reads OPENAI_API_KEY from the environment (.env is loaded in agents/common.py)
    return _client


def transcribe(data: bytes, filename: str) -> str:
    """The customer's voice → text. Returns "" if nothing was said."""
    try:
        result = client().audio.transcriptions.create(model=STT_MODEL, file=(filename, data), prompt=HEARING_HINT)
    except VoiceError:
        raise
    except Exception as e:
        raise VoiceError(f"transcribe: {type(e).__name__}: {e}") from e
    return (result.text or "").strip()


def speak(text: str, lang: str) -> bytes:
    """Text → mp3. The text was already checked by the graph (final_check); here it is only read aloud."""
    try:
        audio = client().audio.speech.create(model=TTS_MODEL, voice=TTS_VOICE, input=text[:3000],
                                             instructions=SPEAKING_STYLE[lang], response_format="mp3")
    except VoiceError:
        raise
    except Exception as e:
        raise VoiceError(f"speak: {type(e).__name__}: {e}") from e
    return audio.content


# What the assistant says out loud (code, not AI)


def spoken_text(page: dict) -> str:
    """The last assistant message + the options of the current question, so the customer hears what they can say."""
    last = next((m["text"] for m in reversed(page["messages"]) if m["role"] == "assistant"), "")
    options = options_sentence(page["widget"], page["lang"])
    return clean_for_speech(last + ("\n" + options if options else ""))


def options_sentence(w: dict, lang: str) -> str:
    """Built from the same options as the buttons, so it always matches the spec exactly."""
    ar = lang == "ar"
    kind = w.get("kind")
    if kind == "clarification":
        return ("الخيارات: " if ar else "Your options are: ") + one_of([o["label"] for o in w["options"]], ar) + "."
    if kind != "field":
        return ""
    if w["type"] == "yes_no":
        return "جاوب بنعم أو لا." if ar else "Please answer yes or no."
    if w["type"] == "choice" and w.get("options"):
        return ("الخيارات: " if ar else "Your options are: ") + one_of([o["label"] for o in w["options"]], ar) + "."
    if w.get("choices"):  # e.g. periods: 1, 2, 3 years...
        return ("مثلاً: " if ar else "For example: ") + one_of([c["label"] for c in w["choices"]], ar) + "."
    if w.get("suggestions"):  # e.g. quick amounts
        amounts = [f"{int(float(n)):,}" for n in w["suggestions"][:3]]
        return ("مثلاً " if ar else "For example ") + one_of(amounts, ar) + (" دينار." if ar else " dinars.")
    return ""


def one_of(items: list[str], ar: bool) -> str:
    if len(items) == 1:
        return items[0]
    joiner, last = ("، ", " أو ") if ar else (", ", " or ")
    return joiner.join(items[:-1]) + last + items[-1]


def clean_for_speech(text: str) -> str:
    """Removes what sounds bad when read aloud: emoji, ticks, warning signs, bullets, quote marks."""
    text = re.sub("[\u2600-\u27bf\U0001f300-\U0001faff\ufe0f]", "", text)  # ✓ ⚠️ 🪪 and other symbols
    text = re.sub(r"^[\s\-•*]+", "", text, flags=re.M)
    text = text.replace("«", "").replace("»", "").replace("“", "").replace("”", "").replace(" / ", "، ")
    text = re.sub(r"[ \t]{2,}", " ", text)
    return re.sub(r"\n{2,}", "\n", text).strip()
