---
name: speech-edit
description: Monte une vidéo parlée (discours, face caméra, interview) en Reel vertical style « affiche imprimée » — orateur détouré en noir et blanc sur un cercle de couleur, une image par idée, mots affichés au rythme de la voix avec un mot clé en grand. À utiliser quand l'utilisateur donne un clip où quelqu'un parle et veut ce style, ou parle de « speech edit », « style Hop », « style affiche ». Pour le style clipping TikTok (titre blanc, emoji, sous-titres multicolores), utiliser montage-clip-tiktok.
---

# Speech edit

Méthode tirée du guide gratuit https://hopstudio.app/free/claude-speech-edit/ (Hop), moteur écrit pour ce dépôt.
Répondre en français, tutoiement.

## Mise en route
```
.claude/skills/speech-edit/setup.sh          # une fois par machine, ~660 Mo
PY=~/.speech-edit/venv/bin/python ; SE=.claude/skills/speech-edit/speech_edit.py
```
Travailler dans un dossier par vidéo. Ne jamais modifier le clip d'origine ni committer les vidéos sans demande.

## Étapes
1. **Transcrire** : `$PY $SE transcribe clip.mp4 words.json [--start S --end E]`. Viser environ 20 s avec une seule idée forte et des mots imagés. Corriger l'orthographe dans `words.json` sans changer ce qui est dit. **Vérifier la langue** : sur un clip français de plus de 10 s, le modèle peut sortir une traduction anglaise. Dans ce cas, retranscrire par morceaux de 3 à 7 s coupés sur les pauses, et ne garder que les morceaux en français. Pour retirer un blanc, couper d'abord le clip avec ffmpeg et décaler les temps.
2. **Plan, puis attendre le OK** : tableau avec, par idée (1 à 3 s), les mots, LE mot clé, l'image (une chose réelle photographiable, pas un symbole), MOVE (le mot est une action) ou HOLD (moment lourd), et où l'on voit l'orateur. Le visage : au moins 25 % du temps, et toujours sur la phrase la plus personnelle. Même plan de l'orateur au début et à la fin pour la boucle. Un mot répété garde la même image.
3. **Images** : pour chacune, un prompt numéroté avec nom de fichier. Même lumière, même grain, noir et blanc avec un petit détail de la couleur d'accent, 9:16, tiers haut vide, un seul objet central, sans visage, texte ni logo. Proposer d'abord les photos de l'utilisateur. Avant d'utiliser un générateur payant connecté, annoncer le coût et demander.
4. **5 premières secondes** : écrire `plan.json`, `check`, puis `render plan.json --to 5`. Montrer 6 images et attendre le OK.
5. **Rendu complet** : `render plan.json` (environ 7 s de calcul par seconde de vidéo sur 4 cœurs ; en arrière-plan au-delà de 15 s).
6. **Contrôle** : `sheet final.mp4 planche.png --every 0.5` et regarder toutes les images : mots lisibles, rien sur un visage, rien de coupé, pas d'image noire, pas deux visuels identiques à la suite. Corriger, relancer.
7. **Sons** (`sfx`) : discrets, seulement quand quelque chose se passe à l'écran. La voix reste devant. Demander à l'utilisateur d'écouter au casque : le son ne peut pas être jugé à l'oreille ici.
8. **Livrer** avec SendUserFile, en disant ce qui est le moins réussi. En option : `compare clip.mp4 final.mp4 avant_apres.mp4 --title "…" [--start S]` (S = début du passage gardé).

## plan.json
```json
{"input": "clip.mp4", "words": "words.json", "output": "final.mp4", "accent": "#C9182F",
 "header": ["Nom", "Sujet"], "credit": "Source de la vidéo",
 "beats": [
  {"words": [0, 7], "key": "pays", "bg": "paper", "speaker": "poster", "motion": "HOLD"},
  {"words": [8, 11], "key": "perdu", "bg": "black", "image": "02_salle.png", "effect": "dim"}],
 "sfx": [{"file": "clac.wav", "at": 1.84, "gain": 0.2}]}
```
- `words` : indices inclus dans `words.json`, sans trou. `key` : un mot de l'idée (dernière occurrence).
- `bg` : `paper`, `black`, `accent`. Alterner.
- `speaker` : `poster` (cercle derrière), `circle` (médaillon), `full` (grand, texte en bas).
- `image` : apparaît exactement sur le mot clé ; `"reveal": "start"` la montre dès le début de l'idée. À utiliser si le mot clé arrive tard, sinon l'écran reste vide.
- `speaker` aussi : `low` (gros plan en bas, texte au-dessus : idéal si le visage remplit le cadre), `cover` (plein cadre sans détourage, texte en bas). Le cadrage est recalculé à chaque changement de caméra ; faire commencer une idée sur la coupe.
- `sequence` : dossier d'images `0000.jpg`… à 30 i/s, pour une animation. Sans générateur d'images, faire des scènes 3D en three.js : voir `exemples/pyramides/` (`npm pack three@0.170.0`, puis `node render.js <dossier three> jobs.json [--still]`, environ 0,25 s par image).
- `effect` : `slice` (coupé en deux), `dim` (lumières qui s'éteignent), `strike` (mot barré).
- `custom` : fichier Python avec `draw(img, c) -> img` pour une animation sur mesure (objets qui tombent, balle qui rate…). `c` = `t`, `key` (secondes depuis le mot clé, négatif avant), `duration`, `accent`, `w`, `h`.
- Réglages : `text_y` (0-1), `align` (`center`/`left`), `small`, `big`.

## Limites
- Un seul orateur, bien visible. Une autre personne dans le cadre serait détourée avec lui.
- Pas de caméra qui voyage entre les pages comme dans le Reel de référence : coupes franches.
- Ne pas changer, ajouter ni réordonner les paroles. Ne pas inventer de chiffre, logo ou citation. Pour la vidéo d'une autre personne : vérifier le droit de l'utiliser, citer la source, ne pas laisser croire qu'elle recommande quelque chose.
