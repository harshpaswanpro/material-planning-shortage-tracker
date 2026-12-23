# Subsea Material Planning & Shortage Tracker

**Material planning for engineered-to-order oil and gas equipment.** The project covers five steps:

1. explode multi-level bills of material;
2. run MRP;
3. set planned lead times from supplier history;
4. run a weekly shortage tracker that shows which purchase order lines to chase first;
5. test all of it against 300 supplier-delay scenarios.

> All data is **simulated**. Parts, suppliers and orders are fictional, and no company's real figures are used. The method carries over; the numbers do not.

![Orders delivered against due dates](assets/demo.gif)

## Key findings

| Question | Answer |
|---|---|
| Why are orders late? | Each order needs **about 35 bought parts**, so one late part makes the whole order late. Planning to quoted lead times plus a flat one-week buffer delivers only **24%** of orders on time |
| Which suppliers cause it? | **5 of 16 suppliers** deliver under 85% of lines on time. The worst forging supplier is at **61%** and needs **4 extra weeks** at the 85th percentile |
| What do supplier-specific lead times do? | On-time delivery rises from **24% to 49%**, and average lateness halves from 1.9 to 0.9 weeks, for **4% more parts inventory** |
| What does the weekly shortage tracker add? | It chases the 2 highest-priority late lines a week, ranked by order value waiting multiplied by weeks late. On-time delivery reaches **66%**, average lateness falls to **0.5 weeks**, and part shortages fall from 60 to 16 lines |

## 1. BOM explosion and MRP

![MRP record](assets/1_mrp.png)

- **BOM:** 4 product families, 12 sub-assemblies, 76 bought parts and 116 BOM lines.
- **BOM explosion:** a recursive SQL CTE ([queries.sql](queries.sql)) offsets each level by its assembly lead time. A unit test checks it against the Python explosion.
- **MRP:** time-phased netting against on-hand stock and safety stock, with minimum order quantities. It produces 466 planned purchase order lines. The chart shows the record for a seal used in all 36 orders.

## 2. Supplier scorecard and planned lead times

![Supplier scorecard](assets/3_suppliers.png)

- **Data:** 2,400 past purchase order lines, giving on-time %, average weeks late and rejected lots for each supplier.
- **Ratings:**
  - **A:** at least 85% on time and no more than 2% rejected lots.
  - **B:** at least 70% on time.
  - **C:** the rest.
- **Planned lead time:** the quoted lead time plus that supplier's 85th-percentile lateness. Reliable suppliers get no extra time, and unreliable ones get up to 4 extra weeks.

## 3. Testing the policies

![Policy test](assets/2_policy.png)

- **Test:** the same 36 orders (Rs 1,249 crore) run through 300 supplier scenarios. Each part can be late, and a rejected lot adds a 3-week replacement.
- **Order completion:**
  - a sub-assembly starts only when all its parts are in;
  - final assembly starts only when every sub-assembly is complete;
  - parts are allocated first in, first out.
- **Spread:** across scenarios, 10th to 90th percentile on-time delivery is **14-33%** for the flat buffer and **56-78%** with the tracker.

## 4. Weekly shortage tracker

![Shortage tracker](assets/4_shortage.png)

- **What it lists:** each week, open purchase order lines whose expected arrival is later than the week they are needed.
- **Ranking:** value of the customer orders waiting multiplied by weeks late.
- **Status:**
  - **Red:** 4 or more weeks late.
  - **Amber:** 2-3 weeks late.
  - **Green:** 1 week late.
- **Week 45 example:** 14 lines, 1 Red and 5 Amber.

## Excel model

`results/material_planning_model.xlsx`, with live formulas:

- **Shortage tracker:** expected weeks are inputs. The sheet calculates weeks late, priority score, RANK and RAG status, and has filters plus columns for action, owner and next follow-up.
- **MRP record:** the inputs are on hand, safety stock, minimum order quantity and lead time. The sheet calculates the full time-phased record: gross requirements, projected on hand, net requirements, planned receipts and planned releases (via OFFSET).
  - It matches the Python MRP week for week.
- **Supplier scorecard:** the rating thresholds are inputs, and the rating and planned lead time are formulas.
- **Policy test** and **Dashboard.**

## How this maps to a planning role

- **Material and production planning:**
  - BOMs;
  - MRP netting;
  - lot sizes, safety stock and lead-time offsets.
- **Procurement follow-up:**
  - a supplier scorecard;
  - expediting priority;
  - an open-PO shortage list.
- **Reporting:** a weekly tracker, RAG status and KPI review. These are the same steps an ERP such as SAP S/4HANA supports (BOM explosion, MRP run, PO follow-up).

## Checks

`python test_project.py` runs 7 checks:

- the SQL and Python BOM explosions agree;
- MRP holds safety stock and minimum order quantities, and balances supply against demand;
- the plan covers every demand;
- with no supplier delays, every order is on time;
- the scorecard counts all 2,400 history lines;
- the policies rank as expected;
- the workbook contains formulas.

## Limits

- **Infinite capacity.** The model ignores machine and labour capacity: an assembly starts as soon as its parts are in.
- **Simple expediting.** A chased line arrives one week earlier, and the team can chase two lines a week.
- **History-based buffers rest on past behaviour.** They need updating as suppliers improve or get worse.

## Run it

```
pip install -r requirements.txt
python run.py
python test_project.py
```
