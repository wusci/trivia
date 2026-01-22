from pathlib import Path
import json

IN_PATH = Path("out/questions.jsonl")
ISSUES = Path("out/issues.jsonl")

def main() -> None:
    if not IN_PATH.exists():
        raise SystemExit("out/questions.jsonl not found. Run parse_to_jsonl.py first.")

    bad = 0
    total = 0

    with IN_PATH.open("r", encoding="utf-8") as f_in, ISSUES.open("w", encoding="utf-8") as f_bad:
        for line in f_in:
            total += 1
            rec = json.loads(line)

            problems = []
            for key in ["source_file", "phase", "number", "category", "qtype", "question", "answer"]:

                if rec.get(key) in (None, "", []):
                    problems.append(f"missing_or_empty:{key}")

            if rec.get("qtype") == "Multiple Choice":
                choices = rec.get("choices") or {}
                # require at least 2 choices and at least one of W/X/Y/Z
                if len(choices) < 2 or not set(choices.keys()).issubset({"W","X","Y","Z"}):
                    problems.append(f"bad_choices_keys:{sorted(list(choices.keys()))}")


            if problems:
                bad += 1
                f_bad.write(json.dumps({"problems": problems, "record": rec}, ensure_ascii=False) + "\n")

    print(f"Total records: {total}")
    print(f"Bad records:   {bad}")
    print(f"Issues file:   {ISSUES if bad else 'none'}")

if __name__ == "__main__":
    main()
