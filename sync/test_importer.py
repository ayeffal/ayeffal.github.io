import datetime
import os
import tempfile
import unittest
from pathlib import Path

import yaml

from checks.pdf_fixture import make_pdf
from sync import importer as imp
from sync.strip import strip_pdf

TODAY = datetime.date(2026, 12, 1)


def paper(uid="r-aaaaaaa1", title="Fish and chips study", authors=("Doe J",), **kw):
    r = {"uid": uid, "type": "publication", "title": title, "date": "2024-05-31",
         "authors": list(authors), "pub_type": "article", "article_kind": "original",
         "pub_status": "published", "venue": "Fake Journal", "doi": "10.0000/" + uid}
    r.update(kw)
    return r


def talk(uid="r-bbbbbbb2", title="Mitochondria talk", **kw):
    r = {"uid": uid, "type": "communication", "title": title, "date": "2024-09-12",
         "authors": ["Doe J"], "meeting": "Congress 2024", "format": "oral"}
    r.update(kw)
    return r


class Case(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.vault = self._tmp.name
        self.repo = {}

    def export(self, records, raw=None):
        path = Path(self.vault, *imp.EXPORT_PARTS)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(raw if raw is not None else yaml.safe_dump(
            {"schema_version": 1, "items": records}, sort_keys=False), encoding="utf-8")

    def cv(self, data):
        path = Path(self.vault, *imp.CV_PARTS)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def manifest(self, entries):
        self.repo["data/manifest.yml"] = (
            imp.MANIFEST_HEADER + (yaml.safe_dump(entries, sort_keys=False)
                                   if entries else "[]\n")).encode()

    def items(self, records):
        self.repo["data/items.yml"] = yaml.safe_dump(
            {"schema_version": 1, "items": records}, sort_keys=False).encode()

    def run_import(self, pending=None, today=TODAY):
        return imp.import_export(self.vault, self.repo.get, pending, today)

    def pending_text(self, pending_out):
        return imp.render_pending(pending_out)

    def confirmed(self, pending_out, **per_uid):
        """The pending file as the owner would leave it, parsed back."""
        data = yaml.safe_load(self.pending_text(pending_out))
        for section in ("new", "missing"):
            for e in data[section]:
                e.update(per_uid.get(e["uid"], {}))
        return data

    def errors(self, **kw):
        with self.assertRaises(imp.SyncError) as cm:
            self.run_import(**kw)
        return cm.exception.errors


class Export(Case):
    def test_missing_export(self):
        self.assertEqual(self.errors(), ["site-export.yaml: not found"])

    def test_bad_yaml_gives_line_not_text(self):
        self.export(None, raw="items: [SECRET\n")
        errs = self.errors()
        self.assertRegex(errs[0], r"^site-export.yaml(\[\d+\])?: not valid YAML$")

    def test_schema_error_has_no_values(self):
        self.export([dict(paper(), pub_type="SECRET")])
        errs = self.errors()
        self.assertTrue(all("SECRET" not in e for e in errs))

    def test_empty_export_with_live_manifest(self):
        self.manifest([{"uid": "r-aaaaaaa1", "type": "papers", "id": "doe-2024-fish"}])
        self.export([])
        self.assertEqual(self.errors(), ["export looks empty"])

    def test_withdrawn_item_back_in_export_is_error(self):
        self.manifest([{"uid": "r-aaaaaaa1", "type": "papers", "id": "doe-2024-fish",
                        "withdrawn": "2026-01-01"}])
        self.items([paper()])
        self.export([paper()])
        self.assertIn("withdrawn but still in the export", self.errors()[0])


class NewItems(Case):
    def test_new_item_writes_pending_and_no_outputs(self):
        self.manifest([])
        self.export([paper(title='Fish: "A" & chips')])
        outputs, pending_out, counts = self.run_import()
        self.assertEqual(outputs, {})
        text = self.pending_text(pending_out)
        data = yaml.safe_load(text)
        self.assertEqual(data["new"][0]["title"], 'Fish: "A" & chips')
        self.assertEqual(data["new"][0]["id"], "doe-2024-fish")
        self.assertIs(data["new"][0]["confirm"], False)
        self.assertIn("   # suggested", text)
        self.assertEqual(counts["papers"]["need_id"], 1)

    def test_confirm_yes_appends_and_writes_items(self):
        self.manifest([])
        self.export([paper()])
        _, pending_out, _ = self.run_import()
        pending = self.confirmed(pending_out, **{"r-aaaaaaa1": {"confirm": True}})
        outputs, po, counts = self.run_import(pending)
        self.assertIsNone(po)
        manifest = yaml.safe_load(outputs["data/manifest.yml"])
        self.assertEqual(manifest, [{"uid": "r-aaaaaaa1", "type": "papers", "id": "doe-2024-fish"}])
        items = yaml.safe_load(outputs["data/items.yml"])
        self.assertEqual(items["schema_version"], 1)
        self.assertEqual(counts["papers"]["new_ids"], 1)

    def test_quoted_and_bare_answers(self):
        self.manifest([])
        self.export([paper()])
        _, pending_out, _ = self.run_import()
        for answer in (True, "yes", "Yes"):
            pending = self.confirmed(pending_out, **{"r-aaaaaaa1": {"confirm": answer}})
            self.assertIsNone(self.run_import(pending)[1], answer)
        for answer in (False, "no", None):
            pending = self.confirmed(pending_out, **{"r-aaaaaaa1": {"confirm": answer}})
            self.assertIsNotNone(self.run_import(pending)[1], answer)

    def test_edited_id_is_used_and_title_edit_ignored(self):
        self.manifest([])
        self.export([paper()])
        _, pending_out, _ = self.run_import()
        pending = self.confirmed(pending_out, **{
            "r-aaaaaaa1": {"confirm": True, "id": "doe-2024-mine", "title": "other"}})
        outputs, _, _ = self.run_import(pending)
        self.assertEqual(yaml.safe_load(outputs["data/manifest.yml"])[0]["id"], "doe-2024-mine")

    def test_bad_and_duplicate_ids_keep_pending(self):
        self.manifest([{"uid": "r-zzzzzzz9", "type": "papers", "id": "doe-2024-used"}])
        self.items([paper(uid="r-zzzzzzz9")])
        self.export([paper(uid="r-zzzzzzz9"), paper()])
        _, pending_out, _ = self.run_import()
        for bad in ("Bad ID", "doe-2024-used", ""):
            pending = self.confirmed(pending_out, **{"r-aaaaaaa1": {"confirm": True, "id": bad}})
            outputs, po, counts = self.run_import(pending)
            self.assertEqual((outputs, po is not None), ({}, True), bad)
            self.assertTrue(counts["problems"], bad)

    def test_changed_export_keeps_answers_that_still_apply(self):
        self.manifest([])
        a, b = paper(), talk()
        self.export([a, b])
        _, pending_out, _ = self.run_import()
        pending = self.confirmed(pending_out, **{
            "r-aaaaaaa1": {"confirm": True, "id": "doe-2024-mine"}})
        self.export([a, b, talk(uid="r-ccccccc3", title="Another talk")])
        outputs, po, _ = self.run_import(pending)
        self.assertIsNotNone(po)
        by_uid = {e["uid"]: e for e in po["new"]}
        self.assertEqual(by_uid["r-aaaaaaa1"]["id"], "doe-2024-mine")
        self.assertEqual(by_uid["r-aaaaaaa1"]["confirm"], "yes")
        self.assertTrue(by_uid["r-ccccccc3"]["suggested"])

    def test_two_new_items_get_different_ids(self):
        self.manifest([])
        self.export([paper(), paper(uid="r-ddddddd4")])
        _, po, _ = self.run_import()
        ids = [e["id"] for e in po["new"]]
        self.assertEqual(ids, ["doe-2024-fish", "doe-2024-fish-chips"])


class Suggest(unittest.TestCase):
    def test_second_word_on_clash_then_empty(self):
        r = paper()
        self.assertEqual(imp.suggest_id(r, {"doe-2024-fish"}), "doe-2024-fish-chips")
        self.assertEqual(imp.suggest_id(r, {"doe-2024-fish", "doe-2024-fish-chips"}), "")

    def test_two_d_is_skipped(self):
        r = paper(title="2D culture models")
        self.assertEqual(imp.suggest_id(r, set()), "doe-2024-culture")

    def test_common_words_skipped(self):
        self.assertEqual(imp.suggest_id(paper(title="The effects of the drug"), set()),
                         "doe-2024-effects")
        self.assertEqual(imp.suggest_id(paper(title="Sobre los efectos"), set()),
                         "doe-2024-efectos")

    def test_accents_and_compound_surnames(self):
        self.assertEqual(imp.suggest_id(
            paper(authors=("García-López J",), title="Señales"), set()),
            "garcia-lopez-2024-senales")
        self.assertEqual(imp.suggest_id(
            paper(authors=("de la Fuente MJ",), title="Neurons"), set()),
            "de-la-fuente-2024-neurons")

    def test_no_qualifying_word(self):
        self.assertEqual(imp.suggest_id(paper(title="of a 2D"), set()), "")


class Missing(Case):
    def setUp(self):
        super().setUp()
        self.manifest([{"uid": "r-aaaaaaa1", "type": "papers", "id": "doe-2024-fish"},
                       {"uid": "r-bbbbbbb2", "type": "talks", "id": "doe-2024-mito"}])
        self.items([paper(), talk()])
        self.export([talk()])

    def test_missing_item_is_listed_and_waits(self):
        outputs, po, counts = self.run_import()
        self.assertEqual(outputs, {})
        self.assertEqual([m["uid"] for m in po["missing"]], ["r-aaaaaaa1"])
        self.assertEqual(po["missing"][0]["title"], "Fish and chips study")
        self.assertEqual(counts["papers"]["missing"], 1)

    def test_withdraw_uses_today(self):
        _, po, _ = self.run_import()
        pending = self.confirmed(po, **{"r-aaaaaaa1": {"confirm": "withdraw"}})
        outputs, po2, counts = self.run_import(pending)
        self.assertIsNone(po2)
        entries = yaml.safe_load(outputs["data/manifest.yml"])
        self.assertEqual(entries[0]["withdrawn"], "2026-12-01")
        self.assertEqual(counts["papers"]["newly_withdrawn"], 1)
        # The withdrawn record is kept in items.yml for its tombstone.
        kept = yaml.safe_load(outputs["data/items.yml"])["items"]
        self.assertEqual(sorted(r["uid"] for r in kept), ["r-aaaaaaa1", "r-bbbbbbb2"])

    def test_yes_is_refused_for_missing(self):
        _, po, _ = self.run_import()
        pending = self.confirmed(po, **{"r-aaaaaaa1": {"confirm": True}})
        outputs, po2, counts = self.run_import(pending)
        self.assertEqual((outputs, po2 is not None), ({}, True))
        self.assertTrue(counts["problems"])


class Cv(Case):
    def setUp(self):
        super().setUp()
        self.manifest([])
        self.export([])

    def test_no_cv(self):
        self.assertEqual(self.run_import()[2]["cv"], "none")

    def test_new_cv_is_stripped_and_dated(self):
        src = make_pdf("Hello", info={"/Author": "Someone"})
        self.cv(src)
        outputs, _, counts = self.run_import()
        self.assertEqual(counts["cv"], "updated")
        self.assertEqual(outputs["cv/cv-public.pdf"], strip_pdf(src))
        self.assertEqual(yaml.safe_load(outputs["data/cv.yml"]), {"date": "2026-12-01"})

    def test_unchanged_when_only_metadata_differs(self):
        self.repo["cv/cv-public.pdf"] = strip_pdf(make_pdf("Hello"))
        self.cv(make_pdf("Hello", info={"/Author": "Someone"}))
        outputs, _, counts = self.run_import()
        self.assertEqual(counts["cv"], "unchanged")
        self.assertNotIn("cv/cv-public.pdf", outputs)

    def test_waiting_pending_skips_cv(self):
        self.export([paper()])
        self.cv(make_pdf("Hello"))
        outputs, po, counts = self.run_import()
        self.assertEqual((outputs, counts["cv"]), ({}, "none"))


class Headers(unittest.TestCase):
    def test_manifest_header_matches_committed_file(self):
        root = Path(__file__).resolve().parent.parent
        head = (root / "data" / "manifest.yml").read_text(encoding="utf-8")
        self.assertTrue(head.startswith(imp.MANIFEST_HEADER))

    def test_rendered_pending_loads_back_and_has_no_empty_sections_error(self):
        text = imp.render_pending({"new": [], "missing": []})
        self.assertEqual(yaml.safe_load(text), {"new": [], "missing": []})


if __name__ == "__main__":
    unittest.main()
