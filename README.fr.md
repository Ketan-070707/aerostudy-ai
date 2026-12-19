# AeroStudy AI

> **Phase 7 sur 7 en cours. La version Windows est en cours de vérification.** Les laboratoires Maths, Aéronautique, Mécanique et Électronique sont disponibles.

[English version](README.md)

AeroStudy AI est une application de bureau Windows (Python + PySide6) pensée pour aider un étudiant en école d'ingénieurs à réviser : bibliothèque de cours, assistant IA local qui cite ses sources, moteurs scientifiques déterministes (maths, aéronautique, RDM, électronique), flashcards à répétition espacée, examens blancs, planning et moyennes.

Je suis étudiant en 2e année à l'IPSA et je la construis d'abord pour mes propres révisions.

Principes : local et privé par défaut (IA locale via Ollama, aucune télémétrie), calculs faits par des moteurs déterministes et jamais par un modèle de langage seul, rien d'affiché à l'écran qui ne soit réel.

## Démonstration avec un cours fictif

[Guide de prise en main](docs/GUIDE.md) · [Feuille de route](ROADMAP.md) · [Performances mesurées](docs/PERFORMANCE.md) · [Sécurité](SECURITY.md)

Dans la bibliothèque, importe [le cours de mécanique](tests/fixtures/corpus/cm_mecanique_solide.pdf). Ouvre Fiches, choisis le document et génère une synthèse. Vérifie la référence de page et modifie le texte avant export. La synthèse et le tableau écartent les pieds de page numérotés qui se répètent sur plusieurs pages du PDF. Vérifie les extraits, car une mention isolée peut rester. La démonstration montre la relecture, le changement des titres, l’enregistrement puis la carte mentale. Les six étapes sont capturées dans l’application avec l’IA désactivée.

![Du PDF de mécanique à la carte mentale en six étapes](docs/screenshots/revision.gif)

Pour t’entraîner sans Ollama, ouvre **Partiels → Annales → Sujet libre**. Garde la question proposée sur le moment d’une force et clique sur **Commencer**. Réponds, puis choisis **Rendre la copie** et confirme. Dans **Correction → Khôlle orale**, tu peux saisir la réponse au clavier.

| Fiche avec aperçu | Question de khôlle |
|---|---|
| ![Fiche de mécanique](docs/screenshots/sheets-preview-light-1280x800.png) | ![Khôlle sur les moments](docs/screenshots/exam-spoken-dark-1920x1080.png) |

Ces vues proviennent de l’application avec des données d’essai. L’option voix s’installe séparément. [Noor](docs/integrations/noor.md) reste désactivé au démarrage. Le [paquet Windows](installer/PACKAGE.md) est en validation. Il reste à vérifier l’installation sur un compte Windows vierge.

## Ce qui marche aujourd'hui

- Bibliothèque de cours avec extraction de texte, OCR, recherche et assistant local avec citations.
- Laboratoire **Maths** (Ctrl+4 par défaut) avec aperçu LaTeX, fractions exactes, équations, systèmes et matrices.
- Laboratoire **Aéronautique** (Ctrl+5 par défaut) avec atmosphère ISA, forces, polaire, palier, montée, descente, virage et équilibre longitudinal.

