import re

import aiohttp

ARTWORK_RE = re.compile(r'/\d+x\d+bb\.(\w+)$')


class AsyncMusicClient:
    def __init__(self):
        self.base_url = "https://itunes.apple.com/search"

    async def fetch_metadata(self, session, query, limit=5):
        """Cherche une chanson de manière asynchrone."""
        params = {
            "term": query,
            "media": "music",
            "entity": "song",
            "limit": str(limit),
        }

        try:
            async with session.get(self.base_url, params=params, timeout=15) as response:
                response.raise_for_status()
                data = await response.json()

                results = []
                for track in data.get("results", []):
                    artwork_url = track.get("artworkUrl100") or ""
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
        except Exception:
            # On ignore silencieusement les erreurs réseaux individuelles
            return []

    async def download_artwork(self, session, url):
        """Télécharge la pochette de manière asynchrone."""
        if not url:
            return None
        try:
            async with session.get(url, timeout=15) as response:
                response.raise_for_status()
                return await response.read()
        except Exception:
            return None
