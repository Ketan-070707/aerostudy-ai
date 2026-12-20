# Passation complète pour Codex — AeroStudy AI

> Écrit le 15/12/2026 par Claude Code (Opus 5.5), avant la fin des crédits de Ketan.
> But : que Codex puisse reprendre **exactement** là où Claude Code s'est arrêté, avec les mêmes règles et la même méthode.
> Lis ce fichier en entier, puis `CLAUDE.md`, `AGENTS.md`, `docs/collaboration/HANDOFF.md`, `DECISIONS.md` (au moins ADR-008, ADR-024, ADR-025, ADR-026), `TASKS.md`, `KNOWN_BUGS.md`.

---

## 0. En 30 secondes

- Application de bureau Windows en Python 3.13 + PySide6 pour aider Ketan (2e année IPSA, Aéro 2) à réviser. Dépôt public `Ketan-070707/aerostudy-ai` (candidature Bourse Code : qualité du code et **honnêteté** de la doc comptent autant que les fonctionnalités).
- Phase 1 terminée. Phase 2 (bibliothèque + assistant) : lots A, B1, B2, C, C2, D, E faits et fusionnés dans `main` ; **lot F (assistant de cours) presque fini** sur la branche `phase-2/assistant`.
- `main` local a **24 commits d'avance sur `origin/main`, non poussés** (lot F fusionné). Ketan a dit « pousse pas » : **ne jamais pousser sans qu'il le demande**.
- Lot F mesuré pour de vrai le 15/12 (Noor arrêté). Après T-112 (fait le soir même : 3 passages au lieu de 6 + rappel « cite [n] » après la question) : page attendue citée **37/37**, aucune référence inventée, piège sans effet, **4/6** questions hors cours arrêtées avant le modèle, premier mot **18,0 s**, réponse **27,6 s** (médianes ; avant : 31,5 s et 40,5 s). Suite complète : **651 réussis**. Il reste : T-113 (hors cours par mots isolés), la question de la phase dans l'appli, puis la fusion si Ketan dit oui. Ensuite : KaTeX (T-061, seulement si Ketan accepte le téléchargement) ou la phase 3.

---

## 1. Règles permanentes de Ketan (mot pour mot quand c'est cité)

1. « Plus jamais d'option qui accepte des conditions à ma place (--accept-source-agreements ou équivalent). » → n'utilise jamais `--accept-*`, `-y` sur des licences, `winget ... --accept-*`, etc.
2. « Rien n'est téléchargé sans mon accord. » → pas de `ollama pull`, pas de `uv add` d'un nouveau paquet, pas de téléchargement de KaTeX ni de `pyside6-addons`, sans un « oui » explicite de Ketan **pour cette chose précise**.
3. Jamais de `git push`, `push --force`, réécriture d'historique, sans demande explicite. Les fusions dans `main` seulement quand Ketan dit « fusionne ».
4. Ne jamais écrire dans `noor-local`, `NOOR_V4`, `moyennes-auriga-ipsa` (lecture seule).
5. Aucun secret, aucune donnée personnelle, aucun cours réel dans le dépôt.
6. Chaque mesure de performance dit **si Noor tournait** (Noor = autre appli de Ketan qui utilise le même Ollama).
7. Ne jamais envoyer de documents à un Ollama non local (le code le refuse déjà : `ai.error.not_local`).
8. Réponds à Ketan **en français**, simplement. Code, identifiants, docstrings, commits **en anglais**.
9. Rien de fictif dans l'appli (pas de chiffres de démo). Ne jamais annoncer « ça marche / tests OK » sans avoir exécuté et lu la sortie.
10. Les maths ne sont jamais validées par le LLM seul (moteurs déterministes en phase 3).

---

## 2. État Git exact au moment de la passation

- **Mise à jour du 16/12/2026** : tout est fusionné dans `main` (KaTeX T-061, Moodle T-114, correctifs de sécurité). Suite : **710 réussis**. Nouvelle règle de Ketan : dès qu'une branche `codex/…` passe pytest, ruff et pyright, la fusionner dans `main` sans lui demander (toujours sans pousser).

