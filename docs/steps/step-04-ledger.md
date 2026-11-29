# Step 4: Hash-chained ledger (done)
- Files: app/ledger.py, scripts/ledger_demo.py, tests/test_ledger.py (11 tests). 28 tests total.
- SQLite table; each block hashes (idx, ts, interval, payload, prev_hash) with SHA-256.
  canonical() sorts keys and rounds floats to 6 decimals so hashes are stable.
- verify() recomputes the whole chain. verify(expected_head=...) also checks a saved head
  hash (anchor), because an attacker who rewrites every hash passes a plain check.
- Balances are derived from ledger entries, never stored.
- tamper_for_demo() edits a block without fixing hashes (demo only, used later by the API).
- Result: 39 blocks for seed 42; tampering with block 19 is detected at block 19.
- Run: python -m scripts.ledger_demo