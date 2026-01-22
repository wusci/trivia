from pathlib import Path
import json
import re

TEXT_DIR = Path("data/text")
OUT_PATH = Path("out/questions.jsonl")
OUT_PATH.parent.mkdir(parents=True, exist_ok=True)

RE_ROUND = re.compile(r"(?:ROUND ROBIN\s*[-–]\s*)?ROUND\s+(\d+)", re.I)
RE_PHASE = re.compile(r"^\s*(TOSS-UP|BONUS)\s*$", re.I)
RE_QHEADER = re.compile(r"^\s*(\d+)\)\s+(.+?)\s+(Short Answer|Multiple Choice)\s+(.*)$")
RE_CHOICE = re.compile(r"^\s*([WXYZ])\)\s*(.+?)\s*$")
RE_ANSWER = re.compile(r"^\s*A\s*N\s*S\s*W\s*E\s*R\s*:\s*(.*)\s*$", re.I)
RE_ACCEPT = re.compile(r"^\s*\((?:ALSO\s+)?ACCEPT:\s*(.+?)\)\s*$", re.I)
RE_REJECT = re.compile(r"^\s*\(DO NOT ACCEPT:\s*(.+?)\)\s*$", re.I)
RE_ANSWER_INLINE = re.compile(r"\bANSWER\b[:\s-]*\s*(.+)$", re.I)
RE_ROUND_IN_FILE = re.compile(r"\bRd(\d+)\b", re.I)
RE_CHOICE_ANYWHERE = re.compile(r"\b([WXYZ])\)\s*")

def clean_line(s: str) -> str:
    # remove weird PDF artifact seen in your samples
    s = s.replace("￾", "")
    s = s.encode("utf-8", "ignore").decode("utf-8", "ignore")
    s = s.replace("â€“", "-")
    return s.strip()

