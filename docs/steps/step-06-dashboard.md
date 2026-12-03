# Step 6: React dashboard (done)
- frontend/ scaffolded with `npm create vite@latest frontend -- --template react`, plus recharts.
- Files: src/api.js, src/App.jsx, src/components/{Controls,HouseChart,Panels,LedgerPanel}.jsx, src/index.css
- The frontend is the clock: while playing it calls POST /sim/step on a timer, then refreshes all data.
- Run: backend `python -m uvicorn app.main:app --reload`, frontend `npm run dev` -> http://localhost:5173
- Not included yet: price-over-the-day chart.