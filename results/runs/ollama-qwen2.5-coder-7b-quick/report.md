# Benchmark report

- Model: ollama / qwen2.5-coder:7b, parameter size 7.6B, quantization Q4_K_M, ollama version 0.40.26, temperature 0.0
- Started: 2026-12-27T16:11:25+00:00, tool 0.3.0, commit unknown
- Prompts: version 2026-12-a; sandbox: local
- Machine: Windows-11-10.0.26300-SP0, 8 CPUs, Python 3.12.10
- Tasks: 5, repeats: 1

## Results

| Metric | A: single pass | B: single agent + repairs | B: single agent (held-out) | C: specialised agents | C: specialised (held-out) |
|---|---:|---:|---:|---:|---:|
| Runs (tasks x repeats) | 5 | 5 | 5 | 5 | 5 |
| Solved | 1 | 1 | 1 | 0 | 1 |
| Final success rate | 20.0 % | 20.0 % | 20.0 % | 0.0 % | 20.0 % |
| First-attempt success | 20.0 % | 20.0 % | 20.0 % | 0.0 % | 0.0 % |
| Acceptance tests passed (final attempts) | 62.9 % | 75.9 % | 68.1 % | 75.9 % | 81.9 % |
| Solved only after repair | 0 | 0 | 0 | 0 | 1 |
| Mean attempts per run | 1.00 | 3.40 | 1.80 | 4.00 | 2.80 |
| Mean repairs when solved | 0.00 | 0.00 | 0.00 | 0.00 | 3.00 |
| Mean model calls per run | 1.0 | 3.4 | 1.8 | 6.0 | 4.4 |
| Median runtime per run | 91.0 s | 494.9 s | 215.5 s | 891.5 s | 641.0 s |
| Tokens per run | 730 | 4,310 | 1,641 | 8,048 | 4,500 |
| Tokens per solved task | 3,651 | 21,551 | 8,206 | n/a | 22,499 |
| Estimated cost per solved task | $0.0000 | $0.0000 | $0.0000 | n/a | $0.0000 |
| Regression rate (repairs) | 0.0 % | 0.0 % | 0.0 % | 6.7 % | 11.1 % |
| Generated-test precision | n/a | n/a | n/a | 44.2 % | 44.4 % |

## Why runs failed

Final category of every unsolved run:

| Category | A | B | B* | C | C* |
|---|---:|---:|---:|---:|---:|
| missing exception | 1 | 0 | 1 | 2 | 1 |
| model error | 0 | 0 | 1 | 0 | 0 |
| unexpected exception | 2 | 2 | 2 | 2 | 2 |
| wrong output | 1 | 2 | 0 | 1 | 1 |

## Per task

Solved runs / runs, with mean attempts in brackets.

| Task | Difficulty | A | B | B* | C | C* |
|---|---|---:|---:|---:|---:|---:|
| discount | medium | ✗ 0/1 (1.0) | ✗ 0/1 (4.0) | ✗ 0/1 (3.0) | ✗ 0/1 (4.0) | ✗ 0/1 (4.0) |
| error_log | easy | ✗ 0/1 (1.0) | ✗ 0/1 (4.0) | ✗ 0/1 (1.0) | ✗ 0/1 (4.0) | ✗ 0/1 (1.0) |
| parse_duration | medium | ✗ 0/1 (1.0) | ✗ 0/1 (4.0) | ✗ 0/1 (4.0) | ✗ 0/1 (4.0) | ✗ 0/1 (4.0) |
| temperature | easy | ✓ 1/1 (1.0) | ✓ 1/1 (1.0) | ✓ 1/1 (1.0) | ✗ 0/1 (4.0) | ✓ 1/1 (4.0) |
| washer_fsm | hard | ✗ 0/1 (1.0) | ✗ 0/1 (4.0) | ✗ 0/1 (0.0) | ✗ 0/1 (4.0) | ✗ 0/1 (1.0) |
