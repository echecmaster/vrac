"""Montage du rush « test monteur » : chaque consigne s'exécute au moment où elle est prononcée.
usage : tibo.py master.mov masque.mkv projet.json"""
import json, sys, os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")); import monteur as M
mst, msk, out = sys.argv[1:4]
MOTS = """Salut 0.02|les .4|monteurs, .56|j'espère .96|que 1.2|vous 1.28|allez 1.36|bien, 1.52|on 1.7|va 1.78|faire 1.86|un 2.0|petit 2.08|test 2.26|ensemble. 2.5
Donc 3.3|c'est 3.42|parti, 3.6|on 3.84|va 4.0|tester 4.24|vos 4.48|capacités. 4.72|Donc 5.74|là, 5.88|je 6.0|fais 6.16|exprès 6.4|de 7.84|laisser 7.94|des 8.16|blancs 8.32|pour 8.8|que 8.96|vous 9.04|fassiez 9.2|des 9.62|cuts. 9.8
Donc 10.16|voilà, 10.32|je 10.56|veux 10.64|un 10.88|montage 11.12|dynamique 11.68|de 12.8|cette 12.96|vidéo. 13.28|Voilà, 16.72|je 17.2|vous 17.3|laisse 17.44|l'animer 17.68|comme 18.32|vous 18.48|voulez, 18.72|avec 19.72|des 19.92|effets, 20.24|des 21.52|green 21.84|screens. 22.24
Là, 24.33|par 24.65|exemple, 24.81|je 25.13|vais 25.29|faire 25.45|afficher 25.61|une 26.01|image 26.09|là, 26.41|faites 27.6|afficher 27.78|l'image 28.25|qui 28.57|est 28.65|juste 28.81|ici. 29.05
Mettez 35.21|une 35.61|petite 35.69|musique 35.93|de 36.17|fond, 36.25|mettez 36.57|une 36.89|petite 36.97|colorimétrie, 37.13|ça 38.3|fait 38.49|pas 38.65|de 38.81|mal. 38.95
Je 41.46|fais 41.56|exprès 41.78|de 42.1|faire 42.18|durer 42.34|un 42.58|petit 42.66|peu 42.74|la 42.9|vidéo 42.98|pour 43.22|que 43.32|vous 43.38|ayez 43.54|de 43.94|la 44.02|matière. 44.18
Je 47.5|vais 47.72|vous 48.04|demander 48.28|de 52.34|faire 52.98|une 53.14|vidéo 53.3|où 53.54|je 53.7|réagis 53.86|à 54.26|moi-même. 54.34|Donc 54.74|là, 55.06|je 55.68|suis 55.9|là, 56.06|et 56.76|là, 56.86|vous 56.98|me 57.1|mettez 57.18|ici 57.58|dans 58.1|un 58.4|angle, 58.56|et 59.34|du 59.42|coup, 59.55|cette 59.92|personne-là, 60.08|qui 60.64|est 60.8|moi, 60.96|je 61.36|regarde 61.6|moi. 62.0
Donc 67.38|là, 67.62|hop, 67.86|mettez 68.34|un 68.74|petit 68.82|effet 69.06|si 69.38|vous 69.54|voulez. 69.66|Voilà, 71.0|super, 71.78|on 72.5|fait 72.58|apparaître 72.68|quelque 73.14|chose 73.36|ici. 73.54
Mettez 77.88|un 78.36|peu 78.44|de 78.6|texte 78.76|là, 79.08|mettez 80.38|du 80.7|texte 80.78|ici 81.02|au 81.42|moment 81.56|où 81.72|je 81.82|parle. 81.98
Je 82.86|m'appelle 83.0|Tibo 83.4|InShape, 83.8|j'ai 84.62|31 84.82|ans, 85.1|je 85.62|fais 85.78|des 86.02|vidéos, 86.1|et 86.9|ça 87.14|se 87.3|passe 87.44|bien. 87.66
Ok, 88.58|c'est 88.82|nickel. 89.1|Donc 90.0|on 90.24|a 90.32|dit 90.48|musique, 90.72|colo, 91.36|des 92.16|effets, 92.4|du 93.28|texte. 93.6
Pour 94.64|le 94.8|test, 94.88|pour 95.68|un 95.84|premier 96.0|jet, 96.32|ça 96.6|devrait 96.72|être 96.94|bon. 97.1|Bon 97.68|courage ! 97.84"""
W = [x.rsplit(" ", 1) for l in MOTS.split("\n") for x in l.split("|")]; W = [dict(w=a, s=float(b)) for a, b in W]
for a, b in zip(W, W[1:] + [dict(s=1e9)]): a["e"] = min(b["s"], a["s"] + .5)
F = [.42, .36]; C = []
def c(a, b, **k): C.append({"in": a, "out": b, "focus": k.pop("focus", F), **k})
c(0, 2.86, grade="brut", zoom=[1, 1.03])
c(3.3, 4.2, trans="flash", zoom=[1.05, 1.12]); c(4.2, 5.28, zoom=[1, 1.06])
c(5.7, 7.35, trans="glitch", zoom=[1.1, 1.1]); c(7.82, 9.15, trans="glitch", zoom=[1.25, 1.28]); c(9.15, 9.62, zoom=[1.02, 1.04]); c(9.62, 9.78, zoom=[1.3, 1.3]); c(9.78, 9.9, zoom=[1.6, 1.6]); c(9.9, 10.04, zoom=[1.05, 1.05])
c(10.12, 11.62, trans="whip", zoom=[1.05, 1.14]); c(11.62, 12.45, trans="spin", zoom=[1.2, 1.35], fx=["punch"]); c(12.78, 13.78, trans="zoom", zoom=[1.02, 1.08])
c(16.7, 19.25, trans="whip", zoom=[1.12, 1.2]); c(19.68, 20.9, trans="glitch", zoom=[1, 1.08]); c(21.45, 22.95, zoom=[1, 1.05], grade="punch"); c(24.28, 25.08, trans="zoom", zoom=[1.05, 1.12], grade="punch")
c(25.08, 27.0, trans="whip", zoom=[1, 1]); c(27.56, 29.72, zoom=[1, 1.0])
c(35.1, 36.52, trans="noir", zoom=[1.02, 1.1]); c(36.52, 37.98, zoom=[1.1, 1.12], grade="brut"); c(38.2, 39.2, trans="whip", zoom=[1, 1.05])
c(41.4, 43.9, trans="whip", zoom=[1.1, 1.2]); c(43.9, 45.0, zoom=[1, 1.04])
c(47.45, 49.0, trans="zoom", zoom=[1.05, 1.15]); c(52.3, 55.2, zoom=[1, 1.08]); c(55.62, 56.45, zoom=[1.18, 1.2]); c(56.7, 58.95, zoom=[1, 1]); c(59.3, 62.95, zoom=[1, 1])
c(67.32, 69.88, trans="glitch", zoom=[1, 1.08], focus=[.62, .45]); c(69.88, 70.25, speed=.55, zoom=[1.08, 1.05], focus=[.65, .45], mute=False)
c(71.0, 71.38, trans="whip", zoom=[1.2, 1.22]); c(71.72, 72.06, zoom=[1.35, 1.38]); c(72.45, 74.05, zoom=[1, 1])
c(77.82, 79.42, trans="whip", zoom=[1.02, 1.08]); c(80.34, 82.24, zoom=[1, 1.05])
c(82.8, 84.4, trans="zoom", zoom=[1, 1.06]); c(84.4, 85.52, freeze=84.36, trans="flash", grade="punch", nocap=True); c(84.6, 85.42, trans="flash", zoom=[1.1, 1.14]); c(85.6, 88.02, zoom=[1, 1.06])
c(88.52, 89.7, trans="whip", zoom=[1.2, 1.3]); c(89.95, 94.55, zoom=[1, 1], focus=[.5, .4])
c(94.6, 97.24, trans="whip", zoom=[1.05, 1.14]); c(97.62, 99.75, trans="flash", zoom=[1, 1.04])
p = dict(source=os.path.abspath(mst), mask=os.path.abspath(msk), fps=25, accent="#FFD21F", words=W, clips=C, fin="none", progress=True, capsize=78, capy=.87, voix="highpass=f=75,afftdn=nr=8:nf=-38,acompressor=threshold=-20dB:ratio=3:attack=6:release=120:makeup=1.6,treble=g=2:f=5000")
ecrire = lambda: json.dump(p, open(out, "w"), ensure_ascii=False, indent=1)
ecrire(); P = M.Projet(out)
def T(x): r = P.out_t(x); assert r is not None, x; return round(r, 3)
def clip(x): return next(i for i, q in enumerate(P.cl) if q["in"] <= x < q["out"] and "freeze" not in q)
def scene(nom, a, b=None, **k):
    """Scène de a à b (temps du rush), répartie sur tous les clips traversés."""
    t0 = T(a); i = clip(a); j = clip(b - .001) if b else i; o = dict(scene=nom, t=t0, fin=T(b - .001) + .04 if b else P.cl[i]["t"] + P.cl[i]["d"], **k)
    for q in range(i, j + 1): C[q].setdefault("scenes", []).append(o)
