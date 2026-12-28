# Benchmark report

- Model: ollama / qwen2.5-coder:7b, parameter size 7.6B, quantization Q4_K_M, ollama version 0.40.26, temperature 0.0
- Started: 2026-12-28T11:01:44+00:00, tool 0.3.0, commit unknown
- Prompts: version 2026-12-a; sandbox: local
- Machine: Windows-11-10.0.26300-SP0, 8 CPUs, Python 3.12.10
- Tasks: 15, repeats: 1

## Results

| Metric | A: single pass | B: single agent + repairs | C: specialised agents |
|---|---:|---:|---:|
| Runs (tasks x repeats) | 15 | 15 | 15 |
| Solved | 2 | 1 | 0 |
| Final success rate | 13.3 % | 6.7 % | 0.0 % |
| First-attempt success | 13.3 % | 6.7 % | 0.0 % |
| Acceptance tests passed (final attempts) | 66.4 % | 78.2 % | 80.7 % |
| Solved only after repair | 0 | 0 | 0 |
| Mean attempts per run | 1.00 | 3.80 | 4.00 |
| Mean repairs when solved | 0.00 | 0.00 | 0.00 |
| Mean model calls per run | 1.0 | 3.8 | 5.9 |
| Median runtime per run | 98.9 s | 528.3 s | 860.6 s |
| Tokens per run | 780 | 4,830 | 8,336 |
| Tokens per solved task | 5,852 | 72,452 | n/a |
| Estimated cost per solved task | $0.0000 | $0.0000 | n/a |
| Regression rate (repairs) | 0.0 % | 4.8 % | 6.7 % |
| Generated-test precision | n/a | n/a | 46.7 % |

## Why runs failed

Final category of every unsolved run:

| Category | A | B | C |
|---|---:|---:|---:|
| missing exception | 4 | 5 | 5 |
| unexpected exception | 5 | 4 | 6 |
| wrong output | 4 | 5 | 4 |

## Per task

Solved runs / runs, with mean attempts in brackets.

| Task | Difficulty | A | B | C |
|---|---|---:|---:|---:|
| appliance_config | hard | ✗ 0/1 (1.0) | ✗ 0/1 (4.0) | ✗ 0/1 (4.0) |
| cheapest_start | medium | ✗ 0/1 (1.0) | ✗ 0/1 (4.0) | ✗ 0/1 (4.0) |
| debounce | medium | ✗ 0/1 (1.0) | ✗ 0/1 (4.0) | ✗ 0/1 (4.0) |
| discount | medium | ✗ 0/1 (1.0) | ✗ 0/1 (4.0) | ✗ 0/1 (4.0) |
| energy_report | medium | ✗ 0/1 (1.0) | ✗ 0/1 (4.0) | ✗ 0/1 (4.0) |
| error_log | easy | ✗ 0/1 (1.0) | ✗ 0/1 (4.0) | ✗ 0/1 (4.0) |
| firmware_version | medium | ✗ 0/1 (1.0) | ✗ 0/1 (4.0) | ✗ 0/1 (4.0) |
| hysteresis | easy | ✗ 0/1 (1.0) | ✗ 0/1 (4.0) | ✗ 0/1 (4.0) |
| moving_average | easy | ✗ 0/1 (1.0) | ✗ 0/1 (4.0) | ✗ 0/1 (4.0) |
| parse_duration | medium | ✗ 0/1 (1.0) | ✗ 0/1 (4.0) | ✗ 0/1 (4.0) |
| run_length | medium | ✗ 0/1 (1.0) | ✗ 0/1 (4.0) | ✗ 0/1 (4.0) |
| sensor_csv | hard | ✓ 1/1 (1.0) | ✗ 0/1 (4.0) | ✗ 0/1 (4.0) |
| service_date | medium | ✗ 0/1 (1.0) | ✗ 0/1 (4.0) | ✗ 0/1 (4.0) |
| temperature | easy | ✓ 1/1 (1.0) | ✓ 1/1 (1.0) | ✗ 0/1 (4.0) |
| washer_fsm | hard | ✗ 0/1 (1.0) | ✗ 0/1 (4.0) | ✗ 0/1 (4.0) |
