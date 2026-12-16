# AeroStudy AI

> **Phase 3 sur 7 en cours.** Les laboratoires Maths et Aéronautique sont disponibles.

[English version](README.md)

AeroStudy AI est une application de bureau Windows (Python + PySide6) pensée pour aider un étudiant en école d'ingénieurs à réviser : bibliothèque de cours, assistant IA local qui cite ses sources, moteurs scientifiques déterministes (maths, aéronautique, RDM, électronique), flashcards à répétition espacée, examens blancs, planning et moyennes.

Je suis étudiant en 2e année à l'IPSA et je la construis d'abord pour mes propres révisions.

Principes : local et privé par défaut (IA locale via Ollama, aucune télémétrie), calculs faits par des moteurs déterministes et jamais par un modèle de langage seul, rien d'affiché à l'écran qui ne soit réel.

## Ce qui marche aujourd'hui

- Bibliothèque de cours avec extraction de texte, OCR, recherche et assistant local avec citations.
- Laboratoire **Maths** (Ctrl+4 par défaut) avec aperçu LaTeX, fractions exactes, équations, systèmes et matrices.
- Laboratoire **Aéronautique** (Ctrl+5 par défaut) avec atmosphère ISA et calcul des forces au point de vol.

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

**Outil pédagogique, non certifié pour la préparation de vols réels.** Le modèle suppose de l’air sec standard et des coefficients adaptés aux conditions saisies. Il ne prédit pas ces coefficients et n’impose pas le vol en palier. CL peut être négatif. La finesse est indéfinie si la vitesse ou CD vaut zéro.

## Captures

| Vue d'ensemble (sombre) | Paramètres (clair) |
|---|---|
| ![Vue d'ensemble, thème sombre](docs/screenshots/overview-dark-1280x800.png) | ![Paramètres, thème clair](docs/screenshots/settings-light-1280x800.png) |

![Palette de commandes, thème sombre](docs/screenshots/palette-dark.png)

Produites par `scripts/screenshots.py` sur un dossier de données neuf et vide.

## Feuille de route (prévue, pas encore faite)

| Phase | Contenu prévu |
|---|---|
| 3 | Suite des laboratoires de maths, aéronautique, RDM et électronique |
| 4 | Flashcards FSRS, fiches et exports, exercices, mode partiel |
| 5 | Notes et moyennes, planning, Pomodoro, import de calendrier (ICS), tableau de bord complet |
| 6 | Extensions facultatives : API OpenAI / Anthropic, voix, khôlle orale |
| 7 | Mesures de performance, packaging, documentation, première version publique |

Cahier des charges complet : [`docs/SPEC.md`](docs/SPEC.md) · architecture : [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) · état actuel : [`docs/collaboration/PROJECT_STATE.md`](docs/collaboration/PROJECT_STATE.md).

## L'installer (Windows)

Nécessite Windows 10/11 et [Python 3.13](https://www.python.org/downloads/windows/) avec le lanceur `py`. Clone ou télécharge ce dépôt, puis double-clique sur `Installer_AeroStudy.bat` (environ 80 Mo téléchargés depuis PyPI la première fois). Lance l'application par le raccourci ou `Demarrer_AeroStudy.bat`. `Diagnostic_AeroStudy.bat` écrit un rapport partageable sans secret ; `Desinstaller_AeroStudy.bat` garde tes données sauf si tu choisis de les supprimer. L'application tourne depuis le dossier cloné : ne le déplace pas après l'installation. Ollama et Tesseract sont seulement vérifiés, jamais installés.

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