scene("texte", 4.72, text="CAPACITÉS", size=300, y=.34)
scene("texte", 11.68, text="DYNAMIQUE", size=190, y=.30, x=.43, color="#F2B40C")
scene("contour", 20.24); scene("decor", 21.5, 22.2, mode="vert"); scene("decor", 22.2, mode="synth"); scene("decor", 24.3, mode="espace")
scene("cible", 26.35, 29.0); scene("image", 29.0, src=98.9)
scene("clones", 44.1)
scene("reaction", 57.5, 61.95, src=31.6); scene("droste", 61.95, d=1.0)
scene("texte", 54.34, text="MOI-MÊME", size=290, y=.33); scene("energie", 68.12, 70.249, clap=T(69.9) - T(68.12)); scene("haltere", 73.1)
scene("texte", 78.76, text="TEXTE", size=460, y=.33); scene("texte", 80.78, 81.4, text="TEXTE", size=460, y=.33, color="#F2B40C"); scene("texte", 81.4, text="JE PARLE", size=350, y=.33)
i = clip(84.39) + 1; tf = P.cl[i]["t"]; C[i]["scenes"] = [dict(scene="heros", t=tf, text="TIBO INSHAPE", size=265)]
i = clip(37.2); C[i]["volets"] = [[T(37.1), "froid"], [T(37.38), "nb"], [T(37.66), "cine"]]
drop = T(3.6); mus = T(36.0); nrj = T(69.9)
p["hits"] = [drop, T(11.68), T(29.05), mus, nrj, tf]
hab = p["habillages"] = [dict(hab="viseur", t=0, dur=2.86), dict(hab="onde", t=T(6.0), dur=T(8.55) - T(6.0), cut=T(7.82) - T(6.0) - .12), dict(hab="egaliseur", t=mus, dur=T(37.05) - mus), dict(hab="liste", t=T(90.72), dur=T(94.5) - T(90.72), items=[[T(x) - T(90.72), n] for x, n in ((90.72, "MUSIQUE"), (91.36, "COLO"), (92.4, "EFFETS"), (93.6, "TEXTE"))]), dict(hab="crt", t=P.dur - .52, dur=.53)]
def coche(txt, quand, **k): hab.append(dict(hab="coche", t=T(quand), dur=1.15, text=txt, y=.93 if k.get("bas") else .09, x=k.get("x", .82)))
coche("CUTS", 9.8); coche("DYNAMIQUE", 12.8); coche("EFFETS", 20.4); coche("FOND VERT", 22.3, x=.2); coche("MUSIQUE", 36.1); coche("COLORIMÉTRIE", 37.7); coche("RÉACTION", 58.1)
p["titles"] = [dict(t=T(84.82), dur=1.6, style="lower", text="Tibo InShape", sub="31 ans · Vidéaste", y=.70), dict(t=T(84.82), dur=1.7, style="count", **{"from": 0, "to": 31}, fmt="%d ANS", x=.85, y=.32, size=125)]
p["sanslegende"] = [[0, .0], [T(6.0), T(8.55)], [T(54.34), T(54.74)], [T(4.72), T(5.27)], [T(11.68), T(12.44)], [T(78.76), T(79.4)], [T(80.78), T(82.23)], [T(84.82), T(85.41)], [T(90.0), T(94.5)]]
S = p["sfx"] = []
def sfx(n, t, g=.35, **k): S.append(dict(name=n, t=round(t, 3), gain=g, **k))
sfx("riser", drop, .3, endsat=True, d=1.2); sfx("riser", mus, .22, endsat=True, d=.7); sfx("riser", nrj, .5, endsat=True, d=1.7); sfx("riser", tf, .2, endsat=True, d=.8)
for x in (9.62, 9.78, 9.9): sfx("click", T(x), .6)
for h in hab:
    if h["hab"] == "coche": sfx("ding", h["t"], .16)