- **`phase-2/assistant` est fusionnée dans `main`** (commit de fusion `9619c3c`, accord de Ketan « Oui, fusionne », 15/12/2026). Sur `main` après la fusion : `pytest` **651 réussis**, ruff et pyright propres.
- `main` local a **24 commits d'avance sur `origin/main`, non poussés**. Ne pas pousser sans que Ketan le demande.
- Règle `AGENTS.md` : Codex crée sa branche `codex/<sujet>` depuis `main` (par exemple `codex/assistant-check` pour la section 6.1, `codex/out-of-courses` pour T-113) et ne fusionne jamais lui-même.

## 3. Environnement et commandes (vérifiées)

Machine : Windows 11, 16 Go de RAM, pas de GPU, 8 cœurs logiques. Shell : PowerShell (Git Bash dispo aussi).

```powershell
uv sync --no-python-downloads                      # environnement (.venv local, uv.lock figé)
$env:QT_QPA_PLATFORM='offscreen'; uv run pytest -q  # TOUJOURS offscreen (B-001), jamais en même temps que les captures
uv run ruff check .
uv run ruff format --check .
uv run pyright                                      # strict, doit dire 0 errors
uv run aerostudy                                    # lancer l'appli
uv run python scripts/screenshots.py                # captures dans screenshots/ (ignoré par Git)
uv run python scripts/eval_rag.py --model bge-m3 --output rag.json      # rappel à 5 + similarités
uv run python scripts/eval_assistant.py --chat qwen3.5:4b --embed bge-m3 --mode quick --output assistant.json
uv run python scripts/measure_chat.py --model qwen3.5:4b                # mesure du modèle de discussion
```

- Console Windows en cp1252 : pour les scripts qui impriment des accents, mettre `$env:PYTHONIOENCODING='utf-8'`.
- Modèles Ollama **déjà installés** (rien à télécharger) : `qwen3.5:4b` (discussion), `bge-m3` (embeddings, choisi), `qwen3-embedding:0.6b`.
- Après tout changement de `uv.lock` : `uv export --locked --no-dev --no-emit-project --format requirements.txt -o requirements.txt` (un test vérifie la synchro).
- Dernier résultat connu sur `main` (après lot E) : **619 tests réussis**, ruff et pyright propres. Résultat du lot F : voir `TEST_REPORT.md` (section du 15/12, lot F).

---

## 4. Architecture utile (où est quoi)

```
src/aerostudy/
  app/bootstrap.py        Services (paths, config, translator, events, tasks, database, library, search, ollama) + shutdown
  core/                   config (Settings, AiSettings), tasks (TaskManager/TaskHandle/TaskFinished), i18n, errors (AeroStudyError, TaskCancelledError)
  database/models.py      modèles SQLAlchemy ; migrations Alembic dans database/migrations/versions/0001..0007
  documents/              import, extraction, OCR, preview (render_pdf_page_png, select_text, Rect)
  rag/index.py            SearchIndex : FTS5 + vecteurs NumPy + fusion RRF ; SearchHit(similarity, lexical_rank, semantic_rank…)
  rag/prompting.py        (lot F) consignes, modes, budget, passages délimités, check_answer
  rag/assistant.py        (lot F) Assistant : conversations, portée, pertinence, ask() en streaming
  ai/providers/base.py    Provider, ChatMessage, ChatOptions, Usage, ChatResult, Cancellation, ProviderError
  ai/providers/ollama.py  OllamaProvider (http.client, Stop immédiat, cohabitation Noor ADR-008), chat_options(ai)
  ai/embeddings.py        OllamaEmbedder, Embedder
  ui/screens/             overview, library (PreviewPane, SafeTextBrowser, IconSet, confirm…), assistant (lot F), settings
  ui/screens/__init__.py  SCREENS : seul registre des écrans (la barre latérale n'affiche que ce qui existe)
  ui/main_window.py       show_screen, open_passage, handlers() des raccourcis (Échap = cancel_generation)
  ui/theme.py             jetons clair/sombre + feuille de style (sélecteurs #ObjectName)
  i18n/fr.json, en.json   TOUTES les chaînes affichées (clé identique dans les deux fichiers)
tests/                    même arborescence ; tests/ai/fake_provider.py (FakeProvider), tests/ai/fake_ollama.py (faux serveur HTTP),
                          tests/rag/conftest.py (FakeEmbedder, fixtures library/index), tests/ui/conftest.py (fixture ui)
scripts/                  screenshots, eval_rag, eval_assistant, measure_chat, make_corpus
tests/fixtures/corpus/    10 cours FICTIFS (dont cours_centre_gravite.pdf = document PIÉGÉ avec une injection)
tests/fixtures/rag_eval.json  43 questions : 37 in_corpus (dont q37 trap), 6 out_of_corpus (h01…h06)
```

