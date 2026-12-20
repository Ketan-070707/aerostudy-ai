# AeroStudy AI

> **Phase 7 of 7 in progress. Windows release checks are underway.** The Math, Aeronautics, Mechanics and Electronics labs are available.

[Version française](README.fr.md)

AeroStudy AI is a Windows desktop app (Python + PySide6) meant to help an engineering student study: a course library, a local AI assistant that cites its sources, deterministic science engines (maths, aeronautics, strength of materials, electronics), spaced-repetition flashcards, mock exams, planning and grade averages.

I am a second-year student at IPSA (a French aerospace engineering school), and I am building it first for my own revision.

Principles: local-first and private by default (local AI through Ollama, no telemetry), numbers computed by deterministic engines and never by a language model alone, and nothing shown on screen that is not real.

## Demo with a sample course

[Getting started in French](docs/GUIDE.md) · [Roadmap](ROADMAP.md) · [Measured performance](docs/PERFORMANCE.md) · [Security](SECURITY.md)

Import the [sample mechanics course](tests/fixtures/corpus/cm_mecanique_solide.pdf) into the library. In Sheets, select the document and generate a summary. Verify the page reference and edit the text before export. Summaries and tables skip repeated numbered PDF footers. Check the extracts because isolated footer lines may remain. The demo shows how to review the text, edit the headings, save the sheet and open its mind map. All six steps were captured in the app with AI disabled.

![From a mechanics PDF to a mind map in six steps](docs/screenshots/revision.gif)

To practise without Ollama, open **Mock exams → Past papers → Custom paper**. Keep the default question about the moment of a force and select **Start**. Answer it, select **Submit exam** and confirm. In **Review → Spoken practice**, you can type your answer.

| Sheet preview | Practice question |
|---|---|
| ![Mechanics sheet](docs/screenshots/sheets-preview-light-1280x800.png) | ![Practice question on moments](docs/screenshots/exam-spoken-dark-1920x1080.png) |

These are French application screens using sample data. Voice support is a separate installation. [Noor](docs/integrations/noor.md) starts disabled. The [Windows folder build](installer/PACKAGE.md) still needs verification on a clean Windows account.

## What works today

- Course library with text extraction, OCR, search and a local assistant with citations.
- **Math** lab (Ctrl+4 by default) with live LaTeX preview, exact fractions, equations, systems and matrices.
- **Aeronautics** lab (Ctrl+5 by default) with ISA conditions, forces, drag polar, level flight, climb, descent, turns and pitch balance.

- A main window with light and dark themes, a collapsible sidebar (Ctrl+B) and an AI badge that reports whether a local Ollama server really answers.
- An overview screen with real service status (AI, database, data folder) and actions that only appear when they are useful.
- A settings screen (Ctrl+,): general, appearance, local AI (lists the models actually installed), privacy (what is stored and where, ZIP export of all data, full deletion with a typed confirmation), data and backups (backup and restore from the interface), editable keyboard shortcuts, diagnostics (real memory and CPU use, data sizes, services, versions).
- A first-run assistant: language, theme, profile, detection of Ollama and Tesseract, model choice.
- A command palette (Ctrl+K), F1 shortcut help, toasts and a notification centre.
- Under the hood: local SQLite database (WAL) with Alembic migrations, a backup before every migration, a daily automatic backup with rotation; settings, logs with secret masking, French/English translations, cancellable background tasks.
- A Windows installer without uv (`Installer_AeroStudy.bat`): isolated environment, pinned dependencies with hashes, Desktop and Start menu shortcuts, data kept on update and on uninstall unless you choose otherwise.
- Local tests on Python 3.13 with pytest, pytest-qt and Hypothesis. Code checks with Ruff and Pyright.

### Try the Math lab

Enter an expression and press Enter. Use **Previous** and **Next** to inspect the row operations.

| Input | Result |
|---|---|
| `1/2 + 1/3` | 5/6 |
| `x² = 2` | Two exact roots, −√2 and √2 |
| `x+y=3; x-y=1` | x = 2 and y = 1 |
| `[2 1; 1 2]` | Rank 2, determinant 3, inverse, eigenvalues 1 and 3 and their eigenvectors |

Use a linear or quadratic equation in one variable, or up to six linear equations in six variables. Use rational coefficients and parentheses around products in denominators, as in `x/(2*3)`. The algebra solver rejects variable denominators.

