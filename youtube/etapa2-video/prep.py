import json, re, subprocess, sys
FF = "/Library/Frameworks/Python.framework/Versions/3.14/lib/python3.14/site-packages/imageio_ffmpeg/binaries/ffmpeg-macos-aarch64-v7.1"
TEXTS = [
"Un día sin trabajar en tu comunidad parece gratis. Nadie lo nota. Nada duele. Pero tiene un precio, y lo pagas semanas después.",
"Hagamos la cuenta con un ejemplo. Si tu meta es hablar con veinte personas al día, un día en cero son veinte conversaciones que no existieron. Con proporciones de ejemplo, unos tres registros y un primer depósito que nunca llegaron. Tres días así al mes son sesenta conversaciones perdidas. Y la persona que no conociste tampoco te recomienda a nadie. No pierdes clientes. Pierdes a los clientes que nunca conociste.",
"Y casi nunca se rompe por pereza. Se rompe en momentos que se repiten: después de un buen mes, cuando sientes que puedes aflojar. Después de un día sin respuestas. O cuando llevas una semana ausente y te da vergüenza volver a escribir.",
"¿Cómo se trabaja con disciplina? Primero, fija un número del día que dependa solo de ti. No de clientes: de conversaciones. Por ejemplo, veinte personas nuevas y diez seguimientos. Y luego, divide tus días en el calendario. Un lunes, por ejemplo: a las nueve, prospección. A las diez, tu transmisión en vivo. A las once, seguimiento a los nuevos. A las doce, reunión de activación con los nuevos. A la una, publicidad. Cada día de la semana tiene su propio orden. Lo que no tiene hora, no se hace.",
"Segundo, decide hoy qué harás en tu peor día. Ese es tu día mínimo: cinco conversaciones. Un día flojo mantiene la cadena. Un día en cero la corta.",
"Tercero, cada noche, dos minutos: anota tus cinco números. Personas nuevas, seguimientos, registros, primeros depósitos y clientes activos. Y el viernes, mira el más flojo y cambia una sola cosa.",
"La disciplina no es motivación. Es no regalarle días a la nada. Esta noche escribe tu número del día, ponle hora en tu calendario y anota tus cinco números de hoy. Porque un cliente es suerte. Un número diario cumplido es una empresa, y es crecimiento.",
"Escribe en los comentarios cuál será tu número del día. Y si quieres armar tu plan conmigo, agenda una reunión: el link está en mi perfil.",
]
LEAD, GAP, OUTRO = 0.4, 0.55, 3.0

def probe(f):
    out = subprocess.run([FF, "-hide_banner", "-i", f, "-af", "silencedetect=noise=-38dB:d=0.18", "-f", "null", "-"], capture_output=True, text=True).stderr
    dur = float(re.search(r"Duration: (\d+):(\d+):([\d.]+)", out).group(3)) + 60*int(re.search(r"Duration: (\d+):(\d+)", out).group(2))
    st = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", out)]
    en = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", out)]
    sil = []
    for a, b in zip(st, en):
        if sil and a - sil[-1][1] < 0.05: sil[-1][1] = b
        else: sil.append([a, b])
    lead = 0.03
    # leading/trailing silence estimate via -45dB
    out2 = subprocess.run([FF, "-hide_banner", "-i", f, "-af", "silencedetect=noise=-45dB:d=0.05", "-f", "null", "-"], capture_output=True, text=True).stderr
    st2 = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", out2)]
    en2 = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", out2)]
    speech_start = en2[0] if st2 and st2[0] < 0.05 and en2 else lead
    speech_end = st2[-1] if st2 and (len(en2) < len(st2)) else dur - 0.05
    sil = [s for s in sil if s[0] > speech_start + 0.2 and s[1] < speech_end - 0.2]
    return dur, sil, speech_start, speech_end

def align(text, dur, sil, s0, s1):
    words = text.split()
    L = [len(w) + 1 for w in words]
    tot = sum(L); cum = [0]
    for l in L: cum.append(cum[-1] + l)
    cands = [i for i in range(1, len(words)) if re.search(r"[.,:?;]$", words[i-1])]
    speech = s1 - s0 - sum(b - a for a, b in sil)
    bounds = []; last = 0; acc = 0; prev = s0
    for a, b in sil:
        acc += a - prev; prev = b
        frac = acc / speech
        opts = [c for c in cands if c > last]
        if not opts: break
        c = min(opts, key=lambda c: abs(cum[c] / tot - frac))
        bounds.append((c, a, b)); last = c
    segs = []; wi = 0; t = s0
    for c, a, b in bounds:
        segs.append((wi, c, t, a)); wi = c; t = b
    segs.append((wi, len(words), t, s1))
    out = []
    for i0, i1, ta, tb in segs:
        ln = sum(L[i0:i1]); x = ta
        for i in range(i0, i1):
            d = (tb - ta) * L[i] / ln
            out.append({"w": words[i], "t0": round(x, 3), "t1": round(x + d, 3)}); x += d
    return out

def chunks(words):
    res = []; cur = []
    for k, w in enumerate(words):
        cur.append(w)
        nxt = words[k+1]["w"] if k + 1 < len(words) else ""
        if len(cur) >= 4 and re.search(r"[.?]$", nxt) and not re.search(r"[.,:?;]$", w["w"]): continue
        if len(cur) >= 4 or re.search(r"[.,:?;]$", w["w"]) and len(cur) >= 2 or re.search(r"[.?:]$", w["w"]):
            res.append(cur); cur = []
    if cur: res.append(cur)
    return [{"text": " ".join(x["w"] for x in c), "t0": c[0]["t0"], "t1": c[-1]["t1"]} for c in res]

secs = []; t = LEAD; parts = []
for i, txt in enumerate(TEXTS, 1):
    f = f"s{i}.mp3"
    dur, sil, s0, s1 = probe(f)
    w = align(txt, dur, sil, s0, s1)
    for x in w: x["t0"] = round(x["t0"] + t, 3); x["t1"] = round(x["t1"] + t, 3)
    secs.append({"start": round(t, 3), "dur": round(dur, 3), "end": round(t + dur, 3), "words": w, "chunks": chunks(w)})
    parts.append((f, t))
    t += dur + GAP + (1.2 if i == 7 else 0)
total = round(t - GAP + OUTRO, 3)
json.dump({"total": total, "secs": secs}, open("timeline.json", "w"), ensure_ascii=False)
open("timeline.js", "w").write("window.TL=" + json.dumps({"total": total, "secs": secs}, ensure_ascii=False) + ";")
# audio mix
inputs = []; filt = []
for k, (f, off) in enumerate(parts):
    inputs += ["-i", f]
    ms = int(off * 1000)
    filt.append(f"[{k}:a]aresample=48000,adelay={ms}|{ms}[a{k}]")
filt.append("".join(f"[a{k}]" for k in range(len(parts))) + f"amix=inputs={len(parts)}:normalize=0,apad,atrim=0:{total},loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[out]")
subprocess.run([FF, "-y", "-hide_banner", "-loglevel", "error", *inputs, "-filter_complex", ";".join(filt), "-map", "[out]", "-ac", "2", "voice.wav"], check=True)
print("total", total)
for i, s in enumerate(secs, 1): print(i, s["start"], s["end"], len(s["chunks"]))
