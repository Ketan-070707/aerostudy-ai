# Rapport de tests

> Une entrée par session, la plus récente en haut. **Uniquement des résultats réellement obtenus**, avec la commande exacte.
> Un test non exécuté s'écrit « non exécuté », jamais « OK ».

---

## Modèle d'entrée

### <date> — <agent> — branche `<branche>` — commit `<hash court>`

| Vérification | Commande | Résultat réel |
|---|---|---|
| Lint | `ruff check .` | … |
| Formatage | `ruff format --check .` | … |
| Types | `pyright` | … |
| Tests | `pytest -q` | X passés, Y échoués, Z ignorés (durée) |
| CI GitHub | — | verte / rouge / non poussée |

**Vérification visuelle** : écrans capturés, comparés à quelle maquette, défauts trouvés et corrigés.

**Mesures** (si faites) : démarrage, RAM au repos, RAM avec modèle, premier token, rappel à 5 du RAG… avec la configuration.

**Remarques** : tests ajoutés, tests désactivés et pourquoi.

---

## Historique

Aucune session de code pour l'instant.
