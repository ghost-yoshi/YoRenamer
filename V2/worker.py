import os
import re
from mutagen.mp3 import MP3
from mutagen.id3 import ID3, APIC, TIT2, TPE1, TALB, TCON, TDRC, error


class AudioWorker:
    @staticmethod
    def clean_query_from_filename(filename):
        """Nettoie le nom de fichier pour la recherche API."""
        name, _ = os.path.splitext(filename)
        # Retire les blocs entre crochets/parenthèses (bitrate, "official video"...)
        name = re.sub(r'\[[^\]]*\]|\([^)]*\)', ' ', name)
        # Sépare les mots avant de supprimer les mots parasites
        name = re.sub(r'[_\-.]+', ' ', name)
        name = re.sub(
            r'\b(official|video|lyrics|audio|hd|hq|visualizer|slowed|reverb|sped\s*up)\b',
            ' ', name, flags=re.IGNORECASE,
        )
        name = re.sub(r'\b\d{2,4}\s*k\b', ' ', name, flags=re.IGNORECASE)
        return re.sub(r'\s+', ' ', name).strip()

    @staticmethod
    def sanitize_filename(name):
        """Retire les caractères interdits et normalise les espaces."""
        name = re.sub(r'[\\/*?:"<>|\x00-\x1f]', "", name)
        name = re.sub(r'\s+', ' ', name).strip(' .')
        return name or "Inconnu"

    @staticmethod
    def _guess_image_mime(data):
        if data.startswith(b'\x89PNG\r\n\x1a\n'):
            return 'image/png'
        if data.startswith(b'GIF87a') or data.startswith(b'GIF89a'):
            return 'image/gif'
        return 'image/jpeg'

    @staticmethod
    def _unique_path(directory, filename, current):
        """Ajoute un suffixe (2), (3)... si le nom cible est déjà pris."""
        base, ext = os.path.splitext(filename)
        candidate = filename
        index = 2
        while True:
            path = os.path.join(directory, candidate)
            if path == current or not os.path.exists(path):
                return path
            candidate = f"{base} ({index}){ext}"
            index += 1

    def get_local_duration_ms(self, filepath):
        """Lit la durée du fichier MP3 local en millisecondes pour la comparaison."""
        try:
            audio = MP3(filepath)
            return int(audio.info.length * 1000)
        except Exception:
            return 0

    def process_file(self, filepath, metadata, artwork_bytes=None):
        """Injecte les tags ID3 et renomme le fichier physiquement."""
        try:
            # 1. Gestion stricte des tags ID3
            try:
                audio = ID3(filepath)
            except error:
                audio = ID3()

            # setall remplace le tag existant : relancer le script ne duplique rien
            audio.setall('TIT2', [TIT2(encoding=3, text=metadata['title'])])
            audio.setall('TPE1', [TPE1(encoding=3, text=metadata['artist'])])
            audio.setall('TALB', [TALB(encoding=3, text=metadata['album'])])

            if metadata.get('genre'):
                audio.setall('TCON', [TCON(encoding=3, text=metadata['genre'])])
            if metadata.get('year'):
                audio.setall('TDRC', [TDRC(encoding=3, text=metadata['year'])])

            # 2. Ajout de la pochette si les bytes ont été fournis par le Main
            if artwork_bytes:
                audio.setall('APIC', [
                    APIC(
                        encoding=3,
                        mime=self._guess_image_mime(artwork_bytes),
                        type=3,
                        desc='Cover',
                        data=artwork_bytes,
                    )
                ])

            audio.save(filepath, v2_version=3)

            # 3. Renommage physique sur le disque
            directory = os.path.dirname(filepath)
            safe_artist = self.sanitize_filename(metadata['artist'])
            safe_title = self.sanitize_filename(metadata['title'])

            new_filename = f"{safe_artist} - {safe_title}.mp3"
            new_filepath = self._unique_path(directory, new_filename, filepath)

            if filepath != new_filepath:
                os.rename(filepath, new_filepath)
                return os.path.basename(new_filepath)
            return os.path.basename(filepath)

        except Exception as e:
            print(f"Erreur lors du traitement local de {filepath}: {e}")
            return None
