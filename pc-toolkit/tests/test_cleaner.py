import os, tempfile, unittest
from unittest import mock
from pctoolkit import cleaner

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

if __name__ == "__main__":
    unittest.main()