- Une fenêtre principale avec thèmes clair et sombre, barre latérale repliable (Ctrl+B) et badge IA qui indique si un serveur Ollama local répond vraiment.
- Une vue d'ensemble avec l'état réel des services (IA, base, dossier de données) et des actions qui n'apparaissent que si elles servent.
- Un écran Paramètres (Ctrl+,) : général, apparence, IA locale (liste les modèles réellement installés), confidentialité, données et sauvegardes (sauvegarde et restauration depuis l'interface), raccourcis modifiables.
- Un assistant de premier démarrage : langue, thème, profil, détection d'Ollama et de Tesseract, choix du modèle.
- Une palette de commandes (Ctrl+K), l'aide des raccourcis (F1), des notifications.
- En coulisses : base SQLite locale (WAL) avec migrations Alembic, sauvegarde avant chaque migration, sauvegarde automatique quotidienne avec rotation ; réglages, journaux avec masquage des secrets, traductions français/anglais, tâches de fond annulables.
- Tests locaux sous Python 3.13 avec pytest, pytest-qt et Hypothesis. Vérification du code avec Ruff et Pyright.

### Essayer le laboratoire Maths

Saisis une expression puis appuie sur Entrée. Les boutons **Précédent** et **Suivant** permettent de parcourir les opérations du pivot de Gauss.

| Saisie | Résultat |
|---|---|
| `1/2 + 1/3` | 5/6 |
| `x² = 2` | Deux racines exactes, −√2 et √2 |
| `x+y=3; x-y=1` | x = 2 et y = 1 |
| `[2 1; 1 2]` | Rang 2, déterminant 3, inverse, valeurs propres 1 et 3 et vecteurs associés |

Une équation de degré 1 ou 2 à une inconnue, ou jusqu’à six équations linéaires à six inconnues. Utilise des coefficients rationnels et des parenthèses autour des produits au dénominateur, comme dans `x/(2*3)`. La résolution algébrique refuse les dénominateurs contenant une variable.

Pour une matrice de taille maximale 6 × 6, sépare les coefficients par des espaces et les lignes par des points-virgules. Écris les fractions sans espace. La réduction porte sur [A | I] pour les matrices carrées. Les valeurs et vecteurs propres sont exacts jusqu’à l’ordre 2 et approchés aux ordres 3 à 6. Les résultats numériques peuvent être sensibles aux arrondis près de valeurs propres multiples.

### Tracer une fonction

Dans **Maths → Algèbre**, sélectionne une expression puis clique sur **sin** pour l’entourer, ou clique sans sélection pour écrire entre les parenthèses. Essaie `2sin(x)`, `y = x²` ou `1/x`, puis **Tracer f(x)**. Modifie les bornes et valide avec Entrée ou **Actualiser**. La molette zoome et le glisser déplace la vue. PNG enregistre la vue, CSV les points de tout l’intervalle avec une ligne vide entre les branches détectées.

Une fonction réelle de x à la fois, angles en radians, 1 001 points uniformes entre deux bornes de −10⁶ à 10⁶ espacées d’au moins 10⁻⁶. Les valeurs non définies ou hors ±10¹² sont omises. Les variations rapides et certaines discontinuités peuvent être manquées. Réduis l’intervalle pour affiner le tracé.

### Analyse

Dans **Maths → Analyse**, choisis une opération puis **Charger un exemple** et **Calculer**. Les exemples sont modifiables.

| Opération | Exemple | Résultat |
|---|---|---|
| Dérivée | `x² sin(x)` | 2x sin(x) + x² cos(x) |
| Primitive | `x exp(x)` | (x − 1) exp(x) + C |
| Intégrale définie | `sin(x)` de 0 à `pi` | 2 |
| Intégrale double | `xy` sur [0,1]² | 1/4 |
| Intégrale curviligne | P = −y et Q = x sur (cos t, sin t), de 0 à 2π | 2π |
| Équation différentielle | y′ + y = 0 avec y(0) = 1 | exp(−x) |

Le moteur accepte des polynômes et des combinaisons limitées de sin, cos et exp à argument affine. Pour les intégrales doubles, il intègre d’abord en x entre deux bornes polynomiales en y de degré au plus 2. Pour les intégrales curvilignes, il calcule ∫ P dx + Q dy pour des champs polynomiaux de degré au plus 3 et des chemins simples paramétrés par t. Les dénominateurs doivent être des constantes rationnelles non nulles.

Les équations y′ + a y = c et y″ + a y′ + b y = c ont des coefficients et seconds membres constants. Les conditions initiales sont données en 0. Le tracé représente la solution numérique de Runge-Kutta à 1 024 pas. Le moteur compare sa valeur finale à la formule exacte. Les limites de taille et de précision sont détaillées dans [ADR-033](docs/collaboration/DECISIONS.md).

### Complexes, séries et trigonométrie

Dans **Maths → Complexes et séries**, choisis une opération dans la liste. Entre `(1+i)^2` pour voir les trois formes de 2i. Les racines n-ièmes sont proposées pour n de 1 à 12. Le bouton **Charger un exemple** remplit les champs de chaque outil.

- Taylor calcule un polynôme de degré 0 à 8 au centre choisi et évalue ce polynôme au point demandé.
- Les sommes connues couvrent les inverses de puissances entières de 2 à 8 et les séries géométriques de raison rationnelle de module inférieur à 1. Avec p = 2, la somme de 1/nᵖ vaut π²/6.
- La simplification accepte des expressions en sinus et cosinus à arguments affines. La résolution traite sin(x), cos(x) ou tan(x) égaux à un rationnel sur [0, 2π[. Par exemple, `sin(x)=1/2` donne π/6 et 5π/6.

### Vecteurs et repères

Sépare les composantes par des points-virgules. Pour le produit vectoriel, `1;0;0` et `0;1;0` donnent (0, 0, 1). Le gradient, la divergence et le rotationnel donnent une expression symbolique ainsi qu’une évaluation au point choisi. Essaie le rotationnel du champ `-y;x;0`.

Les rotations sont actives dans une base orthonormée directe. Inverse le signe de l’angle pour tourner le repère. En 3D, indique un axe non nul passant par l’origine. Les conversions fonctionnent dans les deux sens. Les coordonnées cylindriques sont (ρ, φ, z) et les sphériques (r, φ, θ), en radians. L’azimut φ est mesuré depuis +x vers +y et l’angle polaire θ depuis +z. Sur l’axe z, l’azimut est indéfini.

### Calcul numérique

Dans **Numérique**, cherche un minimum ou maximum sur un intervalle fermé pour un polynôme de degré au plus 3. Le moteur compare la recherche SciPy aux valeurs exactes aux bornes et aux points stationnaires. Il renvoie un point optimal en cas d’égalité.

Pour Lagrange et les splines cubiques naturelles, saisis 2 à 10 abscisses strictement croissantes et autant d’ordonnées. Sépare les valeurs par des points-virgules. Aucune extrapolation. Les données numériques sont rationnelles, de valeur absolue et dénominateur au plus 100 000. Le graphique montre 201 échantillons. Le contrôle exact de l’interpolation porte sur le point demandé.

### Essayer le laboratoire Aéronautique

Ouvre **Aéronautique** avec **Ctrl+5**. Les résultats se mettent à jour à chaque modification. Les nombres seuls utilisent les unités indiquées. Tu peux aussi saisir `5 km`, `234 km/h` ou `150 cm`.

| Saisie | Résultats |
|---|---|
| Altitude géopotentielle de 0 à 20 km | Température, pression, masse volumique, vitesse du son et viscosité dynamique selon Sutherland |
| Ajoute la vitesse vraie | Pression dynamique et Mach |
| Renseigne la corde de référence | Nombre de Reynolds |
| Renseigne la surface alaire, CL et CD | Portance, traînée et finesse, indépendamment de la corde |

Clique sur **Charger l’exemple** pour reproduire le point de vol du [§8.7](docs/SPEC.md) à 65 m/s au niveau de la mer. Avec 16,2 m², CL = 0,28 et CD = 0,035, tu obtiens 11,74 kN de portance, 1,47 kN de traînée et une finesse de 8,0. Essaie ensuite `5 km` en gardant les coefficients fixes. La portance passe à 7,05 kN.

**Outil pédagogique, non certifié pour la préparation de vols réels.** L’onglet **Point de vol** utilise l’air sec standard et les coefficients que tu saisis sans imposer le vol en palier. CL peut être négatif. La finesse est indéfinie si la vitesse ou CD vaut zéro.

#### Comparer les performances

Dans chaque onglet, **Charger l’exemple** remplit les champs visibles. Les paramètres communs sont repris quand tu changes d’onglet. Les vitesses sont des vitesses vraies. L’exemple de palier utilise 1 200 kg, 16,2 m² et un CL maximal de 1,5 au niveau de la mer.

| Onglet | Essai |
|---|---|
| Polaire | Saisis CD₀ = 0,025 et k = 0,045 ou sélectionne **Avec e et A** pour calculer k à partir de l’efficacité et de l’allongement. |
| Palier | À 65 m/s, le CL requis est de 0,28071 et la puissance nécessaire de 77,79 kW. La finesse maximale atteint 14,91 à 39,89 m/s. Le seuil de décrochage est à 28,12 m/s. |
| Montée et descente | À 65 m/s, essaie 100 kW utiles pour obtenir +1,89 m/s, puis 0 kW pour obtenir −6,61 m/s. La pente est mesurée par rapport à l’horizontale. |
| Virage | Pour un virage coordonné en palier à 60°, le facteur de charge vaut 2 et le seuil de décrochage passe à 39,77 m/s. |
| Équilibre longitudinal | Avec un centrage à 25 % de corde et un foyer à 35 %, la marge statique vaut +10 %. Compare le moment au centre de gravité au moment à ajouter pour obtenir l’équilibre. |

La polaire est supposée valable à configuration fixe. Les calculs de palier, de pente, de virage et d’équilibre refusent les vitesses inférieures au seuil de décrochage correspondant. L’approximation par excès de puissance utilise la traînée du palier et se limite ici à ±10°. Les positions sont mesurées depuis le bord d’attaque sur 0 à 100 % de la corde moyenne. Les moments cabreurs sont positifs. Le modèle ne vérifie ni les limites de structure ni la capacité réelle de propulsion. Voir [ADR-036](docs/collaboration/DECISIONS.md).

Dans **Polaire** ou **Palier**, charge un exemple. Le point vert indique la valeur saisie. Utilise la molette pour zoomer, déplace la vue à la souris et clique sur **Recadrer** pour revenir à la courbe entière. PNG enregistre la vue et CSV toutes les valeurs. En palier, les courbes commencent à la vitesse de décrochage.

Les deux Campus sont fictifs. Pour les [Caravan](https://cessna.txtav.com/en/turboprop/caravan) et [Grand Caravan EX-Pod](https://cessna.txtav.com/en/turboprop/grand-caravan-ex), seules la masse maximale au décollage et la surface alaire sont préremplies (Textron Aviation, versions terrestres, consulté le 17/12/2026). Charger un avion remplace les saisies après confirmation. Complète les champs manquants pour calculer un scénario pédagogique.

### Essayer la mécanique du solide

Ouvre **Mécanique** avec **Ctrl+6**. Chaque vecteur contient trois composantes séparées par des points-virgules, par exemple `0; -10 kN; 0`. Dans **Forces et moments** ou **Vitesses**, saisis les deux torseurs et le point B pour obtenir leur somme, leurs automoments et leur comoment. **Puissance** associe un torseur d’action et un torseur cinématique.

Dans **Équilibre (PFS)**, charge l’exemple puis remplace chaque `?` par la réaction affichée pour vérifier l’équilibre. Les coordonnées sont mesurées depuis une origine commune. De 1 à 24 actions sur un seul solide, une inconnue indépendante par composante cartésienne marquée. L’équilibre est exact pour les décimales saisies. Les résultats affichés sont arrondis à neuf chiffres significatifs. Une solution unique ne garantit pas la stabilité des appuis.

Dans **Poutre 2D**, charge l’exemple de 4 m puis modifie la force ou ajoute un élément. Utilise une articulation et un appui simple vertical à des positions distinctes, ou un encastrement. Le modèle accepte jusqu’à 24 éléments, dont les couples et les charges verticales uniformes sur une partie ou la totalité de la poutre. Les charges vers le bas sont négatives. Chaque diagramme donne le pic en valeur absolue avec son signe et sa première position. Pour une discontinuité, le CSV contient les deux limites à la même abscisse.

Dans **Sections et contraintes**, choisis une section puis un calcul. Les cotes sans unité sont en mm, la longueur de la barre en m, les modules en GPa. Les axes x et y sont centrés et respectivement horizontal et vertical. Le profilé en I a deux semelles identiques, le T une semelle supérieure. La torsion est limitée aux sections circulaires. Les chargements sont séparés, en élasticité linéaire et petites déformations. Les résultats ne vérifient ni le flambement ni la résistance à la rupture.

Pour dessiner la poutre, indique sa longueur, choisis un outil **+** et clique à l’abscisse souhaitée. Complète les efforts dans **Saisie numérique**. Fais glisser les appuis, forces et couples par pas de 1 % de la longueur. La position et les cotes sont à l’échelle. Les flèches indiquent la direction, leur longueur est fixe. Pour les charges superposées, les extrémités de charges réparties ou une position précise, utilise les champs numériques.

Au clavier, choisis le type puis **Ajouter** pour saisir une ligne complète. Sur le schéma, les flèches déplacent la sélection, **Suppr** la retire, **Ctrl+Z** annule et **Ctrl+Y** rétablit. Les boutons conservent jusqu’à 100 modifications pendant la session.

### Essayer l’électronique

Ouvre **Électronique** avec **Ctrl+7** et charge le pont diviseur. Saisis une branche par ligne, par exemple `R1 in out 1 kΩ`. Utilise des noms uniques, deux nœuds (masse obligatoire `0`) et une valeur SI ou une unité compatible. R, V, I, C, L désignent résistance, tension, courant, capacité et inductance. Un fil s’écrit `W1 a b`. Limite de 32 branches. Le courant de référence va du premier nœud vers le second. Une puissance négative indique un générateur.

En continu établi, les bobines idéales sont en court-circuit et les condensateurs ouverts. Pour Thévenin et Norton, retire la charge externe et renseigne les deux bornes dans l’ordre souhaité. Les composants conservés participent tous à l’équivalent. Une sortie de résistance nulle ne donne pas de courant de Norton fini.

Dans **Phaseurs et Bode**, charge le filtre RC. Les sources sont en valeurs efficaces. Ajoute une phase en degrés si nécessaire, par exemple `V1 in 0 1 V @30`. Sans bornes de sortie, l’application calcule seulement les phaseurs de tension et de courant à la fréquence choisie. Pour Bode, conserve une seule source de tension active, puis renseigne les deux nœuds de sortie. Les 161 points couvrent quatre décades autour de la fréquence saisie. Les résonances fines peuvent passer entre deux points. Le calcul refuse les systèmes singuliers ou mal conditionnés. Le CSV utilise des fréquences en Hz.

Dans **Transitoires**, choisis RC, RL ou RLC série et charge un exemple. Le circuit est au repos avant l’échelon. Compare la solution analytique et l’intégration numérique avec le curseur. La tension affichée est celle du condensateur ou, pour RL, de la bobine. L’export concerne la méthode choisie. En RLC, le modèle accepte ζ ≤ 1 000 et limite le tracé oscillatoire à huit périodes propres.

En **Courant continu**, essaie le montage Zener. La première borne est l’anode. Écris `D1 out 0 0,7 V` pour une diode de seuil 0,7 V et `Z1 0 out 5,1 V` pour un claquage à 5,1 V (seuil direct de 0,7 V). Quatre diodes maximum. Garde le port vide pour ces circuits non linéaires. Les résultats supposent un modèle à seuil sans fuite ni résistance dynamique.

Dans **Éditeur sur grille**, choisis un composant puis indique ses bornes A et B sur une ligne ou colonne, à trois cases au moins l’une de l’autre. Saisis la valeur puis clique sur **Appliquer**. Place les fils entre les bornes, ajoute la masse et nomme les nœuds. Les fils sont idéaux. Une extrémité ou un nœud marqué crée une jonction, un simple croisement ne relie pas les fils. Limite de 32 composants et 64 éléments au total.

La grille affiche le point de fonctionnement continu. Sélectionne une résistance pour examiner la loi d’Ohm et les bilans de nœud et de maille. Les flèches et Entrée remplacent la souris. Suppr retire la sélection, Ctrl+Z et Ctrl+Y annulent et rétablissent sur la grille. Les boutons d’ouverture copient le circuit vers une saisie textuelle indépendante. Les phaseurs sont réservés aux circuits linéaires.

Dans l’assistant, sélectionne une égalité numérique après la réponse et vérifie-la localement. Le badge couvre uniquement ce calcul exact. Contrôle séparément les unités, les variables et le raisonnement.

### Flashcards · Ctrl+8

Crée un paquet par matière et chapitre, puis une carte. Utilise […] pour un mot manquant, du LaTeX sans délimiteurs au verso pour une formule, ou une image PNG/JPEG de 5 Mo maximum au recto. Appuie sur Espace pour révéler puis sur 1 à 4 pour noter. La vue d’ensemble affiche les cartes dues. La rétention mesure les rappels réussis après la première présentation.

Sélectionne un paquet puis **Depuis un cours ou Anki**. Choisis une page ou une section, lis l’extrait (3 000 premiers caractères) et lance la génération avec un modèle de conversation Ollama local. Vérifie les réponses, coche les cartes à garder parmi les cinq propositions maximum et confirme. La source apparaît avec la réponse. Le modèle peut se tromper.

L’échange Anki utilise deux champs texte UTF-8. Importe jusqu’à 1 000 cartes par fichier (2 Mo, 10 000 caractères par champ). Les colonnes suivantes sont ignorées. Exporte vers un nouveau fichier CSV ou TSV. Images, calendrier, références et mise en forme sont exclus. Inspecte les fichiers de provenance inconnue dans un éditeur de texte avant toute ouverture dans un tableur.

### Fiches · Ctrl+9

Choisis un document, un chapitre détecté ou un passage surligné. Génère la fiche localement à partir des phrases du cours, ou écris en Markdown. Les titres structurent la carte mentale. La synthèse retient jusqu’à deux phrases par page ou section. Les filtres par mots-clés peuvent manquer des passages. Contrôle les références avant de réviser. Les exemples corrigés traitent uniquement les expressions numériques isolées. Les conversions utilisent les unités reconnues par le laboratoire. Génération et aperçu limités à 100 000 caractères. Les modifications non vides sont sauvegardées au changement de fiche ou à la fermeture.

Le bouton **Exporter** crée un nouveau PDF A4 paginé avec formules rendues, un fichier Word avec code LaTeX éditable, titres, listes et tableaux simples, ou un fichier Markdown avec le texte original. Contrôle les formules longues et les tableaux avant impression. Le PDF requiert QtWebEngine et KaTeX.

**Exercices** propose 11 modèles. Reprends le même chapitre et la même graine pour rejouer un exercice. Demande des indices ou saisis une valeur avec unité (tolérance 0,1 %), un nombre sans unité pour un scalaire adimensionnel ou un polynôme exact en x pour la dérivée. Barème sur un point, sans historique des notes.

Active le chronomètre avant de générer un calcul. **Questions de cours** utilise Ollama local sur les 3 000 premiers caractères de la page choisie. Compare la proposition du QCM ou de la question ouverte au passage source. Les suggestions IA restent sans note.

Dans Partiels, prépare un sujet libre ou vérifie les suggestions locales sur une annale et son corrigé. Valide les lignes avant de commencer. Le temps continue de courir après fermeture.

Rends ta copie pour ouvrir la correction. Évalue tes réponses ouvertes avec le corrigé et le barème pour obtenir la note pondérée sur 20. L’avis facultatif de l’IA locale ne change aucun point. Valide les révisions pour créer les flashcards et un planning dans Partiels (trois questions par jour). La khôlle écrite reprend tes questions sans modifier ta note.

La Vue d’ensemble indique les chapitres à retravailler après une réponse incorrecte et permet de lancer un nouvel exercice ciblé. Le suivi combine exercices et questions de partiel du même modèle. Les réponses perdent la moitié de leur poids tous les 30 jours. À partir de six réponses, le taux de l’erreur la plus fréquente sur les cinq dernières réponses est comparé aux cinq précédentes disponibles. Les flashcards se consultent par paquet dans Historique.

### Notes et progrès

Le [préréglage IPSA Aéro 2 S1](src/aerostudy/grades/ipsa_s1.json) reprend la [source JavaScript](https://github.com/Ketan-070707/moyennes-auriga-ipsa/blob/e771ae7a18426f37de7b209e205b6c41f7929ffa/moyennes-auriga-ipsa.user.js). Les règles sont modifiables et échangeables en JSON. Les notes manquantes sont exclues des moyennes provisoires. Aucune règle de validation officielle n’est déduite. Dans **Organiser → Notes et progrès**, saisis une note ou importe un relevé local. Double-clique sur une ligne pour rectifier son affectation. Le menu contextuel permet de modifier ou de supprimer une ligne.

- **Mes notes** accepte un CSV UTF-8 (virgule, point-virgule ou tabulation), la première feuille d’un classeur XLSX en valeurs seules ou un JSON contenant une liste d’objets, directement ou dans le champ `notes`. Limites de 5 Mo par fichier, 64 colonnes et 5 000 lignes dans le carnet. Associe au minimum les colonnes du libellé et de la note. Vérifie l’aperçu avant de confirmer l’ajout. Importer deux fois le même fichier ajoute les lignes deux fois.
- **Moyennes** distingue les résultats actuels et projetés. Les absences justifiées et injustifiées sont comptées séparément sans pénalité automatique. Les matières inconnues restent visibles et hors moyenne jusqu’à leur rattachement.
- **Simulation** calcule au centième la note minimale sur une épreuve supplémentaire, en incluant les hypothèses saisies avec le statut Simulation. Choisis une matière, une UE ou la moyenne du semestre.
- **Progression** trace la moyenne cumulée de la matière par ordre de date. **Règles** permet de modifier les poids, de charger un préréglage ou de l’exporter. Applique les changements pour recalculer les résultats.

Exemple de fichier JSON fictif compatible avec le préréglage, sans connexion à Auriga.

```json
{"notes":[{"libelle":"Ma211","type":"Partiel","note":12,"date":"2026-10-12"},{"libelle":"Ma211","type":"DS","note":"15,0","date":"2026-11-03"}]}
```

Le carnet local `grades.json` et sa version précédente `grades.bak` se trouvent dans le dossier de données affiché sur la Vue d’ensemble. Ils sont distincts des sauvegardes SQLite. Pour transférer les notes, copie également ces fichiers, application fermée. L’export des règles ne contient aucune note.

### Planning et tableau de bord

Dans **Planning**, ajoute une séance de 25 à 50 minutes. Déplace-la à la souris ou tire le bord inférieur pour ajuster sa durée. Ouvre la séance pour lancer le Pomodoro, régler les durées et passer en concentration. Chaque phase démarre sur commande. Le mode concentration coupe les alertes d’AeroStudy. Sous Windows, tant que l’application tourne, l’icône de notification donne accès au planning. Les rappels sont émis pendant la première minute d’une séance non cochée. Leur affichage dépend des paramètres de Windows.

L’import ICS local remplace les plages occupées après confirmation. Les répétitions quotidiennes et hebdomadaires doivent avoir une fin. Copie `planning.json` séparément des sauvegardes SQLite, application fermée.

La vue d’ensemble additionne les durées prévues des séances cochées une fois leur heure de fin passée. Elle répartit les minutes à minuit local. Modifier ou supprimer une séance modifie cet historique. Le temps du Pomodoro ne valide aucune séance automatiquement.

Dans le carnet, saisis un partiel daté sans note, hors simulation, pour afficher son compte à rebours. La vue d’ensemble distingue les notes datées de l’objectif du simulateur actif. La maîtrise moyenne donne le même poids à chaque chapitre évalué. Les suggestions retiennent jusqu’à trois chapitres dont la dernière réponse est incorrecte, par maîtrise croissante, ainsi que le prochain partiel.

### Profil pédagogique local

Dans la vue d’ensemble, ouvre **Profil pédagogique**. Le tableau regroupe les durées déclarées par matière pour la semaine en cours, la semaine précédente et l’ensemble du planning conservé. La casse et les espaces ne créent pas de matières distinctes.

Le mode pédagogique choisi s’applique aux nouvelles conversations. Il préserve le mode des conversations enregistrées et des brouillons en cours. Le niveau enregistré et les statistiques de l’exercice sélectionné sur l’accueil peuvent guider les réponses de l’assistant de cours. Le résumé utilise le taux de maîtrise, les effectifs et une erreur fréquente reconnue. Il exclut les réponses brutes, les noms de documents et le planning. L’assistant le réserve aux requêtes Ollama sur la machine, avec une source explicite `:local` et un modèle GGUF vérifié. Si la vérification échoue, si le serveur ne reconnaît pas cette syntaxe ou si le contexte manque de place, la question part sans résumé. Utilise une installation locale de confiance. Seuls les choix de mode et de niveau sont enregistrés dans `learning-preferences.json`, séparément de SQLite. Un fichier invalide ou modifié en dehors de l’application bloque l’écriture.

### Clés des API en ligne

Dans **Paramètres → IA locale → Clés des API en ligne**, sélectionne OpenAI ou Anthropic. Le champ masqué sert à enregistrer ou remplacer la clé dans le Gestionnaire d’identifiants Windows. L’application relit la valeur pour vérifier l’enregistrement sans afficher la clé ni tester sa validité auprès du fournisseur. **Oublier la clé** demande confirmation puis contrôle sa disparition.

Les clés sont liées au compte Windows sur ce PC, en dehors du dossier de données et de son export. Oublie les clés avant de supprimer ce dossier si tu veux aussi les effacer. Enregistrer une clé laisse le traitement local actif. Dans l’Assistant, **Envoyer** et Entrée utilisent toujours Ollama. Pour une seule question, choisis **API payante…**, sélectionne le fournisseur et saisis l’identifiant du modèle. Vérifie le destinataire, le corps JSON complet (consignes, historique retenu, extraits et question) et la réservation estimée. La clé sert uniquement à l’authentification. Coche la case puis clique sur **Envoyer une fois**. Refuser ou fermer conserve la question en brouillon. Une nouvelle demande exige un nouvel accord. Une interruption après envoi ne retire pas les données déjà transmises.

### Dépenses API

Dans **Paramètres → IA locale → Dépenses API**, fixe deux plafonds en USD. Ils sont communs aux fournisseurs de ce dossier de données et valent zéro au départ. Le budget se calcule par jour et par mois civils locaux, à la date de départ de la requête. Enregistrer de nouveaux plafonds conserve les dépenses.

AeroStudy refuse une demande si sa réservation dépasse le disponible. Le coût estimé utilise les jetons annoncés et les tarifs texte standard du fichier [pricing.json](src/aerostudy/assets/pricing.json). Une demande interrompue sans compte fiable reste réservée. Les modèles absents utilisent les tarifs maximaux de la table. Le suivi local dans `api-budget.json` ne couvre ni les autres applications ni les écarts de facturation du fournisseur. Conserve ce fichier en changeant de dossier de données.

## L'installer (Windows)

Nécessite Windows 10/11 et [Python 3.13](https://www.python.org/downloads/windows/) avec le lanceur `py`. Clone ou télécharge ce dépôt, puis double-clique sur `Installer_AeroStudy.bat`. L’installateur lance l’application. Pour les démarrages suivants, utilise le raccourci ou `Demarrer_AeroStudy.bat`. Relis le rapport de `Diagnostic_AeroStudy.bat` avant tout partage. Il peut contenir des chemins personnels et des extraits de journal. `Desinstaller_AeroStudy.bat` garde tes données sauf si tu choisis de les supprimer. L'application tourne depuis le dossier cloné : ne le déplace pas après l'installation. Ollama et Tesseract sont seulement vérifiés, jamais installés.

## Lancer en développement

Nécessite Windows 10/11, Python 3.13 (3.12 pris en charge) et [uv](https://docs.astral.sh/uv/). Ollama est facultatif : sans lui, l'application indique que l'IA locale n'est pas disponible.

```powershell
uv sync
uv run aerostudy
```

Vérifications :

```powershell
uv run ruff check .
uv run ruff format --check .
uv run pyright
uv run pytest -q
```

## Méthode de travail

Je développe ce projet avec deux assistants IA, **Claude Code** (développeur principal) et **ChatGPT** (relecteur et développeur d'appoint sur ses propres branches `codex/`). J'écris le cahier des charges, je prends les décisions, je relis et je fusionne.

Les règles communes sont dans [`CLAUDE.md`](CLAUDE.md) et [`AGENTS.md`](AGENTS.md). Le relais entre les sessions passe par [`docs/collaboration/`](docs/collaboration/) : état du projet, tâches, décisions (ADR), bugs connus, rapports de tests et note de passage de relais écrite à la fin de chaque session.

## Licence

MIT — voir [`LICENSE`](LICENSE). Composants tiers (police Inter, icônes Lucide, bibliothèques Python) : [`docs/THIRD_PARTY_LICENSES.md`](docs/THIRD_PARTY_LICENSES.md).

## Dictée française locale sous Windows

Dans Fiches, « Lire à voix haute » lit le texte brut avec la voix Windows locale, balises et formules comprises. Échap arrête la lecture. Ce bouton n’utilise pas le micro.

Avec l’option voix installée, **Lecture avec micro…** permet aussi d’interrompre la fiche en parlant. Mets un casque pour éviter que la synthèse soit elle-même détectée. Confirme **Activer le micro et lire** pour commencer. Le détecteur analyse des fenêtres de 384 ms en mémoire, sans transcrire tes paroles. La fin de lecture, une prise de parole détectée, Échap ou Ctrl+Alt+M coupe la lecture et le micro. Des voix en arrière-plan peuvent aussi l’interrompre.

Depuis la racine du projet, dans PowerShell avec uv, installe l’option voix puis le modèle voulu. Les téléchargements se font depuis PyPI et Hugging Face. Les poids Systran restent dans le dossier voice-models de l’environnement virtuel. Compte environ 78 Mo pour tiny ou 148 Mo pour base, en plus des dépendances. Les empreintes SHA-256 sont vérifiées avant installation. Remplace tiny par base pour installer le second modèle.

```powershell
uv sync --locked --extra voice
.venv/Scripts/python scripts/install_voice_model.py tiny
.venv/Scripts/python -m aerostudy
```

Dans Assistant, après import d’un cours, clique sur **Dicter**, choisis le modèle puis **Activer le micro**. Le micro par défaut doit accepter le format mono 16 kHz, 16 bits. **Couper et transcrire** arrête le micro avant la transcription. La capture s’arrête aussi après 30 secondes. Échap ou Ctrl+Alt+M pendant l’écoute annule la capture. L’application n’écrit aucun fichier audio. Vérifie le texte ajouté au brouillon avant de l’envoyer. La dictée ne contacte aucun service. L’installation standard par lot Windows reste sans cette option.

## Khôlle orale

Dans **Partiels**, ouvre le corrigé d’une copie rendue et choisis **Khôlle orale**. Windows lit une question à la fois. Échap interrompt la lecture. **Dicter** ouvre la dictée locale et demande d’activer le micro. Relis le texte, notamment les unités et les choix de QCM, puis clique sur **Répondre**. La saisie au clavier reste disponible.

Après une erreur ou pour une question ouverte, une relance propose un indice. Seule ta dernière réponse compte. Les exercices et les QCM reprennent le barème de la copie. Pour une question ouverte, compare ta réponse au corrigé et saisis tes points. La note indicative sur 20 reste dans la fenêtre. Elle ne modifie ni la copie ni le profil.
