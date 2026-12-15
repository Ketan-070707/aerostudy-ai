# Passage de relais

> Réécrit à la fin de **chaque** session (garder seulement les 3 dernières sessions, archiver les précédentes en bas sous forme d'une ligne chacune).
> C'est le premier fichier que lit l'agent suivant.

---

## Dernière session

- **Date** : 15/12/2026
- **Agent** : Claude Code (Opus 5.5)
- **Branche** : `phase-2/extraction` (non fusionnée, non poussée)
- **Phase / lot** : phase 2, lot B2 (T-051, T-052, fin de T-048 côté service)

### Ce qui a été fait
- `documents/ocr.py` : Tesseract appelé directement (TSV, confiance, délai, annulation, sans console) ; rendu des pages scannées à 300 dpi.
- `documents/math_zones.py` : repérage du LaTeX existant et des formules imprimées.
- `extract.py` : chapitres (signets, titres numérotés, styles Word, titres de diapositives, titre Markdown) et tableaux (pdfplumber, Word, PowerPoint).
- `library.py` : OCR à l'import ou en différé, file `import_queue` (migration 0003) et reprise au démarrage, réimport sans recopie ; branché dans `app/bootstrap.py`.
- Garde-fous après revue de sécurité : image réduite avant l'OCR (taille lue dans l'en-tête, refus au-delà de 64 Mpx), OCR plafonné (200 pages, 30 min), fichier sur lequel l'app s'est arrêtée jamais réimporté automatiquement, OCR différé limité à 2 tentatives.
- pdfplumber ajouté (≈ 11 Mo avec ses dépendances, accord de Ketan) ; pytesseract non retenu. ADR-021.

### État des tests
- ruff OK, pyright 0 erreur, pytest **493 réussis** (Tesseract présent).

### En cours / interrompu
- Rien.

### Prochaine étape
- Lot C : écran Bibliothèque (glisser-déposer, progression, liste et grille, filtres, aperçu, métadonnées, taille maximale dans Paramètres, confiance OCR « approximatif » sous 60).

### Message pour Claude Code
- Tesseract est hors PATH (`C:\Program Files\Tesseract-OCR`) : `find_engine()` le trouve ; il est mis en cache pour la session.
- PDFium perd parfois une espace (« M_Δ =M_O ») : la recherche (lot D) devra normaliser.
- Ne jamais lancer de remplacement de texte contenant des antislashs ou des accents par un script passé dans le shell Bash : passer par l'outil d'édition (deux lignes abîmées pendant ce lot, réparées).

### Message pour ChatGPT
- Rien pour l'instant.

### À vérifier par Ketan
- Rien de visible dans l'application pour l'instant (l'écran Bibliothèque vient au lot C).

---

## Sessions précédentes (archive)

- 14-15/12/2026 — Claude Code — phase 2, lot B1 : import sûr et extraction du texte, plus correction de sécurité (contrôle de la copie privée), fusionné dans `main` et poussé.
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
