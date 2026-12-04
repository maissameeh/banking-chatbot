"""
main.py: the web server. Run it with:  uvicorn main:app --reload

Every endpoint turns what the customer did on the page into an "event" and gives it to the chatbot (graph.py).
"""
import logging
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import db
import voice
from agents import read_spec, start_ai
from graph import Chatbot
from rules import Invalid

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

spec = read_spec()             # the AI reads spec.md (only if it changed since last time)
chatbot = Chatbot(spec, start_ai())
app = FastAPI(title="Banking Chatbot")
STATIC = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=STATIC), name="static")


def do(app_id, action, *args):
    """Runs a chatbot action and turns its errors into clear answers for the page, in the customer's language."""
    try:
        return action(app_id, *args)
    except KeyError:
        raise HTTPException(404, "Not found")
    except (Invalid, db.BadFile) as e:
        raise HTTPException(422, e.ar if language_of(app_id) == "ar" else e.en)
    except PermissionError:
        raise HTTPException(409, "تم إرسال الطلب ولا يمكن تعديله." if language_of(app_id) == "ar" else "Already submitted; it can't be changed.")


def language_of(app_id):
    try:
        return chatbot.state(app_id)["lang"]
    except KeyError:
        return "ar"


class NewApplication(BaseModel):
    lang: Literal["ar", "en"] = "ar"


class ChatMessage(BaseModel):
    text: str | None = Field(default=None, max_length=1500)
    action: Literal["answer", "resolve", "skip", "skip_offer"] | None = None
    field: str | None = None
    value: Any = None
    option: str | None = None


class Language(BaseModel):
    lang: Literal["ar", "en"]


class Edit(BaseModel):
    field: str
    value: Any


class DocumentValues(BaseModel):
    values: dict[str, Any]


class Fingerprint(BaseModel):
    data_hash: str


class Consent(BaseModel):
    data_hash: str
    share_data: bool
    no_guarantee_understood: bool


class Submit(BaseModel):
    final_confirmation: bool


@app.get("/")
def home():
    return FileResponse(STATIC / "index.html")


@app.post("/api/applications")
def new_application(body: NewApplication):
    return chatbot.start(body.lang)


@app.get("/api/applications/{app_id}")
def get_application(app_id: str):
    return do(app_id, chatbot.page)


@app.patch("/api/applications/{app_id}/lang")
def change_language(app_id: str, body: Language):
    return do(app_id, chatbot.send, {"type": "language", "lang": body.lang})


@app.post("/api/applications/{app_id}/messages")
def chat(app_id: str, body: ChatMessage):
    if body.action == "answer":
        event = {"type": "answer", "field": body.field, "value": body.value}
    elif body.action == "resolve":
        event = {"type": "option", "option": body.option}
    elif body.action == "skip":
        event = {"type": "skip", "field": body.field}
    elif body.action == "skip_offer":
        event = {"type": "no_thanks"}
    elif body.text and body.text.strip():
        event = {"type": "message", "text": body.text.strip()}
    else:
        raise HTTPException(422, "Empty message")
    return do(app_id, chatbot.send, event)


@app.patch("/api/applications/{app_id}/fields")
def edit_answer(app_id: str, body: Edit):
    return do(app_id, chatbot.send, {"type": "edit", "field": body.field, "value": body.value})


@app.post("/api/applications/{app_id}/documents")
async def upload_document(app_id: str, doc_type: str = Form(..., max_length=64), file: UploadFile = File(...)):
    return do(app_id, chatbot.upload, doc_type, file.filename, await file.read(db.MAX_SIZE + 1))


@app.put("/api/applications/{app_id}/documents/{doc_id}")
async def replace_document(app_id: str, doc_id: str, file: UploadFile = File(...)):
    return do(app_id, chatbot.replace_document, doc_id, file.filename, await file.read(db.MAX_SIZE + 1))


@app.delete("/api/applications/{app_id}/documents/{doc_id}")
def delete_document(app_id: str, doc_id: str):
    return do(app_id, chatbot.remove_document, doc_id)


@app.post("/api/applications/{app_id}/documents/confirm")
def confirm_document(app_id: str, body: DocumentValues):
    return do(app_id, chatbot.send, {"type": "confirm_document", "values": body.values})


@app.get("/api/applications/{app_id}/documents/{doc_id}/file")
def view_document(app_id: str, doc_id: str):
    data, content_type = do(app_id, chatbot.file, doc_id)
    return Response(data, media_type=content_type, headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})


@app.post("/api/applications/{app_id}/review")
def review(app_id: str, body: Fingerprint):
    return do(app_id, chatbot.send, {"type": "review_ok", "data_hash": body.data_hash})


@app.post("/api/applications/{app_id}/consent")
def consent(app_id: str, body: Consent):
    return do(app_id, chatbot.send, {"type": "consent", **body.model_dump()})


@app.post("/api/applications/{app_id}/submit")
def submit(app_id: str, body: Submit, idempotency_key: str = Header(..., alias="Idempotency-Key", max_length=100)):
    return do(app_id, chatbot.send, {"type": "submit", "final_confirmation": body.final_confirmation, "idempotency_key": idempotency_key})


# Voice: only a new way in (speech → text) and out (text → speech). The graph and all its checks are the same.

@app.post("/api/applications/{app_id}/voice")
async def voice_message(app_id: str, audio: UploadFile = File(...)):
    """The customer spoke: turn it into text and send it to the chatbot exactly like a typed message."""
    data = await audio.read(voice.MAX_AUDIO + 1)
    if len(data) > voice.MAX_AUDIO:
        raise HTTPException(413, "Recording too long")
    ar = language_of(app_id) == "ar"
    try:
        text = await run_in_threadpool(voice.transcribe, data, audio.filename or "voice.webm")
    except voice.VoiceError as e:
        logging.getLogger("voice").warning(e)
        raise HTTPException(503, "ما قدرت أسمع الصوت هلأ، جرّب مرة ثانية أو اكتب." if ar else "I couldn't process the audio. Please try again or type.")
    if not text:
        raise HTTPException(422, "ما سمعتك منيح، ممكن تعيد؟" if ar else "I didn't catch that, could you say it again?")
    db.log(app_id, "customer", "voice_message", {"chars": len(text)})  # the text itself is saved with the messages
    return await run_in_threadpool(do, app_id, chatbot.send, {"type": "message", "text": text[:1500]})


@app.post("/api/applications/{app_id}/speech")
def speech(app_id: str):
    """The assistant's last reply + the options, as mp3. The reply was already checked by the graph."""
    page = do(app_id, chatbot.page)
    try:
        audio = voice.speak(voice.spoken_text(page), page["lang"])
    except voice.VoiceError as e:
        logging.getLogger("voice").warning(e)
        raise HTTPException(503, "Speech is not available right now")
    return Response(audio, media_type="audio/mpeg", headers={"Cache-Control": "no-store"})