For matrices up to 6 × 6, separate coefficients with spaces and rows with semicolons. Write fractions without spaces. Square matrices use [A | I] for row reduction. Eigenvalues and eigenvectors are exact up to order 2 and approximate for orders 3 through 6. Numerical results near repeated eigenvalues can be sensitive to rounding.

### Plot a function

In **Math → Algebra**, select an expression and click **sin** to wrap it, or click with no selection to type inside the parentheses. Try `2sin(x)`, `y = x²` or `1/x`, then **Plot f(x)**. Edit the bounds and press Enter or **Refresh**. Scroll to zoom and drag to pan. PNG saves the view. CSV saves the sampled interval with blank lines separating detected branches.

One real function of x at a time, angles in radians, 1,001 uniform samples within ±10⁶ and a minimum interval width of 10⁻⁶. Undefined values and values outside ±10¹² are omitted. Narrow the interval to inspect rapid changes or discontinuities that sampling may miss.

### Calculus

Open **Math → Calculus**, choose an operation, then select **Load example** and **Calculate**. You can edit each example.

| Operation | Example | Result |
|---|---|---|
| Derivative | `x² sin(x)` | 2x sin(x) + x² cos(x) |
| Antiderivative | `x exp(x)` | (x − 1) exp(x) + C |
| Definite integral | `sin(x)` from 0 to `pi` | 2 |
| Double integral | `xy` over [0,1]² | 1/4 |
| Line integral | P = −y and Q = x on (cos t, sin t), from 0 to 2π | 2π |
| Differential equation | y′ + y = 0 with y(0) = 1 | exp(−x) |

The engine accepts polynomials and limited combinations of sin, cos and exp of affine arguments. Double integrals run in x first with bounds of degree at most two in y. Line integrals evaluate ∫ P dx + Q dy for polynomial fields of degree at most three along simple paths parameterized by t. Denominators must be nonzero rational constants.

The equations y′ + a y = c and y″ + a y′ + b y = c use constant coefficients and forcing. Initial conditions are specified at zero. The chart shows a 1,024-step Runge–Kutta solution. The engine compares the numerical endpoint with the exact formula. See [ADR-033](docs/collaboration/DECISIONS.md) for size and precision limits.

### Complex numbers, series and trigonometry

Open **Math → Complex numbers & series** and choose an operation. Enter `(1+i)^2` to see three forms of 2i. Nth roots support orders 1 through 12. **Load example** fills the fields for each tool.

- Taylor builds a polynomial of degree 0 through 8 around a chosen center and evaluates the polynomial at the requested point.
- Known sums include reciprocal integer powers from 2 through 8 and geometric series with a rational ratio of absolute value below 1. For p = 2 the sum of 1/nᵖ is π²/6.
- Simplification accepts sine and cosine of affine expressions. Solve sin(x), cos(x) or tan(x) equal to a rational constant on [0, 2π). For example, `sin(x)=1/2` yields π/6 and 5π/6.

### Vectors and coordinates

Separate components with semicolons. The cross product of `1;0;0` and `0;1;0` is (0, 0, 1). Gradient, divergence and curl return symbolic results and a numerical evaluation at the requested point. Try the curl of `-y;x;0`.

Rotations are active in a right-handed orthonormal basis. Negate the angle to rotate the frame. In 3D, supply a nonzero axis through the origin. Coordinate conversions work in both directions. Cylindrical coordinates are (ρ, φ, z) and spherical coordinates are (r, φ, θ), with angles in radians. Azimuth φ is measured from +x towards +y and polar angle θ from +z. Azimuth is undefined on the z axis.

### Numerical methods

Find a minimum or maximum of a polynomial of degree up to 3 on a closed interval. The engine compares SciPy searches to exact endpoint and stationary values, returning one optimum in a tie.

Lagrange and natural cubic spline interpolation take 2 to 10 strictly increasing x values and matching y values separated by semicolons. No extrapolation. Numerical data are rational with absolute value and denominator up to 100,000. Charts show 201 samples. The exact interpolation check applies to the requested point.

### Try the Aeronautics lab

Open **Aeronautics** with **Ctrl+5**. Results update as you edit. Bare numbers use the units next to each field. You can also enter `5 km`, `234 km/h` or `150 cm`.

| Input | Results |
|---|---|
| Geopotential altitude from 0 to 20 km | Temperature, pressure, density, speed of sound and dynamic viscosity using Sutherland’s law |
| Add true airspeed | Dynamic pressure and Mach number |
| Enter the reference chord | Reynolds number |
| Enter wing area, CL and CD | Lift, drag and lift-to-drag ratio, independent of chord |

