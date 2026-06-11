# corpus-near-deduper

Near-duplicate paragraph filter for local text corpora. Hashes overlapping word shingles and drops paragraphs whose Jaccard similarity meets a threshold. Writes a CSV report or JSON summary; optional sqlite cache keeps repeat runs cheap.

```sh
python -m corpusdedupe corpus/ --shingle 5 --threshold 0.9 --report duplicates.csv
```

Requires Python 3.10+. Test with `python -m unittest discover -s tests`.
