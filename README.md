# mri-ram

Local RAM and memory pressure monitoring for this Mac, exposed as a terminal
command.

## Install On This Machine

This repo is meant to be wired into the interactive shell as `mri-ram`.
On macOS, a small symlink is enough: the code stays in this repo, while the
command name lives in a directory your shell already searches.

```sh
mkdir -p "$HOME/.local/bin"
ln -sf "$PWD/scripts/snapshot.py" "$HOME/.local/bin/mri-ram"
```

This is useful because:

- `mri-ram` works from any terminal directory, not only from this repo
- changes made in this repo are picked up immediately by the command
- no Python package install step is needed for this Mac-focused utility
- the command can be replaced or removed by changing one symlink

Make sure `~/.local/bin` is on your zsh `PATH`:

```sh
echo 'export PATH="$HOME/.local/bin:$PATH"' >> "$HOME/.zshrc"
```

Open a new terminal, or reload zsh:

```sh
source "$HOME/.zshrc"
```

Then verify the command points at this repo:

```sh
command -v mri-ram
ls -l "$(command -v mri-ram)"
```

New zsh sessions can then run:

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

## Code Layout

- `scripts/snapshot.py`: executable entrypoint used by the `mri-ram` symlink
- `scripts/mri_ram/cli.py`: argument parsing, JSON output, and watch mode
- `scripts/mri_ram/snapshot.py`: assembles one memory snapshot
- `scripts/mri_ram/parsers.py`: parses macOS command output
- `scripts/mri_ram/processes.py`: reads and groups process RSS data
- `scripts/mri_ram/formatters.py`: renders the human-readable terminal view
