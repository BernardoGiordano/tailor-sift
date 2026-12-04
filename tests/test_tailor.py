"""tailor.py scoring, validation, rendering, querying, export and diff."""
import copy
import csv
import io
import json
import tempfile
import unittest
from pathlib import Path

from helpers import EXAMPLE, GOLDEN_RENDER, GOLDEN_SCORED, load_script, run_script

tailor = load_script("tailor")

COMPUTED = ("score", "level", "confidence", "confidence_label", "span_years", "src", "visibility")


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def golden():
    return read_json(GOLDEN_SCORED)


class ScoreTest(unittest.TestCase):

    def test_scores_match_golden(self):
        scored = tailor.compute(read_json(EXAMPLE))
        expected = {s["id"]: s for s in golden()["skills"]}
        for skill in scored["skills"]:
            with self.subTest(skill=skill["id"]):
                want = expected[skill["id"]]
                for field in COMPUTED:
                    self.assertEqual(skill.get(field), want.get(field), field)
                self.assertEqual(skill["factors"], want["factors"])

    def test_score_cli_writes_the_golden_catalog(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "skills.json"
            target.write_text(EXAMPLE.read_text(encoding="utf-8"), encoding="utf-8")
            run_script("tailor", "score", target)
            got, want = read_json(target), golden()
            for data in (got, want):
                data["scoring"].pop("computed_at")
            self.assertEqual(got, want)

    def test_golden_catalog_validates_strictly(self):
        errors, warnings = tailor.validate(golden())
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])

    def test_level_floors(self):
        cases = {100: "A", 70: "A", 69: "B", 50: "B", 49: "C", 0: "C"}
        for score, level in cases.items():
            with self.subTest(score=score):
                self.assertEqual(tailor.level_of(score), level)


class ValidateTest(unittest.TestCase):

    def errors_after(self, mutate):
        data = copy.deepcopy(golden())
        mutate(data)
        return tailor.validate(data)[0]

    @staticmethod
    def skill(data, sid):
        return next(s for s in data["skills"] if s["id"] == sid)

    def assert_error(self, mutate, fragment):
        errors = self.errors_after(mutate)
        self.assertTrue(any(fragment in e for e in errors), f"no error containing {fragment!r} in {errors}")

    def test_factor_out_of_range(self):
        def mutate(d):
            self.skill(d, "java")["factors"]["depth"] = 7
        self.assert_error(mutate, "factors.depth must be an integer 0-5")

    def test_unknown_source(self):
        def mutate(d):
            self.skill(d, "java")["evidence"][0]["source_id"] = "nowhere"
        self.assert_error(mutate, "unknown source_id 'nowhere'")

    def test_skill_without_evidence(self):
        def mutate(d):
            self.skill(d, "java")["evidence"] = []
        self.assert_error(mutate, "needs at least one evidence item")

    def test_duplicate_skill_id(self):
        def mutate(d):
            d["skills"].append(copy.deepcopy(self.skill(d, "java")))
        self.assert_error(mutate, "duplicate id 'java'")

    def test_period_that_ends_before_it_starts(self):
        def mutate(d):
            self.skill(d, "java")["period"] = {"start": "2024", "end": "2020"}
        self.assert_error(mutate, "period.start is after period.end")

    def test_undeclared_track(self):
        def mutate(d):
            self.skill(d, "java")["tracks"] = ["NOPE"]
        self.assert_error(mutate, "unknown track 'NOPE'")

    def test_cli_fails_on_errors(self):
        data = golden()
        self.skill(data, "java")["evidence"] = []
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "skills.json"
            target.write_text(json.dumps(data), encoding="utf-8")
            proc = run_script("tailor", "validate", target, check=False)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("needs at least one evidence item", proc.stdout)


class RenderTest(unittest.TestCase):

    def test_render_matches_golden(self):
        self.assertEqual(tailor.render(golden()), GOLDEN_RENDER.read_text(encoding="utf-8"))


class QueryTest(unittest.TestCase):

    JOB_AD = "Senior backend engineer. Java 17, Spring Boot, Kafka and PostgreSQL. Kubernetes and Rust a plus.\n"

    def query(self, *args):
        with tempfile.TemporaryDirectory() as tmp:
            jd = Path(tmp) / "job.txt"
            jd.write_text(self.JOB_AD, encoding="utf-8")
            out = run_script("tailor", "query", GOLDEN_SCORED, "--jd", jd, "--format", "json", *args).stdout
        return json.loads(out)

    def test_job_ad_matches_rank_first(self):
        result = self.query()
        hits = [s["jd_hits"] for s in result["skills"]]
        self.assertEqual(hits, sorted(hits, reverse=True))
        matched = {s["id"] for s in result["skills"] if s["jd_hits"]}
        self.assertEqual(matched, {"java", "spring-boot", "postgresql", "kafka"})

    def test_reports_terms_no_skill_covers(self):
        self.assertEqual(set(self.query()["jd_terms_not_covered"]), {"Kubernetes", "Rust"})

    def test_filters_by_level_and_track(self):
        skills = self.query("--min-level", "A", "--track", "BE")["skills"]
        self.assertTrue(skills)
        for s in skills:
            self.assertEqual(s["level"], "A")
            self.assertIn("BE", s["tracks"])


class ExportTest(unittest.TestCase):

    def test_jsonresume_hides_confidential_names(self):
        out = run_script("tailor", "export", GOLDEN_SCORED, "--format", "jsonresume").stdout
        data = json.loads(out)
        self.assertEqual(set(data), {"skills", "projects"})
        self.assertNotIn("Acme", out)
        names = {p["name"] for p in data["projects"]}
        self.assertIn("Subscription billing platform rewrite", names)

    def test_csv_has_one_row_per_skill(self):
        out = run_script("tailor", "export", GOLDEN_SCORED, "--format", "csv").stdout
        rows = list(csv.DictReader(io.StringIO(out)))
        self.assertEqual(len(rows), len(golden()["skills"]))
        self.assertNotIn("Acme", out)


class DiffTest(unittest.TestCase):

    def test_reports_a_changed_score(self):
        data = golden()
        next(s for s in data["skills"] if s["id"] == "java")["factors"]["depth"] = 2
        tailor.compute(data)
        with tempfile.TemporaryDirectory() as tmp:
            new = Path(tmp) / "new.json"
            new.write_text(json.dumps(data), encoding="utf-8")
            out = run_script("tailor", "diff", GOLDEN_SCORED, new).stdout
        self.assertIn("Java: 89A -> 79A", out)


if __name__ == "__main__":
    unittest.main()
