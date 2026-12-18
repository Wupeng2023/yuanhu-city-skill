"""城市配乐生成器：纯 numpy 程序化合成的原创配乐（48kHz 立体声 wav，零外部素材/无版权问题）。

风格由 city_profile.json 的 music 决定，结构跟随 project.json 的镜头时间线：
  style: guofeng(编钟古韵) | imperial(帝都威仪) | jiangnan(丝竹水乡) | coastal(海风开阔)
         | snow(雪域空灵) | modern(现代都会) | custom(自定义)
  music 字段可覆盖: tempo_bpm / root(C,D,E,F,G,A,B,F#,Bb..) / scale(penta_major,penta_minor,
         minor,major,dorian) / instruments([...]) / intensity(0..1) / seed(可选)
  可用乐器: bell 编钟, xun 埙/箫, drum 大鼓, pluck 古筝/拨弦, strings 弦乐铺底,
           choir 人声铺底, synth 电子脉冲, crystal 水晶铃, ocean 海风/水声, woodblock 木鱼/板, horn 号角

用法: python compose_score.py --profile city_profile.json --project project.json --out score.wav
"""
import argparse
import json
import wave
from pathlib import Path

import numpy as np

SR = 48000
ROOTS = {"C": 60, "C#": 61, "D": 62, "Eb": 63, "E": 64, "F": 65, "F#": 66, "G": 67, "Ab": 68, "A": 69, "Bb": 70, "B": 71}
SCALES = {
    "penta_major": [0, 2, 4, 7, 9],
    "penta_minor": [0, 3, 5, 7, 10],
    "minor": [0, 2, 3, 5, 7, 8, 10],
    "major": [0, 2, 4, 5, 7, 9, 11],
    "dorian": [0, 2, 3, 5, 7, 9, 10],
}
STYLES = {
    "guofeng": dict(tempo=62, root="D", scale="penta_major", instruments=["bell", "xun", "pluck", "drum"], lead="xun"),
    "imperial": dict(tempo=58, root="D", scale="penta_major", instruments=["bell", "drum", "strings", "choir"], lead="strings"),
    "jiangnan": dict(tempo=73, root="G", scale="penta_major", instruments=["pluck", "xun", "strings", "woodblock"], lead="xun"),
    "coastal": dict(tempo=66, root="A", scale="major", instruments=["strings", "bell", "ocean", "horn"], lead="horn"),
    "snow": dict(tempo=54, root="E", scale="penta_minor", instruments=["crystal", "strings", "choir", "drum"], lead="crystal"),
    "modern": dict(tempo=96, root="C", scale="penta_minor", instruments=["synth", "pluck", "drum", "bell"], lead="synth"),
}
STYLE_ALIAS = {"古风": "guofeng", "国风": "guofeng", "编钟": "guofeng", "帝都": "imperial", "水乡": "jiangnan",
               "江南": "jiangnan", "海滨": "coastal", "海": "coastal", "高原": "snow", "雪域": "snow",
               "现代": "modern", "都会": "modern"}


def env(n, a=0.01, d=0.6, s=0.3, r=0.4):
    e = np.zeros(n)
    ai, di, ri = max(1, int(a * SR)), max(1, int(d * SR)), max(1, int(r * SR))
    si = max(0, n - ai - di - ri)
    if n < ai:
        e[:] = np.linspace(0, 1, n); return e
    e[:ai] = np.linspace(0, 1, ai)
    if n > ai + di:
        e[ai:ai + di] = np.linspace(1, s, di)
        e[ai + di:ai + di + si] = s
    else:
        e[ai:] = np.linspace(1, s, n - ai); r = 0
    if r > 0:
        rr = min(ri, n)
        e[-rr:] = np.linspace(e[-rr] if e[-rr] != 0 else s, 0, rr)
    return e


