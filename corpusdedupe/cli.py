'''Command line interface for corpusdedupe.'''
import argparse
import json
import sys
from pathlib import Path

from .core import (
    TEXT_SUFFIXES,
    ShingleCache,
    dedupe_paragraphs,
    load_paragraphs,
    summary,
    write_csv_report,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog='corpusdedupe',
        description='Remove near-duplicate paragraphs using shingle hashes.',
    )
    parser.add_argument('corpus', type=Path)
    parser.add_argument('--shingle', type=int, default=5)
    parser.add_argument('--threshold', type=float, default=0.9)
    parser.add_argument('--report', type=Path)
    parser.add_argument('--cache', type=Path)
    parser.add_argument('--suffix', action='append')
    parser.add_argument('--json', action='store_true', dest='as_json')
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.shingle < 1:
        print('shingle size must be at least 1', file=sys.stderr)
        return 2
    if not 0 < args.threshold <= 1:
        print('threshold must be in (0, 1]', file=sys.stderr)
        return 2
    suffixes = {suffix.lower() for suffix in (args.suffix or TEXT_SUFFIXES)}
    try:
        paragraphs = load_paragraphs(args.corpus, suffixes)
    except FileNotFoundError:
        print(f'corpus not found: {args.corpus}', file=sys.stderr)
        return 2
    cache = ShingleCache(args.cache) if args.cache else None
    try:
        kept, duplicates = dedupe_paragraphs(
            paragraphs,
            shingle_size=args.shingle,
            threshold=args.threshold,
            cache=cache,
        )
    finally:
        if cache is not None:
            cache.close()
    result = summary(kept, duplicates)
    if args.report:
        write_csv_report(args.report, kept, duplicates)
    if args.as_json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print('kept {} paragraphs; dropped {} near-duplicates'.format(result['kept'], result['duplicates']))
    return 0
