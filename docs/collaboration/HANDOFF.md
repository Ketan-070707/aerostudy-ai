# Passage de relais

> Réécrit à la fin de **chaque** session (garder seulement les 3 dernières sessions, archiver les précédentes en bas sous forme d'une ligne chacune).
> C'est le premier fichier que lit l'agent suivant.

---

## Dernière session

20/12/2026 — Codex sur codex/release-docs depuis d6f70e4. Travail local uniquement.

### Prochaine étape

Utiliser dist/review7. Les demandes de fusion #1 et #2 sont réservées à la revue de Ketan. Ne pas fusionner ni réécrire l’historique. Avant publication complète, terminer les essais sur compte Windows vierge et au casque, la vérification des attributions Chromium et la revue de la version complète.

### Message pour Claude Code

**20/12/2026 — T-106 et T-108** · review7 validé localement, quatre contrôles GitHub réussis.

installer/PACKAGE.md, docs/RELEASE_AUDIT.md et suivi. Seuls les correctifs approuvés ont été poussés sur codex/privacy-main et codex/privacy-preview. Les PR #1 et #2 restent ouvertes en brouillon. Aucun envoi de codex/release-docs.

**20/12/2026 — T-119 et T-108** · B-018 reproduit et corrigé. Correctifs de confidentialité envoyés en PR #1 et #2.

src/aerostudy/i18n/{fr,en}.json, tests/ui/test_library_screen.py et suivi. Deux PR en brouillon, aucun changement de main ni de preview/aerostudy-revision. Après accord complémentaire, seuls les deux libellés OCR ont été envoyés à la suite sur codex/privacy-preview. La branche locale conserve également le test de non-régression.

**20/12/2026 — T-108** · Deux correctifs de confidentialité validés localement pour les révisions distantes.

docs/RELEASE_AUDIT.md et suivi de collaboration. Les correctifs ignorés par Git sont dans dist/privacy-c356925/main.zip et preview.zip. Chacun vise sa seule révision. Aucun push, aucune réécriture. Voir le rapport de tests pour les trois contrôles du corpus.

**20/12/2026 — T-108** · Les 1 430 mêmes tests passent sur deux copies Git isolées sous Python 3.12 et 3.13.

docs/RELEASE_AUDIT.md, docs/THIRD_PARTY_LICENSES.md et suivi de collaboration. Vérification des 1 139 entrées du manifeste review6, des 176 commits accessibles à c4f2827 et du registre Qt WebEngine 6.140.0. Les contrôles sont locaux. Aucun push, aucune réécriture ni modification des sources de l’application.

**20/12/2026 — T-106** · Mise à jour review5 vers review6 validée sur profil fictif.

installer/PACKAGE.md, docs/RELEASE_AUDIT.md, docs/THIRD_PARTY_LICENSES.md et suivi de collaboration. Le dossier dist/review6 est le candidat local. Ancien exécutable et données de test conservés. Aucun changement de programme, aucune publication.

**19/12/2026 — T-107** · Contrôle des 66 liens locaux et des médias de présentation des deux README.

Suivi uniquement dans HANDOFF, PROJECT_STATE, TASKS et TEST_REPORT. Les deux README visent les mêmes médias et le même PDF d’exemple. La capture de khôlle montre la fenêtre de dialogue. Les dimensions dans les noms de fichier correspondent au scénario de capture, les pixels du fichier peuvent différer.

**19/12/2026 — T-108** · Audit étendu aux 173 commits accessibles à 1db438f et aux métadonnées des captures.

docs/RELEASE_AUDIT.md et quatre fichiers de suivi. Deux anciennes pièces identifiées restent à arbitrer. Le dernier paquet testé est review5. Aucun changement de programme, aucune diffusion.

**19/12/2026 — T-106** · Refus d’une mise à jour invalide et réinstallation de review5 vérifiés sur le profil fictif.

Seuls les quatre documents de suivi ont changé. Une copie jetable du manifeste indiquait une empreinte erronée pour AeroStudy.exe. Rejet confirmé avant changement de raccourci. Réinstallation du paquet original puis démarrage normal, sans reconstruction. Les trois versions installées pour la recette sont distinctes du profil utilisateur.

**19/12/2026 — T-119** · Reprise des révisions, notes et planning vérifiée. B-015 à B-017 corrigés dans les sources.

ui/sidebar.py et ui/screens/{assistant,exam_review,grades,oral_exam,score_input,sheets}.py. Libellés de groupes masqués sous 760 px de haut, commandes des fiches sur deux rangées si nécessaire, sélecteur de cours plus étroit et note lisible dans les deux thèmes. Tests UI assistant_screen, main_window, score_input, sheets et study_resume ajoutés ou complétés. Trois passages par review5 avec des profils fictifs. Détails et échecs intermédiaires dans TEST_REPORT. Les captures restent dans build.

**19/12/2026 — T-119** · Persistance de la fenêtre vérifiée sur deux lancements du binaire review5.

Recette locale uniquement. Fichiers modifiés dans docs/collaboration uniquement (TASKS, PROJECT_STATE, TEST_REPORT, HANDOFF). Profil applicatif jetable sur le compte courant. Aucun changement de code ni de paquet.

**19/12/2026 — T-108** · Paquet Windows review5 contrôlé, 1 419 tests réussis et 52 tests d’installation vérifiés sur le code final.

B-014 corrigé dans installer/hooks, package_entry.py et package_notices.py. Vérification du profil de compilation dans check_profile_paths.py et check_windows.ps1. Textes FSF dans installer/licenses, tests dans tests/installer/test_notices.py et test_profile_paths.py. Guides installer/PACKAGE.md, docs/RELEASE_AUDIT.md, docs/THIRD_PARTY_LICENSES.md et suivi de collaboration actualisés. Construction locale dist/review5, mise à jour depuis review4 et démarrage via la cible du raccourci de test réussis. L’audit de 169 commits à 71846a0 situe les deux anciennes pièces nominatives. Les profils et versions antérieurs ont été conservés.

**19/12/2026 — T-106** · Installateur Windows et mise à jour réelle de review3 vers review4 dans un profil de test.

installer/build_windows.ps1, check_windows.ps1, hooks, package_notices.py, prepare_folder.py, install_folder.ps1, PACKAGE.md, tests/installer et workflow manuel. B-013 corrigé, les 44 DLL héritées du PATH de compilation sont absentes de review4. Le nouvel installateur vérifie chaque fichier, maintient les versions côte à côte et ne remplace le raccourci qu’après un démarrage de contrôle. Test sous PowerShell 7 avec -LocalOnly. Le menu Démarrer réel, le compte Windows vierge et le workflow distant restent à vérifier.

**19/12/2026 — T-108** · Paquet review3 contrôlé et 1 399 tests réussis.

installer/package_notices.py, tests/installer/test_notices.py, installer/PACKAGE.md, docs/THIRD_PARTY_LICENSES.md et docs/RELEASE_AUDIT.md. La vérification compare les binaires livrés avec les entrées de compilation et le manifeste initial par chemin relatif. Les 72 fichiers natifs sans correspondance RECORD et les composants intégrés aux roues, notamment Qt, demandent une revue. Dossier dist/review3/AeroStudy local, non publié.

**19/12/2026 — T-107** · Démonstration actualisée avec la synthèse filtrée.

README.md, README.fr.md, docs/GUIDE.md, scripts/record_demo.py et docs/screenshots/revision.gif. La démo vérifie l’absence du pied de page avant toute modification des titres par le scénario.

**19/12/2026 — T-119** · B-012 corrigé pour la synthèse et le tableau, y compris via Noor.

revision/sheets.py, ui/screens/sheets.py, ui/noor.py et leurs tests. Détection sur au moins deux pages distinctes, numéro de page vérifié, même préfixe et même total. Aucun changement de la source, du détail ou des sélections. Une ligne unique ou sans pagination explicite est conservée.

**19/12/2026 — T-108** · Paquet review2 vérifié et suite finale de 1 382 tests réussie.

docs/RELEASE_AUDIT.md et collaboration. Construction avec les deux traductions corrigées, les contrôles intégrés et les notices. Fichiers locaux sous dist/review2/AeroStudy et rapports sous build, exclus de Git. Aucun service payant ni publication. B-012 reste ouvert.

**19/12/2026 — T-107** · Démonstration de la révision sur le PDF fictif, du premier import à la carte mentale.

README.md, README.fr.md, docs/GUIDE.md, docs/screenshots/revision.gif et scripts/record_demo.py. Démonstration avec un profil temporaire hors ligne. La phase de relecture modifie la fiche dans l’éditeur pour retirer les pieds de page de la synthèse, voir B-012. Installation et précautions de partage du diagnostic corrigées. Relire les deux guides avant publication.

**19/12/2026 — T-119** · Bibliothèque au singulier et libellés de stockage local corrigés en français et anglais.

src/aerostudy/ui/screens/library.py, i18n/fr.json et en.json, tests/ui/test_library_screen.py, scripts/screenshots.py. Le nouveau mode --library-only importe le PDF fictif hors ligne. B-011 corrigé. B-012, pieds de page dans les synthèses, observé pendant la démonstration.

**19/12/2026 — T-108** · Notices du paquet review1, réinstallation isolée et migration vérifiées.

installer/package_notices.py, build_windows.ps1, check_windows.ps1 et PACKAGE.md, tests/installer/test_notices.py, docs/THIRD_PARTY_LICENSES.md, RELEASE_AUDIT.md. Les notices disponibles sont comparées aux sources locales. Le dossier review1 a passé les contrôles du binaire. Les composants Qt, Chromium, codecs et binaires natifs, le compte Windows vierge et les anciennes images demandent encore une revue.

**19/12/2026 — T-106** · Contrôle Windows étendu et conservation des environnements incompatibles.

installer/install.ps1, build_windows.ps1, check_windows.ps1, package_entry.py, PACKAGE.md, tests/installer/test_installer_files.py et KNOWN_BUGS. Les caches des migrations ont révélé un chemin de profil dans les 14 fichiers .pyc du premier paquet local. Interdiction de le diffuser. La construction parallèle review1 et la réinstallation sur profil fictif sont à contrôler.

**19/12/2026 — T-119** · Générateur de documents fictifs vérifié en mode strict.

scripts/make_corpus.py, correction du typage Qt et Office et vérification des retours de sauvegarde PNG. Les fichiers suivis du corpus sont inchangés.

**19/12/2026 — T-108** · Audit de prépublication et brouillon de diffusion locaux.

docs/RELEASE_AUDIT.md, docs/RELEASE_DRAFT.md, capture de tableau de bord et corpus PPTX régénéré. Le chemin de profil et les métadonnées des versions historiques nécessitent une décision du mainteneur. Aucun secret opérationnel identifié par les motifs testés. Aucun push ni réécriture.

**19/12/2026 — T-107** · Documentation de validation en français et anglais.

README, guide de prise en main, architecture, ROADMAP, CHANGELOG, CONTRIBUTING, SECURITY et deux captures synthétiques. Parcours étudiant existant conservé, relecture par Ketan restante.

**19/12/2026 — T-106** · Paquet Windows de validation construit et démarré, installation indépendante à vérifier.

installer/build_windows.ps1, check_windows.ps1, package_entry.py, PACKAGE.md, tests/installer/test_upgrade.py, licences et workflow manuel sans publication. Dossier local dist/AeroStudy ignoré par Git. Pas d’installateur binaire validé. Vérifier fuseaux ICS non intégrés, fonctions scientifiques différées et mise à jour sur Windows vierge.

**19/12/2026 — T-105** · Mesures de démarrage, indexation et assistant local.

docs/PERFORMANCE.md et scripts/measure_desktop.py, différer show_static dans ui/screens/diagnostics.py. Des pauses de démarrage restent visibles. Noor non détecté.

**19/12/2026 — T-104** · Diagnostic et journal des pauses de la boucle Qt.

ui/performance, screens/diagnostics et assistant, main_window, ui/noor, traductions et tests/ui/test_performance. Échantillonnage toutes les 20 ms, journal au-delà de 100 ms entre deux battements. Un retard peut provenir de la mise en veille ou de la charge du système. Moyennes calculées en session sur les réponses de l’Assistant avec mesures disponibles. Statistiques de l’index et modèles Ollama locaux en tâche de fond.

**19/12/2026 — T-119** · Audit de vérité initial, B-005 et B-006 corrigés.

Parcours du lanceur sur profil temporaire, textes FR/EN de confidentialité, premier démarrage et diagnostic corrigés, avertissement dans screens/flashcards, README de phase mis à jour. Toutes les fonctions ne sont pas encore validées manuellement.

**19/12/2026 — T-103** · Interface locale Noor désactivée par défaut.

integrations/noor.py, ui/noor.py, main_window, settings, security/data_control, traductions, captures, tests/ui/test_noor.py et docs/integrations/noor.md. Accès temporaire depuis Confidentialité, jeton exclu des exports. Recherche lexicale et résumé limité aux séances du planning. Aucun changement dans Noor. T-101 et T-102 restent à essayer avec Ketan au casque.

**19/12/2026 — T-102 en revue** · Khôlle orale sur copie rendue, dictée locale avec relecture, une relance, corrigé et note indicative séparée du partiel.

ui/screens/exam_review.py et oral_exam.py, traductions, scripts/screenshots.py, tests/ui/test_oral_exam.py et README FR/EN. Réutilise les questions, les méthodes et evaluate de la copie. Les questions ouvertes sont auto-évaluées après affichage de la correction. La dernière réponse seule compte. Résultat éphémère, sans écriture sur la copie ni le profil. Test du lanceur à volume nul avec entrée synthétique, 16/20 après auto-évaluation. Reste à tester au casque avec une voix humaine.

**T-101 interruption** · Lecture avec micro sur confirmation, casque recommandé. Silero VAD hors ligne, fenêtre glissante de 384 ms, vérification tous les 128 ms lorsque le traitement suit. Modifications dans voice/recognition, ui/dictation, ui/screens/sheets, i18n, tests/ui/test_dictation.py, scripts/screenshots.py et README. 102 tests ciblés réussis. Écoute et sortie sonore physiques non validées.

**T-101 dictée** · voice/recognition, ui/dictation, ui/screens/assistant, traductions, scripts de capture, bench et installation, tests, pyproject et verrou, guides et licences. Tiny et base installés dans .venv pour le développement. Aucun son enregistré. Tester le matériel avec Ketan. ADR-060.

**19/12/2026 — T-101 en cours** · Lecture locale du texte brut des fiches avec la voix Windows WinRT de PySide6. Arrêt au clic, par Échap, à la modification ou à la sortie de l’écran.

ui/screens/sheets.py, ui/main_window.py, i18n FR/EN et tests/ui/test_sheet_voice.py. 56 tests réussis, voix simulée. WinRT prêt en fr_FR. Pas de micro, de modèle téléchargé ni de reconnaissance. Restent dictée, indicateur, coupure globale et interruption vocale.


**19/12/2026 — T-100 terminée** · Routage ponctuel, aperçu du corps JSON exact, accord à usage unique et badge payant. ADR-059.

ai/providers/online.py, rag/assistant.py, ui/consent.py, ui/screens/assistant.py, ui/main_window.py, traductions, scripts/screenshots.py, tests ai/ui et README FR/EN. Entrée et Envoyer restent locaux. Aucun résumé de profil joint aux requêtes payantes. L’utilisateur peut examiner les extraits et l’historique inclus avant chaque accord. 132 tests ciblés réussis. Lanceur testé sur profil temporaire, annulation et brouillon vérifiés. Contrôle visuel des dialogues en clair et du consentement en sombre. Fournisseurs simulés uniquement. Vérifier les prix et les modèles avant tout usage réel. Aucun changement de core, database ou thème.

**19/12/2026 — T-099 terminée** · Plafonds quotidien et mensuel, réservations, dépenses et diagnostic. Appels payants désactivés. ADR-058.

ai/budget.py, ai/providers/online.py, assets/pricing.json, ui/expenses.py, réglages, diagnostic, traductions, captures, tests ai/ui et README. Les plafonds en centimes sont nuls par défaut. Conserver api-budget.json séparément de SQLite. Toute interruption sans compte fiable maintient le montant réservé. Vérifier les prix avant activation. Contrôle local des estimations, sans garantie sur la facture du compte.

**19/12/2026 — T-098 terminée** · Fournisseurs OpenAI et Anthropic inactifs par défaut, clés Windows avec saisie masquée, vérification de l’écriture et de la suppression. ADR-057.

ai/providers/online.py, security/credentials.py, ui/api_keys.py, ui/screens/settings.py, traductions, scripts/screenshots.py, tests ai/security/ui, pyproject.toml et verrous, README FR/EN, licences. Les clés des deux comptes Windows restent hors des exports. Tests avec coffre et HTTPS simulés, aucun appel payant. Le lanceur a ouvert les réglages sur profil temporaire. Pas d’écriture dans le vrai coffre, pas de test de clé en ligne. Ne pas brancher de permission inconditionnelle dans l’application. Gérer les réservations et les interruptions dans T-099 avant T-100.

**19/12/2026 — T-097 terminée** · Résumé pédagogique dans le seul message système des requêtes Ollama locales vérifiées. ADR-056. 116 tests ciblés réussis.

Modifications dans ui/profile, ui/main_window, ui/screens/assistant, rag/assistant, ai/providers/ollama, traductions, tests ai/rag/ui et README. Aucun changement de core ou database. L’interface transmet des statistiques agrégées du thème sélectionné et le niveau enregistré. Aucun résumé dans les messages persistés. Vérification à chaque question, endpoint fixé et source :local, omission si incertitude ou contexte insuffisant. Scénario Qt sur PDF fictifs avec serveur simulé, y compris après passage à un modèle distant. Captures vérifiées. Compatibilité avec un vrai serveur local non testée ici.

**19/12/2026 — T-097 partielle** · Profil local depuis la vue d’ensemble, temps par matière, préférences et aperçu du chapitre. Aucune transmission du profil.

ui/profile.py, main_window, screens/assistant et dashboard, i18n, scripts/screenshots.py, tests/ui/test_learning_profile.py et README FR/EN. learning-preferences.json séparé de SQLite, écrit via QSaveFile. Le mode par défaut préserve le brouillon et les conversations existantes. Niveau affiché uniquement. Contrôle Ollama désactivé pour --planning-only. Sans changement de database/core. Aucun service réel dans ce lot.

**19/12/2026 — T-097 en cours** · Temps déclaré par matière et format des préférences locales.

revision/profile.py et tests/revision/test_profile.py. Semaines civiles locale et précédente, total cumulé, regroupement des variantes de casse et d’espaces. Seules les séances cochées et échues comptent.

**19/12/2026 — T-096 terminée** · Tableau de bord explicable, durées déclarées, planning, partiel, notes et maîtrise. Suite complète de 1 297 tests réussie.

ui/screens/dashboard.py et overview.py, ui/main_window.py, i18n, tests/ui/test_dashboard.py, scripts/screenshots.py et README FR/EN. Historique calculé depuis les séances cochées et échues, recalculé après édition. Partiel réel daté sans note, objectif affiché pendant une simulation active. Trois dernières erreurs de chapitre au plus, triées par maîtrise croissante parmi les chapitres dont la dernière réponse est incorrecte. Chaque conseil expose sa source. Vrai lanceur avec venv temporaire. Pas d’installation persistante. Vérifier la visibilité effective des bannières Windows sur la machine cible.

**19/12/2026 — T-096 en cours** · Temps déclaré des séances cochées et échues, par jour local.

revision/history.py et tests/revision/test_history.py. Découpage à minuit, durée prévue déclarée par la case terminée, sans déduire une activité du minuteur. Recalcul depuis planning.json après édition ou suppression.

**19/12/2026 — T-095 terminée** · Rappels au début des séances, icône Windows et silence en concentration.

ui/reminders.py, main_window, i18n et tests/ui/test_reminders.py. Scrutation toutes les 15 secondes durant la première minute, une seule notification par horaire pendant cette minute, aucune relance après concentration. Texte système générique. Test du vrai .bat avec venv et profil temporaires, sans modifier l’installation utilisateur.

**19/12/2026 — T-095 en cours** · Pomodoro réglable lié à la séance enregistrée et concentration plein écran. Les toasts restent dans le centre de notifications.

ui/pomodoro.py, ui/screens/planning.py, ui/notifications.py, traductions, tests/ui/test_pomodoro.py et scripts/screenshots.py. Chaque nouvelle phase attend un démarrage manuel. La séance reste à cocher explicitement. Parcours Windows validé via le module avec le Python du projet, le pythonw du lanceur installé est absent.

**19/12/2026 — T-095 en cours** · Grille hebdomadaire, déplacement et durée à la souris, édition et import ICS local avec confirmation.

ui/screens/planning et registre, i18n, tests ui/planning et palette, scripts/screenshots.py. planning.json indépendant de SQLite, écrit via QSaveFile. Les obligations importées remplacent les précédentes après validation.

**19/12/2026 — T-095 en cours** · Modèle de semaine modifiable.

revision/week.py et tests/revision/test_week.py. Les modifications et le remplacement des obligations sont validés avant application. Données locales horodatées en UTC.

**19/12/2026 — T-094** · Durées ICS, récurrences bornées et résolution des zones Windows via Qt.

revision/ics.py, ui/calendar_zone.py et tests associés. DAILY et WEEKLY avec COUNT ou UNTIL, INTERVAL, BYDAY et EXDATE. Limites de 4 096 occurrences et 3 660 jours par série. Séries sans borne, exceptions déplacées et règles mensuelles refusées. Tests avec heures françaises et planificateur.

T-094 · revision/replan.py et test_replan.py. À partir des séances terminées observées, remplace les créneaux échus sans validation, conserve les autres, retourne déplacements et chapitres non replacés. Test de répétition et saturation. Pas de modification des notes.

T-094 · La première version ICS limitée aux événements simples a été étendue dans a95aafb. Import avec confirmation dans le planning depuis e6056b7.

T-094 · revision/priority.py et test_priority.py. Urgence inverse des jours restants plafonnée à 1, coefficient, écart à la cible et chapitres admissibles restants. La note sert de repli sans maîtrise, puis la cible entière sans observation. Alternance si possible.

**19/12/2026 — T-094 en cours** · Proposition déterministe de créneaux libres, sans calendrier connecté. T-093 livrée dans 2216b98, statut synchronisé.

src/aerostudy/revision/slots.py, tests/revision/test_slots.py et documents de collaboration. propose_slots accepte des intervalles avec fuseau, des obligations, des réservations hypothétiques et une borne de reprise. Le demandeur choisit le nombre de séances et leur durée commune. Le résultat peut être incomplet si la capacité manque. Ni écriture de calendrier ni connexion aux données de notes.

**19/12/2026 — T-092 terminée** · Notes et progrès, import avec aperçu, projections et note minimale, absences, historique graphique et édition du préréglage. Voir ADR-055.

grades/book et imports, ui/screens/grades et grade_import, registre, i18n, tests grades, ui et palette, scripts/screenshots.py, README et docs/collaboration. Profil temporaire uniquement. Sauvegarder grades.json et grades.bak séparément de SQLite. Les imports ajoutent les lignes après aperçu, sans dédoublonnage. Pour T-094, lire le carnet via Store et isoler les hypothèses des résultats observés.

**19/12/2026 — T-091 terminée** · Moteur Python des moyennes et préréglage indicatif IPSA Aéro 2 S1. Parité sur les 15 scénarios T-090, import et export JSON des règles. Voir ADR-054.

grades/engine.py, rules.py, ipsa_s1.json, i18n, tests/grades/test_engine.py, README et docs/collaboration. Les données de référence JS restent inchangées. Le moteur est autonome, sans interface à ce stade. Grade.subject_code permet une affectation manuelle explicite, parse_score distingue une valeur vide du zéro. Les absences se traitent séparément en T-092.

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
- 19/12/2026 · Accord explicite de Ketan pour database sur T-089. Migration additive 0013 et modèle des tentatives, sans changement de core. Tests sur bases temporaires.
- T-097 · Reste à étudier le résumé dans le prompt avec une garantie de traitement local. Ne pas transmettre au fournisseur externe ou à un endpoint distant configurable. Vérifier le contexte et les tests avec faux fournisseur avant intégration.
- La mesure initiale du lot F, T-112, KaTeX, Moodle et T-113 sont faits. Suite dans docs/prompts/PHASE_3_moteurs_scientifiques.md.

### À vérifier par Ketan
- Écran Assistant avec `qwen3.5:4b` : poser une question sur un vrai cours, cliquer sur une source, essayer « Arrêter » et Échap, « Expliquer une zone », et une question sans rapport avec les cours.

---

## Sessions précédentes (archive)

- 19/12/2026 · T-090 · Référence JavaScript des notes (c86aa5a).
- 19/12/2026 · T-089 · Suivi des tentatives et exercices ciblés (5082a3b).
- 19/12/2026 · T-089 · Suivi des rappels FSRS (69cb07f).
- 18/12/2026 · T-089 · Maîtrise par chapitre (c6d651f).
- 18/12/2026 · T-088 · Correction et khôlle (91a9af6).
- 18/12/2026 · T-087 · Examens blancs avec reprise (11f89c2).
- 17/12/2026 · T-086 · Chronomètre et quiz sourcés (b6d0846).
- 17/12/2026 · T-085 · Modèles reproductibles et correction moteur (5549123).
- 17/12/2026 · T-084 · Exports des fiches (f238304).
- 17/12/2026 · T-083 fiches et carte mentale (ece48a5).
- 17/12/2026 · T-082 cartes sourcées et Anki (c521e7f).
- 17/12/2026 · T-081 flashcards FSRS (add1e48).
- 17/12/2026 · T-079 vérification locale des calculs (591e4d3).
- 17/12/2026 · T-078 éditeur électronique (5b9dc5f).
- 17/12/2026 · T-077 transitoires et diodes (5d20866).
- 17/12/2026 · T-077 phaseurs et Bode (12984c4).
**17/12/2026 — T-076** · Analyse nodale modifiée en courant continu, 826673e, ADR-039.
**17/12/2026 — T-075** · Éditeur graphique de poutre, 413f621.
**17/12/2026 — T-074** · Sections et contraintes, 576dc80.
**17/12/2026 — T-073** · Poutres et diagrammes, f532de0, ADR-038.
**17/12/2026 — T-072** · Torseurs et vérification ou résolution du PFS, 01adf01.
**17/12/2026 — T-071** · Courbes, profils et exports du laboratoire aéronautique, b807720.
**16/12/2026 — T-070** · Performances et équilibre longitudinal, 9a2ff7a. Voir ADR-036.
**16/12/2026 — T-069** · ISA, forces et point de vol, ae81267. Voir ADR-035.
**16/12/2026 — T-068** · Palette et tracé Maths avec exports, 0c884c5. Voir T-118 pour les limites.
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

## T-106 — 21 décembre 2026

Message pour Claude Code — installer/check_profile_paths.py, runner_wheel_files.json et tests/installer/test_profile_paths.py. À chaque changement de roue ou de Python, vérifier les SHA-256 des archives dans uv.lock, comparer les 36 membres et recompiler les deux __config__.py avec leurs chemins relatifs avant de renouveler les empreintes PYZ. Aucun renouvellement automatique.
