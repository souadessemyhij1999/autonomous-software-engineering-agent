# Benchmark report

> **Scripted mock backend.** The replies are fixed files, so these numbers only show that the
> pipeline works end to end. They say nothing about how well any workflow performs.

- Model: mock / scripted, temperature 0.0
- Started: 2026-12-25T23:59:44+00:00, tool 0.3.0, commit 2a6eb55
- Prompts: version 2026-12-a; sandbox: local
- Machine: Linux-6.18.44-fc-v5705-x86_64-with-glibc2.39, 2 CPUs, Python 3.13.18
- Tasks: 15, repeats: 1

## Results

| Metric | A: single pass | B: single agent + repairs | B: single agent (held-out) | C: specialised agents | C: specialised (held-out) |
|---|---:|---:|---:|---:|---:|
| Runs (tasks x repeats) | 15 | 15 | 15 | 15 | 15 |
| Solved | 4 | 14 | 5 | 14 | 6 |
| Final success rate | 26.7 % | 93.3 % | 33.3 % | 93.3 % | 40.0 % |
| First-attempt success | 26.7 % | 26.7 % | 26.7 % | 26.7 % | 26.7 % |
| Acceptance tests passed (final attempts) | 93.6 % | 99.4 % | 95.5 % | 99.4 % | 96.4 % |
| Solved only after repair | 0 | 10 | 1 | 10 | 2 |
| Mean attempts per run | 1.00 | 1.93 | 1.07 | 1.93 | 1.13 |
| Mean repairs when solved | 0.00 | 0.79 | 0.20 | 0.79 | 0.33 |
| Mean model calls per run | 1.0 | 1.9 | 1.1 | 3.9 | 3.1 |
| Median runtime per run | 0.2 s | 0.4 s | 0.4 s | 0.8 s | 0.4 s |
| Tokens per run | 720 | 1,837 | 787 | 3,722 | 2,501 |
| Tokens per solved task | 2,700 | 1,968 | 2,360 | 3,988 | 6,252 |
| Estimated cost per solved task | $0.0000 | $0.0000 | $0.0000 | $0.0000 | $0.0000 |
| Regression rate (repairs) | 0.0 % | 14.3 % | 0.0 % | 14.3 % | 0.0 % |
| Generated-test precision | n/a | n/a | n/a | 100.0 % | 100.0 % |

_Token counts are estimated from text length (the backend did not report usage)._

## Why runs failed

Final category of every unsolved run:

| Category | A | B | B* | C | C* |
|---|---:|---:|---:|---:|---:|
| missing exception | 3 | 0 | 3 | 0 | 2 |
| wrong output | 8 | 1 | 7 | 1 | 7 |

## Per task

Solved runs / runs, with mean attempts in brackets.

| Task | Difficulty | A | B | B* | C | C* |
|---|---|---:|---:|---:|---:|---:|
| appliance_config | hard | ✗ 0/1 (1.0) | ✓ 1/1 (2.0) | ✗ 0/1 (1.0) | ✓ 1/1 (2.0) | ✗ 0/1 (1.0) |
| cheapest_start | medium | ✗ 0/1 (1.0) | ✓ 1/1 (2.0) | ✗ 0/1 (1.0) | ✓ 1/1 (2.0) | ✗ 0/1 (1.0) |
| debounce | medium | ✗ 0/1 (1.0) | ✓ 1/1 (2.0) | ✓ 1/1 (2.0) | ✓ 1/1 (2.0) | ✓ 1/1 (2.0) |
| discount | medium | ✗ 0/1 (1.0) | ✓ 1/1 (2.0) | ✗ 0/1 (1.0) | ✓ 1/1 (2.0) | ✗ 0/1 (1.0) |
| energy_report | medium | ✗ 0/1 (1.0) | ✓ 1/1 (2.0) | ✗ 0/1 (1.0) | ✓ 1/1 (2.0) | ✗ 0/1 (1.0) |
| error_log | easy | ✓ 1/1 (1.0) | ✓ 1/1 (1.0) | ✓ 1/1 (1.0) | ✓ 1/1 (1.0) | ✓ 1/1 (1.0) |
| firmware_version | medium | ✓ 1/1 (1.0) | ✓ 1/1 (1.0) | ✓ 1/1 (1.0) | ✓ 1/1 (1.0) | ✓ 1/1 (1.0) |
| hysteresis | easy | ✗ 0/1 (1.0) | ✓ 1/1 (2.0) | ✗ 0/1 (1.0) | ✓ 1/1 (2.0) | ✗ 0/1 (1.0) |
| moving_average | easy | ✓ 1/1 (1.0) | ✓ 1/1 (1.0) | ✓ 1/1 (1.0) | ✓ 1/1 (1.0) | ✓ 1/1 (1.0) |
| parse_duration | medium | ✗ 0/1 (1.0) | ✓ 1/1 (2.0) | ✗ 0/1 (1.0) | ✓ 1/1 (2.0) | ✗ 0/1 (1.0) |
| run_length | medium | ✓ 1/1 (1.0) | ✓ 1/1 (1.0) | ✓ 1/1 (1.0) | ✓ 1/1 (1.0) | ✓ 1/1 (1.0) |
| sensor_csv | hard | ✗ 0/1 (1.0) | ✓ 1/1 (3.0) | ✗ 0/1 (1.0) | ✓ 1/1 (3.0) | ✗ 0/1 (1.0) |
| service_date | medium | ✗ 0/1 (1.0) | ✓ 1/1 (2.0) | ✗ 0/1 (1.0) | ✓ 1/1 (2.0) | ✗ 0/1 (1.0) |
| temperature | easy | ✗ 0/1 (1.0) | ✓ 1/1 (2.0) | ✗ 0/1 (1.0) | ✓ 1/1 (2.0) | ✓ 1/1 (2.0) |
| washer_fsm | hard | ✗ 0/1 (1.0) | ✗ 0/1 (4.0) | ✗ 0/1 (1.0) | ✗ 0/1 (4.0) | ✗ 0/1 (1.0) |
