from contextlib import asynccontextmanager
from pathlib import Path
from uuid import UUID, uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from google import genai
from google.genai import types
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.config import Settings
from app.db.models import Base, ConversationTurn, Ticket
from app.db.seed import seed_orders
from app.graph.builder import build_graph
from app.graph.nodes import MAX_STEPS, SupportAgent
from app.language import turn_language
from app.tools.faq import PolicyIndex
from app.tools.ticket import CATEGORY_NAMES, create_ticket


STATIC = Path(__file__).resolve().parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = Settings.load()
    engine = create_engine(settings.database_url, pool_pre_ping=True)
    with Session(engine) as db:
        Base.metadata.create_all(engine)
        seed_orders(db)
    client = None
    if settings.mode == "gemini":
        client = genai.Client(
            api_key=settings.api_key,
            http_options=types.HttpOptions(timeout=12000, retry_options=types.HttpRetryOptions(attempts=1)),
        )
    try:
        app.state.engine = engine
        app.state.mode = settings.mode
        app.state.graph = build_graph(SupportAgent(PolicyIndex(), client, settings.model))
        yield
    finally:
        if client:
            client.close()
        engine.dispose()


app = FastAPI(title="Storefront Support", version="1.0.0", lifespan=lifespan)
app.mount("/assets", StaticFiles(directory=STATIC), name="assets")


class ChatRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    message: str = Field(min_length=1, max_length=1000, description="A customer message in English or Hindi.")
    session_id: UUID | None = None


def ticket_json(ticket: Ticket):
    return {
        "id": ticket.id,
        "reference": ticket.id.split("-")[0].upper(),
        "category": CATEGORY_NAMES[ticket.category],
        "summary": ticket.summary,
        "reason": ticket.reason,
        "status": ticket.status,
        "created_at": ticket.created_at.isoformat(),
    }


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health(request: Request):
    return {"status": "ok", "mode": request.app.state.mode, "max_steps": MAX_STEPS}


@app.post("/chat")
def chat(req: ChatRequest, request: Request):
    session_id = str(req.session_id or uuid4())
    with Session(request.app.state.engine) as db:
        recent = db.scalars(
            select(ConversationTurn).where(ConversationTurn.session_id == session_id)
            .order_by(ConversationTurn.id.desc()).limit(5)
        ).all()
        language = turn_language(req.message, recent[0].question if recent else "")
        result = request.app.state.graph.invoke({
            "db": db, "history": [(turn.question, turn.reply) for turn in reversed(recent)],
            "question": req.message, "language": language, "steps": 0, "trace": [],
        })
        ticket = None
        if result.get("category"):
            new_ticket = create_ticket(db, session_id, result["category"], result["summary"], result["reason"])
            db.flush()
            ticket = ticket_json(new_ticket)
        db.add(ConversationTurn(session_id=session_id, question=req.message, reply=result["reply"]))
        db.commit()
        return {
            "session_id": session_id,
            "language": language,
            "reply": result["reply"],
            "escalated": ticket is not None,
            "steps_taken": result["steps"],
            "sources": [] if ticket else result.get("sources", []),
            "order": None if ticket else result.get("order"),
            "ticket": ticket,
            "trace": result["trace"],
        }


@app.get("/tickets")
def list_tickets(request: Request):
    with Session(request.app.state.engine) as db:
        rows = db.scalars(select(Ticket).order_by(Ticket.created_at.desc()).limit(50))
        return [ticket_json(ticket) for ticket in rows]


@app.patch("/tickets/{ticket_id}/resolve")
def resolve_ticket(ticket_id: UUID, request: Request):
    with Session(request.app.state.engine) as db:
        ticket = db.get(Ticket, str(ticket_id))
        if ticket is None:
            raise HTTPException(status_code=404, detail="Ticket not found")
        ticket.status = "resolved"
        result = ticket_json(ticket)
        db.commit()
        return result
