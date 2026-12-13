PROMPT = """Tu nettoies des noms de fichiers audio pour les chercher dans une API musicale.

Pour chaque entrée, renvoie une requête de recherche : "artiste titre".
RÈGLES :
- Supprime uniquement le bruit : extension, bitrate (256k, 48k), numéros d'ID,
  "mp3", "official", "visualizer", "lyrics", "audio", "video", "HD",
  "slowed", "reverb", "sped up", "edit by ...", "demo", "remix de tiers".
- Remplace _ et - de séparation par des espaces.
- N'INVENTE RIEN : n'ajoute aucun mot absent du nom d'origine.
- Si tu ne peux pas identifier de titre, renvoie la chaîne nettoyée telle quelle.
- Réponds UNIQUEMENT par un tableau JSON [{"id": <int>, "query": "<str>"}], un objet par entrée.

EXEMPLES :
1: steve_lacy_dark_red_mp3_73439.mp3
2: X-REHAB__OFFICIAL_Visualizer__-_ICEDMANE(256k).mp3
3: TRILLIUM_-_S3RL___SLOWED___BEST_PART_LOOPED__(48k).mp3
Réponse :
[{"id":1,"query":"steve lacy dark red"},
 {"id":2,"query":"icedmane x-rehab"},
 {"id":3,"query":"s3rl trillium"}]

À TRAITER :
"""

import json
import os
import time

import requests


class QueryCleaner:

    def __init__(self, url, api_key, batch_size=12, retries=2, bypass_token=None):
        if not url or not api_key:
            raise ValueError("PROXY_URL ou PROXY_TOKEN manquant : vérifie ton .env")
        self.url = url
        self.api_key = api_key
        self.batch_size = batch_size
        self.retries = retries
        # Déploiement Vercel protégé : jeton "Protection Bypass for Automation"
        self.bypass_token = bypass_token or os.getenv("PROXY_BYPASS")

    def clean_batch(self, filenames):
        """filenames: liste de noms. Retourne {nom_fichier: requête}."""
        if not filenames:
            return {}

        lines = "\n".join(
            f"{i}: {name}" for i, name in enumerate(filenames, 1)
        )
        params = {"prompt": PROMPT + lines, "token": self.api_key}
        headers = (
            {"x-vercel-protection-bypass": self.bypass_token}
            if self.bypass_token else None
        )

        last_error = "erreur inconnue"
        for attempt in range(self.retries + 1):
            try:
                r = requests.get(self.url, params=params, headers=headers, timeout=60)
            except requests.Timeout:
                last_error = "délai dépassé (60s)"
            except requests.RequestException as e:
                # Ne jamais inclure l'URL : elle contient le token
                last_error = f"réseau : {type(e).__name__}"
            else:
                if r.status_code >= 400:
                    last_error = f"HTTP {r.status_code}"
                else:
                    try:
                        answer = r.json().get("answer", "")
                    except ValueError:
                        last_error = "réponse non JSON"
                    else:
                        items = self._parse_json_list(answer)
                        if not items:
                            last_error = "réponse sans tableau JSON"
                        else:
                            return {
                                filenames[it["id"] - 1]: str(it["query"]).strip()
                                for it in items
                                if isinstance(it, dict)
                                and isinstance(it.get("id"), int)
                                and 1 <= it["id"] <= len(filenames)
                                and str(it.get("query", "")).strip()
                            }
            if attempt < self.retries:
                time.sleep(1)

        raise RuntimeError(f"Appel IA échoué après {self.retries + 1} essais ({last_error}).")

    @staticmethod
    def _parse_json_list(text):
        start, end = text.find("["), text.rfind("]")
        if start == -1 or end == -1:
            return []
        try:
            items = json.loads(text[start:end + 1])
            return items if isinstance(items, list) else []
        except json.JSONDecodeError:
            return []
