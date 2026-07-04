"""Parsers for macOS memory command output."""

from __future__ import annotations

import re
from typing import Any

from mri_ram.constants import GIB, MIB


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

    return {
        "totalBytes": to_bytes(match.group(1), match.group(2)),
        "usedBytes": to_bytes(match.group(3), match.group(4)),
        "freeBytes": to_bytes(match.group(5), match.group(6)),
        "encrypted": encrypted,
    }


def to_bytes(value: str, unit: str) -> int:
    multiplier = {"K": 1024, "M": MIB, "G": GIB, "T": 1024**4}[unit]
    return int(float(value) * multiplier)
