# Step 3: Double-auction market (done)
- Files: app/market.py, scripts/run_day.py, tests/test_market.py (10 tests)
- Each interval: ask = feed_in + margin, bid = retail - margin (retail 15, feed-in 5, illustrative).
  Bids sorted high to low, asks low to high, matched while bid >= ask, FCFS on ties.
  One price per interval = midpoint of the last matched bid and ask. Leftovers go to the grid.
- Margins: A=1, B=3, C=2.
- Result (seed 42): 39 trades, 5.95 kWh peer-to-peer, grid import 45.25, export 32.05.
  Total cost 577.99 grid-only vs 518.49 with P2P (saving 59.50, about 10%).
- Finding: little P2P volume because solar surplus is at midday but House C consumes
  in the morning and evening. Motivates a battery upgrade later.
- Run: python -m scripts.run_day [--seed N]