def sig_bell(freq, dur, rng):
    x = np.arange(int(dur * SR)) / SR
    w = np.zeros_like(x)
    for m, a in [(1.0, 1.0), (2.01, 0.45), (2.98, 0.28), (4.07, 0.16), (5.4, 0.08)]:
        w += a * np.sin(2 * np.pi * freq * m * x + rng.uniform(0, 6.28))
    return w * np.exp(-x * 2.4) * (1 - np.exp(-x * 260)) / 2.0


def sig_xun(freq, dur, rng):
    x = np.arange(int(dur * SR)) / SR
    ph = 2 * np.pi * freq * x + 0.06 * np.sin(2 * np.pi * 4.8 * x)
    w = np.sin(ph) + 0.22 * np.sin(2 * ph) + 0.08 * np.sin(3 * ph) + 0.05 * rng.standard_normal(len(x))
    return w * env(len(x), 0.18, 0.25, 0.7, 0.5) / 1.3


def sig_drum(dur, rng, low=62):
    x = np.arange(int(0.5 * SR)) / SR
    f = low * np.exp(-x * 6) + 42
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-x * 5.5)
    hit = rng.standard_normal(len(x)) * np.exp(-x * 42) * 0.25
    return (body + hit) / 1.5


def sig_pluck(freq, dur, rng):
    x = np.arange(int(0.7 * SR)) / SR
    w = np.sin(2 * np.pi * freq * x) + 0.3 * np.sin(4 * np.pi * freq * x)
    return w * np.exp(-x * 6) * (1 - np.exp(-x * 300))


def sig_strings(freq, dur, rng):
    x = np.arange(int(dur * SR)) / SR
    w = np.zeros_like(x)
    for det in (0.997, 1.0, 1.004):
        for h, a in [(1, 1.0), (2, 0.45), (3, 0.28), (4, 0.14), (5, 0.08)]:
            w += a * np.sin(2 * np.pi * freq * det * h * x + rng.uniform(0, 6.28))
    w = w / 3.0 * (1 + 0.08 * np.sin(2 * np.pi * 5.1 * x))
    return w * env(len(x), 0.9, 0.4, 0.85, 0.9) / 1.6


def sig_choir(freq, dur, rng):
    x = np.arange(int(dur * SR)) / SR
    ph = 2 * np.pi * freq * x + 0.05 * np.sin(2 * np.pi * 4.6 * x)
    w = np.sin(ph) + 0.5 * np.sin(2 * ph) + 0.25 * np.sin(3 * ph) + 0.12 * np.sin(4 * ph)
    return w * env(len(x), 1.1, 0.3, 0.9, 1.0) / 2.2


def sig_synth(freq, dur, rng):
    x = np.arange(int(dur * SR)) / SR
    w = np.zeros_like(x)
    for h in range(1, 8):
        w += np.sin(2 * np.pi * freq * h * x) * (1 if h % 2 else 0.35) / h
    return w * np.exp(-x * 9.0) * (1 - np.exp(-x * 500)) / 1.2


def sig_crystal(freq, dur, rng):
    x = np.arange(int(dur * SR)) / SR
    w = np.sin(2 * np.pi * freq * x + 1.4 * np.sin(2 * np.pi * 2.01 * freq * x) * np.exp(-x * 5))
    w += 0.25 * np.sin(2 * np.pi * 3.02 * freq * x) * np.exp(-x * 7)
    return w * np.exp(-x * 3.2) / 1.3


def sig_ocean(dur, rng):
    n = int(dur * SR)
    x = np.arange(n) / SR
    noise = rng.standard_normal(n)
    k = 900
    sm = np.convolve(noise, np.ones(k) / k, mode="same")
    swell = 0.5 + 0.5 * np.sin(2 * np.pi * (0.13 * x) - 1.3)
    return sm * swell * env(n, 1.2, 0.5, 0.85, 1.5) * 6.0


def sig_wood(freq, dur, rng):
    x = np.arange(int(0.09 * SR)) / SR
    return (np.sin(2 * np.pi * 820 * x) + 0.4 * rng.standard_normal(len(x))) * np.exp(-x * 55)


