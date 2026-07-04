"""Build memory snapshots from local macOS commands."""

from __future__ import annotations

import datetime as dt
import platform
from typing import Any

from mri_ram.commands import run
from mri_ram.constants import GIB
from mri_ram.parsers import parse_memory_pressure, parse_swap, parse_vm_stat
from mri_ram.processes import process_groups, process_rows, top_processes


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
