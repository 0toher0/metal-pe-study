"""답안·팩트체크·강의 대본 형식 검증 + 반응식 계수 검산.

실행: python -E -P scripts/check_content.py [문항id …]   (생략하면 전체)
ERROR가 있으면 종료코드 1. WARN(반응식 계수)은 사람이 보고 판단한다.
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
D = ROOT / "data"
SUB = str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789")
ELEM = set("H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Sc Ti V Cr Mn Fe Co Ni Cu Zn Ga Ge As Se Br Sr Y Zr Nb Mo Ag Cd In Sn Sb Te I Ba La Ce Nd W Re Os Ir Pt Au Hg Pb Bi Th U Ta Rh Ru Pd M R".split())
TOK = r"(?:(?:\d+/\d+|\d+(?:\.\d+)?|½)?\s?[\[\(<]?[A-Z][A-Za-z0-9\(\)\]>·]*[↑↓]?)"
EQ = re.compile(rf"({TOK}(?:\s\+\s{TOK})*)\s*(?:=|→|⇌|⇄|↔)\s*({TOK}(?:\s\+\s{TOK})*)")


def atoms(f):
    """화학식 → 원소별 개수. 못 읽으면 None."""
    tot = Counter()
    for part in f.replace("·", ".").split("."):
        m = re.match(r"(\d*)(.*)", part)
        k, s, i, stack = int(m.group(1) or 1), m.group(2), 0, [Counter()]
        while i < len(s):
            if s[i] in "([":
                stack.append(Counter())
                i += 1
            elif s[i] in ")]":
                n = re.match(r"\d*", s[i + 1:]).group()
                i += 1 + len(n)
                if len(stack) < 2:
                    return None
                for e, v in stack.pop().items():
                    stack[-1][e] += v * int(n or 1)
            else:
                e = re.match(r"([A-Z][a-z]?)(\d*)", s[i:])
                if not e:
                    return None
                el, n, ln = e.group(1), e.group(2), len(e.group())
                if el not in ELEM:
                    el, n, ln = el[0], "", 1
                    if el not in ELEM:
                        return None
                stack[-1][el] += int(n or 1)
                i += ln
        if len(stack) != 1:
            return None
        for e, v in stack[0].items():
            tot[e] += v * k
    return tot


def side(t, first_only=False):
    """한 변의 원소 합. first_only=True면 '2FeO·SiO2'의 앞 숫자를 첫 산화물에만 건다(광물 표기)."""
    tot = Counter()
    for term in re.split(r"\s+\+\s+", t.strip()):
        term = re.sub(r"\((?:s|l|g|aq)\)|[↑↓]", "", term).strip()
        m = re.match(r"^(\d+/\d+|\d+(?:\.\d+)?|½)?\s*(.+)$", term)
        if not m:
            return None
        c = m.group(1) or "1"
        c = 0.5 if c == "½" else int(c.split("/")[0]) / int(c.split("/")[1]) if "/" in c else float(c)
        f = re.sub(r"^[\[(<]([^\])>]+)[\])>]$", r"\1", m.group(2).strip())
        f = re.sub(r"^S0$", "S", f)  # 원소 황 S⁰ 표기
        if first_only and "·" in f:
            f, c = m.group(1) + f if m.group(1) and m.group(1).isdigit() else f, 1.0
        a = atoms(f)
        if not a:
            return None
        for e, v in a.items():
            tot[e] += v * c
    return tot


def eq_warn(text):
    out = []
    t = text.translate(SUB).replace("**", "")
    for m in EQ.finditer(t):
        w = m.group(0)
        after, before = t[m.end():m.end() + 4], t[max(0, m.start() - 3):m.start()]
        if "+" not in w or after.lstrip()[:1] in "+⁺⁻^" and after.strip() or before.rstrip().endswith("+"):
            continue
        try:
            pairs = [(side(m.group(1), p), side(m.group(2), r)) for p in (False, True) for r in (False, True)]
        except (ValueError, IndexError, ZeroDivisionError):
            continue
        if all(a and b and any(abs(a[e] - b[e]) > 0.02 for e in set(a) | set(b)) for a, b in pairs):
            out.append(" ".join(w.split()))
    return out


def check(i, q):
    err, warn = [], []

    def load(p):
        f = D / p / f"{i}.json"
        if not f.exists():
            err.append(f"{p} 파일 없음")
            return None
        try:
            return json.loads(f.read_text(encoding="utf-8"))
        except ValueError as e:
            err.append(f"{p} JSON 오류 {e}")
            return None

    a, m, fc, lec = load("answers"), load("memory"), load("factcheck"), load("lecture")
    ten = q["points"] == 10
    if a:
        if a["id"] != i:
            err.append("answers id 불일치")
        urls = [l.get("url", "") for t in a["theories"] for l in t.get("links", [])]
        if len(urls) != len(set(urls)):
            err.append("같은 링크 중복")
        for t in a["theories"]:
            if not t.get("name") or not t.get("summary") or not t.get("links"):
                err.append("theories 항목에 name·summary·links 필요")
            for l in t.get("links", []):
                if {"title", "url", "source", "verified"} - set(l):
                    err.append(f"링크 필드 누락 {l.get('url')}")
        if len(urls) < 4:
            err.append(f"출처 {len(urls)}개 — 4개 이상 필요")
        if not [u for u in urls if "wikipedia.org" not in u]:
            err.append("위키백과 외 출처 1개 이상 필요")
        body = "\n".join(s["body"] for s in a["answer"])
        if body.count("```") % 2:
            err.append("코드블록 ``` 짝 안 맞음")
        for w in eq_warn(body + "\n" + str((m or {}).get("formula", ""))):
            warn.append("반응식 계수 확인: " + w)
    if fc:
        its = fc.get("items", [])
        need = 5 if ten else 7
        if fc.get("id") != i or not fc.get("checked"):
            err.append("factcheck id·checked 필요")
        if len(its) < need:
            err.append(f"factcheck items {len(its)}개 — {need}개 이상")
        for x in its:
            c = str(x.get("claim", ""))[:30]
            if x.get("v") not in ("ok", "fix", "open"):
                err.append("v는 ok|fix|open")
            if not x.get("claim") or not x.get("why"):
                err.append("claim·why 필요")
            if x.get("v") in ("ok", "fix") and not (x.get("url") or x.get("calc")):
                err.append(f"ok/fix에는 url 또는 calc 필요: {c}")
            if x.get("v") == "fix" and not x.get("was"):
                err.append(f"fix에는 was(고치기 전) 필요: {c}")
    if lec:
        segs = lec.get("segs", [])
        n = sum(len(s.get("t", "")) for s in segs)
        lo, hi = (1000, 1700) if ten else (1800, 2800)
        if lec.get("id") != i:
            err.append("lecture id 불일치")
        if not lo <= n <= hi:
            err.append(f"강의 글자수 {n} — {lo}~{hi}")
        if len(segs) < (5 if ten else 7):
            err.append("강의 단락 부족")
        for s in segs:
            if not s.get("h") or not s.get("t"):
                err.append("segs에 h·t 필요")
                continue
            bad = set(re.findall(r"[^가-힣\s.,?!]", s["t"]))
            if bad:
                err.append(f"강의 t에는 한글과 . , ? ! 만: {''.join(sorted(bad))[:30]} @ {s['h']}")
            if len(s["t"]) > 480:
                err.append(f"단락이 너무 김({len(s['t'])}>480) @ {s['h']}")
            for sen in re.split(r"[.?!]", s["t"]):
                if len(sen) > 130:
                    err.append(f"문장이 너무 김({len(sen)}>130): {sen[:30]}…")
    return err, warn


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    qs = {q["id"]: q for q in json.loads((D / "questions.json").read_text(encoding="utf-8"))}
    ids = sys.argv[1:] or list(qs)
    ne = nw = 0
    for i in ids:
        e, w = check(i, qs[i])
        ne += len(e)
        nw += len(w)
        for x in e:
            print("ERROR", i, x)
        for x in w:
            print("WARN ", i, x)
    print(f"{len(ids)}문항 — ERROR {ne}, WARN {nw}")
    sys.exit(1 if ne else 0)


if __name__ == "__main__":
    main()
