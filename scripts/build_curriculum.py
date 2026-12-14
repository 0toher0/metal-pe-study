"""data/questions.json + topics.json → data/curriculum.json (일일 3문항 학습 계획).

설계 원칙
- 월~토: 새 기출 3문항 / 일: 그 주 18문항 복습 + 25점 1문항 실전 쓰기(모의)
- 단원 순서: 제강 → 연속주조·조괴 → 제선 → 일반야금 → 비철제련 → 금속재료일반
  (제강·연주를 먼저 두어 2027 제강기능장 필기(1/23)·실기(3월) 준비와 겹치게 함)
- 단원 안에서는 빈출 주제끼리 묶고(같은 주제 연속 학습), 10점(개념) → 25점(응용) 순
- 시험 전 학습일이 부족하면 우선순위(빈출도·최근 출제·배점) 낮은 문항은 '여유 학습' 풀로 뺌
- 시험 직전 6일: 총정리(빈출 Top 주제 답안 재작성, 1~4교시 모의 1세트)

실행: python -E -P scripts/build_curriculum.py
"""
import json
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"

START = date(2026, 12, 15)
EXAM = date(2027, 5, 22)          # 제142회 기술사 필기 (2027 시행계획 공고 요약 기준)
FINAL_DAYS = 6                    # 시험 직전 총정리 기간
PER_DAY = 3
PHASES = ["4. 제강", "5. 연속주조·조괴", "3. 제선", "2. 일반 야금", "6. 비철제련", "1. 금속재료 일반"]
LATEST_ROUND = 139


def main():
    qs = json.loads((DATA / "questions.json").read_text(encoding="utf-8"))
    topics = json.loads((DATA / "topics.json").read_text(encoding="utf-8"))
    qmap = {q["id"]: q for q in qs}

    # 문항별 대표 주제 = 가장 많이 출제된 주제
    q_topic = {}
    for t in sorted(topics, key=lambda t: -t["count"]):
        for qid in t["qids"]:
            q_topic.setdefault(qid, t)

    def priority(q):
        t = q_topic.get(q["id"])
        s = (t["count"] if t else 1) * 3
        if q["round"] >= LATEST_ROUND - 12:  # 최근 5회(127~139회)
            s += 2
        if q["points"] == 25:
            s += 1
        return s

    for q in qs:
        t = q_topic.get(q["id"])
        q["topic"] = t["name"] if t else None
        q["topic_count"] = t["count"] if t else 1
        q["priority"] = priority(q)

    # 학습일 달력
    days = []
    d = START
    final_start = EXAM - timedelta(days=FINAL_DAYS)
    while d < EXAM:
        if d >= final_start:
            kind = "final"
        elif d.weekday() == 6:
            kind = "review"
        else:
            kind = "study"
        days.append({"date": d.isoformat(), "kind": kind, "qids": []})
        d += timedelta(days=1)
    days.append({"date": EXAM.isoformat(), "kind": "exam", "qids": []})

    study_days = [x for x in days if x["kind"] == "study"]
    capacity = len(study_days) * PER_DAY
    ranked = sorted(qs, key=lambda q: (-q["priority"], -q["round"]))
    selected = {q["id"] for q in ranked[:capacity]}

    # 단원 → 주제 묶음 → 10점 먼저 → 최근 회차 먼저
    def order_key(q):
        t = q_topic.get(q["id"])
        return (
            PHASES.index(q["category"]),
            -(t["count"] if t else 0),
            t["name"] if t else "~",
            q["points"],
            -q["round"],
            q["period"], q["no"],
        )

    ordered = sorted((qmap[i] for i in selected), key=order_key)
    for i, q in enumerate(ordered):
        day = study_days[i // PER_DAY]
        day["qids"].append(q["id"])
        q["day"] = day["date"]

    # 일요일 복습 = 직전 6일 문항 + 그중 25점 1문항 모의 작성
    for i, x in enumerate(days):
        if x["kind"] != "review":
            continue
        week = [q for y in days[max(0, i - 6):i] if y["kind"] == "study" for q in y["qids"]]
        x["review"] = week
        big = [q for q in week if qmap[q]["points"] == 25]
        x["mock"] = big[0] if big else (week[0] if week else None)

    # 총정리: 빈출 상위 주제
    top = [t["name"] for t in sorted(topics, key=lambda t: -t["count"])[:18]]
    finals = [x for x in days if x["kind"] == "final"]
    for i, x in enumerate(finals):
        x["focus_topics"] = top[i * 3:(i + 1) * 3]

    for x in days:
        if x["qids"]:
            x["phase"] = qmap[x["qids"][0]]["category"]

    optional = [q["id"] for q in sorted(qs, key=order_key) if q["id"] not in selected]
    events = [
        {"date": "2027-01-05", "end": "2027-01-08", "title": "제81회 기능장 필기 원서접수", "exam": "jegang"},
        {"date": "2027-01-23", "title": "제81회 기능장(제강기능장) 필기시험", "exam": "jegang", "major": True},
        {"date": "2027-01-29", "title": "제81회 기능장 필기 합격예정자 발표", "exam": "jegang"},
        {"date": "2027-02-02", "end": "2027-02-05", "title": "제81회 기능장 실기 원서접수", "exam": "jegang"},
        {"date": "2027-03-13", "end": "2027-03-31", "title": "제81회 기능장 실기시험 기간", "exam": "jegang", "major": True},
        {"date": "2027-04-05", "end": "2027-04-08", "title": "제142회 기술사 필기 원서접수", "exam": "pe"},
        {"date": "2027-04-09", "title": "제81회 기능장 최종합격 발표(1차)", "exam": "jegang"},
        {"date": "2027-05-22", "title": "제142회 금속제련기술사 필기시험", "exam": "pe", "major": True},
        {"date": "2027-06-07", "end": "2027-06-10", "title": "제82회 기능장 필기 원서접수", "exam": "jegang"},
        {"date": "2027-06-26", "title": "제82회 기능장(제강기능장) 필기시험", "exam": "jegang", "major": True},
        {"date": "2027-06-30", "title": "제142회 기술사 필기 합격예정자 발표", "exam": "pe"},
        {"date": "2027-08-07", "end": "2027-08-20", "title": "제142회 기술사 면접시험 기간", "exam": "pe", "major": True},
        {"date": "2027-08-28", "end": "2027-09-17", "title": "제82회 기능장 실기시험 기간", "exam": "jegang"},
        {"date": "2027-09-03", "title": "제142회 기술사 최종합격 발표", "exam": "pe"},
    ]
    out = {
        "generated": date.today().isoformat(),
        "start": START.isoformat(),
        "exam": EXAM.isoformat(),
        "per_day": PER_DAY,
        "phases": PHASES,
        "days": days,
        "optional": optional,
        "events": events,
    }
    (DATA / "curriculum.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    (DATA / "questions.json").write_text(json.dumps(qs, ensure_ascii=False, indent=1), encoding="utf-8")
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    print(f"study days {len(study_days)}, scheduled {len(selected)}, optional {len(optional)}")
    for p in PHASES:
        ds = [x["date"] for x in days if x.get("phase") == p]
        print(p, ds[0], "~", ds[-1], len(ds), "days")


if __name__ == "__main__":
    main()
