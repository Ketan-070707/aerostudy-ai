# Guide de démarrage — AeroStudy AI avec Claude Code

Ce kit sert à faire développer AeroStudy par Claude Code (et ChatGPT en appui) proprement, phase par phase, sans perdre le fil d'une session à l'autre.

## Ce que contient le kit

| Fichier | Rôle |
|---|---|
| `CLAUDE.md` | Les règles permanentes. Claude Code le relit au début de chaque session. |
| `AGENTS.md` | Les mêmes règles pour ChatGPT / Codex, plus leur façon de travailler. |
| `docs/SPEC.md` | Ton cahier des charges restructuré : périmètre v1 / plus tard par module, critères d'acceptation, valeurs de référence pour les tests, décisions techniques par défaut, licences. |
| `docs/prompts/PHASE_0…7` | Un prompt par phase, prêt à coller. |
| `docs/prompts/PROMPTS_UTILES.md` | Reprise de session, bug, revue visuelle, audit, prompts pour ChatGPT… |
| `docs/collaboration/` | La mémoire partagée du projet : état, tâches, décisions, passage de relais, bugs, résultats des tests. |
| `docs/design/` | Tes maquettes et les jetons de design (couleurs, tailles) mesurés dessus. |
| `.gitignore` | Empêche de commiter secrets et données personnelles dès le premier jour. |

## Ce qui a changé par rapport à ton cahier des charges

- **Rien n'a été retiré.** Chaque module a maintenant une v1 réaliste, une liste « plus tard » et des critères vérifiables.
- **Ordre des phases** : les moteurs scientifiques passent avant les exercices (phase 3 au lieu de 4), parce que les corrigés d'exercices sont calculés par ces moteurs.
- **Phase 0 ajoutée** : inspection de ta machine et de tes dépôts, et validation des choix techniques avant d'écrire du code.
- **Valeurs de référence** pour les tests (ISA, point de vol de ta maquette, poutre de ta maquette, circuits, intégrales, moyennes…), calculées et vérifiées.
- **Ce que j'ai repris de tes dépôts** : l'installation de Noor (`.bat` → PowerShell → venv), son stockage des clés, son budget API, ses réglages Ollama testés sur ton PC ; les règles de calcul de `moyennes-auriga-ipsa` comme préréglage, avec des tests qui comparent le Python au JavaScript.
- **Points de vigilance ajoutés** : licence de PyMuPDF (AGPL), licence de Piper, pas de PyTorch, une seule IA chargée à la fois (même modèle que Noor si les deux tournent), citations jamais inventées, Auriga uniquement par import de fichier.

## Avant de commencer (une seule fois)

1. **Logiciels** sur ton PC :
   - Python 3.13 depuis python.org (décision de phase 0, ADR-004) (coche « py launcher » et « Add to PATH ») ;
   - Git for Windows (Claude Code s'en sert pour son terminal Bash) ;
   - Ollama (tu l'as déjà pour Noor) ;
   - Tesseract OCR avec la langue française (utile dès la phase 2 ; la phase 0 te dira comment) ;
   - Node.js : facultatif, sert en phase 5 pour comparer tes moyennes au script JavaScript.
2. **Dossier du projet** : crée par exemple `C:\Users\<toi>\Projets\aerostudy-ai`. Évite un dossier synchronisé par OneDrive (souvent « Documents » ou « Bureau ») : la synchronisation se bat avec Git et l'environnement Python.
3. **Copie le contenu du kit** dans ce dossier (les fichiers et le dossier `docs/` à la racine, pas le dossier du kit lui-même). Le PDF des maquettes est déjà dans `docs/design/`.
4. **Ouvre l'app Claude desktop**, onglet **Code**, et choisis ce dossier.
5. **Installe les plugins** (bouton **+** → Add plugins, ou en tapant les commandes) :
   ```text
   /plugin install superpowers@claude-plugins-official
   /plugin install pyright-lsp@claude-plugins-official
   /plugin install context7@claude-plugins-official
   /plugin install security-guidance@claude-plugins-official
   /plugin install commit-commands@claude-plugins-official
   /plugin install claude-md-management@claude-plugins-official
   ```
   Pour `pyright-lsp`, il faut aussi `pip install pyright`.
6. **Computer use** (facultatif, pour les tests « comme un utilisateur ») : active-le dans les réglages de l'app desktop.

## Comment travailler, session après session

1. **Phase 0** : colle `PHASE_0_inspection_architecture.md`. Lis attentivement son plan (décisions, licence, réutilisation de Noor), corrige ce qui ne te va pas, puis valide.
2. **Chaque phase suivante** : colle le prompt de la phase au début. Claude Code propose un plan pour le premier lot ; tu valides ; il code, teste, vérifie, met à jour les fichiers de collaboration et te fait un rapport.
3. **Une session = un lot.** Pour le lot suivant, ouvre une nouvelle session (contexte propre) et colle le prompt « Reprendre le travail » de `PROMPTS_UTILES.md`. `HANDOFF.md` fait le lien.
4. **Entre deux sessions, teste toi-même** : lance l'app, essaie ce qui vient d'être fait, et signale les bugs avec le prompt « Signaler un bug ».
5. **Si l'usage arrive à sa limite** en pleine session : prompt « S'arrêter proprement ». Rien n'est perdu.
6. **Tous les 2-3 lots** : prompt « Audit de vérité ». Ça évite d'empiler des fonctionnalités « presque finies ».

## Avec ChatGPT

- Rôle principal conseillé : **relecteur** (prompt 8 de `PROMPTS_UTILES.md`) sur chaque branche avant fusion, et **second avis** sur les formules physiques.
- Rôle secondaire : développer un module isolé sur une branche `codex/…` (l'électronique en phase 3, les notes en phase 5, par exemple), jamais en même temps que Claude Code sur les mêmes fichiers.
- C'est toi qui fusionnes dans `main`, après relecture.

## GitHub

- Crée le dépôt `aerostudy-ai` en **privé** au début ; passe-le en public en phase 7, quand la documentation et l'audit de l'historique sont faits.
- Claude Code commite, mais ne pousse que quand tu le lui demandes.

## Rappel important

Les maquettes contiennent des données fictives (8 h 25, 68 %, J-2…). L'app doit reproduire leur **design**, jamais leurs chiffres : tant qu'il n'y a pas de vraies données, elle affiche des états vides.
