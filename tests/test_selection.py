from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from tentamaker.scripts import make_exam


class SelectionTests(TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        self.config = root / "config.toml"
        self.config.write_text("seed = 0\n")
        self.history = root / "selection"
        self.history.mkdir()
        paths = patch.multiple(
            make_exam, _config_path_local=root, _dir_selection=self.history
        )
        paths.start()
        self.addCleanup(paths.stop)

    def test_only_variant_is_reused_but_other_questions_can_change(self):
        make_exam.save_selection([("A", 1, 1), ("A", 2, 1)], "2026-01-01")
        questions = {("A", 1, 1): (), ("A", 2, 1): (), ("A", 2, 2): ()}
        selected = make_exam.create_selection(questions, True, "2026-02-01")
        self.assertEqual(selected, [("A", 1, 1), ("A", 2, 2)])

    def test_configured_seed_is_reproducible(self):
        questions = {("A", i, v): () for i in range(1, 9) for v in range(1, 6)}
        with patch("os.urandom", return_value=b"1234"):
            first = make_exam.create_selection(questions, True, "2026-02-01")
        with patch("os.urandom", return_value=b"9876"):
            second = make_exam.create_selection(questions, True, "2026-02-01")
        self.assertEqual(first, second)

    def test_existing_selection_takes_priority(self):
        make_exam.save_selection([("A", 1, 1)], "2026-02-01")
        questions = {("A", 1, 1): (), ("A", 1, 2): ()}
        self.assertEqual(
            make_exam.create_selection(questions, True, "2026-02-01"),
            [("A", 1, 1)],
        )

    def test_nonrandom_selection_still_uses_last_variant(self):
        questions = {("B", 2, 3): (), ("B", 2, 1): ()}
        self.assertEqual(
            make_exam.create_selection(questions, False, "2026-02-01"),
            [("B", 2, 3)],
        )

    def test_previous_exam_ignores_future_dates_and_unrelated_files(self):
        make_exam.save_selection([("A", 1, 1)], "2026-01-01")
        make_exam.save_selection([("A", 1, 2)], "2026-03-01")
        (self.history / "notes.txt").touch()
        self.config.write_text("")
        questions = {("A", 1, 1): (), ("A", 1, 2): ()}
        self.assertEqual(
            make_exam.create_selection(questions, True, "2026-02-01"),
            [("A", 1, 2)],
        )
