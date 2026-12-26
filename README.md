# One part short

A subsea machine needs about 35 bought parts. If one is late, nothing ships. How do you plan the orders, and which late part do you chase first?

**Short answer: plan with the lead times suppliers really keep, not the ones they promise. On-time orders go from 24% to 49% for 4% more stock. Two calls a week, ranked by value waiting times weeks late, bring it to 66%.**

**[▶ Chase the late parts](https://harshpaswanpro.github.io/material-planning-shortage-tracker/)** · **[See all my projects](https://harshpaswanpro.github.io/)**

[![A yellow subsea machine on a deck at sea in a storm](assets/deck.jpg)](https://harshpaswanpro.github.io/material-planning-shortage-tracker/)

On the deck stands a machine with five parts missing. You see two late parts at a time and can call one supplier. The late parts are real rows of the tracker.

> The suppliers, prices and orders are **simulated**. No real company's data is used.

## What I found

| Plan | Orders on time | Parts short | Average stock |
|---|---|---|---|
| Use the promised lead times | 24% | 60 | ₹2.01 crore |
| Use the lead times kept before | 49% | | ₹2.10 crore |
| **The same, and chase two parts a week** | **66%** | **16** | ₹2.11 crore |

Averages of 300 simulated futures for 36 orders worth ₹1,249 crore.

- **Why it is so hard:** if each of 35 parts is on time 96 times in 100, all of them are on time only about 24 times in 100.
- **Few suppliers cause it.** 5 of 16 are on time less than 85% of the time. The worst, for forgings, is at 61% and needs four extra weeks.

## How it is built

| Path | What it does |
|---|---|
| `run.py` | Bills of material, order planning (MRP), supplier history, 300 futures, the tracker |
| `queries.sql` | Supplier scorecard and shortage list in SQL |
| `results/material_planning_model.xlsx` | The planning sheet with live formulas |
| `results/shortage_tracker_week45.csv` | The late parts used in the game |
| `web/` | The 3D deck, written with three.js |

```
pip install -r requirements.txt
python run.py && python test_project.py
npm install && npm run build
```

## Be careful

- I assume that a call shortens the delay. A supplier may simply be full.
- Lead times of the future are drawn from the same pattern as the past. A new crisis would break that.

By Harsh Paswan.
