import datetime
import unittest

import yaml

from sync import schemas as s

ENTRY = {"uid": "r-p7m2kw4d", "type": "papers", "id": "yeffal-2026-tag"}


def has(errors, text):
    return any(text in e for e in errors)


class Manifest(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(s.validate_manifest([]), [])
        e2 = {"uid": "r-a1b2c3d4", "type": "talks", "id": "de-la-fuente-2025-two-words",
              "withdrawn": "2027-01-15"}
        self.assertEqual(s.validate_manifest([ENTRY, e2]), [])

    def test_not_a_list(self):
        self.assertTrue(has(s.validate_manifest({}), "must be a list"))

    def test_missing_and_unknown(self):
        errors = s.validate_manifest([{"uid": "r-p7m2kw4d", "extra": "x"}])
        self.assertTrue(has(errors, "[0].type: required"))
        self.assertTrue(has(errors, "[0].id: required"))
        self.assertTrue(has(errors, "[0].extra: unknown"))

    def test_bad_values(self):
        self.assertTrue(has(s.validate_manifest([{**ENTRY, "uid": "x"}]), "uid: does not match"))
        self.assertTrue(has(s.validate_manifest([{**ENTRY, "type": "books"}]), "type: unknown"))
        self.assertTrue(has(s.validate_manifest([{**ENTRY, "id": "Bad_ID"}]), "id: does not match"))
        self.assertTrue(has(s.validate_manifest([{**ENTRY, "id": "yeffal-26-tag"}]), "id: does not match"))

    def test_withdrawn(self):
        self.assertTrue(has(s.validate_manifest([{**ENTRY, "withdrawn": "2027-13-01"}]),
                            "withdrawn: must be a valid"))

    def test_unquoted_date_is_reported_not_a_crash(self):
        data = yaml.safe_load("- uid: r-p7m2kw4d\n  type: papers\n"
                              "  id: yeffal-2026-tag\n  withdrawn: 2027-01-15\n")
        self.assertIsInstance(data[0]["withdrawn"], datetime.date)
        self.assertTrue(has(s.validate_manifest(data), "must be a quoted string"))

    def test_duplicates(self):
        dup_uid = [ENTRY, {**ENTRY, "id": "yeffal-2026-other"}]
        self.assertTrue(has(s.validate_manifest(dup_uid), "[1].uid: duplicate"))
        dup_id = [ENTRY, {**ENTRY, "uid": "r-a1b2c3d4"}]
        self.assertTrue(has(s.validate_manifest(dup_id), "[1].id: duplicate"))
        same_id_other_type = [ENTRY, {**ENTRY, "uid": "r-a1b2c3d4", "type": "talks"}]
        self.assertEqual(s.validate_manifest(same_id_other_type), [])

    def test_errors_never_hold_values(self):
        errors = s.validate_manifest([{**ENTRY, "id": "SECRET_TITLE"}])
        self.assertFalse(has(errors, "SECRET_TITLE"))


class Authored(unittest.TestCase):
    def test_valid(self):
        front = {"related": ["talks/surname-2024-tag"],
                 "files": [{"url": "https://zenodo.org/x", "label": "Recording",
                            "rights": "© the authors"}]}
        self.assertEqual(s.validate_authored(front), [])
        self.assertEqual(s.validate_authored({}), [])

    def test_unknown_key(self):
        self.assertTrue(has(s.validate_authored({"title": "x"}), "title: unknown key"))

    def test_abstract_is_phase_2(self):
        self.assertTrue(has(s.validate_authored({"abstract": "text"}), "Phase 2"))

    def test_related(self):
        self.assertTrue(has(s.validate_authored({"related": "x"}), "related: must be a list"))
        self.assertTrue(has(s.validate_authored({"related": ["books/surname-2024-tag"]}),
                            "related[0]"))
        self.assertTrue(has(s.validate_authored({"related": ["talks/Bad"]}), "related[0]"))

    def test_files(self):
        good = {"url": "https://example.org/a", "label": "L", "rights": "R"}
        self.assertTrue(has(s.validate_authored({"files": [{**good, "url": "ftp://x"}]}),
                            "url: must be an http(s) URL"))
        self.assertTrue(has(s.validate_authored({"files": [{"url": good["url"]}]}),
                            "label: required"))
        self.assertTrue(has(s.validate_authored({"files": [{**good, "label": " "}]}),
                            "label: must be a non-empty string"))
        self.assertTrue(has(s.validate_authored({"files": [{**good, "x": 1}]}), "x: unknown key"))

    def test_hosted_path_is_phase_2(self):
        entry = {"path": "poster.pdf", "label": "L", "rights": "R"}
        errors = s.validate_authored({"files": [entry]})
        self.assertTrue(has(errors, "path: not supported yet (Phase 2)"))
        self.assertFalse(has(errors, "url: required"))

    def test_not_a_mapping(self):
        self.assertTrue(has(s.validate_authored([]), "not a mapping"))


class Cv(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(s.validate_cv({"date": "2026-11-28"}), [])

    def test_rejected(self):
        self.assertTrue(has(s.validate_cv({}), "date: required"))
        self.assertTrue(has(s.validate_cv({"date": "28/11/2026"}), "valid YYYY-MM-DD"))
        self.assertTrue(has(s.validate_cv({"date": "2026-11-28", "x": 1}), "x: unknown key"))
        self.assertTrue(has(s.validate_cv(yaml.safe_load("date: 2026-11-28")),
                            "must be a quoted string"))


if __name__ == "__main__":
    unittest.main()
