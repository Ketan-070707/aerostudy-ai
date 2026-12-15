# Passage de relais

> Réécrit à la fin de **chaque** session (garder seulement les 3 dernières sessions, archiver les précédentes en bas sous forme d'une ligne chacune).
> C'est le premier fichier que lit l'agent suivant.

---

## Dernière session

- **Date** : 14/12/2026
- **Agent** : Claude Code (Opus 5.5)
- **Branche** : `phase-2/import`, fusionnée dans `main` (non poussée)
- **Phase / lot** : phase 2, lot B1 (T-048 à T-050, partie service)

### Ce qui a été fait
- Migration 0002 : tables `documents` et `document_units` (suppression en cascade).
- `documents/checks.py` : type réel, taille, archives Office bornées, macros, anciens formats et fichiers protégés refusés.
- `documents/extract.py` : une unité par page, diapositive, feuille, section Word ou fichier texte ; images et scans marqués pour l'OCR.
- `documents/library.py` : copie intacte avec SHA-256, doublons, versions, dossiers récursifs, tâche de fond annulable, suppression.
- pypdfium2 ajouté ; python-docx, python-pptx, openpyxl passés en dépendances d'exécution (`requirements.txt` à jour) ; diagnostic de l'installateur complété. ADR-020.

### État des tests
- ruff OK, pyright 0 erreur, pytest **455 réussis**.

### En cours / interrompu
- Rien. La taille maximale vit dans `Limits` (200 Mo) : à brancher sur les Paramètres avec l'écran (lot C).

### Prochaine étape
- Lot 2-B2 : OCR (Tesseract hors PATH : `C:\Program Files\Tesseract-OCR`), tableaux (pdfplumber, à télécharger avec accord), chapitres, zones mathématiques, reprise d'un import interrompu.

### Message pour Claude Code
- Essai OCR fait sur `scan_electronique.png` (`-l fra`, 0,6 s) : « · » lu « : » ou « - », « / » lu « Î », « I » lu « | ». Comparer avec tolérance pour les questions `needs_ocr`.
- PDFium perd parfois une espace (« M_Δ =M_O ») : les tests comparent sans espaces ; la recherche (lot D) devra normaliser.
- `scripts/make_corpus.py` choisit seul la plateforme Qt « offscreen » et charge Cambria Math. Ne régénérer que si le contenu change.

### Message pour ChatGPT
- Rien pour l'instant.

### À vérifier par Ketan
- Rien de visible dans l'application pour l'instant (l'écran Bibliothèque vient au lot C).

---

## Sessions précédentes (archive)

- 14/12/2026 — Claude Code — phase 2, lot A : corpus fictif et jeu d'évaluation de 43 questions, fusionné dans `main` et poussé.
- 14/12/2026 — Claude Code — phase 1, lot D : installateur sans uv, démarrage, diagnostic, désinstallation, icône, fusionné dans `main` et poussé.
- 14/12/2026 — Claude Code — phase 1, lot C2 : Confidentialité, export ZIP, suppression complète, Diagnostic, fusionné dans `main` et poussé.
- 14/12/2026 — Claude Code — `main` : publication sur GitHub (README, captures, CI corrigée et verte).
- 14/12/2026 — Claude Code — phase 1, lot C1 : Paramètres (six sections), assistant de premier démarrage, actions réelles de la vue d'ensemble, fusionné dans `main`.
- 14/12/2026 — Claude Code — phase 1, lot B2 : palette Ctrl+K, aide F1, notifications, registre de raccourcis, composants, onglets cachés, fusionné dans `main`.
- 14/12/2026 — Claude Code — phase 1, lot B1 : thème, fenêtre, barre latérale, badge IA réel, captures, fusionné dans `main`.
- 14/12/2026 — Claude Code — phase 1, lot A2 : base SQLite WAL, migrations Alembic, sauvegardes et restauration, fusionné dans `main`.
- 14/12/2026 — Claude Code — phase 1, lot A1 : noyau (chemins, réglages, journaux, i18n, tâches, événements, démarrage, test d'architecture), fusionné dans `main`.
- 14/12/2026 — Claude Code — phase 0 : inspection, décisions ADR-001 à ADR-012, squelette, CI, backlog (sur `main`).
