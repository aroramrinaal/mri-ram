"""Command-line interface for mri-ram."""

from __future__ import annotations

import argparse
import json
import sys
import time

from mri_ram.formatters import format_snapshot
from mri_ram.snapshot import build_snapshot


def positive_int(value: str) -> int:
    parsed = int(value)
    if parsed <= 0:
        raise argparse.ArgumentTypeError("must be greater than zero")
    return parsed


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mri-ram",
        description="Show local RAM usage, memory pressure, swap, and top RSS processes on macOS.",
    )
    parser.add_argument("--json", action="store_true", help="print the snapshot as JSON")
    parser.add_argument(
        "--raw",
        action="store_true",
        help="include raw vm_stat, memory_pressure, and swap output in JSON",
    )
    parser.add_argument(
        "--limit",
        type=positive_int,
        default=10,
        help="number of process groups and processes to show in text output",
    )
    parser.add_argument(
        "--watch",
        type=positive_int,
        metavar="SECONDS",
        help="refresh text output every N seconds",
    )
    return parser


def print_once(args: argparse.Namespace) -> None:
    snapshot = build_snapshot(include_raw=args.raw)
    if args.json:
        print(json.dumps(snapshot, indent=2, sort_keys=True))
        return

    print(format_snapshot(snapshot, args.limit))


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    if args.json and args.watch:
        parser.error("--watch is only supported for text output")

    if not args.watch:
        print_once(args)
        return

    try:
        while True:
            print("\033[2J\033[H", end="")
            print_once(args)
            sys.stdout.flush()
            time.sleep(args.watch)
    except KeyboardInterrupt:
        print()
