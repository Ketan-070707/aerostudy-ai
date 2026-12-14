# Test fixtures

## `corpus/` and `corpus_edge/`

Fictional course material written for AeroStudy AI. None of it is copied from a real course,
textbook or school document: it is free of rights and released with the project (MIT).
Every number in it is computed by `scripts/make_corpus.py` (ISA atmosphere, statics, lift,
tension…), never typed by hand.

| File | Format | Reference unit |
|---|---|---|
| `cm_mecanique_solide.pdf` | PDF, text layer | page |
| `td_statique_corrige.pdf` | PDF, exercises then corrections | page |
| `cours_centre_gravite.pdf` | PDF with a **prompt injection** on page 2 (trap) | page |
| `cours_aero_atmosphere_portance.docx` | Word, headings and a table | section heading |
| `diaporama_rdm_traction.pptx` | PowerPoint | slide |
| `donnees_isa_materiaux.xlsx` | Excel, two sheets | sheet |
| `notes_vecteurs.md`, `fiche_thermo.txt` | text | whole file |
| `scan_electronique.png`, `scan_electronique.pdf` | simulated scan (tilted, noisy), no text layer: needs OCR | file / page |

`corpus_edge/` holds broken inputs the importer must refuse cleanly: empty files, a truncated
PDF, a PNG named `.pdf`, a text file named `.docx`.

## `rag_eval.json`

Evaluation set for retrieval: each in-corpus question lists the document and unit where the
answer is, plus a short `evidence` string found in that unit; out-of-corpus questions expect
no source. `tests/rag/test_corpus.py` checks that every `evidence` is really in its unit.

## Regenerating

```powershell
uv run python scripts/make_corpus.py
```

Requires the Cambria Math font of Windows. The text content is stable from one run to the
next; the bytes are not (PDF and Office files store a creation date and an identifier), so
regenerate only when the content changes. `--preview` writes a contact sheet of the PDF pages
to `screenshots/` for a visual check.