Select **Load example** to reproduce the [§8.7](docs/SPEC.md) flight point at 65 m/s at sea level. With a wing area of 16.2 m², CL = 0.28 and CD = 0.035, lift is 11.74 kN, drag is 1.47 kN and the lift-to-drag ratio is 8.0. Change the altitude to `5 km` while keeping the coefficients fixed. Lift falls to 7.05 kN.

**Educational tool, not certified for real flight planning.** The **Flight point** tab uses standard dry air and the supplied coefficients without enforcing level flight. CL may be negative. The lift-to-drag ratio is undefined at zero speed or zero CD.

#### Compare flight performance

**Load example** fills the visible fields. Shared inputs carry over as you switch tabs. All speeds are true airspeeds. The level flight example uses 1,200 kg, 16.2 m² and a maximum CL of 1.5 at sea level.

| Tab | Try it |
|---|---|
| Drag polar | Enter CD₀ = 0.025 and k = 0.045 or choose **From e and A** to derive k from efficiency and aspect ratio. |
| Level flight | At 65 m/s, the required CL is 0.28071 and the power requirement is 77.79 kW. Maximum L/D is 14.91 at 39.89 m/s. Stall speed is 28.12 m/s. |
| Climb and descent | At 65 m/s, try 100 kW of useful power for +1.89 m/s, then 0 kW for −6.61 m/s. Gradient is measured relative to horizontal distance. |
| Turn | A 60° coordinated level turn gives a load factor of 2 and a stall speed of 39.77 m/s. |
| Pitch balance | A CG at 25% chord and neutral point at 35% give a +10% static margin. Compare the moment about the CG to the additional moment needed for trim. |

The polar assumes a fixed configuration. Level flight, climb, turn and pitch calculations reject speeds below the corresponding stall threshold. The excess power model uses level-flight drag and is limited here to ±10°. Positions run from 0 to 100% of mean chord aft of its leading edge. Positive moments are nose-up. The model does not check structural or propulsion limits. See [ADR-036](docs/collaboration/DECISIONS.md).

Load an example in **Polar** or **Level flight**. The green dot marks the selected condition. Zoom with the wheel, drag to pan and fit the curve to reset the view. PNG saves the current view and CSV exports all samples. Level flight curves start at stall speed.

