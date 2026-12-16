import tempfile
import unittest
from pathlib import Path

from corpusdedupe.core import (
    ShingleCache,
    dedupe_paragraphs,
    load_paragraphs,
    normalize_text,
    paragraph_similarity,
    shingle_hashes,
    tokenize,
)


class CoreTest(unittest.TestCase):
    def test_normalize_text(self):
        self.assertEqual(normalize_text('Hello, WORLD!! 42'), 'hello world 42')

    def test_shingle_count(self):
        tokens = tokenize('one two three four five')
        self.assertEqual(len(shingle_hashes(tokens, 3)), 3)

    def test_identical_paragraphs_score_one(self):
        self.assertEqual(paragraph_similarity('a b c d e', 'a b c d e', 2), 1.0)

    def test_dedupe_keeps_first(self):
        paragraphs = [
            {'path': 'a.txt', 'index': 0, 'text': 'alpha beta gamma delta epsilon'},
            {'path': 'b.txt', 'index': 0, 'text': 'alpha beta gamma delta epsilon'},
            {'path': 'c.txt', 'index': 0, 'text': 'zeta eta theta iota kappa'},
        ]
        kept, duplicates = dedupe_paragraphs(paragraphs, shingle_size=3, threshold=0.9)
        self.assertEqual(len(kept), 2)
        self.assertEqual(len(duplicates), 1)
        self.assertEqual(duplicates[0]['duplicate_of'], 'a.txt')

    def test_load_txt_and_csv(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'a.txt').write_text('one two three.\n\nfour five six.\n', encoding='utf-8')
            (root / 'b.csv').write_text('text\nfoo bar\nfoo bar\n', encoding='utf-8')
            rows = load_paragraphs(root)
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[0]['path'], 'a.txt')

    def test_csv_without_header(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'rows.csv').write_text('foo bar\nfoo bar\n', encoding='utf-8')
            rows = load_paragraphs(root)
        self.assertEqual(len(rows), 2)

    def test_cache_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache = ShingleCache(Path(tmp) / 'cache.sqlite')
            cache.put('alpha beta', 2, {'x', 'y'})
            self.assertEqual(cache.get('alpha beta', 2), {'x', 'y'})
            cache.close()


if __name__ == '__main__':
    unittest.main()