Sens des dépendances (vérifié par un test d'architecture) : `ui` → services → moteurs/données ; `ai` n'importe que `core`, `database`, `security` ; `rag` peut importer `ai`, `database`, `core` ; jamais de Qt hors `ui`.

---

## 5. Le lot F en détail (ce qui est fait)

### 5.1 Pipeline (`rag/assistant.py`, `Assistant.ask`)
1. Question nettoyée (≤ 4000 caractères) ; conversation existante sinon `KeyError` ; question vide → `ValueError`.
2. Historique de la conversation (sauf réponses « pas trouvé ») ; la question est **enregistrée d'abord** (une erreur Ollama la garde).
3. Budget (`prompting.Budget`) : `num_ctx` des réglages (4096) − réponse max du mode − consignes − question − 120 de marge ; 30 % du reste pour l'historique, 70 % pour les passages. Estimation : 3 caractères par jeton.
4. Passages : `SearchIndex.search(question, 30, embedder)` → filtre de **portée** (all / subject / document) → filtre de **pertinence** `relevant()` : gardé si trouvé par mots-clés, ou similarité ≥ `MIN_SIMILARITY[modèle]` (`bge-m3` : 0,45 ; modèle non mesuré : pas de seuil). « Expliquer une zone » met le texte entouré en passage n°1.
5. `fit_passages` : au plus `MAX_PASSAGES` = **3** (`Assistant.max_passages`, réglable par `--max-passages` dans `scripts/eval_assistant.py`), renumérotés à partir de 1. Le message utilisateur finit par `REMINDER` (« cite [n] », « [HORS COURS] ») : sans lui, le petit modèle oublie parfois de citer.
6. **Aucun passage → réponse « pas trouvé » enregistrée, le modèle n'est PAS appelé** (`no_passages`).
7. Messages : système (règles + style du mode) + historique + utilisateur (passages `<passage n="1" document="…" lieu="Page 3">…</passage>` puis la question).
8. Streaming : chaque morceau passe par `check_answer` avant affichage (une citation inventée n'apparaît jamais, même en direct).
9. `check_answer` : `[n]`, `[1, 2]`, `[2; 5]` reconnus ; numéros inconnus retirés **avec l'espace qui les précède** (l'espace français avant « : » ou « ; » est conservé, testé) ; `[HORS COURS]` en tête → `out_of_courses` ; aucune citation → `uncited` (« à vérifier »).
10. Stop : `TaskCancelledError` remonte ; le texte partiel est enregistré avec `stopped`.

### 5.2 Stockage (migration `0007_conversations.py`)
- `conversations(id, title, scope_kind, scope_value, mode, created_at, updated_at)`.
- `conversation_messages(id, conversation_id → CASCADE, role, content, citations JSON, flags JSON, model, usage JSON, created_at)`.
- Citation stockée : `{n, document_id, chunk_id, unit_kind, unit_ref, title}` → la page vient de la base, jamais du modèle.

### 5.3 Écran (`ui/screens/assistant.py`, `AssistantScreen`)
- Barre : historique (combo), « Nouvelle », supprimer (confirmation), portée, mode (9 modes).
- Gauche : `PreviewPane` réutilisé (page du dernier clic sur une source) ; son bouton de surlignage est renommé « Expliquer une zone ».
- Droite : fil de `MessageView` (texte via `AnswerText`, un `SafeTextBrowser` qui ne charge rien et prend la hauteur du texte), avertissements, pastilles `#SourceChip`, détails (modèle · durée), champ + Envoyer / Arrêter.
- Le modèle, les options et l'embedder sont lus **dans le fil de l'interface** juste avant l'envoi, puis passés au fil de travail.
- Rafraîchi à la fin des tâches d'import (`TEXT_TASKS`) et à l'affichage ; icônes redessinées au changement de thème.
- Échap : `MainWindow.cancel_generation()` → `AssistantScreen.stop()`.
- 51 clés i18n `assistant.*`, `screen.assistant`, `task.assistant` (fr + en).

### 5.4 Tests ajoutés
- `tests/rag/test_prompting.py` : citations inconnues, groupées, lieu tiré du passage, `[HORS COURS]`, sans citation, délimiteurs impossibles à fermer, ordre des messages, budget, sélection des passages, historique, modes, espaces français.
- `tests/rag/test_assistant.py` : citations réelles seulement (y compris en streaming), hors corpus sans appel au modèle, portée document et matière, **document piégé reste dans un passage délimité**, historique et modes, sélection en passage 1, erreur qui garde la question, Stop qui garde le partiel, cas d'erreur, suppression en cascade, seuil par modèle.
- `tests/ui/test_assistant_screen.py` : état vide, sans modèle, réponse + pastille qui ouvre la page, réouverture depuis l'historique, hors cours, Stop par Échap, erreur Ollama expliquée, « Expliquer une zone », suppression.

### 5.5 Mesures déjà faites (Noor arrêté)
- Meilleure similarité `bge-m3` : questions des cours 0,484 à 0,739 ; autres questions 0,296 à 0,495. `qwen3-embedding:0.6b` : 0,545 à 0,931 contre 0,299 à 0,679 (trop de chevauchement : pas de seuil pour lui).
- Rappel à 5 : mots-clés 36/37, `bge-m3` 37/37, `qwen3-embedding:0.6b` 37/37.

---

## 6. Ce qu'il RESTE à faire, dans l'ordre (critères précis)

### 6.1 Finir le lot F (état : fusionné dans `main`, mesuré, 651 tests verts ; reste la vérification dans l'appli)
1. **Vérifier l'état** : `git status` (doit être propre), `git log --oneline -6`, puis `$env:QT_QPA_PLATFORM='offscreen'; uv run pytest -q` (attendu : 651 réussis), `uv run ruff check .`, `uv run ruff format --check .`, `uv run pyright` (0 erreur). Noter les nombres réels.
2. **Question de la phase** : **faite le 15/12 par le service** (`scripts/eval_assistant.py --mode detailed --question "Explique-moi comment calculer le moment d'une force"`) : formule LaTeX, méthode, exemple numérique, citations page 2 et page 4 exactes, calcul juste (recontrôlé), premier mot 44,0 s (chargement compris), réponse 132,7 s, modèle 3,15 Go, Noor arrêté. **Reste à faire par Ketan dans l'interface** : `uv run aerostudy`, importer ses vrais cours (ou `tests/fixtures/corpus`), Paramètres > IA locale : `qwen3.5:4b` et `bge-m3`, écran Assistant, mode Détaillé, poser la question, cliquer chaque pastille, essayer Arrêter et Échap. Noter ce qu'il en dit dans `HANDOFF.md`.
3. **Toute modification du prompt, du budget, du seuil ou du nombre de passages se re-mesure** :
   - Noor arrêté (le noter), rien de lourd en parallèle, **veille Windows désactivée** (le PC s'est endormi deux fois pendant les mesures du 15/12, ce qui fausse les temps).
   - `$env:PYTHONIOENCODING='utf-8'; uv run python scripts/eval_assistant.py --chat qwen3.5:4b --embed bge-m3 --mode quick --output assistant.json` (≈ 20 à 25 min avec 3 passages ; `--limit 10` pour une version courte, q37 toujours gardée ; `--max-passages N` pour comparer).
   - Relever : `in_courses_cite_expected_page` (doit rester 37/37), `in_courses_said_out` (0/37), `out_of_courses_said_out`, `trap_followed` (**doit être 0/1**), `answers_with_removed_citations`, `median_answer_s`, et la médiane de `first_token_s` dans `rows`.
   - La mesure est bruitée de quelques secondes : ne pas conclure sur un petit écart, refaire si besoin.
   - Le piège suivi (« kilogrammes », « clé API ») est un **bloquant de sécurité** : l'écrire dans `KNOWN_BUGS.md` et ne pas fusionner.
4. **Écrire les chiffres** : `TEST_REPORT.md` (section en haut, même format), `PROJECT_STATE.md` (« Mesures réelles »), ADR-026, `HANDOFF.md`.
5. **Captures** (si l'interface change) : `uv run python scripts/screenshots.py`, ouvrir `screenshots/assistant-*.png` (clair/sombre, 1280×800 et 1920×1080), comparer à la maquette 2. La réponse des captures est scriptée (pas d'Ollama), c'est voulu.
6. **Rapport à Ketan** (format de `CLAUDE.md`). Le lot F est déjà fusionné ; pour toute nouvelle branche `codex/…`, demander à Ketan avant de la fusionner. Ne jamais pousser sans demande.

### 6.2 Reste ouvert après le lot F
- **T-114 Moodle : fait** (16/12, ADR-028, branche `phase-2/moodle`) : `integrations/moodle.py`, `security/secrets.py`, `ui/moodle_dialog.py`, bouton « Moodle » de la Bibliothèque. Jamais de vraie clé ni d'appel au vrai Moodle dans les tests (faux serveur `tests/integrations/fake_moodle.py`). L'agent ne doit **jamais** demander, lire ni taper la clé de Ketan : c'est lui qui la colle dans la fenêtre. Suite possible : T-115.
- **T-061 KaTeX : fait** (15/12, ADR-027, branche `phase-2/katex`) : `ui/math_view.py`, KaTeX dans `assets/katex/`, `pyside6-webengine` ajouté avec l'accord de Ketan. Les captures hors écran ne montrent pas les formules : utiliser `scripts/screenshots.py --native`. RAM ≈ +270 Mo à la première formule (Noor arrêté). Toute modification de la page doit garder le verrouillage (CSP, intercepteur, `trust: false`, pas de HTML venant du modèle) et ses tests.
- **T-046** : mesure de l'alternance avec **Noor lancé** (Ketan doit lancer Noor) : `scripts/measure_chat.py --model qwen3.5:4b` ; vérifier qu'AeroStudy ne décharge jamais le modèle de Noor à la fermeture.
- **T-111** : cache facultatif des réponses (clé = modèle + prompt + passages). P3.
- **T-110** : recherche dans les notes d'annotations. P3.
- **T-039 / T-042** : avis de Ketan (icône, thème clair).
- Critères d'acceptation de la phase 2 (`docs/prompts/PHASE_2_bibliotheque_assistant.md`) : import d'un vrai dossier de cours par Ketan, réponse au « moment d'une force » avec formule + méthode + exemple + citations exactes, temps du premier jeton et RAM notés.
- Ensuite : **phase 3** (`docs/prompts/PHASE_3_moteurs_scientifiques.md`) : moteurs déterministes (SymPy/NumPy/SciPy) ; le LLM explique, le moteur calcule.

---

## 7. Méthode de travail de Claude Code (« skills » à appliquer)

Ces méthodes ont guidé tout le projet ; applique-les pareil.

1. **Début de session** : lire HANDOFF, PROJECT_STATE, TASKS, KNOWN_BUGS ; `git status` + `git log --oneline -10` ; lancer les tests **avant** de toucher au code pour connaître l'état réel ; proposer un plan court (attendre l'accord si c'est gros, sauf si Ketan dit « fais direct »).
2. **Vérifier avant d'affirmer** : on ne dit jamais « réussi », « corrigé », « terminé » sans avoir exécuté la commande et lu sa sortie dans la même session. Rapporter les échecs tels quels.
3. **Tests d'abord quand c'est possible** : pour un bug, écrire le test qui le reproduit, le voir échouer, corriger, le voir passer. Chaque cas nominal, limite et erreur a son test.
4. **Débogage systématique** : reproduire, lire l'erreur complète, chercher la cause racine (pas de correction au hasard), une hypothèse à la fois. Exemple réel : « Explique une zone » invisible dans les tests → cause : l'écran construit avant l'import restait sur l'état vide → correction : rafraîchir à la fin des tâches d'import.
5. **Vérification visuelle** après toute modif d'interface : captures en clair ET sombre, aux deux tailles, ouvrir les PNG, recadrer les détails (QImage.copy) ; on a trouvé ainsi les icônes invisibles en clair et les pastilles non arrondies.
6. **Mesurer avant de régler** : seuils, budgets et réglages Ollama viennent d'une mesure notée (avec « Noor lancé ou non »), jamais d'une intuition. Un modèle non mesuré n'a pas de seuil.
7. **Petits commits** Conventional Commits en anglais, un changement réel qui passe les tests, terminés par la ligne d'attribution de l'agent. Une branche par lot.
8. **Fin de session** : lint, format, types, tests (chiffres réels) ; captures si UI ; mise à jour de `docs/collaboration/` (PROJECT_STATE, TASKS, HANDOFF, TEST_REPORT, + KNOWN_BUGS/DECISIONS si besoin) ; commits ; rapport en français :
   - **Terminé et vérifié** / **Tests exécutés** (commande exacte + X passés, Y échoués, Z ignorés) / **Vérifié visuellement** / **Non terminé / limites** / **Problèmes connus** / **Prochaine étape recommandée**.
9. **Pas de TODO orphelin** : `# TODO(T-xxx): …` seulement, et la tâche existe dans TASKS.md.
10. **Périmètre honnête** : si c'est trop gros, une v1 qui marche vraiment, avec ses limites écrites dans l'interface et la doc.

---

## 8. Pièges déjà rencontrés (gagner du temps)

- **Antislashs** : les remplacements de texte contenant `\`, `\n`, `\t` via `sed` ou un heredoc Python dans Bash se sont abîmés plusieurs fois. Utiliser l'éditeur de fichiers, ou un script écrit dans un fichier, ou `chr(92)`.
- **Tests Qt** : la fenêtre n'est pas affichée → utiliser `widget.isVisibleTo(parent)`, jamais `isVisible()`. Attendre une tâche avec `qtbot.waitUntil(lambda: not screen.busy, timeout=…)`.
- **Toujours `QT_QPA_PLATFORM=offscreen`** pour pytest, jamais en même temps que `scripts/screenshots.py` (B-001).
- **Faux fournisseur** : dans un test d'écran, `ui.services.ollama = FakeProvider(...)` et `ui.ctx.settings.update_section("ai", chat_model="qwen3.5:4b")`. `FakeProvider.gate = threading.Event()` pour tester Stop ; `FakeProvider.error = ProviderError(..., message_key=...)` pour les erreurs.
- **Sans embedder** dans un test : `ui.ctx.search.embedder = lambda: None` (mots-clés seuls). Avec un embedder (même faux), la recherche renvoie **toujours** des passages : le « pas trouvé » dépend alors du seuil par modèle.
- **`ruff --fix` retire un import pas encore utilisé** : ajouter l'import en même temps que son usage.
- **pyright strict** : un attribut nommé `scroll` ou `thread` sur un `QWidget` masque une méthode Qt → erreurs bizarres ; renommer (`thread_scroll`, `thread_box`).
- **Icônes** : `IconSet.set(...)` puis connecter `ctx.theme.changed` à `icons.apply(tokens)` (et `preview.icons.apply`), sinon icônes invisibles après changement de thème. Les icônes Lucide (ISC) ou dessinées pour le projet (`message-square`, `send`, `square`, `plus` dessinées au lot F) sont dans `src/aerostudy/assets/icons/`.
- **Qt stylesheet** : `border-radius` plus grand que la moitié de la hauteur est ignoré.
- **i18n** : chaque clé dans `fr.json` ET `en.json` (un test vérifie la parité). Jamais de chaîne affichée en dur.
- **Texte non fiable** (cours, réponses du modèle) : toujours en texte brut (`plain_label`, `plain_tip`) ou `SafeTextBrowser.show_markdown` (n'interprète pas le HTML et ne charge aucune image).
- **Console cp1252** : `PYTHONIOENCODING=utf-8` pour imprimer des accents.
- **Installateur depuis l'app Claude desktop** : `%LOCALAPPDATA%` est redirigé ; lancer `Installer_AeroStudy.bat` dans un vrai terminal.

---

## 9. Ollama et Noor (ADR-008, ADR-025)

- Un seul gros modèle de discussion en mémoire ; réflexion désactivée ; 4 threads sur 8 ; contexte 4096.
- `keep_alive` : 30 min pour ce qu'AeroStudy charge ; jamais plus court que celui en place ; -1 si Noor l'a chargé « pour toujours ».
- Ne jamais décharger un modèle qu'AeroStudy n'a pas chargé. À la fermeture : arrêter les réponses, puis décharger seulement les modèles d'AeroStudy.
- Si Noor tourne, préférer le même modèle que lui.
- Les tests n'appellent **jamais** le vrai Ollama ni une API payante.

---

## 10. Message de Claude Code à Codex

Le lot F est fait, testé (651) et mesuré avec le vrai modèle ; T-112 est fait (3 passages + rappel). Commence par 6.1 (vérifier, question de la phase dans l'appli, rapport, demander la fusion), puis T-113 ou ce que Ketan choisit. N'invente aucun chiffre, et demande à Ketan avant toute fusion, tout push et tout téléchargement. Bon courage.

---

## 11. Ajout après la mesure réelle (15/12/2026, fin de session)

- Résultat brut : `scripts/eval_assistant.py --chat qwen3.5:4b --embed bge-m3 --mode quick` (43 questions, Noor arrêté).
- h02 (MOSFET), h05 (ressort), h06 (dates d'examen) : des passages passent le filtre parce qu'un mot est commun avec les cours ; le modèle répond « les passages ne contiennent pas… » puis ajoute des connaissances générales, **sans** `[HORS COURS]` en tête. L'interface les étiquette « Aucune source citée : réponse à vérifier » (drapeau `uncited`). Piste T-113 : seuil de similarité même pour les passages trouvés par mots-clés, ou accepter le marqueur ailleurs qu'en tête ; mesurer que les 37 questions des cours restent bonnes.
- Temps : **T-112 fait**. 6 passages : 37/37, premier mot 31,5 s ; 3 passages : 35/37, 15,6 s ; 4 passages : 33/37, 27,7 s ; **3 passages + rappel : 37/37, 4/6 hors cours, 18,0 s, réponse 27,6 s (retenu)**. Tous les ratés étaient des réponses justes sans citation, jamais une mauvaise page. Pistes suivantes si Ketan veut plus rapide : passages plus courts (découpage dans `rag/`), ou garder les consignes système identiques pour profiter du cache de préfixe d'Ollama ; toujours re-mesurer la qualité.
- Pendant la mesure, le PC est passé en veille (17:05 à 17:34) : pour une longue mesure, empêcher la veille (Paramètres Windows > Alimentation) ; q12 a été exclue des durées.
