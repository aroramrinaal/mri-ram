#!/usr/bin/env python3
"""Emit a macOS RAM snapshot as JSON."""

from __future__ import annotations

import datetime as dt
import json
import os
import platform
import re
import subprocess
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


def build_snapshot() -> dict[str, Any]:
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

    return {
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
        "raw": {
            "vmStat": vm_stat_raw,
            "memoryPressure": memory_pressure_raw,
            "swapUsage": swap_raw,
        },
    }


def main() -> None:
    print(json.dumps(build_snapshot(), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
