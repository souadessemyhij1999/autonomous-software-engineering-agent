# Repository instructions for AI coding assistants
- Python 3.12; format readable functions and use type hints when appropriate.
- Never edit `benchmark/tasks/*/test_solution.py`: these are independent acceptance tests.
- Treat every generated implementation as untrusted; execute it only in the locked-down container.
- No network calls from generated programs; no use of real company data.
- Follow test-first development and include regression tests for every fixed defect.
- When reporting success, include exact test results, number of attempts, and limitations.
