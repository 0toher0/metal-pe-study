"""강의 대본(data/lecture/*.json) → 여자·남자 선생님 음성(docs/audio/F|M/<id>.webm) + data/audio.json(단락 시작 시각).

실행: C:/Users/jinyu/.venvs/tts/Scripts/python.exe scripts/record_lectures.py [--shard 0/3] [--watch] [id …]
      python -E -P scripts/record_lectures.py --index     # audio.json만 다시 만들기(음성 모델 불필요)
- 음성 모델: Supertonic 3(공개 가중치, OpenRAIL). 이 PC의 CPU에서만 돌고 대본을 밖으로 보내지 않는다.
- 대본이 바뀐 것만 다시 녹음한다(글자·목소리 설정의 해시로 판단).
- --watch: 새로 생기는 대본을 기다리며 계속 녹음한다. _cache/rec/STOP 파일이 생기면 끝낸다.
"""
import argparse
import ctypes
import hashlib
import json
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LEC, OUT, REC = ROOT / "data" / "lecture", ROOT / "docs" / "audio", ROOT / "_cache" / "rec"
VOICES = {"F": "F1", "M": "M3"}
STEPS, SPEED, GAP, KBPS = 6, 1.05, 0.6, 16


def key(segs, v):
    raw = json.dumps([[s["t"] for s in segs], VOICES[v], STEPS, SPEED, GAP, KBPS], ensure_ascii=False)
    return hashlib.sha1(raw.encode()).hexdigest()[:8]


def order():
    """공부 달력에서 가까운 날짜부터."""
    qs = json.loads((ROOT / "data" / "questions.json").read_text(encoding="utf-8"))
    day = {i: d["date"] for d in json.loads((ROOT / "data" / "curriculum.json").read_text(encoding="utf-8"))["days"] for i in d["qids"]}
    today = time.strftime("%Y-%m-%d")
    return sorted((q["id"] for q in qs), key=lambda i: (day.get(i, "9999") < today, day.get(i, "9999")))


def valid(segs):
    return bool(segs) and all(s.get("t") and not re.search(r"[^가-힣\s.,?!]", s["t"]) for s in segs)


def load(i):
    try:
        segs = json.loads((LEC / f"{i}.json").read_text(encoding="utf-8"))["segs"]
        return segs if valid(segs) else None
    except (OSError, ValueError, KeyError):
        return None


def side(v, i):
    try:
        return json.loads((REC / v / f"{i}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def index():
    out = {}
    for f in sorted(LEC.glob("*.json")):
        i, segs = f.stem, load(f.stem)
        if not segs:
            continue
        e = {}
        for v in VOICES:
            s = side(v, i)
            if s and s["h"] == key(segs, v) and (OUT / v / f"{i}.webm").exists():
                e[v] = {"h": s["h"], "d": s["d"], "m": s["m"]}
        if len(e) == len(VOICES):
            out[i] = e
    (ROOT / "data" / "audio.json").write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
    hrs = sum(x["F"]["d"] for x in out.values()) / 3600
    mb = sum(p.stat().st_size for p in OUT.rglob("*.webm")) / 1e6 if OUT.exists() else 0
    print(f"녹음 완료 {len(out)}문항, 목소리당 {hrs:.1f}시간, {mb:.0f} MB")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--shard", default="0/1")
    ap.add_argument("--watch", action="store_true")
    ap.add_argument("--index", action="store_true")
    ap.add_argument("--threads", type=int, default=4)
    a = ap.parse_args()
    if a.index:
        index()
        return
    import numpy as np
    from ctypes import wintypes
    # 백그라운드 절전 제한(EcoQoS)을 끄지 않으면 수십 배 느려진다. 녹음하는 동안 PC가 잠들지 않게도 한다.
    k = ctypes.WinDLL("kernel32")

    class St(ctypes.Structure):
        _fields_ = [("v", wintypes.ULONG), ("c", wintypes.ULONG), ("m", wintypes.ULONG)]
    k.GetCurrentProcess.restype = wintypes.HANDLE
    k.SetProcessInformation.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    k.SetProcessInformation(k.GetCurrentProcess(), 4, ctypes.byref(St(1, 1, 0)), 12)
    k.SetThreadExecutionState(0x80000001)
    k.SetPriorityClass.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    k.SetPriorityClass(k.GetCurrentProcess(), 0x4000)  # 우선순위 '보통 미만' — 녹음 중에도 PC를 쓸 수 있게
    import onnxruntime as ort
    base = ort.SessionOptions

    def options():
        o = base()
        o.add_session_config_entry("session.intra_op.allow_spinning", "0")  # 여러 개를 함께 돌릴 때 약 30% 빠르다
        return o
    ort.SessionOptions = options
    from supertonic import TTS
    tts = TTS(auto_download=False, intra_op_num_threads=a.threads, inter_op_num_threads=1)
    style = {v: tts.get_voice_style(voice_name=n) for v, n in VOICES.items()}
    sr = getattr(tts, "sample_rate", 44100)
    n0, n = map(int, a.shard.split("/"))
    mine = a.ids or [i for j, i in enumerate(order()) if j % n == n0]
    while True:
        did = False
        for i in mine:
            if (REC / "STOP").exists():
                print("STOP")
                return
            segs = load(i)
            # 방금 쓰인 대본은 작성자가 아직 고치는 중일 수 있어 10분 뒤에 녹음한다
            if not segs or (a.watch and time.time() - (LEC / f"{i}.json").stat().st_mtime < 600):
                continue
            for v in VOICES:
                h, old, dst = key(segs, v), side(v, i), OUT / v / f"{i}.webm"
                if old and old["h"] == h and dst.exists():
                    continue
                t0, parts, marks, pos = time.time(), [], [], 0
                gap = np.zeros(int(sr * GAP), dtype=np.float32)
                for s in segs:
                    w, _ = tts.synthesize(" ".join(s["t"].split()), voice_style=style[v], lang="ko", total_steps=STEPS, speed=SPEED)
                    w = np.asarray(w, dtype=np.float32).ravel()
                    marks.append(round(pos / sr, 2))
                    parts += [w, gap]
                    pos += len(w) + len(gap)
                x = np.concatenate(parts)
                loud = x[np.abs(x) > 0.01]
                x = np.tanh(x * (0.13 / max(1e-4, float(np.sqrt((loud ** 2).mean())))))  # 두 목소리의 크기를 맞춘다
                dst.parent.mkdir(parents=True, exist_ok=True)
                (REC / v).mkdir(parents=True, exist_ok=True)
                tmp = REC / v / f"{i}.webm"
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(sr), "-ac", "1", "-i", "-",
                                "-c:a", "libopus", "-b:a", f"{KBPS}k", "-application", "voip", "-frame_duration", "40", str(tmp)],
                               input=x.astype(np.float32).tobytes(), check=True)
                tmp.replace(dst)
                d = round(pos / sr, 1)
                (REC / v / f"{i}.json").write_text(json.dumps({"h": h, "d": d, "m": marks}), encoding="utf-8")
                did = True
                print(f"{time.strftime('%H:%M')} {i} {v} {d}s ({time.time() - t0:.0f}s 걸림)", flush=True)
        if not a.watch:
            return
        if not did:
            time.sleep(30)


if __name__ == "__main__":
    main()
