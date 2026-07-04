"""Local command execution helpers."""

from __future__ import annotations

import subprocess


def run(command: list[str]) -> str:
    return subprocess.check_output(command, text=True, stderr=subprocess.STDOUT)
