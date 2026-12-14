"""data/*.json → app/data.js(개발용) + dist/index.html(데이터 내장 단일 파일) + docs/(GitHub Pages 배포본).

실행: python -E -P scripts/build_app.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"


def read(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def main():
    answers = {}
    for f in sorted((DATA / "answers").glob("*.json")):
        a = json.loads(f.read_text(encoding="utf-8"))
        answers[a["id"]] = a
    bundle = {
        "questions": read("questions.json"),
        "topics": read("topics.json"),
        "curriculum": read("curriculum.json"),
        "guide": read("frame_guide.json"),
        "schedule": read("schedule.json"),
        "answers": answers,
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
    shutil.copytree(ROOT / "app" / "icons", pages / "icons", dirs_exist_ok=True)
    sys.stdout.reconfigure(encoding="utf-8")
    print(f"answers {len(answers)}, dist {len((out / 'index.html').read_bytes()) // 1024} KB")


if __name__ == "__main__":
    main()
