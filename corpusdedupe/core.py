'''Near-duplicate paragraph detection built on word shingles.'''
import hashlib
import json
import re
import sqlite3
from pathlib import Path

WORD_RE = re.compile(r'[a-z0-9]+')
TEXT_SUFFIXES = {'.txt', '.md', '.csv'}


def normalize_text(text: str) -> str:
    return ' '.join(WORD_RE.findall(text.lower()))


def tokenize(text: str) -> list[str]:
    return WORD_RE.findall(text.lower())


def shingle_hashes(tokens: list[str], size: int) -> tuple[str, ...]:
    if size < 1:
        raise ValueError('shingle size must be at least 1')
    if not tokens:
        return ()
    if len(tokens) < size:
        joined = ' '.join(tokens)
        return (hashlib.sha1(joined.encode('utf-8')).hexdigest(),)
    hashes = []
    for index in range(len(tokens) - size + 1):
        chunk = ' '.join(tokens[index:index + size])
        hashes.append(hashlib.sha1(chunk.encode('utf-8')).hexdigest())
    return tuple(hashes)


def jaccard(left: set[str], right: set[str]) -> float:
    if not left and not right:
        return 1.0
    if not left or not right:
        return 0.0
    return len(left & right) / len(left | right)


def paragraph_similarity(left: str, right: str, shingle_size: int = 5) -> float:
    left_set = set(shingle_hashes(tokenize(left), shingle_size))
    right_set = set(shingle_hashes(tokenize(right), shingle_size))
    return jaccard(left_set, right_set)


def split_paragraphs(text: str) -> list[str]:
    blocks = re.split(r'\n\s*\n', text.strip())
    return [block.strip() for block in blocks if block.strip()]


def _csv_blocks(text: str) -> list[str]:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if lines and lines[0].lower() in {'text', 'paragraph', 'content'}:
        lines = lines[1:]
    return lines


def iter_corpus_files(root: Path, suffixes: set[str]) -> list[Path]:
    if root.is_file():
        return [root] if root.suffix.lower() in suffixes else []
    return sorted(
        path for path in root.rglob('*')
        if path.is_file() and path.suffix.lower() in suffixes
    )


def load_paragraphs(root: Path, suffixes: set[str] | None = None) -> list[dict]:
    root = Path(root)
    if not root.exists():
        raise FileNotFoundError(str(root))
    allowed = {suffix.lower() for suffix in (suffixes or TEXT_SUFFIXES)}
    base = root if root.is_dir() else root.parent
    paragraphs = []
    for path in iter_corpus_files(root, allowed):
        try:
            text = path.read_text(encoding='utf-8', errors='replace')
        except OSError:
            continue
        blocks = _csv_blocks(text) if path.suffix.lower() == '.csv' else split_paragraphs(text)
        relative = path.relative_to(base) if path.is_relative_to(base) else path.name
        for index, block in enumerate(blocks):
            paragraphs.append({'path': relative.as_posix(), 'index': index, 'text': block})
    return paragraphs


class ShingleCache:
    def __init__(self, path: Path | None):
        self.path = Path(path) if path else None
        self._conn = None
        if self.path is not None:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self._conn = sqlite3.connect(str(self.path))
            self._conn.execute(
                'CREATE TABLE IF NOT EXISTS fingerprints (key TEXT PRIMARY KEY, shingles TEXT NOT NULL)'
            )
            self._conn.commit()

    def _key(self, text: str, size: int) -> str:
        material = f'{size}:{normalize_text(text)}'
        return hashlib.sha1(material.encode('utf-8')).hexdigest()

    def get(self, text: str, size: int) -> set[str] | None:
        if self._conn is None:
            return None
        row = self._conn.execute(
            'SELECT shingles FROM fingerprints WHERE key = ?',
            (self._key(text, size),),
        ).fetchone()
        if row is None:
            return None
        return set(json.loads(row[0]))

    def put(self, text: str, size: int, shingles: set[str]) -> None:
        if self._conn is None:
            return
        self._conn.execute(
            'INSERT OR REPLACE INTO fingerprints (key, shingles) VALUES (?, ?)',
            (self._key(text, size), json.dumps(sorted(shingles))),
        )
        self._conn.commit()

    def close(self) -> None:
        if self._conn is not None:
            self._conn.close()
            self._conn = None


def dedupe_paragraphs(
    paragraphs: list[dict],
    shingle_size: int = 5,
    threshold: float = 0.9,
    cache: ShingleCache | None = None,
) -> tuple[list[dict], list[dict]]:
    if shingle_size < 1:
        raise ValueError('shingle size must be at least 1')
    if not 0 < threshold <= 1:
        raise ValueError('threshold must be in (0, 1]')
    kept = []
    duplicates = []
    for item in paragraphs:
        text = item['text']
        shingles = cache.get(text, shingle_size) if cache else None
        if shingles is None:
            shingles = set(shingle_hashes(tokenize(text), shingle_size))
            if cache is not None:
                cache.put(text, shingle_size, shingles)
        match = None
        best = 0.0
        for existing in kept:
            score = jaccard(shingles, existing['_shingles'])
            if score > best:
                best = score
            if score >= threshold:
                match = existing
                break
        if match is None:
            kept.append({**item, '_shingles': shingles})
        else:
            duplicates.append({
                **item,
                'duplicate_of': match['path'],
                'duplicate_of_index': match['index'],
                'similarity': round(best, 4),
            })
    clean_kept = [
        {key: value for key, value in item.items() if key != '_shingles'}
        for item in kept
    ]
    return clean_kept, duplicates


def summary(kept: list[dict], duplicates: list[dict]) -> dict:
    return {
        'kept': len(kept),
        'duplicates': len(duplicates),
        'total': len(kept) + len(duplicates),
    }


def _csv_cell(value: object) -> str:
    text = str(value)
    if any(char in text for char in ',"\n'):
        return '"' + text.replace('"', '""') + '"'
    return text


def write_csv_report(path: Path, kept: list[dict], duplicates: list[dict]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    header = ['status', 'path', 'index', 'duplicate_of', 'duplicate_of_index', 'similarity', 'text']
    lines = [','.join(header)]
    for row in kept:
        lines.append(','.join([
            'kept',
            _csv_cell(row['path']),
            _csv_cell(row['index']),
            '',
            '',
            '',
            _csv_cell(row['text']),
        ]))
    for row in duplicates:
        lines.append(','.join([
            'duplicate',
            _csv_cell(row['path']),
            _csv_cell(row['index']),
            _csv_cell(row['duplicate_of']),
            _csv_cell(row['duplicate_of_index']),
            _csv_cell(row['similarity']),
            _csv_cell(row['text']),
        ]))
    path.write_text('\n'.join(lines) + '\n', encoding='utf-8')
