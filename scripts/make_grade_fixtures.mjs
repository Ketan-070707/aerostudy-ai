// Regenerate the indicative S1 reference using a local read-only Git clone.
// Usage: node scripts/make_grade_fixtures.mjs <path-to-clone> [--check]
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { readFileSync, writeFileSync } from "node:fs";
import { runInNewContext } from "node:vm";

const [, , clone, flag] = process.argv;
if (!clone || (flag && flag !== "--check") || process.argv.length > 4) {
  throw new Error("Usage: node scripts/make_grade_fixtures.mjs <clone> [--check]");
}

const source = {
  repository: "https://github.com/Ketan-070707/moyennes-auriga-ipsa",
  commit: "e771ae7a18426f37de7b209e205b6c41f7929ffa",
  file: "moyennes-auriga-ipsa.user.js",
  sha256: "3fc91b21d8860644b9aac638b6a7b7b2f058e8febd3f17e1ef62408f7481f25c",
};

// Read the exact Git object, independent of local edits and Windows newline conversion.
const bytes = execFileSync("git", [
  "--no-replace-objects", "-C", clone, "show", source.commit + ":" + source.file,
]);
assert.equal(createHash("sha256").update(bytes).digest("hex"), source.sha256);
const module = { exports: {} };
runInNewContext(bytes.toString("utf8"), { module }, { filename: source.file, timeout: 2000 });
const { calculer, POIDS_DEFAUT } = module.exports;

// Project only the serializable fields. The original objects contain circular UE links.
const units = calculer([], POIDS_DEFAUT).ues.map(({ code, nom, ects, matieres }) => ({
  code, nom, ects,
  subjects: matieres.map(({ code, nom, poids }) => ({ code, nom, poids })),
}));
const cases = [];
function sample(id, notes, overrides = {}) {
  const weights = { ...POIDS_DEFAUT, ...overrides };
  const result = calculer(notes, weights);
  const subjects = {};
  const means = {};
  const owner = new Map(result.nonRattachees.map(note => [note, null]));
  for (const ue of result.ues) {
    means[ue.code] = { mean: ue.moyenne, complete: ue.complete };
    for (const subject of ue.matieres) {
      subjects[subject.code] = subject.moyenne;
      for (const note of subject.notes) owner.set(note, subject.code);
    }
  }
  assert.equal(owner.size, notes.length);
  const expected = {
    assignments: notes.map(note => owner.get(note)),
    subjects, units: means, generale: result.generale, ectsPris: result.ectsPris,
  };
  cases.push({ id, notes, overrides, expected });
  return expected;
}

const note = (libelle, type, note) => ({ libelle, type, note });
const math = (type, score) => note("Analyse : calcul différentiel", type, score);
const ds = "Devoir sur table";
const example = [math("Partiel", 12), math(ds, 15)];
sample("empty", []);
assert.equal(sample("ma211", example).subjects.Ma211, 13.2);
const three = [math("Partiel", 15), math(ds, 13), math("TP", 16)];
sample("three_weights", three);
sample("permuted", [...three].reverse());
sample("custom", example, { Partiel: 0.5, [ds]: 1 });
sample("fallback", [math("Partiel", 8), math("Oral libre", 12)]);
sample("zero_type", [math("Partiel", 17)], { Partiel: 0 });
sample("zero_subject", [note("Enseignement Voltaire", "TP", 20)]);
sample("unmatched", ["Cours inconnu", "CAO 2", "Thermodynamique II"].map(
  label => note(label, "Partiel", 10)
));
sample("limits", [math("TP", 0), note("TOEIC", "Partiel", 20)]);
sample("decimals", [
  note(" CALCUL   DIFFERENTIEL ", "TP", 13.75), math("TP", 7.25),
  math("Partiel", 15.125), note("Intégrales multiples", ds, 10.1),
  note("RDM", "Colle", 11.25), note("Stage", "Autre", 17),
]);
const labels = [
  "Calcul différentiel", "Intégrales multiples", "Thermodynamique", "RDM",
  "Mécanique du solide", "CAO", "Électromagnétisme", "Physique des ondes",
  "Électronique", "Python", "Aéronautique", "Grand projet programmation",
  "Physique de l'Univers", "Projet ROVER", "Éthique", "Gestion de projet",
  "Enseignement Voltaire", "Business English",
];
const types = Object.keys(POIDS_DEFAUT);
sample("all_types", types.map((type, i) => math(type, 2 * (i + 1))));
sample("disabled_partial", example, { Partiel: 0 });
const semester = labels.map((label, i) => note(label, types[i % types.length], (7 * i + 3) % 19));
const full = sample("semester", semester);
assert.equal(full.ectsPris, 30);
assert.ok(Object.values(full.subjects).every(Number.isFinite));
sample("without_voltaire", semester.filter(n => n.libelle !== "Enseignement Voltaire"));

const fixture = { schema: 1, source, indicative: true, preset: "IPSA Aéro 2 – S1 – 2026-2027",
  defaultWeights: POIDS_DEFAUT, units, cases };
const output = new URL("../tests/fixtures/auriga_s1.json", import.meta.url);
const json = JSON.stringify(fixture, (_key, value) => {
  if (typeof value === "number") assert.ok(Number.isFinite(value));
  return value;
}, 2) + "\n";
if (flag === "--check") {
  assert.ok(readFileSync(output, "utf8").replaceAll("\r\n", "\n") === json,
    "Committed reference differs from JavaScript output");
} else {
  writeFileSync(output, json);
}
console.log(flag ? "Verified" : "Generated", cases.length, "cases from", source.commit);
