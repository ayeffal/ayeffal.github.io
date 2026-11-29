import unittest

from checks import append_only as a

E1 = {"uid": "r-aaaaaaa1", "type": "papers", "id": "doe-2024-a"}
E2 = {"uid": "r-bbbbbbb2", "type": "talks", "id": "doe-2024-b"}


class Manifest(unittest.TestCase):
    def test_append_passes(self):
        self.assertEqual(a.check_manifest([E1], [E1, E2]), [])

    def test_removal_fails(self):
        self.assertTrue(a.check_manifest([E1, E2], [E1]))

    def test_reorder_fails(self):
        self.assertTrue(a.check_manifest([E1, E2], [E2, E1]))

    def test_changed_id_fails(self):
        self.assertTrue(a.check_manifest([E1], [dict(E1, id="doe-2024-z")]))

    def test_withdrawn_added_passes(self):
        self.assertEqual(a.check_manifest([E1], [dict(E1, withdrawn="2026-01-01")]), [])

    def test_withdrawn_changed_fails(self):
        w = dict(E1, withdrawn="2026-01-01")
        self.assertTrue(a.check_manifest([w], [dict(E1, withdrawn="2026-02-02")]))
        self.assertTrue(a.check_manifest([w], [E1]))


class Ledger(unittest.TestCase):
    def test_kept_and_added(self):
        self.assertEqual(a.check_ledger(["# h", "/a/"], ["# h2", "/a/", "/b/"]), [])

    def test_removed_line_fails(self):
        self.assertTrue(a.check_ledger(["/a/", "/b/"], ["/a/"]))


if __name__ == "__main__":
    unittest.main()
