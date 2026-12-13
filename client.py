import re
import requests

ARTWORK_RE = re.compile(r'/\d+x\d+bb\.(\w+)$')


class MusicClient:
    def __init__(self):
        self.base_url = "https://itunes.apple.com/search"

    def fetch_metadata(self, query, limit=5):
        """Cherche une chanson et retourne une liste de résultats."""
        params = {
            "term": query,
            "media": "music",
            "entity": "song",
            "limit": limit,
        }

        try:
            response = requests.get(self.base_url, params=params, timeout=10)
            response.raise_for_status()
            data = response.json()

            results = []
            for track in data.get("results", []):
                artwork_url = track.get("artworkUrl100") or ""
                # Passe la pochette en 600x600 en gardant le bon format d'image
                artwork_url = ARTWORK_RE.sub(r'/600x600bb.\1', artwork_url)
                year = str(track.get("releaseDate") or "")[:4]
                results.append({
                    "title": track.get("trackName") or "Inconnu",
                    "artist": track.get("artistName") or "Inconnu",
                    "album": track.get("collectionName") or "Inconnu",
                    "year": year if year.isdigit() else "",
                    "genre": track.get("primaryGenreName", ""),
                    "artwork_url": artwork_url,
                    "duration_ms": track.get("trackTimeMillis") or 0,
                })
            return results
        except (requests.RequestException, ValueError) as e:
            print(f"Erreur API : {e}")
            return []

    def download_artwork(self, url):
        """Télécharge l'image depuis l'URL et retourne les bytes bruts."""
        if not url:
            return None
        try:
            response = requests.get(url, timeout=10)
            response.raise_for_status()
            return response.content
        except requests.RequestException as e:
            print(f"Erreur téléchargement pochette : {e}")
            return None
