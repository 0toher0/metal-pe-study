"""data/*.json → app/data.js(개발용) + dist/index.html(데이터 내장 단일 파일) + docs/(GitHub Pages 배포본).

실행: python -E -P scripts/build_app.py
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"


def read(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


ID_RE = re.compile(r"\b(\d{2,3}-\d-\d{1,2})\b")


def bigrams(t):
    t = re.sub(r"[\s\(\)\[\],.·:/~\-]", "", t)
    return {t[i:i + 2] for i in range(len(t) - 1)}


def norm(k):
    return re.sub(r"[\s\(\)·]", "", k).lower()


def related(questions, answers, limit=6):
    """문항마다 연관 문항 목록 [(id, 이유)] — 같은 주제·동일 문제·답안 상호 참조·공통 키워드·공통 학습 링크로 점수화."""
    Q = {q["id"]: q for q in questions}
    bg = {i: bigrams(q["text"]) for i, q in Q.items()}
    kw = {i: {norm(k): k for k in answers.get(i, {}).get("keywords", [])} for i in Q}
    urls = {i: {l["url"] for t in answers.get(i, {}).get("theories", []) for l in t.get("links", [])} | {l["url"] for l in Q[i].get("links", [])} for i in Q}
    freq = {}
    for i in Q:
        for u in urls[i]:
            freq[u] = freq.get(u, 0) + 1
    urls = {i: {u for u in urls[i] if freq[u] <= 8} for i in Q}  # 여러 문항에 두루 붙은 일반 링크는 연관 근거에서 제외
    refs = {i: set(ID_RE.findall(answers.get(i, {}).get("pitfalls", ""))) - {i} for i in Q}
    out = {}
    for a in Q:
        cand = []
        for b in Q:
            if a == b:
                continue
            sc, why = 0.0, []
            inter = len(bg[a] & bg[b]); uni = len(bg[a] | bg[b]) or 1
            jac = inter / uni
            if jac >= 0.55:
                sc += 10; why.append("동일·유사 문제")
            else:
                sc += jac * 8
            if Q[a].get("topic") and Q[a].get("topic") == Q[b].get("topic"):
                sc += 6; why.append("같은 빈출 주제")
            if b in refs[a] or a in refs[b]:
                sc += 5; why.append("답안에서 함께 보라고 한 문항")
            common = [kw[a][k] for k in kw[a] if k in kw[b]]
            if common:
                sc += 3 * len(common); why.append("공통 키워드: " + ", ".join(common[:3]))
            if urls[a] & urls[b]:
                sc += 2; why.append("같은 학습 자료")
            if Q[a]["category"] == Q[b]["category"]:
                sc += 1
            if sc >= 5 and why:
                cand.append((sc, b, " · ".join(why)))
        cand.sort(key=lambda x: (-x[0], x[1]))
        out[a] = [[b, w] for _, b, w in cand[:limit]]
    return out


def main():
    answers = {}
    for f in sorted((DATA / "answers").glob("*.json")):
        a = json.loads(f.read_text(encoding="utf-8"))
        answers[a["id"]] = a
    memory = {}
    if (DATA / "memory").exists():
        for f in sorted((DATA / "memory").glob("*.json")):
            m = json.loads(f.read_text(encoding="utf-8"))
            memory[m["id"]] = m
    questions = read("questions.json")
    bundle = {
        "questions": questions,
        "topics": read("topics.json"),
        "curriculum": read("curriculum.json"),
        "guide": read("frame_guide.json"),
        "schedule": read("schedule.json"),
        "answers": answers,
        "memory": memory,
        "related": related(questions, answers),
    }
    js = "window.DATA = " + json.dumps(bundle, ensure_ascii=False, separators=(",", ":")) + ";\n"
    js = js.replace("</", "<\\/")
    (ROOT / "app" / "data.js").write_text(js, encoding="utf-8")

    html = (ROOT / "app" / "index.html").read_text(encoding="utf-8")
    tag = '<script src="data.js"></script>'
    assert tag in html
    out = ROOT / "dist"
    out.mkdir(exist_ok=True)
    (out / "index.html").write_text(html.replace(tag, "<script>" + js + "</script>"), encoding="utf-8")

    # GitHub Pages 배포용(docs/) — index.html + data.js 분리 그대로
    pages = ROOT / "docs"
    pages.mkdir(exist_ok=True)
    (pages / "index.html").write_text(html, encoding="utf-8")
    (pages / "data.js").write_text(js, encoding="utf-8")
    (pages / ".nojekyll").write_text("", encoding="utf-8")
    import shutil
    shutil.copy2(ROOT / "app" / "manifest.webmanifest", pages / "manifest.webmanifest")
    shutil.copy2(ROOT / "app" / "sw.js", pages / "sw.js")
    shutil.copytree(ROOT / "app" / "icons", pages / "icons", dirs_exist_ok=True)
    sys.stdout.reconfigure(encoding="utf-8")
    print(f"answers {len(answers)}, memory {len(memory)}, dist {len((out / 'index.html').read_bytes()) // 1024} KB")


if __name__ == "__main__":
    main()
