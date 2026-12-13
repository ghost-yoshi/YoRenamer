# YoRenamer

Renomme et tague des fichiers MP3 à partir des métadonnées de l'API iTunes.
Le nom de fichier est nettoyé par une IA (proxy Gemini) puis comparé à la durée
locale pour éviter les mauvais titres.

## Installation

```bash
python -m venv .venv
.venv/bin/pip install -r requirements.txt
```

## Configuration

Crée un fichier `.env` à la racine (il n'est pas versionné) :

```
PROXY_URL=https://...
PROXY_TOKEN=...
```

Sans ces variables, le script démarre quand même avec un nettoyage regex.

Si le proxy est un déploiement Vercel protégé par SSO, ajoute
`PROXY_BYPASS=<secret>` (Protection Bypass for Automation côté Vercel).
Le script l'envoie dans l'en-tête `x-vercel-protection-bypass`.

## Utilisation

```bash
.venv/bin/python main.py /chemin/du/dossier [--dry-run] [--no-ai] [--workers 3]
```

- `--dry-run` : affiche les changements sans écrire ni supprimer de doublons.
- `--no-ai` : désactive l'IA et garde le nettoyage regex.
- `--workers` : nombre de fichiers traités en parallèle.

Les doublons binaires exacts sont supprimés (hors `--dry-run`).
Les noms de conflit reçoivent un suffixe ` (2)`, ` (3)`...

## V2

`V2/` est une version asynchrone expérimentale (`aiohttp`). Elle n'a pas le
nettoyage IA ni le mode `--dry-run`.