Both Campus models are fictional. The [Caravan](https://cessna.txtav.com/en/turboprop/caravan) and [Grand Caravan EX-Pod](https://cessna.txtav.com/en/turboprop/grand-caravan-ex) provide only maximum takeoff mass and wing area (Textron Aviation, landplanes, accessed 17 December 2026). Loading an aircraft replaces inputs after confirmation. Supply the remaining parameters for an educational scenario.

### Try rigid body mechanics

Open **Mechanics** with **Ctrl+6**. Enter three components per vector, for example `0; -10 kN; 0`. Enter two force or velocity torsors and a reference point B to compute their sum, self-moments and comoment. **Power** combines force and motion.

In **Static equilibrium**, load the example, then replace each `?` with its calculated reaction to check the balance. Use one common origin and 1 to 24 actions on one body. Each marked Cartesian component is independent. Decimal inputs are balanced exactly. Results are displayed with up to nine significant digits. Unique reactions alone do not ensure support stability.

In **2D beam**, load the 4 m example and change the force or add an element. Use one pin and one vertical roller at different positions, or one clamp. Up to 24 elements are supported, including couples and uniform transverse loads over part or all of the beam. Downward loads are negative. Each diagram reports the signed peak magnitude and its first position. At a discontinuity the CSV lists both limits at the same coordinate.

In **Sections and stresses**, choose a shape and a calculation. Bare cross-section dimensions use mm, member length uses m and elastic moduli use GPa. The centroidal x and y axes are horizontal and vertical respectively. The I-section has identical flanges and the T-section has a top flange. Torsion requires a circular section. Load cases are separate and assume small strains and linear elasticity. No buckling or failure check is performed.

Enter the beam length, choose a **+** tool and click to place an element. Complete loads under **Numeric input**. Drag supports, forces and couples in increments of 1% of the span. Locations and dimensions are to scale. Arrow length is fixed and only indicates direction. Use numeric fields for overlapping loads, distributed load endpoints or exact positioning.

For keyboard entry, select a type and choose **Add**. On the drawing, use the arrows to move the selection, **Delete** to remove it, **Ctrl+Z** to undo and **Ctrl+Y** to redo. History retains up to 100 changes in this session.

### Try electronics

Open **Electronics** with **Ctrl+7** and load the voltage divider. Enter up to 32 branches, one per line, for example `R1 in out 1 kΩ`. Enter a unique name, two nodes (ground `0` is required) and a value in SI or compatible units. R, V, I, C and L denote resistance, voltage, current, capacitance and inductance. Write wires as `W1 a b`. Positive current flows from the first node to the second. Negative power denotes delivery.

At DC steady state, ideal inductors are shorts and capacitors are open. For Thévenin and Norton, remove the external load and enter two output nodes in order. All remaining branches contribute to the equivalent. A zero resistance port has no finite Norton current.

In **Phasors and Bode**, load the RC filter. Enter RMS sources with optional phase in degrees, for example `V1 in 0 1 V @30`. Leave output blank for voltage and current phasors at the selected frequency. For Bode, use one active voltage source and enter the two output nodes. The 161 samples span four decades centred on the selected frequency. Narrow resonances may be missed. Singular or ill-conditioned systems are rejected. CSV frequencies are in Hz.

In **Transients**, select series RC, RL or RLC and load an example. The circuit starts at rest. Use the slider to compare the analytical solution and numerical integration. Voltage is measured across the capacitor or, for RL, across the inductor. Exports follow the selected method. RLC accepts ζ ≤ 1,000 and displays at most eight natural periods for oscillatory systems.

In **Direct current**, try the Zener example. The first terminal is the anode. Enter `D1 out 0 0.7 V` for a 0.7 V forward drop or `Z1 0 out 5.1 V` for 5.1 V breakdown (0.7 V forward). Use up to four diodes and leave the port blank. This threshold model omits leakage and dynamic resistance.

In **Grid editor**, choose a component and place terminals A and B at least three cells apart along a row or column. Enter the value and choose **Apply**. Add wires, ground and node names. Wires are ideal. Endpoints or marked nodes create junctions, while unmarked wire crossings are isolated. The grid supports 32 components and 64 items in total.

The grid displays the DC operating point. Select a resistor for Ohm’s law, node and loop balances. Use arrows and Enter for keyboard placement, Delete to remove and Ctrl+Z or Ctrl+Y to undo or redo on the grid. Opening in DC or phasors creates an independent text copy. Phasors require a linear circuit.

In Assistant, select a numerical equality after the reply finishes and verify it locally. The badge covers only that exact calculation. Check units, variables and reasoning separately.

### Flashcards · Ctrl+8

Create a subject and chapter deck, then a card. Use […] for a missing word, raw LaTeX on the back of a formula card, or a PNG/JPEG up to 5 MB on the front. Press Space to reveal, then 1–4 to rate. The overview shows due cards. Retention counts successful recalls after the first presentation.

Select a deck and **From a course or Anki**. Choose a page or section, check the excerpt (first 3,000 characters), and use a local Ollama chat model to propose up to five cards. Check each answer, select the cards to keep, and confirm. Reveal the answer to see the source. Generated answers can contain errors.

Anki text exchange uses UTF-8 front/back fields. Import up to 1,000 cards per file (2 MB, 10,000 characters per field). Extra columns are ignored. Export to a new CSV or TSV file. Images, scheduling, sources and formatting are excluded. Use a text editor to inspect untrusted files before opening them in a spreadsheet.

### Study sheets · Ctrl+9

Choose a document, detected chapter or highlighted passage. Generate a sheet locally from source sentences, or start typing in Markdown. Headings build the mind map. Summaries select up to two sentences per page or section. Keyword filters may miss content. Check each reference before studying. Worked examples recompute standalone numeric expressions only. SI conversions use supported units. Generated sheets and previews are limited to 100,000 characters. Nonempty changes are saved when switching sheets or closing.

Use **Export** to create a new PDF (rendered formulas, A4 page numbers), Word file (editable LaTeX source, basic headings, lists and tables) or Markdown file (original text). Check long formulas and tables before printing. PDF export requires QtWebEngine and KaTeX.

**Exercises** offers 11 seeded problems. Use the same topic and seed to replay one. Request hints or submit a value with units (0.1% tolerance), a number for dimensionless answers or an exact polynomial in x for differentiation. Each question earns one point. Scores are not saved.

Enable the stopwatch before generating a calculation. **Course questions** uses local Ollama on the first 3,000 characters of a selected page. Compare the suggested multiple-choice or open answer with the excerpt. AI suggestions are ungraded.

Mock exams use manually edited templates or local suggestions from past papers and solutions. Validate the rows before starting. The timer continues while the app is closed.

Submit the paper to see the review. Mark your own written answers against the reference before viewing the weighted score out of 20. Optional local AI comments never change the grade. Approve missed questions to create flashcards and a dated list in Partiels (three questions per day). The text viva reuses submitted questions without changing the grade.

The overview shows chapters to revisit after an incorrect answer and offers targeted practice. Exercises and exam questions using the same template share a score. Answer weights halve every 30 days. From six answers onward, the most common error rate for the last five answers is compared with up to five preceding answers. Flashcard mastery is available per deck in History.

### Grades and progress

The [IPSA Aéro 2 S1 preset](src/aerostudy/grades/ipsa_s1.json) follows the [JavaScript reference](https://github.com/Ketan-070707/moyennes-auriga-ipsa/blob/e771ae7a18426f37de7b209e205b6c41f7929ffa/moyennes-auriga-ipsa.user.js). Rules can be edited and exchanged as JSON. Provisional averages exclude missing marks. The engine makes no official pass or fail decisions. Open **Grades and progress** to enter marks, edit rows or map columns in a local UTF-8 CSV, a values-only XLSX first sheet or a JSON array of records (also accepted under `notes`). Preview before appending. Repeated imports append duplicates. Limits are 5 MB per file, 64 columns and 5,000 rows per book. See the [example file format](README.fr.md#notes-et-progrès).

Excused and unexcused absences are counted separately without automatic penalties. Unassigned entries stay visible. Simulated marks affect projections only. The target calculator includes those projections and finds the minimum mark to the next hundredth on one extra assessment. The chart tracks each subject’s cumulative weighted average by date.

The app saves `grades.json` and its previous version `grades.bak` in the data directory shown on Overview. These files are separate from SQLite backups. Copy both files with the app closed when moving data. Rule exports do not contain marks.

### Planning and dashboard

In **Planning**, add a 25–50 minute session. Drag it to move it or drag its bottom edge to resize it. Open a session to adjust the Pomodoro work and break durations. Start each phase manually. Focus mode silences AeroStudy alerts. While the app runs on Windows, use the tray icon to open the planner. Reminders for unchecked sessions are issued during the first minute, subject to Windows notification settings.

Local ICS import replaces busy intervals after confirmation. Daily and weekly repeats require an end. Copy `planning.json` separately from SQLite backups with the app closed.

Overview totals scheduled minutes for checked sessions after their end, splitting at local midnight. Editing or removing sessions updates those totals. The Pomodoro never marks a session complete automatically.

Enter a dated, ungraded Partiel in the grade book outside simulation for its countdown. Overview separates dated marks from the active simulator target. Mean mastery weights each assessed chapter equally. Suggestions cover up to three chapters with an incorrect last answer, lowest mastery first, plus the nearest exam.

### Local learning profile

Open **Learning profile** on Overview. The table groups declared minutes by subject for the current calendar week, the previous week and the entire retained schedule. Differences in case and spacing are ignored.

The preferred teaching mode applies to new conversations. Saved conversations and existing drafts keep their modes. The course assistant can use the saved level, mastery, answer counts and a recognized recurring error from the exercise selected on Overview. The summary excludes raw answers, filenames and schedules. It is reserved for loopback Ollama requests with an explicit `:local` source and verified GGUF metadata. If verification fails, the server lacks this syntax or context space runs out, the assistant omits the summary. Use a trusted local installation. Only mode and level are saved in `learning-preferences.json`, separately from SQLite. An invalid or externally changed file blocks saving.

### Online API keys

Open **Settings → Local AI → Online API keys** and select OpenAI or Anthropic. The masked field saves or replaces a key in Windows Credential Manager. AeroStudy checks the saved value without displaying it or contacting the provider. **Forget key** asks for confirmation and verifies removal.

Keys belong to your Windows account on this PC and stay outside the data folder and its exports. Forget them separately before removing the folder. Saving a key keeps local processing active. In Assistant, **Send** and Enter always use Ollama. For one question, choose **Paid API…**, select a provider and enter a model ID. Check the destination, full JSON body (instructions, retained history, passages and question) and estimated reservation. The key is used only for authentication. Check the box and choose **Send once**. Declining or closing preserves your draft. Each request requires fresh consent. Stopping a sent request cannot recall transmitted data.

### API spending

Set daily and monthly USD limits in **Settings → Local AI → API spending**. Both default to zero and apply across providers in this data directory. Charges belong to the local calendar day and month when a request starts. Editing limits preserves existing spending.

AeroStudy blocks requests whose reservation exceeds the remaining allowance. Estimated spending uses reported tokens and the standard text rates in [pricing.json](src/aerostudy/assets/pricing.json). Interrupted requests without reliable counts stay reserved. Unknown models use the highest rates in the table. Local accounting in `api-budget.json` cannot cover other applications or differences in provider billing. Keep this file when moving your data.

## Install it (Windows)

Requires Windows 10/11 and [Python 3.13](https://www.python.org/downloads/windows/) with the `py` launcher. Clone or download this repository, then double-click `Installer_AeroStudy.bat`. The installer launches the app. Next time, use the shortcut or `Demarrer_AeroStudy.bat`. Review the report from `Diagnostic_AeroStudy.bat` before sharing it. It can contain personal paths and log excerpts. `Desinstaller_AeroStudy.bat` keeps your data unless you choose to delete it. The app runs from the cloned folder: do not move it after installing. Ollama and Tesseract are only checked, never installed.

## Run it in development

Requires Windows 10/11, Python 3.13 (3.12 supported) and [uv](https://docs.astral.sh/uv/). Ollama is optional: without it, the app says the local AI is unavailable.

```powershell
uv sync
uv run aerostudy
```

Checks:

```powershell
uv run ruff check .
uv run ruff format --check .
uv run pyright
uv run pytest -q
```

## How it is built

I develop this project with two AI assistants, **Claude Code** (main developer) and **ChatGPT** (reviewer and occasional developer on its own `codex/` branches). I write the specification, make the decisions, review and merge.

The shared rules are in [`CLAUDE.md`](CLAUDE.md) and [`AGENTS.md`](AGENTS.md). The hand-off between sessions happens in [`docs/collaboration/`](docs/collaboration/): project state, task list, decisions (ADRs), known bugs, test reports and the hand-off note written at the end of every session.

## Licence

MIT — see [`LICENSE`](LICENSE). Third-party components (Inter font, Lucide icons, Python libraries): [`docs/THIRD_PARTY_LICENSES.md`](docs/THIRD_PARTY_LICENSES.md).

## Local French dictation on Windows

In Sheets, Read aloud uses the local Windows voice for raw text including markup and formulas. Esc stops playback. This button does not use a microphone.

With voice support installed, **Read with mic…** also lets you interrupt a sheet by speaking. Use headphones so playback does not trigger a stop. Confirm **Start microphone and read**. Speech detection processes 384 ms windows in memory without transcribing speech. Playback and listening end together on completion, speech detection, Esc or Ctrl+Alt+M. Background voices can also interrupt playback.

From the checkout in PowerShell with uv, install the voice extra and a model. Packages come from PyPI and Systran weights from Hugging Face. Model files stay under voice-models in the virtual environment. Allow about 78 MB for tiny or 148 MB for base in addition to packages. SHA-256 checks run before installation. Replace tiny with base to install the other size.

```powershell
uv sync --locked --extra voice
.venv/Scripts/python scripts/install_voice_model.py tiny
.venv/Scripts/python -m aerostudy
```

With a course imported, open Assistant, click **Dictate**, choose a model and **Start microphone**. The default input must support 16 kHz mono 16-bit audio. Stop and transcribe turns the microphone off before processing. Capture stops after 30 seconds. Esc or Ctrl+Alt+M cancels active capture. No audio files are written. Review the draft before sending. Dictation runs offline. The standard Windows batch installation omits this extra.

## Spoken exam practice

Under **Mock exams**, open a submitted paper’s review and choose **Spoken practice**. Windows reads one question at a time. Esc stops playback. **Dictate** opens local dictation and requires you to start the microphone. Check the transcript, especially units and multiple-choice answers, then submit. You can also type.

An incorrect answer or an open question triggers one follow-up hint. Only the last answer counts. Exercises and multiple-choice questions use the paper’s scoring rules. For open questions, compare your response with the solution and award yourself points. The indicative score out of 20 stays in the dialog and leaves your paper and profile unchanged.
