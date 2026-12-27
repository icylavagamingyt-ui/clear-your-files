import os, tempfile, unittest
from unittest import mock
from pctoolkit import analyzer, cleaner, renamer

class CleanerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        # Allow the test folder even though Windows keeps it under AppData
        patch = mock.patch.object(cleaner, "SKIP", {".git"})
        patch.start()
        self.addCleanup(patch.stop)

    def make(self, name, text):
        path = os.path.join(self.tmp.name, name)
        with open(path, "w") as f:
            f.write(text)
        return path

    def test_finds_only_identical_files(self):
        a, b = self.make("a", "same"), self.make("b", "same")
        self.make("c", "diff")
        groups = cleaner.find_duplicates(self.tmp.name)
        self.assertEqual(len(groups), 1)
        self.assertEqual(set(groups[0][1]), {a, b})

    def test_keeps_changed_file(self):
        a, b = self.make("a", "same"), self.make("b", "new!")
        with mock.patch.object(cleaner, "recycle") as recycle:
            self.assertEqual(cleaner.remove_duplicates(a, [b]), (0, 1))
        recycle.assert_not_called()

    def test_never_removes_the_kept_file(self):
        a = self.make("a", "same")
        with mock.patch.object(cleaner, "recycle") as recycle:
            self.assertEqual(cleaner.remove_duplicates(a, [a]), (0, 1))
        recycle.assert_not_called()
    def test_large_files_filtered_and_sorted(self):
        small = self.make("small", "x")
        big = self.make("big", "x" * 2 * 1024 * 1024)
        mid = self.make("mid", "x" * 1024 * 1024)
        found = [p for p, _ in cleaner.find_large(self.tmp.name, 1)]
        self.assertEqual(found, [big, mid])
        self.assertNotIn(small, found)
    def test_analyze_groups_by_folder_and_type(self):
        os.mkdir(os.path.join(self.tmp.name, "docs"))
        self.make(os.path.join("docs", "a.txt"), "1234")
        folders, types = analyzer.analyze(self.tmp.name)
        self.assertEqual(folders, [("docs", 4)])
        self.assertEqual(types, [("Documents", 4)])

    def test_empty_folders(self):
        outer = os.path.join(self.tmp.name, "outer")
        os.makedirs(os.path.join(outer, "inner"))
        self.assertEqual(analyzer.find_empty(self.tmp.name), [outer])
        self.make(os.path.join("outer", "inner", "file"), "x")
        with mock.patch.object(cleaner, "recycle") as recycle:
            with self.assertRaises(OSError):
                analyzer.remove_empty(outer)
        recycle.assert_not_called()
    def test_rename_and_undo(self):
        self.make("a.txt", "1")
        pairs = renamer.plan(self.tmp.name, prefix="new-")
        renamer.apply(self.tmp.name, pairs)
        self.assertEqual(os.listdir(self.tmp.name), ["new-a.txt"])
        renamer.apply(self.tmp.name, [(new, old) for old, new in pairs])
        self.assertEqual(os.listdir(self.tmp.name), ["a.txt"])

    def test_rename_refuses_collisions(self):
        self.make("a.txt", "1")
        self.make("ab.txt", "2")
        with self.assertRaises(ValueError):
            renamer.plan(self.tmp.name, find="b")

if __name__ == "__main__":
    unittest.main()
