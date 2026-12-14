"""data/answers/*.json 의 학습 링크가 실제로 열리는지 확인한다.

실행: python -E -P scripts/check_links.py
실패한 링크만 출력하고, 실패가 있으면 종료코드 1.
"""
import json
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UA = {"User-Agent": "Mozilla/5.0 (study-app link check)"}


def check(url):
    try:
        req = urllib.request.Request(url, headers=UA, method="GET")
        with urllib.request.urlopen(req, timeout=20) as r:
            return url, r.status
    except Exception as e:  # noqa: BLE001
        return url, f"ERR {getattr(e, 'code', '')} {e.__class__.__name__}"


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    urls = {}
    for f in sorted((ROOT / "data" / "answers").glob("*.json")):
        a = json.loads(f.read_text(encoding="utf-8"))
        for t in a.get("theories", []):
            for l in t["links"]:
                urls.setdefault(l["url"], []).append(a["id"])
    with ThreadPoolExecutor(8) as ex:
        results = list(ex.map(check, urls))
    bad = [(u, s) for u, s in results if s != 200]
    for u, s in bad:
        print(s, u, "←", ",".join(urls[u]))
    print(f"checked {len(urls)} urls, failed {len(bad)}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
