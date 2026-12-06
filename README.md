# Banking Chatbot

A chat assistant that helps a customer fill in a bank application in Arabic or English, reads their ID, shows a
summary to review, and sends it after they agree. **What it asks is written in `spec.md`.** Change that file and
restart: the code stays the same.

The assistant never approves or rejects anything. The bank's team decides.

## Files

| File | What's in it |
|---|---|
| `spec.md` | The requirements: questions, documents, consent, glossary, FAQ. **The file you edit.** |
| `.env` | Your OpenAI key and which model each agent uses |
| `main.py` | The web server (FastAPI): one endpoint per thing the customer can do |
| `graph.py` | The conversation as a LangGraph graph: state, nodes, pauses, and the `Chatbot` class |
| `agents.py` | Everything that calls the AI: reading `spec.md`, and the 4 agents with their prompts |
| `rules.py` | Everything the code decides alone: checking values, safety checks, what to do with the AI's proposals |
| `db.py` | Saving to SQLite (`data/bank.db`) and storing uploaded files privately |
| `spec_understood.json` | What the AI understood from `spec.md` (created automatically; open it to see the questions) |
| `static/` | The chat page: `index.html`, `style.css`, `app.js` |

## Run it

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt
```

Put your key in `.env` (`OPENAI_API_KEY=sk-...`), then:

```bash
uvicorn main:app --reload
```

Open http://127.0.0.1:8000. The assistant greets the customer and asks the first question.

## Change the requirements

1. Edit `spec.md`. For example, add under `### Your details`: `- Marital status: single, married, or other.`
2. Restart the server. The AI sees that `spec.md` changed, reads it again (one call), and saves what it understood
   in `spec_understood.json`.
3. Open `spec_understood.json` to check the new question is there, the way you meant it.

If the AI finds something unclear in the spec (for example a question that depends on one asked later), the server
stops and tells you what to fix.

## How one message flows

```
understand → guard → extract → check_answers → save → plan → write_reply → final_check → (pause or end)
```

- **understand**: what did the customer do? Buttons and edits are handled here directly.
- **guard**: code rules first (attacks, passwords, card numbers), then `guard_agent`.
- **extract**: `extractor_agent` proposes answers, quoting the customer's exact words.
- **check_answers**: code decides: save it, ask to confirm, ask which one, or ignore it.
- **save**: the spec's checks, then the database.
- **plan**: code picks the next step (next question, documents, review, consent, submit).
- **write_reply**: `interviewer_agent` writes the message.
- **final_check**: every AI word is checked (no approval words, no invented numbers). If anything fails, the fixed
  reply is used instead.
- **wait_for_customer**: the graph pauses with `interrupt()` and continues when the customer answers, even after a
  restart.

## Where things are saved

- `data/bank.db`: applications, messages, documents, submissions and the audit log (who did what).
- `data/checkpoints.db`: LangGraph's save file, so paused conversations continue after a restart.
- `data/uploads/`: uploaded files, with random names.




# 🏦 Banking Chatbot – AI-Powered Loan Application Assistant

An intelligent conversational banking assistant designed to help customers submit loan applications and update their application information through a user-friendly chat interface.

The system streamlines the loan application process by guiding customers through the required information and supporting interactions through an AI-powered assistant.

## 🚀 Project Overview

The Banking Chatbot aims to simplify the customer experience when applying for a bank loan.

Instead of navigating complicated forms, customers can interact with an AI assistant that guides them through the application process, collects the required information, and helps update existing application details.

**Important:** The AI assistant does not make loan approval or rejection decisions. Final decisions remain under the responsibility of the bank's management.

## ✨ Key Features

- **Conversational AI Assistant:** Interact with customers through natural language.
- **Loan Application Submission:** Guide customers through submitting loan requests.
- **Information Updates:** Allow customers to update their application information.
- **Agent-Based Architecture:** Organize application workflows through specialized agents.
- **Voice Interaction:** Support voice-related functionality through the application interface.
- **Application Workflow Management:** Coordinate the processing of customer requests.

## 🏗️ Project Architecture

The project is organized into the following components:

| Component | Description |
|---|---|
| `agents/` | Specialized AI agents |
| `static/` | Frontend interface and voice interaction files |
| `data/` | Application data |
| `main.py` | Main application entry point |
| `graph.py` | Workflow and agent orchestration |
| `db.py` | Database operations |
| `rules.py` | Business rules |
| `spec_loan.md` | Loan application specifications |
| `requirements.txt` | Project dependencies |

## 🛠️ Technologies

- Python
- AI / Large Language Models
- Multi-Agent Architecture
- Backend Development
- HTML, CSS and JavaScript
- Database Integration
- Voice Interaction

*Update this list with the exact frameworks, libraries, and services used in the implementation.*

## 📂 Project Structure

```text
BANKING-CHATBOT/
│
├── agents/
│
├── static/
│   ├── app.js
│   ├── index.html
│   ├── style.css
│   └── voice.js
│
├── data/
│
├── main.py
├── graph.py
├── db.py
├── rules.py
├── spec_loan.md
├── requirements.txt
└── README.md
```

## ⚙️ Installation and Setup

### 1. Clone the repository

```bash
git clone https://github.com/maissameeh/banking-chatbot.git
cd banking-chatbot
```

### 2. Create a virtual environment

```bash
python3 -m venv .venv
```

### 3. Activate the environment

macOS / Linux:

```bash
source .venv/bin/activate
```

### 4. Install dependencies

```bash
pip install -r requirements.txt
```

### 5. Configure environment variables

Create a `.env` file and add the environment variables required by the application.

Never publish API keys or credentials.

### 6. Run the application

Add the correct startup command for your application here.

## 🔐 Security and Decision Responsibility

- Protect customer information and sensitive banking data.
- Store API keys and credentials in environment variables.
- Keep loan approval and rejection decisions under the bank's authorized management.
- The AI assistant supports the application process and does not replace human decision-making.

## 👩‍💻 Author

**Mais Qasem**


GitHub: [@maissameeh](https://github.com/maissameeh)

---

*Banking Chatbot – Making loan application interactions simpler through AI.*
