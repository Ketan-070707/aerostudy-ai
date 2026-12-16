# Passage de relais

> Réécrit à la fin de **chaque** session (garder seulement les 3 dernières sessions, archiver les précédentes en bas sous forme d'une ligne chacune).
> C'est le premier fichier que lit l'agent suivant.

---

## Dernière session

16/12/2026 — Codex, branche locale `codex/aeronautics`, sans fusion dans main ni publication. Elle reprend T-069 (`ae81267`), T-068 (`0c884c5`), T-067 (`a72e361`), T-066, T-065, T-064 et le lot 0 de `codex/science-components` et les commits de `codex/backup-uri` et `codex/out-of-courses`.

### Prochaine étape

Phase 3, lot B, T-071 (graphiques de polaire, puissance et poussée, exports PNG/CSV et bibliothèque d’avions, §8.7). Le bandeau pédagogique est déjà présent. Toute valeur d’un avion réel doit être sourcée et datée. Voir la revue T-080 ci-dessous. Vérifier les dépendances avant téléchargement et obtenir un accord explicite pour chaque téléchargement. T-046 et essais Moodle et assistant sur données réelles restent ouverts.

### Message pour Claude Code

**16/12/2026 — T-070** · Aéronautique (Ctrl+5). Cinq onglets ajoutés au point de vol existant. Polaire à k saisi ou calculé, palier avec limite de décrochage, montée et descente par excès de puissance, virage coordonné et équilibre longitudinal. Les champs communs sont repris entre les onglets, les résultats sont recalculés en tâche de fond. Exemple modifiable par onglet. Voir ADR-036 et TEST_REPORT.md.

Moteur et contrôles numériques dans `aeronautics/{flight,performance}.py`, affichage et saisie dans `ui/screens/{aeronautics,flight_forms}.py`, catalogues FR/EN, tests dans `tests/aeronautics/test_performance.py` et `tests/ui/test_aeronautics.py`, captures par `scripts/screenshots.py --native --aero-only`, README FR/EN et docs/collaboration. Aucune nouvelle dépendance. Pour T-071, utiliser `Polar.drag_coefficient` et `level_flight`, avec la même masse volumique pour toute la courbe à altitude fixée. Ne pas tracer en palier les points sous Vs. Vérifier la réactivité des courbes et leurs exports en plus des valeurs ponctuelles. Démarrage depuis le raccourci installé à vérifier sur un poste doté du venv utilisateur.

**16/12/2026 — T-069** · Aéronautique (Ctrl+5, barre latérale et Ctrl+K). Atmosphère ISA en air sec de 0 à 20 km géopotentiels, viscosité de Sutherland, pression dynamique, Mach, Reynolds sur la corde, portance, traînée et finesse. Calcul en SI dans une tâche de fond. Exemple du §8.7 chargé sur demande. Voir ADR-035 pour les hypothèses et TEST_REPORT.md pour les vérifications.

Moteur dans `aeronautics/flight.py`, écran et navigation dans `ui/screens/{aeronautics,__init__}.py`, `assets/icons/aircraft.svg`, i18n FR/EN, tests dans `tests/aeronautics/test_flight.py` et `tests/ui/test_{aeronautics,palette}.py`, `scripts/screenshots.py --native --aero-only`, README FR/EN et docs/collaboration. Aucune nouvelle dépendance. Pour T-070, réutiliser `flight_point` et `GRAVITY_M_S2` sans assimiler le CL arrondi au palier. Graphiques, exports et bibliothèque restent dans T-071. Le lancement par le raccourci installé reste à vérifier quand l’environnement utilisateur sera disponible.

**16/12/2026 — T-068** · Maths → Algèbre (Ctrl+4). Palette de 14 touches, aperçu LaTeX conservé, tracé interactif d’une fonction réelle de x en tâche de fond et exports PNG/CSV. 1 001 points uniformes, coupures détectées sur les échantillons invalides, les changements de signe des dénominateurs et certains pôles. Les oscillations rapides et les ruptures entre points peuvent échapper au tracé.

Fichiers modifiés dans mathematics/plotting.py, ui/screens/maths.py, ui/science.py, tests/{mathematics,ui}/test_plotting.py, i18n FR/EN, scripts/screenshots.py, README FR/EN et docs/collaboration. Aucune nouvelle dépendance. Pour réexaminer le rendu, lancer `python scripts/screenshots.py --native --graph-only`. Le parcours Ctrl+4 fonctionne via le module de démarrage dans .venv. Il reste à vérifier le raccourci de l’installation utilisateur quand celle-ci sera disponible.

- B-004 : accord de Ketan reçu pour database/backups.py et tests de régression.
- Les remplacements contenant des antislashs passés par un script Python dans le shell Bash s'abîment : utiliser l'outil d'édition.
- Avec un modèle d'embeddings, la recherche renvoie toujours des passages : le « pas trouvé » dépend du seuil de `rag/assistant.py` (`MIN_SIMILARITY`), à mesurer pour tout nouveau modèle avec `scripts/eval_rag.py`.
- Un écran construit avant l'import ne voit pas les documents : l'écran Assistant se rafraîchit à la fin des tâches d'import (`TEXT_TASKS`).
- Les icônes d'un écran doivent être redessinées au changement de thème (`IconSet.apply`), sinon elles disparaissent en thème clair.

### Reprise de la revue T-080 (e6aa872)

- **MATH** · Le polynôme caractéristique est (2−λ)²−1. Orienter le cercle dans le sens trigonométrique pour obtenir +2π (−2π en sens inverse). Sommer de n = 1 à l’infini. Pour N = 100 000, l’encadrement intégral du reste entre 1/(N+1) et 1/N donne [1,64493406679822 ; 1,64493406689823], qui contient π²/6.
- **AERO** · Prendre h géopotentielle, γ = 1,4, gradient de −0,0065 K/m jusqu’à 11 km puis température constante. À 20 km, p = 5 474,885 Pa. À 65 m/s, q = 2 587,811 Pa, L = 11 738,31 N et mg = 11 767,98 N. Le C_L arrondi de la maquette donne un écart de 29,67 N. Tester le palier séparément avec C_L = mg/(qS). Pour la polaire, C_L optimal = √(C_D0/k), d’où 39,8895 m/s au niveau de la mer. Le facteur 2 suppose un virage coordonné en palier.
- **MECA** · Pour le degré 1 en statique plane, spécifier une articulation et deux appuis à réaction verticale (4 inconnues pour 3 équations indépendantes). Trois réactions uniquement verticales laissent une translation horizontale libre. Pour la console, 2 kN·m est la valeur absolue. Distinguer réaction et moment interne signé. Pour le rectangle, prendre l’axe central parallèle à b.
- **ELEC** · Diviseur à vide, condensateur initialement déchargé pour 1−exp(−1), sortie du passe-bas aux bornes de C sans charge. À la coupure, H = (1−i)/2. Le LC idéal donne 5 032,92 Hz.

### Message pour ChatGPT
- T-070 vérifiée. Le point de départ du lot B pour T-071 est la branche locale `codex/aeronautics`.
- La mesure initiale du lot F, T-112, KaTeX, Moodle et T-113 sont faits. Suite dans docs/prompts/PHASE_3_moteurs_scientifiques.md.

### À vérifier par Ketan
- Écran Assistant avec `qwen3.5:4b` : poser une question sur un vrai cours, cliquer sur une source, essayer « Arrêter » et Échap, « Expliquer une zone », et une question sans rapport avec les cours.

---

## Sessions précédentes (archive)

**16/12/2026 — T-067** · Maths (Ctrl+4) : 22 opérations dans les onglets Complexes et séries, Vecteurs et repères, Numérique. Fichiers mathematics/{calculus,tools,numerical}.py, ui/screens/{calculus,maths}.py, i18n, tests/{mathematics,ui}/test_tools.py, scripts/screenshots.py, README FR/EN, licences, ADR-034 et dépendances SciPy. Limites et extensions consignées dans T-118. Suite T-068.

**16/12/2026 — T-066** · Maths → Analyse (Ctrl+4) : dérivées, primitives, intégrales définies, doubles et curvilignes, EDO linéaires à coefficients et forçage constants, RK4 et graphique. Voir ADR-033 pour les bornes. Fichiers mathematics/calculus.py, ui/screens/calculus.py et maths.py, tests/mathematics/test_calculus.py, tests/ui/test_calculus.py, i18n, scripts/screenshots.py, README FR/EN. Suite T-067.

**16/12/2026 — T-065** · Maths (Ctrl+4) : équations de degré 1 ou 2, systèmes linéaires et matrices de taille maximale 6 × 6, étapes exactes de Gauss-Jordan. Spectre approché dès la taille 3. Fichiers mathematics/algebra.py, ui/screens/maths.py, ui/math_view.py, i18n, tests/mathematics/test_algebra.py, tests/ui/test_maths.py, scripts/screenshots.py, README FR/EN et ADR-032. Exemples réactivés. Suite T-066.


**16/12/2026 — T-064** · Maths (Ctrl+4) : saisie, multiplication implicite, copie LaTeX et fractions exactes en tâche de fond. Variables et égalités en aperçu. Modifications dans mathematics/expressions.py, ui/science.py, ui/screens/{__init__,maths}.py, i18n, tests/mathematics/test_expressions.py, tests/ui/test_{maths,palette,main_window}.py, scripts/screenshots.py, README, dépendances et licences. Prochain lot T-065.


**16/12/2026 — T-117** · Lot 0 disponible via `uv run python scripts/science_gallery.py` (--theme light ou dark, --language en). Fichiers mathematics/units.py, ui/science.py et science_gallery.py, i18n, scripts/science_gallery.py et screenshots.py, tests/mathematics/test_units.py et tests/ui/test_science.py, dépendances et licences. Exemple autonome, vitesse constante de 0 à 10 000 m/s, aperçu LaTeX indépendant du tracé. Intégration dans les futurs écrans à faire.


**16/12/2026 — T-113** · rag/assistant.py, tests/rag/test_assistant.py et scripts/eval_assistant.py. Filtre bge-m3 après restriction au périmètre. À valider sur de vrais cours, surtout les paraphrases.


**16/12/2026 — T-116** · B-004 corrigé dans database/backups.py via Path.resolve().as_uri(). Test de restauration ajouté dans tests/database/test_backups.py.

- 15–16/12/2026 — Claude Code — lot F, T-112, KaTeX et Moodle fusionnés sur main. Mesures dans TEST_REPORT.md.

- 15/12/2026 — Claude Code — phase 2, lot E : fournisseurs IA (interface Provider, Ollama local avec Stop et cohabitation avec Noor, test, téléchargement confirmé et libération de la mémoire dans les Paramètres) ; fusionné dans `main`, non poussé.
- 15/12/2026 — Claude Code — phase 2, lot D : recherche dans le texte des cours (FTS5, embeddings locaux, fusion RRF, Bibliothèque et Ctrl+K), `bge-m3` suggéré ; fusionné dans `main` avec le lot C2, non poussé.
- 15/12/2026 — Claude Code — phase 2, lot C2 : surlignage et annotations des PDF, texte des documents jamais lu comme du HTML ; fusionné dans `main` avec le lot D, non poussé.
- 15/12/2026 — Claude Code — phase 2, lot C : écran Bibliothèque, documents récents, deux correctifs de sécurité de l'aperçu Markdown ; fusionné dans `main`, non poussé.
- 15/12/2026 — Claude Code — phase 2, lot B2 : OCR, tableaux, chapitres, zones mathématiques, reprise, plus deux correctifs de sécurité ; fusionné dans `main` et poussé.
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
