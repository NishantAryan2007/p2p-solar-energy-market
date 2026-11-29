# Step 5: Simulation engine and FastAPI (done)
- Files: app/engine.py, app/main.py, tests/test_api.py (15 tests). 43 tests total.
- requirements.txt now also has fastapi, uvicorn, httpx.
- engine.Simulation holds one day's state (no web code). step() = one 15-minute auction,
  writes trades to the ledger, saves the head hash as an anchor.
- Design: the frontend is the clock and calls POST /sim/step on a timer (no background threads).
- Endpoints: /sim/state, /sim/reset, /sim/step?n, /houses, /houses/{id}/readings,
  /market/current, /market/history, /trades, /balances, /ledger, /ledger/verify, /ledger/tamper.
- /ledger/verify uses the anchor, so a full hash rewrite is still caught.
- State is in server memory: restarting the server resets the day.
- Run: python -m uvicorn app.main:app --reload  ->  http://127.0.0.1:8000/docs