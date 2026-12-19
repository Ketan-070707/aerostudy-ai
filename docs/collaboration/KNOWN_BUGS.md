# Bugs connus

> Tout défaut constaté et non corrigé dans la même session est inscrit ici. Un bug corrigé garde sa ligne, avec la cause trouvée et le test ajouté.

Gravité : `bloquant` (perte de données, plantage, résultat scientifique faux) · `majeur` (fonction inutilisable) · `mineur` (gêne) · `cosmétique`

| ID | Gravité | Module | Description | Reproduction | Statut | Cause / correction |
|---|---|---|---|---|---|---|
| B-001 | mineur | SOC (tests) | `uv run pytest -q` lancé sans `QT_QPA_PLATFORM=offscreen`, pendant que `scripts/screenshots.py` tournait, ne s'est pas terminé (plus de 2 h, processus arrêté). Relancé seul en mode `offscreen` : 282 réussis en 66 s | Lancer pytest sans `offscreen` en même temps que les captures (14/12/2026) | ouvert | Cause non cherchée : probablement une fenêtre ou une boîte de dialogue réelle restée ouverte. En attendant, lancer les tests avec `QT_QPA_PLATFORM=offscreen` (comme la CI) et jamais en même temps que les captures |
| B-002 | mineur | SECU (sauvegardes) | Chaque sauvegarde laissait deux fichiers vides `-wal` et `-shm` à côté d'elle | Créer une sauvegarde, regarder `backups/` | corrigé (14/12/2026, lot C2) | La copie gardait le mode WAL de la base ; la vérification en lecture seule créait ces fichiers sans pouvoir les nettoyer. Les sauvegardes sont maintenant en un seul fichier (`journal_mode=DELETE`) ; les restes des anciennes sont nettoyés à la rotation. Test : `test_backup_is_a_single_file` |
| B-003 | mineur | SOC (tests) | La suite de tests ralentissait au fil des tests (un changement de thème : 11 s au lieu de 1 s) | `uv run pytest -q --durations=5` | corrigé (14/12/2026, lot C2) | Les fenêtres des tests n'étaient jamais libérées (`deleteLater` sans boucle d'événements) et le panneau de notifications n'avait pas de parent ; chaque feuille de style s'appliquait à des centaines de widgets morts. Libération forcée dans `tests/ui/conftest.py`, panneau rattaché à sa cloche. Suite : 85 s → 57 s |
| B-004 | majeur | Sauvegardes | Chemin avec # tronqué | test_backup_with_uri_characters | corrigé le 16/12/2026 | URI absolue encodée, sauvegarde puis restauration testées |
| B-005 | majeur | Confidentialité | La description annonçait que seules des données techniques étaient stockées | Ouvrir Paramètres puis Confidentialité | corrigé, T-119 | Description FR/EN alignée sur les modèles SQLAlchemy et distinction des fichiers importés. |
| B-006 | mineur | Accueil | Ollama et OCR annoncés pour une phase future | Premier démarrage sans services | corrigé, T-119 | Informations de disponibilité et procédure actualisées en FR/EN. |
| B-007 | mineur | Noor | Windows pouvait abandonner une connexion avant lecture du refus HTTP | POST sans autorisation avec corps | corrigé, T-104 | Lecture bornée avant refus, sans décodage du contenu non authentifié. Dix refus consécutifs vérifiés. |
