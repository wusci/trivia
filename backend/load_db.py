import json
from pathlib import Path
from sqlalchemy import create_engine, text

JSONL_PATH = Path("../out/questions.jsonl")
DB_PATH = Path("./trivia.db")

engine = create_engine(f"sqlite:///{DB_PATH}", future=True)

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS questions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  source_file TEXT,
  round INTEGER,
  phase TEXT,
  number INTEGER,
  category TEXT,
  qtype TEXT,
  question TEXT,
  choices_json TEXT,
  answer TEXT,
  accept_json TEXT,
  reject_json TEXT,
  notes_json TEXT
);

CREATE INDEX IF NOT EXISTS idx_questions_category ON questions(category);
CREATE INDEX IF NOT EXISTS idx_questions_phase ON questions(phase);
CREATE INDEX IF NOT EXISTS idx_questions_qtype ON questions(qtype);
"""

def main():
    if not JSONL_PATH.exists():
        raise SystemExit(f"Missing {JSONL_PATH}. Run ETL first.")

    with engine.begin() as conn:
        for stmt in SCHEMA_SQL.strip().split(";"):
            s = stmt.strip()
            if s:
                conn.execute(text(s))

    rows = 0
    with engine.begin() as conn, JSONL_PATH.open("r", encoding="utf-8") as f:
        for line in f:
            rec = json.loads(line)
            conn.execute(
                text("""
                INSERT INTO questions
                (source_file, round, phase, number, category, qtype, question,
                 choices_json, answer, accept_json, reject_json, notes_json)
                VALUES
                (:source_file, :round, :phase, :number, :category, :qtype, :question,
                 :choices_json, :answer, :accept_json, :reject_json, :notes_json)
                """),
                {
                    "source_file": rec.get("source_file"),
                    "round": rec.get("round"),
                    "phase": rec.get("phase"),
                    "number": rec.get("number"),
                    "category": rec.get("category"),
                    "qtype": rec.get("qtype"),
                    "question": rec.get("question"),
                    "choices_json": json.dumps(rec.get("choices"), ensure_ascii=False),
                    "answer": rec.get("answer"),
                    "accept_json": json.dumps(rec.get("accept", []), ensure_ascii=False),
                    "reject_json": json.dumps(rec.get("reject", []), ensure_ascii=False),
                    "notes_json": json.dumps(rec.get("notes", []), ensure_ascii=False),
                }
            )
            rows += 1

    print(f"Loaded {rows} questions into {DB_PATH}")

if __name__ == "__main__":
    main()
