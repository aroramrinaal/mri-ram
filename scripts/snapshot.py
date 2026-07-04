#!/usr/bin/env python3
"""Inspect this Mac's RAM pressure from the terminal."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import platform
import re
import subprocess
import sys
import time
from typing import Any


GIB = 1024**3
MIB = 1024**2


def run(command: list[str]) -> str:
    return subprocess.check_output(command, text=True, stderr=subprocess.STDOUT)


def parse_vm_stat(output: str) -> dict[str, Any]:
    page_size_match = re.search(r"page size of (\d+) bytes", output)
    if not page_size_match:
        raise RuntimeError("Could not read page size from vm_stat output")

    pages: dict[str, int] = {}
    for line in output.splitlines():
        match = re.match(r"([^:]+):\s+([0-9]+)\.", line.strip())
        if match:
            key = (
                match.group(1)
                .lower()
                .replace('"', "")
                .replace("-", "_")
                .replace(" ", "_")
            )
            pages[key] = int(match.group(2))

    return {
        "pageSizeBytes": int(page_size_match.group(1)),
        "pages": pages,
    }


def parse_memory_pressure(output: str) -> dict[str, Any]:
    total_match = re.search(r"The system has (\d+)", output)
    free_percent_match = re.search(r"System-wide memory free percentage:\s+(\d+)%", output)

    return {
        "totalBytes": int(total_match.group(1)) if total_match else None,
        "systemWideFreePercent": int(free_percent_match.group(1))
        if free_percent_match
        else None,
    }


def parse_swap(output: str) -> dict[str, Any]:
    match = re.search(
        r"total = ([0-9.]+)([A-Z])\s+used = ([0-9.]+)([A-Z])\s+free = ([0-9.]+)([A-Z])",
        output,
    )
    encrypted = "encrypted" in output
    if not match:
        return {
            "totalBytes": None,
            "usedBytes": None,
            "freeBytes": None,
            "encrypted": encrypted,
        }

    def to_bytes(value: str, unit: str) -> int:
        multiplier = {"K": 1024, "M": MIB, "G": GIB, "T": 1024**4}[unit]
        return int(float(value) * multiplier)

    return {
        "totalBytes": to_bytes(match.group(1), match.group(2)),
        "usedBytes": to_bytes(match.group(3), match.group(4)),
        "freeBytes": to_bytes(match.group(5), match.group(6)),
        "encrypted": encrypted,
    }


def process_family(args: str) -> str:
    if "/Applications/Codex.app" in args:
        return "Codex"
    if "Codex Computer Use.app" in args:
        return "Codex Computer Use"
    if "/Applications/" in args and ".app/" in args:
        match = re.search(r"/Applications/(.+?)\.app/", args)
        if match:
            return match.group(1)
    if "railway mcp" in args:
        return "Railway MCP"
    if "mediaanalysisd" in args or "photoanalysisd" in args or "photolibraryd" in args:
        return "Apple photo/media analysis"
    if "mds_stores" in args or "corespotlightd" in args or "Spotlight.app" in args:
        return "Spotlight/indexing"
    return os.path.basename(args.split()[0]) if args.split() else "unknown"


def process_name(args: str) -> str:
    if "/Applications/" in args and ".app/" in args:
        match = re.search(r"/Applications/(.+?\.app)", args)
        if match:
            return match.group(1)
    return os.path.basename(args.split()[0]) if args.split() else "unknown"


def process_rows() -> list[dict[str, Any]]:
    output = run(["ps", "-axo", "pid,rss,args"])
    processes: list[dict[str, Any]] = []
    for line in output.splitlines()[1:]:
        parts = line.strip().split(maxsplit=2)
        if len(parts) < 2:
            continue
        pid = int(parts[0])
        rss_bytes = int(parts[1]) * 1024
        args = parts[2] if len(parts) > 2 else ""
        processes.append(
            {
                "pid": pid,
                "rssBytes": rss_bytes,
                "rssMiB": round(rss_bytes / MIB, 1),
                "name": process_name(args),
                "family": process_family(args),
                "args": args,
            }
        )

    return sorted(processes, key=lambda process: process["rssBytes"], reverse=True)


def top_processes(processes: list[dict[str, Any]], limit: int = 20) -> list[dict[str, Any]]:
    return processes[:limit]


def process_groups(processes: list[dict[str, Any]], limit: int = 20) -> list[dict[str, Any]]:
    groups: dict[str, dict[str, Any]] = {}
    for process in processes:
        family = process["family"]
        group = groups.setdefault(
            family,
            {
                "family": family,
                "rssBytes": 0,
                "rssMiB": 0.0,
                "processCount": 0,
            },
        )
        group["rssBytes"] += process["rssBytes"]
        group["processCount"] += 1

    for group in groups.values():
        group["rssMiB"] = round(group["rssBytes"] / MIB, 1)

    return sorted(groups.values(), key=lambda group: group["rssBytes"], reverse=True)[:limit]


def build_snapshot(include_raw: bool = False) -> dict[str, Any]:
    vm_stat_raw = run(["vm_stat"])
    memory_pressure_raw = run(["memory_pressure"])
    swap_raw = run(["sysctl", "vm.swapusage"])

    vm = parse_vm_stat(vm_stat_raw)
    pressure = parse_memory_pressure(memory_pressure_raw)
    swap = parse_swap(swap_raw)

    page_size = vm["pageSizeBytes"]
    pages = vm["pages"]
    total_bytes = pressure["totalBytes"] or 24 * GIB
    available_pages = pages.get("pages_free", 0) + pages.get("pages_speculative", 0)
    detailed_used_pages = (
        pages.get("pages_active", 0)
        + pages.get("pages_inactive", 0)
        + pages.get("pages_wired_down", 0)
        + pages.get("pages_occupied_by_compressor", 0)
    )

    available_bytes = available_pages * page_size
    used_bytes = max(total_bytes - available_bytes, 0)
    detailed_used_bytes = detailed_used_pages * page_size
    processes = process_rows()

    snapshot = {
        "capturedAt": dt.datetime.now(dt.timezone.utc).isoformat(),
        "host": platform.node(),
        "memory": {
            "totalBytes": total_bytes,
            "totalGiB": round(total_bytes / GIB, 2),
            "availableBytes": available_bytes,
            "availableGiB": round(available_bytes / GIB, 2),
            "usedBytes": used_bytes,
            "usedGiB": round(used_bytes / GIB, 2),
            "usedPercent": round((used_bytes / total_bytes) * 100, 1),
            "detailedUsedBytes": detailed_used_bytes,
            "detailedUsedGiB": round(detailed_used_bytes / GIB, 2),
            "pageSizeBytes": page_size,
            "pages": pages,
        },
        "pressure": {
            "systemWideFreePercent": pressure["systemWideFreePercent"],
            "throttledPages": pages.get("pages_throttled", 0),
            "pageouts": pages.get("pageouts", 0),
            "swapins": pages.get("swapins", 0),
            "swapouts": pages.get("swapouts", 0),
            "compressorPages": pages.get("pages_occupied_by_compressor", 0),
            "compressedPages": pages.get("pages_stored_in_compressor", 0),
        },
        "swap": swap,
        "processGroups": process_groups(processes),
        "topProcesses": top_processes(processes),
    }

    if include_raw:
        snapshot["raw"] = {
            "vmStat": vm_stat_raw,
            "memoryPressure": memory_pressure_raw,
            "swapUsage": swap_raw,
        }

    return snapshot


def gib(value: int | None) -> str:
    if value is None:
        return "unknown"
    return f"{value / GIB:.2f} GiB"


def pressure_label(snapshot: dict[str, Any]) -> str:
    memory = snapshot["memory"]
    pressure = snapshot["pressure"]
    swap = snapshot["swap"]
    free_percent = pressure["systemWideFreePercent"]

    if (
        pressure["throttledPages"] > 0
        or memory["usedPercent"] >= 95
        or (free_percent is not None and free_percent <= 5)
        or (swap["usedBytes"] and swap["usedBytes"] > 2 * GIB)
    ):
        return "critical"
    if (
        memory["usedPercent"] >= 90
        or (free_percent is not None and free_percent <= 15)
        or swap["usedBytes"]
    ):
        return "watch"
    return "healthy"


def format_snapshot(snapshot: dict[str, Any], limit: int) -> str:
    memory = snapshot["memory"]
    pressure = snapshot["pressure"]
    swap = snapshot["swap"]
    label = pressure_label(snapshot)

    lines = [
        f"mri-ram on {snapshot['host']} ({label})",
        f"Captured: {snapshot['capturedAt']}",
        "",
        "Memory",
        f"  Used:      {memory['usedGiB']:.2f} / {memory['totalGiB']:.2f} GiB ({memory['usedPercent']:.1f}%)",
        f"  Available: {memory['availableGiB']:.2f} GiB",
        f"  Free:      {pressure['systemWideFreePercent']}% system-wide",
        "",
        "Pressure",
        f"  Swap:       {gib(swap['usedBytes'])} used / {gib(swap['totalBytes'])} total",
        f"  Pageouts:   {pressure['pageouts']:,}",
        f"  Swap in/out: {pressure['swapins']:,} / {pressure['swapouts']:,}",
        f"  Compressor: {pressure['compressorPages']:,} resident pages, {pressure['compressedPages']:,} stored pages",
        "",
        f"Top process families by RSS (top {limit})",
    ]

    for group in snapshot["processGroups"][:limit]:
        lines.append(
            f"  {group['family'][:34]:34} {group['rssMiB']:>9.1f} MiB  {group['processCount']:>3} proc"
        )

    lines.extend(["", f"Top processes by RSS (top {limit})"])
    for process in snapshot["topProcesses"][:limit]:
        lines.append(
            f"  {process['pid']:>6}  {process['rssMiB']:>9.1f} MiB  {process['name'][:44]}"
        )

    return "\n".join(lines)


def positive_int(value: str) -> int:
    parsed = int(value)
    if parsed <= 0:
        raise argparse.ArgumentTypeError("must be greater than zero")
    return parsed


def parser() -> argparse.ArgumentParser:
    cli = argparse.ArgumentParser(
        prog="mri-ram",
        description="Show local RAM usage, memory pressure, swap, and top RSS processes on macOS.",
    )
    cli.add_argument("--json", action="store_true", help="print the snapshot as JSON")
    cli.add_argument(
        "--raw",
        action="store_true",
        help="include raw vm_stat, memory_pressure, and swap output in JSON",
    )
    cli.add_argument(
        "--limit",
        type=positive_int,
        default=10,
        help="number of process groups and processes to show in text output",
    )
    cli.add_argument(
        "--watch",
        type=positive_int,
        metavar="SECONDS",
        help="refresh text output every N seconds",
    )
    return cli


def print_once(args: argparse.Namespace) -> None:
    snapshot = build_snapshot(include_raw=args.raw)
    if args.json:
        print(json.dumps(snapshot, indent=2, sort_keys=True))
        return

    print(format_snapshot(snapshot, args.limit))


def main() -> None:
    args = parser().parse_args()
    if args.json and args.watch:
        parser().error("--watch is only supported for text output")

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


if __name__ == "__main__":
    main()
