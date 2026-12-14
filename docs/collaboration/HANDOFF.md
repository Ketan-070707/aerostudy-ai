# Passage de relais

> Réécrit à la fin de **chaque** session (garder seulement les 3 dernières sessions, archiver les précédentes en bas sous forme d'une ligne chacune).
> C'est le premier fichier que lit l'agent suivant.

---

## Dernière session

- **Date** : 14/12/2026
- **Agent** : Claude Code (Opus 5.5)
- **Branche** : `phase-2/corpus`, fusionnée dans `main` (non poussée)
- **Phase / lot** : phase 2, lot A (T-063, première moitié)

### Ce qui a été fait
- `scripts/make_corpus.py` génère un corpus **fictif** dans `tests/fixtures/corpus/` : CM de mécanique (6 pages), TD de statique avec corrigé (4 pages), cours piégé (injection en page 2), cours d'aéro en Word (sections), diaporama RDM, classeur ISA et matériaux, notes Markdown, fiche texte, scan simulé (PNG et PDF sans texte). Fichiers cassés dans `corpus_edge/`.
- `tests/fixtures/rag_eval.json` (même script) : 37 questions avec document, unité et extrait attendus, 6 questions hors corpus. `tests/fixtures/README.md` décrit le tout.
- `tests/rag/test_corpus.py` (45 tests) ; dépendances de développement python-docx, python-pptx, openpyxl. ADR-019.

### État des tests
- ruff OK, pyright 0 erreur, pytest **372 réussis**.

### En cours / interrompu
- Rien. Le rappel à 5 (fin de T-063) se mesurera quand l'import et la recherche existeront.

### Prochaine étape
- Lot 2-B : import des documents (extraction PDF, Word, PowerPoint, Excel, texte ; OCR du scan). Tesseract est installé (T-043 fait) mais **pas dans le PATH** : le chercher aussi dans `C:\Program Files\Tesseract-OCR`. Essai sur `scan_electronique.png` (`-l fra`, 0,6 s) : texte lisible, mais « · » lu « : » ou « - », « / » lu « Î », « I » lu « | » ; les questions `needs_ocr` du jeu d'évaluation demanderont une comparaison tolérante.

### Message pour Claude Code
- Lancer `scripts/make_corpus.py` **sans** forcer de plateforme Qt : il choisit lui-même « offscreen » et charge Cambria Math. Ne régénérer que si le contenu change (les octets bougent à chaque fois).
- Lancer l'installateur dans un vrai terminal (outil terminal), jamais par l'outil PowerShell de l'app : `%LOCALAPPDATA%` y est redirigé.

### Message pour ChatGPT
- Rien pour l'instant.

### À vérifier par Ketan
- Optionnel : ouvrir les fichiers de `tests/fixtures/corpus/` pour juger s'ils ressemblent à de vrais cours.

---

## Sessions précédentes (archive)

- 14/12/2026 — Claude Code — phase 1, lot D : installateur sans uv, démarrage, diagnostic, désinstallation, icône, fusionné dans `main` et poussé.
- 14/12/2026 — Claude Code — phase 1, lot C2 : Confidentialité, export ZIP, suppression complète, Diagnostic, fusionné dans `main` et poussé.
- 14/12/2026 — Claude Code — `main` : publication sur GitHub (README, captures, CI corrigée et verte).
- 14/12/2026 — Claude Code — phase 1, lot C1 : Paramètres (six sections), assistant de premier démarrage, actions réelles de la vue d'ensemble, fusionné dans `main`.
- 14/12/2026 — Claude Code — phase 1, lot B2 : palette Ctrl+K, aide F1, notifications, registre de raccourcis, composants, onglets cachés, fusionné dans `main`.
- 14/12/2026 — Claude Code — phase 1, lot B1 : thème, fenêtre, barre latérale, badge IA réel, captures, fusionné dans `main`.
- 14/12/2026 — Claude Code — phase 1, lot A2 : base SQLite WAL, migrations Alembic, sauvegardes et restauration, fusionné dans `main`.
- 14/12/2026 — Claude Code — phase 1, lot A1 : noyau (chemins, réglages, journaux, i18n, tâches, événements, démarrage, test d'architecture), fusionné dans `main`.
- 14/12/2026 — Claude Code — phase 0 : inspection, décisions ADR-001 à ADR-012, squelette, CI, backlog (sur `main`).
