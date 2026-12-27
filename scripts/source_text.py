"""출처 본문 확인 도구 — URL을 열어 본문 텍스트를 저장(캐시)하고 낱말 주변 문장을 보여 준다.

  python -E -P scripts/source_text.py URL                 # 상태·제목·앞부분
  python -E -P scripts/source_text.py URL 낱말1 "낱말 2"    # 그 낱말이 나오는 문장들
  python -E -P scripts/source_text.py --grep 낱말 [낱말…]   # 이미 받아 둔 모든 출처에서 (모든 낱말이 한 문단에) 찾기
  python -E -P scripts/source_text.py --prefetch           # 답안에 쓰인 모든 링크를 미리 받기
캐시: _cache/sources (git 제외)
"""
import hashlib
import html
import json
import re
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "_cache" / "sources"
UA = {"User-Agent": "Mozilla/5.0 (study-app link check)", "Accept": "text/html,application/pdf,*/*"}


def to_text(raw, ctype):
    if raw[:5] == b"%PDF-" or "pdf" in ctype:
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as t:
            t.write(raw)
        try:
            r = subprocess.run(["pdftotext", "-enc", "UTF-8", "-q", t.name, "-"], capture_output=True, timeout=60)
            txt = r.stdout.decode("utf-8", "replace")
        finally:
            Path(t.name).unlink(missing_ok=True)
        return "(PDF)", txt
    s = raw.decode("utf-8", "replace")
    m = re.search(r"<title[^>]*>(.*?)</title>", s, re.S | re.I)
    title = html.unescape(re.sub(r"\s+", " ", m.group(1))).strip() if m else ""
    s = re.sub(r"(?is)<(script|style|noscript|svg|nav|footer).*?</\1>", " ", s)
    s = re.sub(r"(?i)<(br|/p|/div|/li|/tr|/h\d|/td)[^>]*>", "\n", s)
    s = html.unescape(re.sub(r"(?s)<[^>]+>", "", s))
    return title, re.sub(r"\n\s*\n+", "\n", re.sub(r"[ \t\xa0]+", " ", s))


def polite(url):
    """같은 사이트에 요청이 몰리지 않게, 여러 프로세스가 함께 써도 3초 간격을 둔다."""
    host = re.sub(r"\W", "_", urllib.parse.urlsplit(url).netloc)
    d = CACHE.parent / "hosts"
    d.mkdir(parents=True, exist_ok=True)
    f = d / host
    for _ in range(40):
        try:
            last = f.stat().st_mtime
        except OSError:
            last = 0
        wait = last + 3 - time.time()
        if wait <= 0:
            break
        time.sleep(min(wait, 3) + (hash(url) % 10) / 20)
    f.touch()


def get(url):
    CACHE.mkdir(parents=True, exist_ok=True)
    f = CACHE / (hashlib.sha1(url.encode()).hexdigest()[:16] + ".json")
    if f.exists():
        d = json.loads(f.read_text(encoding="utf-8"))
        if d["status"] == 200:
            return d
    d = {"url": url, "status": 0, "title": "", "text": ""}
    for k in range(3):
        try:
            polite(url)
            safe = urllib.parse.quote(url, safe=":/?&=%#+,;@()!~*'$[]")
            with urllib.request.urlopen(urllib.request.Request(safe, headers=UA), timeout=30) as r:
                raw = r.read(30_000_000)
                d["status"] = r.status
                d["title"], d["text"] = to_text(raw, r.headers.get("Content-Type", ""))
            break
        except Exception as e:  # noqa: BLE001
            d["status"] = getattr(e, "code", 0) or 0
            d["title"] = repr(e)[:150]
            if d["status"] not in (0, 429, 503):
                break
            time.sleep(4 * (k + 1))
    f.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    return d


def show(d, words):
    print(f"[{d['status']}] {d['title']}  ({len(d['text'])}자)\n{d['url']}")
    if not words:
        print(d["text"][:900])
        return
    t = re.sub(r"\s+", " ", d["text"])
    for w in words:
        hits = [m.start() for m in re.finditer(re.escape(w), t, re.I)]
        print(f"— '{w}' {len(hits)}회")
        last, shown = -999, 0
        for h in hits:
            if h - last < 350:
                continue
            last = h
            shown += 1
            print("   …" + t[max(0, h - 160):h + 240] + "…")
            if shown >= 4:
                break


def grep(words):
    n = 0
    for f in CACHE.glob("*.json"):
        d = json.loads(f.read_text(encoding="utf-8"))
        t = re.sub(r"\s+", " ", d["text"])
        for m in re.finditer(re.escape(words[0]), t, re.I):
            win = t[max(0, m.start() - 200):m.start() + 250]
            if all(w.lower() in win.lower() for w in words[1:]):
                print(f"* {d['title'][:90]} | {d['url']}\n   …{win}…")
                n += 1
                break
        if n >= 12:
            break
    print(n, "건")


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    a = sys.argv[1:]
    if a[0] == "--prefetch":
        urls = {l["url"] for f in (ROOT / "data" / "answers").glob("*.json")
                for t in json.loads(f.read_text(encoding="utf-8"))["theories"] for l in t["links"]}
        with ThreadPoolExecutor(6) as ex:
            res = list(ex.map(get, sorted(urls)))
        bad = [d for d in res if d["status"] != 200 or len(d["text"]) < 300]
        for d in bad:
            print(d["status"], len(d["text"]), d["url"], d["title"][:80])
        print(len(res), "받음, 실패·본문 없음", len(bad))
    elif a[0] == "--grep":
        grep(a[1:])
    else:
        show(get(a[0]), a[1:])


if __name__ == "__main__":
    main()
