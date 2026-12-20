# Mesures locales du 19 décembre 2026

Windows 11 x64, Intel Core Ultra 5 226V, 8 processeurs logiques, 16 687 771 648 octets de RAM visible, Python 3.13.17. Aucun processus Noor détecté avant les mesures. Pas de service payant. Ces résultats décrivent ce poste et ce corpus. La coexistence avec Noor n’est pas évaluée.

## Démarrage et index

Depuis la racine, exécuter `.venv/Scripts/python scripts/measure_desktop.py`. Chaque lancement utilise deux profils temporaires. Le premier chronomètre les imports de Qt et de l’application, la création de la base, la fenêtre et le premier traitement des événements. Il ne comprend ni le chargement de l’interpréteur, ni l’assistant de première utilisation, ni un appel à Ollama. Mémoire résidente du processus après deux secondes. Les pauses comptent les intervalles supérieurs à 100 ms entre deux battements Qt espacés nominalement de 20 ms, de la construction du diagnostic jusqu’à son ouverture. Cela inclut la fin du démarrage. La veille et la charge du système peuvent aussi retarder les battements.

Le deuxième profil importe deux PDF fictifs de mécanique, puis chronomètre uniquement la synchronisation lexicale (8 passages), hors import, OCR et embeddings. Une seconde synchronisation porte sur les mêmes fichiers inchangés.

| Version | Fenêtre (ms) | RAM (Mio) | Pauses | Max (ms) | Index initial (ms) | Inchangé (ms) |
|---|---:|---:|---:|---:|---:|---:|
| Avant, essai 1 | 10 668 | 302,9 | 2 | 1 035 | 25,84 | 1,63 |
| Avant, essai 2 | 6 434 | 303,2 | 1 | 630 | 23,78 | 1,52 |
| Après, essai 1 | 6 238 | 302,1 | 2 | 577 | 27,99 | 2,15 |
| Après, essai 2 | 6 172 | 302,4 | 2 | 594 | 27,64 | 1,53 |

La vérification des versions, de Tesseract et de la base par le panneau Diagnostic attend désormais sa première ouverture. La dispersion et les caches Windows interdisent d’attribuer toute la différence à ce changement. Des pauses supérieures à 100 ms subsistent. Les mesures d’index concernent deux petits documents seulement.

## Modèle local

`.venv/Scripts/python scripts/measure_chat.py --model qwen3.5:4b`. Modèle Q4_K_M installé et initialement absent de la RAM. Quatre threads, contexte de 4 096 jetons, réflexion désactivée, 200 jetons de réponse maximum. Trois questions fixes du script, sans extraits de cours. Les questions diffèrent selon l’essai.

| Essai | Premier texte (s) | Réponse complète (s) | Chargement (s) | Jetons/s |
|---|---:|---:|---:|---:|
| Portance, à froid | 13,690 | 19,74 | 12,23 | 13,5 |
| Moment | 0,978 | 8,60 | 0,02 | 12,1 |
| Atmosphère | 0,736 | 7,33 | 0,01 | 13,9 |

Moyennes avec démarrage à froid inclus, 5,135 s avant le premier texte et 11,89 s au total. Premier texte à chaud en 0,857 s en moyenne. Ollama indique 3 146 734 631 octets pour le modèle chargé, distincts de la mémoire de l’application. Arrêt après le premier texte en 66 ms lors d’une quatrième requête. Le script a libéré le modèle chargé pour cet essai.