for x in (90.72, 91.36, 92.4, 93.6): sfx("pop", T(x), .5); sfx("ding", T(x), .14)
for x in (26.35, 44.1, 44.22, 57.5, 73.1, 84.82): sfx("pop", T(x), .55)
for x in (37.1, 37.38, 37.66, 21.5, 61.95): sfx("whoosh", T(x), .25)
sfx("glitch", T(22.2), .25); sfx("glitch", T(20.24), .2); sfx("impact", T(4.72), .3); sfx("impact", T(78.76), .3); sfx("impact", T(80.78), .3); sfx("impact", T(81.4), .3); sfx("ding", T(73.3), .3); sfx("glitch", P.dur - .5, .3); sfx("click", .02, .5)
# la musique se coupe avant « mettez une petite musique » puis repart pile sur le mot
p["sfxgain"] = .5
p["music"] = dict(bpm=128, gain=.5, duck=.26, root=45, sections=[[0, -1], [drop, 3], [T(5.7), 1], [T(7.82), 2], [T(11.68), 3], [T(16.7), 1], [T(20.24), 3], [T(25.08), 2], [T(35.1), -1], [mus, 3], [T(41.4), 1], [T(44.1), 3], [T(47.45), 1], [T(57.5), 2], [T(67.32), 0], [nrj, 3], [T(77.82), 2], [T(82.8), 1], [tf, 3], [T(89.95), 2], [T(94.6), 1], [T(97.62), 0]])
ecrire(); print(f"{P.dur:.1f}s, {len(C)} clips, temps clés :", {k: T(v) for k, v in dict(image=29.3, vert=21.8, synth=22.6, espace=24.7, clones=44.6, pip=58.6, droste=62.4, boule=69, clap=69.95, haltere=73.7, colo=37.5, eq=36.3, onde=7.0, texte=81.1, parle=81.7, cap=5.0, dyn=12, liste=93.8, aura=20.6, colo2=37.8).items()}, "heros", tf + .6)
