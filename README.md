# mri-ram

Local RAM and memory pressure monitoring for this Mac, exposed as a terminal
command.

## Install On This Machine

This repo is meant to be wired into the interactive shell as `mri-ram`.

```sh
ln -sf "$PWD/scripts/snapshot.py" "$HOME/.local/bin/mri-ram"
```

`~/.local/bin` is already loaded from `~/.zshrc`, so new zsh sessions can run:

```sh
mri-ram
```

## Usage

Human-readable summary:

```sh
mri-ram
```

Refresh every 5 seconds:

```sh
mri-ram --watch 5
```

Machine-readable JSON:

```sh
mri-ram --json
```

Include raw macOS command output in JSON for audit/debugging:

```sh
mri-ram --json --raw
```

Show more or fewer process rows:

```sh
mri-ram --limit 20
```

## Snapshot Data

The command collects:

- `memory`: total, used, available, page counts
- `pressure`: memory pressure counters, swapins/swapouts, pageouts
- `swap`: current macOS swap usage
- `processGroups`: highest RSS process families
- `topProcesses`: highest RSS processes
- `raw`: original command outputs when `--raw` is used

It uses local macOS tools only: `vm_stat`, `memory_pressure`, `sysctl`, and
`ps`.
