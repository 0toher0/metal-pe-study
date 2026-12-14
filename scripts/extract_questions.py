"""raw/ 엑셀(기출 정리본) → data/questions.json, data/topics.json 변환.

실행: python -E -P scripts/extract_questions.py  (프로젝트 루트에서)
"""
import json
import re
import sys
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "raw" / "금속제련기술사_기출문제_97-139회.xlsx"


def main():
    wb = openpyxl.load_workbook(SRC)
    ws = wb["기출 전체"]
    questions = []
    for row in ws.iter_rows(min_row=2):
        rnd = row[0].value
        if not rnd:
            continue
        links = []
        for c in row[8:18]:
            if c.value and c.hyperlink and c.hyperlink.target:
                label = str(c.value)
                kind = "wiki" if label.startswith("[해설]") else "paper"
                title = re.sub(r"^\[[^\]]+\]\s*", "", label)
                links.append({"kind": kind, "title": title, "url": c.hyperlink.target})
        q = {
            "id": f"{rnd}-{row[2].value}-{row[3].value}",
            "round": rnd,
            "year": row[1].value,
            "period": row[2].value,
            "no": row[3].value,
            "points": row[4].value,
            "text": row[5].value,
            "category": row[6].value,
            "books": row[7].value,
            "links": links,
            "source_file": row[18].value,
        }
        questions.append(q)

    ws = wb["빈출 주제"]
    topics = []
    for row in ws.iter_rows(min_row=5, values_only=True):
        if not row[0] or not isinstance(row[0], int):
            continue
        refs = re.findall(r"(\d+)회\((\d)-(\d+)\)", row[3] or "")
        topics.append({
            "rank": row[0],
            "name": row[1],
            "count": row[2],
            "qids": [f"{a}-{b}-{c}" for a, b, c in refs],
            "category": row[4],
            "points": row[5],
        })

    out = ROOT / "data"
    (out / "questions.json").write_text(json.dumps(questions, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "topics.json").write_text(json.dumps(topics, ensure_ascii=False, indent=1), encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    print(len(questions), "questions,", len(topics), "topics,", sum(len(q["links"]) for q in questions), "links")


if __name__ == "__main__":
    main()
