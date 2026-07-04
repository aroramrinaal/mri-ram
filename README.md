# mri-ram

Local RAM and memory pressure monitoring utilities for this Mac.

## Snapshot

Run:

```sh
./scripts/snapshot.py
```

Returns one JSON snapshot with:

- `memory`: total, used, available, page counts
- `pressure`: memory pressure counters, swapins/swapouts, pageouts
- `swap`: current macOS swap usage
- `processGroups`: highest RSS process families
- `topProcesses`: highest RSS processes
- `raw`: original command outputs for audit/debugging
