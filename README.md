# vrac

## monteur
Logiciel de montage piloté par JSON (Python, OpenCV, FFmpeg).

    python monteur/analyse.py rush.mp4 travail/ <modèle parakeet-tdt-0.6b-v3>   # plans, silences, visages, transcription
    python monteur/derush.py travail/ projet.json                               # premier montage
    python monteur/monteur.py image projet.json 12.5 apercu.png                 # une image
    python monteur/monteur.py rendu projet.json final.mp4                       # rendu complet

Exemple complet avec détourage et effets sur mesure : `monteur/projets/tibo.py` (masque créé par `monteur/detourage.py`).

Dépendances : `onnxruntime numpy "opencv-python-headless<5" scipy pillow soundfile sherpa-onnx`, FFmpeg, police Inter Display.
Musique et bruitages sont synthétisés par `son.py`.
