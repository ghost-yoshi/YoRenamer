import os
import argparse
import concurrent.futures

from dotenv import load_dotenv

from ai_cleaner import QueryCleaner
from cleaner import AudioCleaner
from client import MusicClient
from worker import AudioWorker

load_dotenv()

MAX_WORKERS = 3
MAX_DURATION_GAP_MS = 15_000  # écart de durée toléré (15 s)


def traiter_un_fichier(filename, query, target_dir, client, worker, dry_run):
    """Traite un fichier. Retourne (statut, message)."""
    filepath = os.path.join(target_dir, filename)

    results = client.fetch_metadata(query)
    if not results:
        return "erreur", f"[{filename}] Échec : aucune métadonnée (requête : {query})"

    local_duration = worker.get_local_duration_ms(filepath)
    if local_duration > 0:
        best_match = min(results, key=lambda x: abs(x['duration_ms'] - local_duration))
        ecart = abs(best_match['duration_ms'] - local_duration)
        if ecart > MAX_DURATION_GAP_MS:
            return ("rejet", f"[{filename}] Rejeté : écart de durée {ecart // 1000}s "
                             f"(requête : {query} -> {best_match['artist']} - {best_match['title']})")
    else:
        best_match = results[0]
        ecart = None

    if dry_run:
        ecart_txt = f"{ecart // 1000}s" if ecart is not None else "?"
        return ("ok", f"[{filename}] (dry-run) -> {best_match['artist']} - {best_match['title']} "
                      f"(écart {ecart_txt})")

    artwork_bytes = None
    if best_match.get('artwork_url'):
        artwork_bytes = client.download_artwork(best_match['artwork_url'])

    new_name = worker.process_file(filepath, best_match, artwork_bytes)

    if not new_name:
        return "erreur", f"[{filename}] Échec de l'écriture."
    if new_name == filename:
        return "ok", f"[{filename}] Déjà correctement nommé."
    return "ok", f"[{filename}] -> Renommé en : {new_name}"


def main():
    parser = argparse.ArgumentParser(
        description=f"Normalise les MP3 ({MAX_WORKERS} workers par défaut)."
    )
    parser.add_argument("dossier", help="Chemin vers le dossier MP3")
    parser.add_argument("--dry-run", action="store_true",
                        help="Affiche les changements sans écrire")
    parser.add_argument("--no-ai", action="store_true",
                        help="Désactive le nettoyage des noms par l'IA")
    parser.add_argument("--workers", type=int, default=MAX_WORKERS,
                        help=f"Nombre de workers (défaut : {MAX_WORKERS})")
    args = parser.parse_args()

    target_dir = args.dossier
    if not os.path.isdir(target_dir):
        print(f"Erreur : dossier introuvable : {target_dir}")
        return 1

    # Nettoyage des doublons (synchrone, destructif -> ignoré en dry-run)
    if args.dry_run:
        print("(dry-run) scan des doublons ignoré")
    else:
        AudioCleaner(target_dir).remove_exact_duplicates()

    fichiers = sorted(f for f in os.listdir(target_dir) if f.lower().endswith('.mp3'))
    if not fichiers:
        print("Aucun fichier MP3 dans le dossier.")
        return 0

    client = MusicClient()
    worker = AudioWorker()

    # Nettoyage des noms par l'IA, en lots (optionnel : sinon fallback regex)
    queries = {}
    cleaner_ai = None
    if args.no_ai:
        print("Nettoyage IA désactivé (--no-ai) : fallback regex.")
    else:
        proxy_url = os.getenv("PROXY_URL")
        proxy_token = os.getenv("PROXY_TOKEN")
        if proxy_url and proxy_token:
            cleaner_ai = QueryCleaner(proxy_url, proxy_token)
        else:
            print("PROXY_URL ou PROXY_TOKEN absent : fallback regex.")

    if cleaner_ai:
        bs = cleaner_ai.batch_size
        echecs = 0
        print(f"\n--- Nettoyage IA des noms ({len(fichiers)} fichiers, lots de {bs}) ---")
        for i in range(0, len(fichiers), bs):
            lot = fichiers[i:i + bs]
            try:
                queries.update(cleaner_ai.clean_batch(lot))
                echecs = 0
            except Exception as e:
                echecs += 1
                print(f"  Lot {i // bs + 1} échoué : {e} (fallback regex)")
                if echecs >= 2:
                    print("  IA indisponible : fallback regex pour le reste.")
                    break
        print(f"  {len(queries)}/{len(fichiers)} requêtes obtenues par l'IA")

    workers = max(1, args.workers)
    print(f"\n--- Lancement de {workers} workers sur {len(fichiers)} fichiers ---")

    compteurs = {"ok": 0, "rejet": 0, "erreur": 0}
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as executor:
        futures = [
            executor.submit(
                traiter_un_fichier,
                filename,
                queries.get(filename) or worker.clean_query_from_filename(filename),
                target_dir, client, worker, args.dry_run,
            )
            for filename in fichiers
        ]

        # Récolte propre des résultats (évite les print entremêlés)
        try:
            for future in concurrent.futures.as_completed(futures):
                statut, message = future.result()
                compteurs[statut] += 1
                print(message)
        except KeyboardInterrupt:
            print("\nInterruption : annulation des tâches en attente...")
            executor.shutdown(wait=False, cancel_futures=True)
            return 130

    print(f"\n--- Terminé : {compteurs['ok']} traités, "
          f"{compteurs['rejet']} rejetés, {compteurs['erreur']} erreurs. ---")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
