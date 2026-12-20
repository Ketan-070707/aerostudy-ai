# Interface locale pour Noor

Dans AeroStudy, ouvre **Paramètres → Confidentialité → Activer Noor pour cette session**. Au démarrage, aucun port n’est ouvert pour Noor. Le service écoute uniquement sur `127.0.0.1`, sur un port choisi par Windows. Les appels ne nécessitent ni Ollama ni accès à Internet. Le dépôt Noor reste indépendant.

## Accès

AeroStudy crée `%APPDATA%\AeroStudy\noor_api.json` dans le dossier de données actif, avec deux champs, `port` (entier) et `token` (secret aléatoire de 32 octets encodé en base64url). Le dossier peut être redirigé par `AEROSTUDY_DATA_DIR`. Tout processus capable de lire le fichier peut utiliser ces droits, notamment lire des passages de cours. Ne copie pas le jeton dans un journal ou un dépôt. Il est exclu des exports. Désactiver Noor ou fermer normalement AeroStudy retire le fichier et révoque le jeton. Les tâches en cours reçoivent une demande d’annulation. Les fiches déjà enregistrées restent présentes. Après un plantage, si le fichier bloque le démarrage, ferme toutes les instances et renomme le fichier résiduel avant de réessayer.

Chaque requête utilise POST, le chemin exact sans paramètres, un corps JSON UTF-8 de 1 à 4096 octets, `Content-Type: application/json`, un Content-Length et `Authorization: Bearer <token>`. Les requêtes avec Origin, un autre Host ou un encodage de transfert sont refusées. Aucun cookie. Le port et le secret changent d’une activation à l’autre (un port peut être réutilisé).

| Chemin | Corps | Résultat |
|---|---|---|
| /search | `{"query":"moment"}` | `hits`, au plus cinq résultats lexicaux avec document_id, title, ref et snippet. Recherche de 1 à 200 caractères. |
| /reviews | `{}` | `sessions`, dix prochaines séances non terminées du planning, start UTC ISO 8601, minutes, subject et chapter. |
| /progress | `{}` | `planned` séances inscrites, `completed` séances cochées et `minutes` correspondantes. Aucun profil individuel de maîtrise. |
| /sheets | `{"document_id":1}` | HTTP 202 avec `id` de tâche. Utilise un identifiant obtenu avec /search. Une fiche courte extraite des sources est enregistrée dans Fiches. |
| /jobs | `{"id":1}` | `state` parmi pending, running, succeeded, failed ou cancelled. `sheet_id` en cas de succès. Une création à la fois, 32 derniers identifiants de la session. |
| /focus | `{"subject":"Mécanique"}` | `{"ok":true}` après démarrage du minuteur de 25 min. Sujet de 1 à 120 caractères. Aucun ajout au planning. |
| /exercise | `{"topic":"moment"}` | `{"ok":true}` après ouverture au premier plan et lancement de la génération. |

Thèmes acceptés pour /exercise : moment, transport, beam, isa, lift, divider, mna, derivative, integral, system, rotation. Une notification signale dans AeroStudy les actions déclenchées. Un exercice avec réponse en cours est préservé.

Les réponses réussies utilisent HTTP 200 sauf création asynchrone. Erreurs possibles : 400 entrée invalide, 401 jeton absent ou invalide, 403 accès interdit, 404 route ou tâche inconnue, 409 action incompatible avec le travail en cours, 503 indisponibilité. Ne pas répéter automatiquement une commande d’écriture après une perte de connexion.

## Exemple de client Python avec httpx

```python
import json
import os
from pathlib import Path
import httpx

folder = Path(os.environ.get("AEROSTUDY_DATA_DIR") or Path(os.environ["APPDATA"]) / "AeroStudy")
info = json.loads((folder / "noor_api.json").read_text(encoding="utf-8"))
port = info["port"]
if type(port) is not int or not 1 <= port <= 65535:
    raise ValueError("Port invalide")
with httpx.Client(
    base_url=f"http://127.0.0.1:{port}",
    headers={"Authorization": "Bearer " + info["token"]},
    trust_env=False,
    follow_redirects=False,
    timeout=6,
) as client:
    result = client.post("/search", json={"query": "moment"})
    result.raise_for_status()
    hits = result.json()["hits"]
    print(len(hits))
```

Validation sur données fictives avec un client HTTP local. Le branchement de ce client dans Noor reste à réaliser par Ketan.
