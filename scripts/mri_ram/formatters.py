"""Human-readable snapshot formatting."""

from __future__ import annotations

from typing import Any

from mri_ram.constants import GIB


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