def sig_horn(freq, dur, rng):
    x = np.arange(int(dur * SR)) / SR
    w = np.zeros_like(x)
    for h, a in [(1, 1.0), (2, 0.6), (3, 0.4), (4, 0.22), (5, 0.12)]:
        w += a * np.sin(2 * np.pi * freq * h * x + 0.02 * np.sin(2 * np.pi * 4.2 * x))
    return w * env(len(x), 0.35, 0.3, 0.8, 0.6) / 2.2


class Mix:
    def __init__(self, dur, rng):
        self.N = int(round(dur * SR))
        self.L = np.zeros(self.N, np.float64)
        self.R = np.zeros(self.N, np.float64)
        self.rng = rng

    def add(self, sig, start, amp=1.0, pan=0.0):
        i0 = int(round(start * SR))
        if i0 >= self.N or i0 + len(sig) <= 0:
            return
        s0 = max(0, -i0)
        i0 = max(0, i0)
        n = min(len(sig) - s0, self.N - i0)
        if n <= 0:
            return
        gl = amp * np.sqrt(0.5 * (1 - pan))
        gr = amp * np.sqrt(0.5 * (1 + pan))
        seg = sig[s0:s0 + n]
        self.L[i0:i0 + n] += seg * gl
        self.R[i0:i0 + n] += seg * gr


def _pick_section_energy(i, n, shot):
    if "energy" in shot:
        return float(shot["energy"])
    if i == 0:
        return 0.42
    if i == n - 1:
        return 0.90
    prog = i / max(n - 1, 1)
    return round(0.55 + 0.18 * np.sin(np.pi * prog), 3)


