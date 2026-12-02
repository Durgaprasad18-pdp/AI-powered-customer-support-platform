# Storefront Support

Storefront Support is a bilingual customer support assistant for a fictional e-commerce store. It answers policy questions with source excerpts, tracks sample orders, and creates tickets for issues that need human review. Customers can chat in English or Hindi.

Built for CloudCosmos’s **Clone & Elevate** challenge, the project draws inspiration from [Minimal AI](https://www.ycombinator.com/companies/minimal-ai) and focuses on policy answers that customers can verify and a queue that support agents can act on.

## Tech Stack

| Component | Technology |
| --- | --- |
| Backend and REST API | Python 3.12, FastAPI, Uvicorn |
| Agent workflow | LangGraph, Google Gen AI SDK, Gemini 3.5 Flash-Lite |
| Policy retrieval | ChromaDB with TF-IDF vectors |
| Data storage | SQLAlchemy, SQLite for local development, PostgreSQL 16 with Docker |
| Frontend | HTML, CSS, JavaScript |
| Packaging | Docker and Docker Compose |

## Setup & Run Instructions

Clone the repository and open the project folder.

```bash
git clone https://github.com/Durgaprasad18-pdp/AI-powered-customer-support-platform.git
cd AI-powered-customer-support-platform
```

### Local setup with SQLite

Use Python 3.12.

**Windows**

```cmd
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app
```

**macOS or Linux**

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn app.main:app
```

### Docker setup with PostgreSQL

With Docker running, execute this command from the repository root.

```bash
docker compose up --build
```

Open [the support workspace](http://127.0.0.1:8000) to try the app or [the interactive API docs](http://127.0.0.1:8000/docs) to test the endpoints. The app loads sample orders and policies at startup.

### Optional Gemini mode

The app starts in **Key-free demo** mode when no API key is configured. This mode uses local routing, ChromaDB retrieval, and database lookups.

To enable live Gemini tool calling, copy `.env.example` to `.env`, set `GEMINI_API_KEY` to your own key, and restart the app. The header will show **Gemini mode**. The `.env` file is excluded from Git.

## Features Implemented

- **Policy answers with citations.** Retrieves the relevant store policy from ChromaDB and displays the original excerpt beneath the answer.
- **English and Hindi chat.** Detects Hindi written in Devanagari and retrieves policy excerpts in the corresponding language.
- **Order tracking with conversation context.** Looks up sample orders, remembers an order for follow-up questions, and asks again if the customer enters an invalid order number.
- **Ticket creation and resolution.** Routes damaged items, product quality complaints, and unsupported policy questions to human review. Tickets include a reference, category, summary, reason, and resolution status.
- **Bounded Gemini workflow.** LangGraph limits live mode to three Gemini calls per turn. The app can fall back to local routing and retrieval if Gemini is rate-limited or unavailable.

### Quick Demo Prompts

| Prompt | Expected result |
| --- | --- |
| Can I return a jacket after 12 days? | Shows the 30-day return policy and its source excerpt. |
| क्या मैं 12 दिन बाद जैकेट वापस कर सकता हूँ? | Answers in Hindi and shows the Hindi policy excerpt. |
| Where is my order? | Asks for an order number. Enter `12345`, then ask “Which carrier is delivering it?” in the same chat. |
| The product quality is very bad. Can you help? | Creates a **Product quality** ticket. Open **Human review** and click **Mark resolved** to update its status. |

## Demo Video

[Watch the Storefront Support demo on YouTube](https://youtu.be/JfWX1Ka8qXM)

## Known Limitations

- The demo uses bundled store policies and two synthetic orders, `12345` and `67890`. It is designed for local use with sample data.
- Hindi support covers Devanagari input. The dashboard and ticket queue labels are in English.
- Policy retrieval uses lexical similarity over a small set of documents. Unfamiliar wording and policy exceptions can require human review.
- Live Gemini mode depends on an API key, available quota, and provider availability.

## References / AI Tools Used

- **Product inspiration.** [Minimal AI in the Y Combinator company directory](https://www.ycombinator.com/companies/minimal-ai)
- **Model and SDK.** [Gemini 3.5 Flash-Lite](https://aistudio.google.com/docs/models/gemini-3.5-flash-lite) and [Google Gen AI Python SDK](https://github.com/googleapis/python-genai)
- **Framework documentation.** [LangGraph Graph API](https://docs.langchain.com/oss/python/langgraph/graph-api) and [Chroma query documentation](https://docs.trychroma.com/docs/querying-collections/query-and-get)
- **Demo data.** Fictional store policies and sample order records were created for this project.
- **AI assistance.** OpenAI Codex assisted with implementation, debugging, testing, and documentation.