def norm_space(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()

def main() -> None:
    txt_files = sorted(TEXT_DIR.glob("*.txt"))
    if not txt_files:
        raise SystemExit("No .txt files found in data/text. Run extract_text.py first.")

    with OUT_PATH.open("w", encoding="utf-8") as out_f:
        for txt_path in txt_files:
            raw_lines = txt_path.read_text(encoding="utf-8", errors="ignore").splitlines()
            lines = [clean_line(x) for x in raw_lines if clean_line(x)]

            round_no = None
            phase = None
            rec = None
            in_choices = False

            # try to detect round from anywhere in the first few lines
            for ln in lines[:30]:
                m = RE_ROUND.search(ln)
                if m:
                    round_no = int(m.group(1))
                    break

            # fallback: derive round from filename like 2020-HS-Rd13.pdf
            if round_no is None:
                m = RE_ROUND_IN_FILE.search(txt_path.with_suffix(".pdf").name)
                if m:
                    round_no = int(m.group(1))

            def flush():
                nonlocal rec
                if not rec:
                    return
                rec["question"] = norm_space(rec["question"])
                if rec["choices"] is not None:
                    rec["choices"] = {k: norm_space(v) for k, v in rec["choices"].items()}
                rec["answer"] = norm_space(rec["answer"]) if rec["answer"] else rec["answer"]
                # Repair: if it's labeled Multiple Choice but we never captured any W/X/Y/Z,
                # treat as Short Answer and set choices to None.
                if rec.get("qtype") == "Multiple Choice" and isinstance(rec.get("choices"), dict) and len(rec["choices"]) == 0:
                    rec["qtype"] = "Short Answer"
                    rec["choices"] = None

                # Repair: if MC choices are missing the letter used in the answer, infer it.
                if rec.get("qtype") == "Multiple Choice" and isinstance(rec.get("choices"), dict):
                    ans = (rec.get("answer") or "").strip()
                    m = re.match(r"^([WXYZ])\)\s*(.+)$", ans, re.I)
                    if m:
                        key = m.group(1).upper()
                        text = m.group(2).strip()
                        if key not in rec["choices"] and text:
                            rec["choices"][key] = text
                
                if rec.get("answer") in (None, ""):
                    rec = None
                    return
                
                # Drop hopeless MC: fewer than 2 choices
                if rec.get("qtype") == "Multiple Choice" and isinstance(rec.get("choices"), dict) and len(rec["choices"]) < 2:
                    rec = None
                    return



                out_f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                rec = None

            for line in lines:
                m = RE_PHASE.match(line)
                if m:
                    phase = m.group(1).upper()
                    continue

                m = RE_QHEADER.match(line)
                if m:
                    flush()
                    number = int(m.group(1))
                    category = norm_space(m.group(2))
                    category = category.replace("â€“", "-").strip()
                    qtype = m.group(3)
                    stem = m.group(4)

                    rec = {
                        "source_file": txt_path.with_suffix(".pdf").name,
                        "round": round_no,
                        "phase": phase,
                        "number": number,
                        "category": category,
                        "qtype": qtype,
                        "question": stem,
                        "choices": {} if qtype.lower() == "multiple choice" else None,
                        "answer": None,
                        "accept": [],
                        "reject": [],
                        "notes": [],
                    }
                    in_choices = rec["choices"] is not None
                    continue

                if not rec:
                    continue

                # Handle embedded "ANSWER ..." inside the same line as question text
                if rec["answer"] is None:
                    m_ans = re.search(r"\bANSWER\b\s*[:\-]?\s*(.*)$", line, flags=re.I)
                    if m_ans:
                        # question part is everything before the ANSWER word
                        before = line[:m_ans.start()].strip()
                        after = m_ans.group(1).strip()
                        after = re.sub(r"_+", " ", after).strip()

                        if before:
                            rec["question"] = (rec["question"] + " " + before).strip()

                        if after:
                            rec["answer"] = after
                        else:
                            rec["answer"] = ""  # will be filled by next line
                        continue



                if in_choices:
                    cm = RE_CHOICE.match(line)
                    if cm:
                        rec["choices"][cm.group(1)] = cm.group(2)
                        continue

                    # Fallback: choices on one line (W) ... X) ... Y) ... Z) ...
                    if ("W)" in line) and ("X)" in line):
                        parts = list(RE_CHOICE_ANYWHERE.finditer(line))
                        for i, mm in enumerate(parts):
                            key = mm.group(1)
                            start = mm.end()
                            end = parts[i + 1].start() if i + 1 < len(parts) else len(line)
                            rec["choices"][key] = line[start:end].strip()
                        if rec["choices"]:
                            continue

                am = RE_ANSWER.match(line)
                if am:
                    ans = am.group(1).strip()
                    if not ans:
                        rec["answer"] = ""  # temporary, will be filled by next line
                    else:
                        rec["answer"] = ans
                    continue

                # If answer is just "W)" / "X)" / etc, pull the next line as the answer text
                if rec.get("answer") in {"W)", "X)", "Y)", "Z)"}:
                    rec["answer"] = rec["answer"]  # keep the letter marker
                    continue


                # If we just saw "ANSWER:" with nothing after it, use the next line as the answer
                if rec.get("answer") in {"", "W)", "X)", "Y)", "Z)"}:
                    nxt = line.strip()
                    if nxt:
                        # if we only had the marker, append the real text
                        if rec["answer"] in {"W)", "X)", "Y)", "Z)"}:
                            rec["answer"] = f'{rec["answer"]} {nxt}'
                        else:
                            rec["answer"] = nxt
                        continue

                ac = RE_ACCEPT.match(line)
                if ac:
                    rec["accept"].append(norm_space(ac.group(1)))
                    continue

                rj = RE_REJECT.match(line)
                if rj:
                    rec["reject"].append(norm_space(rj.group(1)))
                    continue

                # If answer not seen yet, treat as question continuation
                if rec["answer"] is None:
                    rec["question"] += " " + line
                else:
                    rec["notes"].append(line)

            flush()

    print(f"Wrote: {OUT_PATH}")

if __name__ == "__main__":
    main()