def compose(profile, project, out_wav):
    music = dict(profile.get("music", {}))
    style_name = STYLE_ALIAS.get(music.get("style", "guofeng"), music.get("style", "guofeng"))
    preset = STYLES.get(style_name, STYLES["guofeng"])
    tempo = float(music.get("tempo_bpm") or preset["tempo"])
    root = music.get("root") or preset["root"]
    scale_name = music.get("scale") or preset["scale"]
    inst = music.get("instruments") or preset["instruments"]
    lead = music.get("lead") or preset.get("lead", "xun")
    if lead not in inst:
        lead = next((x for x in inst if x in ("xun", "crystal", "horn", "synth", "pluck", "strings", "bell")), None)
    intensity = float(music.get("intensity", 0.7))
    seed = music.get("seed") or (abs(hash(profile.get("slug", "city"))) % 10000) + 2026
    rng = np.random.default_rng(int(seed))

    fps = project.get("fps", 30)
    shots = project["shots"]
    total_frames = sum(s["frames"] for s in shots)
    dur = total_frames / fps
    m = Mix(dur, rng)

    # 音阶音高表（覆盖 root-12 ~ root+26 约 3 个八度）
    sc = SCALES.get(scale_name, SCALES["penta_major"])
    rmid = ROOTS.get(root, 62)
    notes = sorted({rmid - 12 + 12 * o + st for o in range(4) for st in sc if -12 <= 12 * o + st <= 24})
    nstep = len(sc)

    def nf(idx):
        idx = int(np.clip(idx, 0, len(notes) - 1))
        return 440.0 * 2 ** ((notes[idx] - 69) / 12.0)

    base = next(i for i, x in enumerate(notes) if x >= rmid + 12)  # 中音区起点
    beat = 60.0 / tempo
    t = 0.0
    nsec = len(shots)
    prev_idx = base + 2

    for i, sh in enumerate(shots):
        sl = sh["frames"] / fps
        e = _pick_section_energy(i, nsec, sh) * intensity
        e = float(np.clip(e, 0.25, 1.0))
        rdeg = [0, 3, 4 if nstep > 5 else 2, 2, 1][i % 5] % nstep
        tones = [base + rdeg, base + rdeg + 2, base + rdeg + 4]
        tones = [int(np.clip(x, 0, len(notes) - 1)) for x in tones]
        is_end = i == nsec - 1
        is_open = i == 0 and nsec > 2

        # --- 铺底 ---
        if "strings" in inst:
            for j, tn in enumerate(tones):
                m.add(sig_strings(nf(tn - nstep), sl + 0.7, rng), t, amp=0.13 + 0.07 * e, pan=[-0.45, 0.45, 0.1][j])
        if "choir" in inst:
            for j, tn in enumerate(tones[:2]):
                m.add(sig_choir(nf(tn - nstep), sl + 0.8, rng), t, amp=0.16 * e, pan=[-0.3, 0.3][j])
        if "ocean" in inst:
            m.add(sig_ocean(sl + 0.6, rng), t, amp=0.10 + (0.08 if is_open or is_end else 0.0), pan=-0.25)
        if "synth" in inst:
            # 电子风格：底部持续低音 + 八分脉冲
            m.add(sig_strings(nf(tones[0] - nstep), sl + 0.2, rng), t, amp=0.10 + 0.05 * e, pan=0.0)
            n8 = max(1, int(sl / (beat * 0.5)))
            for k in range(n8):
                if rng.random() < 0.45 + 0.45 * e:
                    tn = tones[k % len(tones)] + (nstep if k % 4 == 2 else 0)
                    m.add(sig_synth(nf(tn), 0.25, rng), t + k * beat * 0.5, amp=0.10 + 0.10 * e,
                          pan=0.35 * np.sin(k * 1.7))

        # --- 编钟 / 水晶铃 ---
        if "bell" in inst:
            hits = [(0.0, tones[0] + nstep, 0.26 + 0.10 * e, 0.0), (0.5 * sl, tones[2] + nstep, 0.18 + 0.06 * e, 0.25)]
            if is_end:
                hits += [(0.12, tones[1] + nstep, 0.2, -0.25), (0.26, tones[2] + nstep, 0.18, 0.2)]
            for off, tn, amp, pan in hits:
                if off < sl:
                    m.add(sig_bell(nf(tn), min(2.4, max(0.8, sl * 0.9)), rng), t + off, amp=amp, pan=pan)
        if "crystal" in inst:
            n_hit = max(2, int(sl / beat))
            for k in range(n_hit):
                if k % 2 == 0 or rng.random() < 0.4 + 0.3 * e:
                    tn = tones[k % 3] + (nstep if k % 3 == 2 else 0)
                    m.add(sig_crystal(nf(tn), 1.6, rng), t + k * beat, amp=0.10 + 0.10 * e,
                          pan=0.4 * np.sin(k * 2.1))

        # --- 拨弦/古筝 ---
        if "pluck" in inst:
            n8 = int(sl / (beat * 0.5))
            for k in range(n8):
                if k == 0 or rng.random() < 0.45 + 0.35 * e:
                    tn = tones[(k + 1) % 3] + (nstep if (k // 3) % 2 else 0)
                    m.add(sig_pluck(nf(tn + (nstep if k % 4 == 1 else 0)), 0.7, rng),
                          t + k * beat * 0.5, amp=0.13 + 0.08 * e, pan=0.3 if k % 2 else -0.3)

        # --- 鼓 ---
        if "drum" in inst:
            every = 2 if (e < 0.55 and not is_end) else 1
            k = 0
            while k * beat < sl - 1e-6:
                if k % every == 0:
                    m.add(sig_drum(0.5, rng, low=55 if e > 0.75 else 62), t + k * beat,
                          amp=(0.26 if k % 2 == 0 else 0.17) * (0.5 + e), pan=0.0)
                k += 1
            if e > 0.72 and sl > 0.8:
                for f in range(4):  # 段末滚奏
                    m.add(sig_drum(0.4, rng, low=70), t + sl - (4 - f) * beat * 0.25,
                          amp=0.10 + 0.04 * f, pan=(f - 1.5) * 0.15)

        if "woodblock" in inst:
            k = 0
            while k * beat < sl - 1e-6:
                if k % 2 == 1:
                    m.add(sig_wood(820, 0.09, rng), t + k * beat, amp=0.10 + 0.06 * e, pan=0.3)
                k += 1

        # --- 号角 ---
        if "horn" in inst and (is_open or is_end or i % 2 == 0):
            m.add(sig_horn(nf(tones[1] + nstep), min(sl * 0.9, 2.4), rng), t, amp=0.16 + 0.08 * e, pan=-0.15)

        # --- 主旋律（随机游走，确定性种子） ---
        if lead:
            step = beat if e < 0.62 else beat * 0.5
            nev = max(2, int(sl / step) - 1)
            lo, hi = base - 1, base + 2 * nstep
            idx = int(np.clip(prev_idx, lo, hi))
            for k in range(nev):
                mv = rng.choice([-2, -1, -1, 1, 1, 2, 0])
                idx = int(np.clip(idx + mv, lo, hi))
                d = step * (1.6 if step == beat else 1.4)
                f = nf(idx)
                if lead == "xun":
                    m.add(sig_xun(f, d, rng), t + k * step, amp=0.16 + 0.12 * e, pan=0.08)
                elif lead == "crystal":
                    m.add(sig_crystal(f, min(1.4, d + 0.4), rng), t + k * step, amp=0.12 + 0.10 * e, pan=0.1)
                elif lead == "synth":
                    m.add(sig_synth(f, 0.22, rng), t + k * step, amp=0.13 + 0.10 * e, pan=-0.1)
                elif lead == "horn":
                    m.add(sig_horn(f, min(1.6, d + 0.3), rng), t + k * step, amp=0.13 + 0.10 * e, pan=0.12)
                elif lead == "pluck":
                    m.add(sig_pluck(f, 0.7, rng), t + k * step, amp=0.14 + 0.08 * e, pan=0.05)
                elif lead == "strings":
                    m.add(sig_strings(f, min(1.8, d + 0.5), rng), t + k * step, amp=0.12 + 0.08 * e, pan=0.0)
                elif lead == "bell":
                    m.add(sig_bell(f, min(1.8, d + 0.6), rng), t + k * step, amp=0.14 + 0.08 * e, pan=0.0)
            prev_idx = idx
        t += sl

    # --- 混响、立体声展宽、淡入淡出、限幅归一 ---
    L, R = m.L.copy(), m.R.copy()
    revL, revR = np.zeros_like(L), np.zeros_like(R)
    for delay_s, g in [(0.09, 0.22), (0.17, 0.15), (0.29, 0.10)]:
        d = int(delay_s * SR)
        revL[d:] += (L[:-d] * 0.85 + R[:-d] * 0.15) * g
        revR[d:] += (R[:-d] * 0.85 + L[:-d] * 0.15) * g
    L += revL
    R += revR
    n = len(L)
    tt = np.arange(n) / SR
    fade = np.clip(tt / 0.5, 0, 1) * np.clip((dur - tt) / 1.4, 0, 1)
    L *= fade
    R *= fade
    st = np.stack([L, R], axis=1)
    st = np.tanh(st * 1.15)
    st = st / (np.max(np.abs(st)) + 1e-9) * 0.85
    pcm = (np.clip(st, -1, 1) * 32767).astype(np.int16)
    Path(out_wav).parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_wav), "w") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    info = {"style": style_name, "tempo_bpm": tempo, "root": root, "scale": scale_name,
            "instruments": inst, "lead": lead, "duration_s": round(dur, 3), "seed": int(seed),
            "peak": round(float(np.max(np.abs(st))), 3), "out": str(out_wav)}
    print(json.dumps(info, ensure_ascii=False))
    return info


def main():
    ap = argparse.ArgumentParser(description="圆弧城市 · 配乐生成")
    ap.add_argument("--profile", required=True)
    ap.add_argument("--project", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    profile = json.loads(Path(args.profile).read_text(encoding="utf8"))
    project = json.loads(Path(args.project).read_text(encoding="utf8"))
    compose(profile, project, args.out)


if __name__ == "__main__":
    main()
