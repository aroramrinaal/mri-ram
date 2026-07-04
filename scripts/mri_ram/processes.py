"""Process inspection and grouping."""

from __future__ import annotations

import os
import re
from typing import Any

from mri_ram.commands import run
from mri_ram.constants import MIB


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
