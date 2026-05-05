# corpus-near-deduper

Near-duplicate paragraph filter for local text corpora. Hashes overlapping word shingles and drops paragraphs whose Jaccard similarity meets a threshold.

```sh
python -m corpusdedupe corpus/ --shingle 5 --threshold 0.9 --report duplicates.csv
```
