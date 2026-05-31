import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from corpusdedupe.cli import main


class CliTest(unittest.TestCase):
    def _corpus(self, root: Path) -> Path:
        corpus = root / 'corpus'
        corpus.mkdir()
        (corpus / 'a.txt').write_text(
            'alpha beta gamma delta epsilon\n\nalpha beta gamma delta epsilon\n\nomega sigma tau phi chi\n',
            encoding='utf-8',
        )
        return corpus

    def test_report_and_json_summary(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            corpus = self._corpus(root)
            report = root / 'report.csv'
            buffer = io.StringIO()
            with contextlib.redirect_stdout(buffer):
                code = main([
                    str(corpus),
                    '--shingle', '3',
                    '--threshold', '0.9',
                    '--report', str(report),
                    '--json',
                ])
            self.assertEqual(code, 0)
            payload = json.loads(buffer.getvalue())
            self.assertEqual(payload['kept'], 2)
            self.assertEqual(payload['duplicates'], 1)
            report_text = report.read_text(encoding='utf-8')
            self.assertIn('status,path,index', report_text)
            self.assertIn('duplicate', report_text)

    def test_invalid_threshold(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'a.txt').write_text('one two three', encoding='utf-8')
            code = main([str(root), '--threshold', '1.5'])
        self.assertEqual(code, 2)

    def test_missing_corpus(self):
        code = main(['/path/that/does/not/exist'])
        self.assertEqual(code, 2)


if __name__ == '__main__':
    unittest.main()
