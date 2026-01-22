import json
import random
from typing import Optional, Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from sqlalchemy import create_engine, text
from fastapi.middleware.cors import CORSMiddleware

DB_PATH = "./trivia.db"
engine = create_engine(f"sqlite:///{DB_PATH}", future=True)

app = FastAPI(title="Trivia API", version="1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

Phase = Literal["TOSS-UP", "BONUS"]
QType = Literal["Multiple Choice", "Short Answer"]

class QuestionOut(BaseModel):
    id: int
    category: str
    phase: Optional[str]
    qtype: str
    question: str
    choices: Optional[dict] = None

class AttemptIn(BaseModel):
    question_id: int
    # For MC send "W" / "X" / "Y" / "Z"
    # For SA send free text
    user_answer: str

class AttemptOut(BaseModel):
    correct: bool
    correct_answer: str
    accept: list[str]
    reject: list[str]
    notes: list[str]

def norm(s: str) -> str:
    return "".join(s.upper().split())

@app.get("/categories")
def categories():
    with engine.connect() as conn:
        rows = conn.execute(text("SELECT DISTINCT category FROM questions ORDER BY category")).fetchall()
    return [r[0] for r in rows if r[0]]

@app.get("/question", response_model=QuestionOut)
def get_question(
    category: Optional[str] = None,
    phase: Optional[Phase] = None,
    qtype: Optional[QType] = None,
):
    where = []
    params = {}

    if category:
        where.append("category = :category")
        params["category"] = category
    if phase:
        where.append("phase = :phase")
        params["phase"] = phase
    if qtype:
        where.append("qtype = :qtype")
        params["qtype"] = qtype

    where_sql = ("WHERE " + " AND ".join(where)) if where else ""
    # SQLite random row
    sql = f"""
    SELECT id, category, phase, qtype, question, choices_json
    FROM questions
    {where_sql}
    ORDER BY RANDOM()
    LIMIT 1
    """

    with engine.connect() as conn:
        row = conn.execute(text(sql), params).fetchone()

    if not row:
        raise HTTPException(status_code=404, detail="No question matches filters")

    choices = json.loads(row[5]) if row[5] else None
    if choices == {}:
        choices = None

    return {
        "id": row[0],
        "category": row[1],
        "phase": row[2],
        "qtype": row[3],
        "question": row[4],
        "choices": choices,
    }

@app.post("/attempt", response_model=AttemptOut)
def attempt(payload: AttemptIn):
    with engine.connect() as conn:
        row = conn.execute(
            text("""
            SELECT qtype, answer, choices_json, accept_json, reject_json, notes_json
            FROM questions WHERE id = :id
            """),
            {"id": payload.question_id},
        ).fetchone()

    if not row:
        raise HTTPException(status_code=404, detail="Question not found")

    qtype, answer, choices_json, accept_json, reject_json, notes_json = row
    accept = json.loads(accept_json) if accept_json else []
    reject = json.loads(reject_json) if reject_json else []
    notes = json.loads(notes_json) if notes_json else []

    if not answer:
        # Should not happen since you dropped missing answers, but safe.
        return {"correct": False, "correct_answer": "", "accept": accept, "reject": reject, "notes": notes}

    user = payload.user_answer.strip()

    if qtype == "Multiple Choice":
        # Accept W/X/Y/Z or "W)" style
        user_key = user.upper().replace(")", "").strip()
        user_key = user_key[:1] if user_key else ""
        correct_key = answer.strip().upper()[:1]
        correct = (user_key == correct_key)
    else:
        # Short Answer: normalize and compare against answer and accept list
        correct_norms = [norm(answer)] + [norm(a) for a in accept]
        correct = norm(user) in correct_norms

    return {
        "correct": bool(correct),
        "correct_answer": answer,
        "accept": accept,
        "reject": reject,
        "notes": notes,
    }
