#!/usr/bin/env python3
"""Derush automatique : analyse.json -> projet.json (premier montage, à affiner à la main).
usage : derush.py dossier_de_travail projet.json"""
import json, os, re, sys
HESIT = {"euh", "heu", "hum", "hmm", "bah", "ben"}
nu = lambda w: re.sub(r"[^\wàâäéèêëîïôöùûüç]", "", w.lower())

def phrases(ws, trou=.45):
    g = []
    for w in ws:
        if not g or w["s"] - g[-1][-1]["e"] > trou or g[-1][-1]["w"][-1] in ".?!": g.append([])
        g[-1].append(w)
    return g

def reprises(g):
    """Phrase recommencée juste après (3 premiers mots identiques) : on garde la dernière prise."""
    d = lambda p: [nu(w["w"]) for w in p[:3]]
    return [p for i, p in enumerate(g) if not any(len(p) >= 3 and d(p) == d(q) and q[0]["s"] - p[-1]["e"] < 8 for q in g[i + 1:i + 3])]

def derush(a, avant=.08, apres=.14):
    ws = [w for w in a["words"] if nu(w["w"]) not in HESIT]; seg = []
    for p in reprises(phrases(ws)):
        s, e = max(0, p[0]["s"] - avant), min(a["duration"], p[-1]["e"] + apres)
        if seg and s - seg[-1][1] < .12: seg[-1][1] = e
        else: seg.append([s, e])
    return seg, ws

if __name__ == "__main__":
    wd, out = sys.argv[1:3]; a = json.load(open(os.path.join(wd, "analyse.json"))); seg, ws = derush(a); cl = []
    for i, (s, e) in enumerate(seg):
        f = [x["face"] for x in a["samples"] if s <= x["t"] < e and x["face"]]
        c = {"in": round(s, 3), "out": round(e, 3), "zoom": [1, 1.05] if i % 2 == 0 else [1.12, 1.17]}
        if f: c["focus"] = [round(sorted(v)[len(v) // 2], 3) for v in list(zip(*f))[:2]]
        cl.append(c)
    json.dump(dict(source=os.path.abspath(os.path.join(wd, "master.mov")), clips=cl, words=ws, titles=[], hits=[], sfx=[]), open(out, "w"), ensure_ascii=False, indent=1)
    print(f"{a['duration']:.1f}s -> {sum(e - s for s, e in seg):.1f}s, {len(cl)} clips")
