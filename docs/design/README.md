# Design — références et jetons

## Les maquettes

`AeroStudy_AI_References_visuelles.pdf` contient 6 maquettes conceptuelles (données fictives) :

| Page | Écran | Module | Phase |
|---|---|---|---|
| 1 | Tableau de bord (Vue d'ensemble) | DASH | 1, complété en 5 |
| 2 | Assistant de cours : document et conversation côte à côte | BIB + IA | 2 |
| 3 | Laboratoire aéronautique : paramètres, résultats, polaire, puissance nécessaire | AERO | 3 |
| 4 | Laboratoire mécanique : éditeur de poutre, diagrammes T et M | MECA | 3 |
| 5 | Flashcards : paquets, carte question / réponse, 4 boutons | FLASH | 4 |
| 6 | Planning hebdomadaire | PLAN | 5 |

Règles :
- Reproduire **le design**, jamais les chiffres (8 h 25, 68 %, J-2, 24 cartes… sont fictifs).
- Les « références externes » citées en bas des pages (StudyTrace, DocGPT, OpenVSP, StructForge, Aura Study Companion, StudyFlow) sont des inspirations. On ne copie ni leur interface ni leurs ressources.
- Les écrans sans maquette (Bibliothèque, Maths, Électronique, Fiches, Exercices et partiels, Notes, Paramètres, Confidentialité, Diagnostic) suivent le même langage visuel.

## Jetons de design

### Thème sombre (mesuré sur les maquettes)

| Jeton | Valeur | Usage |
|---|---|---|
| `bg.app` | `#101827` | Fond de la zone de contenu |
| `bg.sidebar` | `#111B2B` | Barre latérale |
| `bg.card` | `#182336` | Cartes |
| `bg.elevated` | `#202D41` | Champs de saisie, élément de navigation actif, badges, pastilles |
| `bg.hover` | `#253246` | Survol |
| `border` | `#314158` | Bordures, séparateurs, fond des barres de progression, grille des graphiques |
| `text.primary` | `#F1F5FC` | Titres et texte principal |
| `text.secondary` | `#A6B4C9` | Libellés, sous-titres, légendes |
| `accent` | `#69A5FF` | Barre de l'élément actif, liens, heures, courbe principale |
| `primary` | `#3475D8` | Logo ; boutons principaux (voir contraste ci-dessous) |
| `success` | `#59D6A5` | « IA locale active », progression bonne, courbe secondaire |
| `warning` | `#F4B96A` | Matière à renforcer, attention |
| `danger` | `#F87171` | Erreurs (absent des maquettes, proposé) |

### Thème clair (proposé à partir de la page des maquettes, à valider visuellement)

| Jeton | Valeur |
|---|---|
| `bg.app` | `#F2F5F9` |
| `bg.sidebar` | `#FFFFFF` |
| `bg.card` | `#FFFFFF` |
| `bg.elevated` | `#EEF2F7` |
| `bg.hover` | `#E6ECF3` |
| `border` | `#DCE1E8` |
| `text.primary` | `#142033` |
| `text.secondary` | `#465974` |
| `accent` | `#2563C9` |
| `primary` | `#2F6BD0` |
| `success` | `#167A55` (au lieu de `#18805A` : 4,37 sur `bg.elevated`, sous AA ; corrigé au lot B1) |
| `warning` | `#A15C07` |
| `danger` | `#B91C1C` |

### Contrastes vérifiés (ratio WCAG)

- Sombre : texte principal sur carte 14,4 ; texte secondaire sur carte 7,5 ; accent sur carte 6,3 ; succès sur `bg.elevated` 7,7 ; avertissement sur carte 9,0 ; danger sur carte 5,7.
- Blanc sur `#3475D8` = 4,49 : juste sous le seuil AA de 4,5 pour du texte normal. Pour les boutons, utiliser `#2F6BD0` (5,1), visuellement presque identique.
- Clair : texte principal sur blanc 16,4 ; secondaire sur blanc 7,1 ; accent 5,7 ; succès 5,3 (4,7 sur `bg.elevated`) ; avertissement 5,2 ; danger 6,5.

### Typographie

- Police : Inter (SIL OFL, embarquée), repli Segoe UI.
- Titre d'écran : 22-24 px, gras · titre de carte : 13-14 px, semi-gras · chiffre clé (KPI) : 24-28 px, gras · texte : 13 px · légende : 11-12 px · intitulé de groupe de la barre latérale : 10-11 px, majuscules, espacement des lettres augmenté.

### Espacements et formes

- Grille de 8 px ; marge intérieure des cartes 16 px ; espace entre cartes 16 px.
- Rayons : cartes 10 px, champs et boutons 6-8 px, badges 6 px.
- Barre latérale ≈ 220 px dépliée ; élément actif = fond `bg.elevated` + barre verticale de 3 px en `accent` à gauche.
- Bordures fines (1 px `border`), ombres très légères ou absentes en sombre.

### Composants vus dans les maquettes

- **Carte KPI** : libellé (semi-gras), grand chiffre, légende secondaire.
- **Badge d'état** en haut à droite (« IA locale active ») : fond `bg.elevated`, texte `success`. Il doit refléter l'état réel.
- **Barres de progression** fines : piste `border`, remplissage `warning` / `accent` / `success` selon le niveau.
- **Pastilles de durée** (« 30 à 45 min ») : fond `bg.elevated`, texte `accent`.
- **Graphiques** : courbe `accent` ou `success`, points visibles, grille horizontale discrète, axes en `text.secondary`.
- **Bouton principal** pleine largeur dans les panneaux de paramètres (« Calculer les performances »).
- **Carte de flashcard** : étiquette QUESTION / RÉPONSE en petites majuscules, quatre boutons de notation en bas.
- **Calendrier** : colonnes par jour, blocs de session colorés par matière, bloc « PARTIEL » mis en évidence.
