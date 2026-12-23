"""Material planning for engineered-to-order subsea equipment: BOM explosion, MRP, supplier lead times and a weekly shortage tracker."""
import re
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd
from matplotlib.patches import Patch

from style import AQUA, BLUE, INK, MUTED, ORANGE, RESULTS, SECONDARY, YELLOW, plt, save, save_gif, save_metrics
from workbook import build_workbook

HORIZON = 90                 # planning weeks
N_ORDERS = 36
REPS = 300                   # supplier-delay scenarios per policy
WARN = 6                     # suppliers confirm a delay about 6 weeks before the quoted arrival
EXPEDITE_PER_WEEK, PULL_IN = 2, 1
REJECT_DELAY = 3             # a rejected lot is replaced in 3 weeks
REVIEW_WEEK = 45             # week shown in the example shortage tracker
FINAL_LT, SUB_LT = 3, 2

# category: (count, quoted lead time range in weeks, unit cost range in Rs, on-hand, MOQ, safety stock)
CATEGORIES = {"Forgings": (10, (16, 26), (300000, 800000), 0, 1, 0), "Castings": (8, (14, 22), (100000, 400000), 0, 1, 0),
              "Valves": (10, (12, 20), (200000, 600000), 0, 1, 0), "Hydraulics": (10, (8, 12), (20000, 150000), 4, 2, 2),
              "Electronics": (8, (10, 16), (50000, 400000), 1, 1, 0), "Pipe & Fittings": (10, (6, 10), (10000, 80000), 8, 4, 4),
              "Seals": (10, (4, 8), (2000, 15000), 60, 20, 30), "Fasteners": (10, (2, 4), (200, 3000), 600, 200, 300)}
# per category: two suppliers, each (chance a line is late, mean weeks late when late, rejected-lot rate)
SUPPLIERS = {"Forgings": [(.30, 4.0, .03), (.08, 2.5, .01)], "Castings": [(.25, 3.5, .04), (.06, 2.0, .01)],
             "Valves": [(.18, 3.0, .01), (.05, 2.0, .005)], "Hydraulics": [(.12, 2.0, .01), (.04, 1.5, .005)],
             "Electronics": [(.20, 3.0, .01), (.05, 2.0, .005)], "Pipe & Fittings": [(.10, 1.5, .02), (.05, 1.5, .01)],
             "Seals": [(.12, 1.5, .01), (.04, 1.0, .005)], "Fasteners": [(.06, 1.0, .005), (.03, 1.0, .005)]}
FAMILIES = {"Subsea Tree": (45, ["Tree Body Assembly", "Tubing Hanger", "Valve Block", "Choke Module"]),
            "Manifold": (60, ["Header Assembly", "Valve Skid", "Hub Connector"]),
            "Wellhead System": (18, ["Wellhead Housing", "Casing Hanger", "Seal Assembly"]),
            "Control Module": (12, ["Hydraulic Manifold Block", "Electronics Pack"])}
SUB_MAIN = {"Tree Body Assembly": "Forgings", "Tubing Hanger": "Forgings", "Valve Block": "Valves", "Choke Module": "Valves",
            "Header Assembly": "Pipe & Fittings", "Valve Skid": "Valves", "Hub Connector": "Castings", "Wellhead Housing": "Forgings",
            "Casing Hanger": "Castings", "Seal Assembly": "Seals", "Hydraulic Manifold Block": "Hydraulics", "Electronics Pack": "Electronics"}
FLAT_BUFFER = 1             # current practice: quoted lead time plus one week for every part
POLICIES = ["Quoted + flat 1-week buffer", "Lead times from supplier history", "History + weekly shortage tracker"]


def make_master(seed=7):
    rng = np.random.default_rng(seed)
    sup, items, bom = [], [], []
    for cat, specs in SUPPLIERS.items():
        for k, (p, m, rj) in enumerate(specs):
            sup.append((f"SUP-{len(sup) + 1:02d}", cat, p, m, rj))
    sup = pd.DataFrame(sup, columns=["supplier_id", "category", "p_late", "mean_late", "reject_rate"])
    for cat, (n, lt, cost, oh, moq, ss) in CATEGORIES.items():
        ids = sup[sup.category == cat].supplier_id.tolist()
        for k in range(n):
            items.append((f"{cat[:3].upper()}-{k + 1:02d}", f"{cat.rstrip('s')} {k + 1:02d}" if cat != "Pipe & Fittings" else f"Pipe fitting {k + 1:02d}",
                          "Buy", cat, ids[k % 2], int(rng.integers(lt[0], lt[1] + 1)), round(float(rng.uniform(*cost)), -2), oh, moq, ss))
    buy = pd.DataFrame(items, columns=["item_id", "name", "type", "category", "supplier_id", "lead_time", "unit_cost", "on_hand", "moq", "safety_stock"])
    by_cat = {c: buy[buy.category == c].item_id.tolist() for c in CATEGORIES}
    rows = []
    for fam, (value, subs) in FAMILIES.items():
        fid = "FG-" + "".join(w[0] for w in fam.split())
        rows.append((fid, fam, "Final", "Finished", None, FINAL_LT, 0.0, 0, 1, 0))
        for s in subs:
            sid = "SA-" + "".join(w[0] for w in s.split()) + f"{len(rows):02d}"
            rows.append((sid, s, "Make", "Sub-assembly", None, SUB_LT, 0.0, 0, 1, 0))
            bom.append((fid, sid, 2 if s in ("Valve Block", "Hub Connector", "Casing Hanger") else 1))
            main = rng.choice(by_cat[SUB_MAIN[s]], 2, replace=False)
            others = [c for c in CATEGORIES if c not in ("Seals", "Fasteners", SUB_MAIN[s])]
            extra = [rng.choice(by_cat[c]) for c in rng.choice(others, 2, replace=False)]
            for part in [*main, *extra]:
                bom.append((sid, part, int(rng.integers(1, 3))))
            for part in rng.choice(by_cat["Seals"], 2, replace=False):
                bom.append((sid, part, int(rng.integers(2, 9))))
            for part in rng.choice(by_cat["Fasteners"], 2, replace=False):
                bom.append((sid, part, int(rng.integers(12, 49))))
        for part in [rng.choice(by_cat["Pipe & Fittings"]), rng.choice(by_cat["Electronics"])]:
            bom.append((fid, part, 1))
    items = pd.concat([pd.DataFrame(rows, columns=buy.columns), buy], ignore_index=True)
    bom = pd.DataFrame(bom, columns=["parent", "child", "qty"]).groupby(["parent", "child"], as_index=False).qty.sum()
    fam_ids = items[items.type == "Final"].item_id.tolist()
    fam_value = dict(zip(fam_ids, [v for v, _ in FAMILIES.values()]))
    o_items = rng.choice(fam_ids, N_ORDERS, p=[.3, .15, .35, .2])
    orders = pd.DataFrame({"order_id": [f"SO-{k + 1:03d}" for k in range(N_ORDERS)], "item_id": o_items,
                           "due_week": np.sort(rng.integers(34, 79, N_ORDERS)),
                           "value_cr": [round(fam_value[i] * rng.lognormal(0, .2), 1) for i in o_items]})
    return sup, items, bom, orders


def make_history(sup, items, seed=3, n=2400):
    """Two years of past purchase order lines: quoted lead time, actual lead time and rejected lots."""
    rng = np.random.default_rng(seed)
    buy = items[items.type == "Buy"].reset_index(drop=True)
    pick = buy.iloc[rng.integers(0, len(buy), n)].reset_index(drop=True)
    s = sup.set_index("supplier_id").loc[pick.supplier_id]
    delay = draw_delay(rng, s.p_late.values, s.mean_late.values)
    rejected = rng.random(n) < s.reject_rate.values
    return pd.DataFrame({"po_line": np.arange(n), "item_id": pick.item_id, "supplier_id": pick.supplier_id, "quoted_lt": pick.lead_time,
                         "actual_lt": pick.lead_time + delay + REJECT_DELAY * rejected, "rejected": rejected.astype(int)})


def draw_delay(rng, p_late, mean_late):
    late = rng.random(len(p_late)) < p_late
    return np.where(late, 1 + rng.poisson(np.maximum(np.asarray(mean_late) - 1, 0)), 0)


def explode(items, bom, orders):
    """Python BOM explosion: one row per order, parent and bought part, with the week the part is needed."""
    lt = items.set_index("item_id").lead_time
    kind = items.set_index("item_id").type
    children = bom.groupby("parent")
    out = []

    def walk(order, parent, qty, need):
        start = need - lt[parent]
        for _, b in children.get_group(parent).iterrows():
            if kind[b.child] == "Buy":
                out.append((order, parent, b.child, qty * b.qty, start))
            else:
                walk(order, b.child, qty * b.qty, start)

    for o in orders.itertuples():
        walk(o.order_id, o.item_id, 1, o.due_week)
    return pd.DataFrame(out, columns=["order_id", "parent", "item_id", "qty", "need_week"])


def mrp(gross, on_hand, safety, moq):
    """Time-phased netting, lot-for-lot with a minimum order quantity. Returns projected on hand and planned receipts by week."""
    weeks = len(gross)
    poh, pr, level = np.zeros(weeks), np.zeros(weeks), on_hand
    for t in range(weeks):
        avail = level - gross[t]
        pr[t] = max(safety - avail, moq) if avail < safety else 0
        level = poh[t] = avail + pr[t]
    return poh, pr


def plan(items, demand):
    """Planned receipts for every bought part, pegged to the orders whose demand triggered them."""
    rows = []
    for it in items[items.type == "Buy"].itertuples():
        d = demand[demand.item_id == it.item_id]
        gross = np.bincount(d.need_week.clip(0, HORIZON - 1), weights=d.qty, minlength=HORIZON)
        _, pr = mrp(gross, it.on_hand, it.safety_stock, it.moq)
        for t in np.flatnonzero(pr):
            rows.append((it.item_id, int(t), int(pr[t])))
    return pd.DataFrame(rows, columns=["item_id", "receipt_week", "qty"])


def groups_for(demand, pos, items):
    """Index arrays per bought part, computed once and reused by every scenario."""
    it = items.set_index("item_id")
    out = []
    for item, d in demand.groupby("item_id", sort=False):
        out.append((d.index.values, np.flatnonzero(pos.item_id.values == item), d.qty.values.astype(float), d.need_week.values,
                    float(it.on_hand[item]), float(it.unit_cost[item])))
    return out


def simulate(policy, pos, demand, orders, items, sup, buffer, rng, groups, trace=False):
    """Release each planned order, draw what the supplier actually does, expedite if the tracker is on, then build the orders."""
    s = sup.set_index("supplier_id").loc[pos.supplier_id]
    delay = draw_delay(rng, s.p_late.values, s.mean_late.values) + REJECT_DELAY * (rng.random(len(pos)) < s.reject_rate.values)
    planned_lt = pos.quoted_lt.values + (pos.supplier_id.map(buffer).values if policy > 0 else FLAT_BUFFER)
    release = np.maximum(pos.receipt_week.values - planned_lt, 0)
    arrival = release + pos.quoted_lt.values + delay
    expedited = np.zeros(len(pos), bool)
    if policy == 2:
        need, score = pos.receipt_week.values, pos.value_at_risk_cr.values
        visible = np.maximum(release, release + pos.quoted_lt.values - WARN)       # when the supplier confirms the delay
        for week in range(HORIZON):
            seen = (visible <= week) & (arrival > need) & (arrival > week) & ~expedited
            idx = np.flatnonzero(seen)
            if len(idx):
                top = idx[np.argsort(-(score[idx] * (arrival[idx] - need[idx])))][:EXPEDITE_PER_WEEK]
                arrival[top] = np.maximum.reduce([need[top], arrival[top] - PULL_IN, np.full(len(top), week + 1)])
                expedited[top] = True
    pos = pos.assign(release_week=release, arrival_week=arrival, expedited=expedited)

    cover = np.zeros(len(demand), int)
    inv = np.zeros(HORIZON)
    weeks = np.arange(HORIZON)
    for di, pi, qty, need, oh, cost in groups:
        order = np.argsort(arrival[pi], kind="stable")
        arr, pq = arrival[pi][order], pos.qty.values[pi][order]
        supply_week = np.concatenate([[-1], arr])
        supply_cum = np.cumsum(np.concatenate([[oh], pq]))
        k = np.searchsorted(supply_cum, np.cumsum(qty))             # first supply event that covers each demand (first in, first out)
        got = np.where(k < len(supply_week), supply_week[np.minimum(k, len(supply_week) - 1)], HORIZON + 20)
        used = np.maximum(need, got)
        cover[di] = used
        in_cum = oh + np.concatenate([[0], np.cumsum(pq)])[np.searchsorted(arr, weeks, side="right")]
        u = np.argsort(used, kind="stable")
        out_cum = np.concatenate([[0], np.cumsum(qty[u])])[np.searchsorted(used[u], weeks, side="right")]
        inv += np.maximum(in_cum - out_cum, 0) * cost
    demand = demand.assign(cover_week=cover)
    sub_ready = demand[demand.parent.str.startswith("SA-")].groupby(["order_id", "parent"]).cover_week.max()
    direct = demand[demand.parent.str.startswith("FG-")].groupby("order_id").cover_week.max()
    o = orders.set_index("order_id")
    sub_finish = (np.maximum(sub_ready, o.due_week.reindex(sub_ready.index.get_level_values(0)).values - FINAL_LT - SUB_LT) + SUB_LT).groupby(level=0).max()
    start = pd.concat([o.due_week - FINAL_LT, sub_finish.reindex(o.index).fillna(0), direct.reindex(o.index).fillna(0)], axis=1).max(axis=1)
    finish = start + FINAL_LT
    late = np.maximum(finish - o.due_week, 0)
    res = {"on_time_pct": 100 * (late == 0).mean(), "avg_weeks_late": late.mean(), "late_weeks_when_late": late[late > 0].mean() if (late > 0).any() else 0,
           "short_lines": int((cover > demand.need_week.values).sum()), "avg_inventory_cr": inv.mean() / 1e7, "expedites": int(expedited.sum())}
    return (res, pos, finish) if trace else res


def query(tables):
    text = (Path(__file__).parent / "queries.sql").read_text(encoding="utf-8")
    parts = re.split(r"-- name: (\w+)\n", text)[1:]
    con = sqlite3.connect(":memory:")
    try:
        for name, df in tables.items():
            df.to_sql(name, con, index=False)
        out = {}
        for name, sql in zip(parts[::2], parts[1::2]):
            needed = set(re.findall(r"\b(?:FROM|JOIN)\s+(\w+)", sql))
            if needed <= set(tables) | {"x"}:
                out[name] = pd.read_sql(sql, con)
        return out
    finally:
        con.close()


def main():
    sup, items, bom, orders = make_master()
    history = make_history(sup, items)
    demand = explode(items, bom, orders).sort_values(["item_id", "need_week", "order_id"]).reset_index(drop=True)
    q = query({"items": items, "bom": bom, "orders": orders, "suppliers": sup, "history": history})
    score = q["supplier_scorecard"]
    buffer = (history.actual_lt - history.quoted_lt).groupby(history.supplier_id).quantile(.85).apply(np.ceil).astype(int)
    score["p85_extra_weeks"] = score.supplier_id.map(buffer)
    score["rating"] = np.select([(score.on_time_pct >= 85) & (score.rejected_pct <= 2), score.on_time_pct >= 70], ["A", "B"], "C")

    pos = plan(items, demand).merge(items[["item_id", "supplier_id", "lead_time", "unit_cost"]]).rename(columns={"lead_time": "quoted_lt"})
    val = orders.set_index("order_id").value_cr
    peg = demand.assign(v=demand.order_id.map(val)).groupby(["item_id", "need_week"]).agg(orders_waiting=("order_id", "nunique"), value_at_risk_cr=("v", "sum"))
    pos = pos.join(peg, on=["item_id", "receipt_week"]).fillna({"orders_waiting": 0, "value_at_risk_cr": 0})
    pos.insert(0, "po_id", [f"PO-{k + 1:04d}" for k in range(len(pos))])

    groups = groups_for(demand, pos, items)
    results = {p: [] for p in range(3)}
    for r in range(REPS):
        for p in range(3):
            results[p].append(simulate(p, pos, demand, orders, items, sup, buffer, np.random.default_rng(1000 + r), groups))
    table = pd.DataFrame({POLICIES[p]: pd.DataFrame(results[p]).mean() for p in range(3)}).T
    dist = {p: np.array([x["on_time_pct"] for x in results[p]]) for p in range(3)}

    # one example run for the tracker, the charts and the workbook
    ex = {p: simulate(p, pos, demand, orders, items, sup, buffer, np.random.default_rng(1000), groups, trace=True) for p in range(3)}
    tr_pos = ex[1][1].assign(expected_week=lambda d: d.arrival_week, need_week=lambda d: d.receipt_week)
    tracker = query({"po": tr_pos[["po_id", "item_id", "qty", "need_week", "expected_week", "release_week", "orders_waiting", "value_at_risk_cr"]],
                     "items": items, "review": pd.DataFrame({"week": [REVIEW_WEEK]})})["shortages"]

    # MRP record for the most widely used seal
    seal = demand[demand.item_id.str.startswith("SEA")].groupby("item_id").order_id.nunique().idxmax()
    it = items.set_index("item_id").loc[seal]
    d = demand[demand.item_id == seal]
    gross = np.bincount(d.need_week, weights=d.qty, minlength=HORIZON)[:HORIZON]
    poh, pr = mrp(gross, it.on_hand, it.safety_stock, it.moq)
    mrp_rec = dict(item=seal, name=it["name"], on_hand=int(it.on_hand), safety=int(it.safety_stock), moq=int(it.moq),
                   lt=int(it.lead_time + buffer[it.supplier_id]), gross=gross, poh=poh, pr=pr)

    # 1. MRP record
    fig, ax = plt.subplots(figsize=(10, 4))
    w = np.arange(HORIZON)
    ax.bar(w, -gross, color=MUTED, width=.8, label="Gross requirement (drawn below zero)")
    ax.bar(w, pr, color=BLUE, width=.8, label="Planned receipt")
    ax.step(w, poh, where="post", color=INK, lw=1.6, label="Projected on hand")
    ax.axhline(it.safety_stock, color=ORANGE, lw=1.2, ls="--", label=f"Safety stock ({int(it.safety_stock)})")
    ax.axhline(0, color=SECONDARY, lw=.8)
    ax.set(xlabel="Week", ylabel="Units", xlim=(20, HORIZON), ylim=(-gross.max() * 1.25, max(poh.max(), it.on_hand) * 1.45))
    ax.legend(loc="upper right", fontsize=8.5, ncol=2)
    ax.set_title(f"MRP record for {it['name']} ({seal}), used in {d.order_id.nunique()} orders: net, then order in lots of {int(it.moq)}")
    save(fig, "1_mrp.png")

    # 2. Policies
    fig, axes = plt.subplots(1, 3, figsize=(11.5, 3.6))
    colors = [MUTED, BLUE, AQUA]
    short = ["Quoted + flat\n1-week buffer", "History-based\nlead times", "History +\nshortage tracker"]
    for ax, col, title, fmt in zip(axes, ["on_time_pct", "avg_weeks_late", "avg_inventory_cr"],
                                   ["Orders delivered on time", "Average weeks late per order", "Average parts inventory (Rs crore)"],
                                   ["{:.0f}%", "{:.1f}", "{:.1f}"]):
        bars = ax.bar(short, table[col], color=colors, width=.6)
        ax.bar_label(bars, [fmt.format(v) for v in table[col]], padding=3, color=INK)
        ax.set_title(title, fontsize=10.5)
        ax.set_ylim(0, table[col].max() * 1.2)
        ax.grid(axis="x", visible=False)
        ax.tick_params(axis="x", labelsize=8.5)
    fig.suptitle(f"Planning with real supplier lead times, plus a weekly shortage tracker (average of {REPS} supplier scenarios)", x=.01, ha="left", fontweight="bold")
    save(fig, "2_policy.png")

    # 3. Supplier scorecard
    sc = score.sort_values("on_time_pct")
    fig, ax = plt.subplots(figsize=(8.6, 5))
    cmap = {"A": AQUA, "B": YELLOW, "C": ORANGE}
    bars = ax.barh(sc.supplier_id + "  " + sc.category, sc.on_time_pct, color=[cmap[r] for r in sc.rating], height=.65)
    ax.bar_label(bars, [f"{v:.0f}%  (+{b} wk at P85)" for v, b in zip(sc.on_time_pct, sc.p85_extra_weeks)], padding=3, fontsize=8.5, color=INK)
    ax.set(xlim=(0, 125), xlabel="Purchase order lines delivered by the quoted date (%)")
    ax.grid(axis="y", visible=False)
    ax.legend(handles=[Patch(color=c, label=f"Rating {r}") for r, c in cmap.items()], loc="lower right", fontsize=8.5)
    ax.set_title("Supplier scorecard from 2,400 past order lines; label = extra weeks to plan at the 85th percentile")
    save(fig, "3_suppliers.png")

    # 4. Shortage tracker
    top = tracker.head(10).iloc[::-1]
    fig, ax = plt.subplots(figsize=(8.6, 4))
    bars = ax.barh(top.po_id + "  " + top.name, top.value_at_risk_cr * top.weeks_late, color=[ORANGE if wl >= 4 else YELLOW if wl >= 2 else MUTED for wl in top.weeks_late], height=.6)
    ax.bar_label(bars, [f"{wl} wk late, {n:.0f} order{'s' if n != 1 else ''}" for wl, n in zip(top.weeks_late, top.orders_waiting)], padding=3, fontsize=8.5, color=INK)
    ax.legend(handles=[Patch(color=ORANGE, label="Red: 4+ weeks late"), Patch(color=YELLOW, label="Amber: 2-3 weeks"), Patch(color=MUTED, label="Green: 1 week")],
              loc="lower right", fontsize=8.5)
    ax.set(xlabel="Priority = value of orders waiting (Rs crore) x weeks late", xlim=(0, (top.value_at_risk_cr * top.weeks_late).max() * 1.4))
    ax.grid(axis="y", visible=False)
    ax.set_title(f"Shortage tracker, week {REVIEW_WEEK}: the {len(tracker)} late purchase order lines, top 10 to chase")
    save(fig, "4_shortage.png")

    # demo: orders delivered by week
    due = np.sort(orders.due_week.values)
    fins = {p: np.sort(ex[p][2].values) for p in range(3)}
    fig, ax = plt.subplots(figsize=(8.6, 3.8))
    fig.subplots_adjust(left=.08, right=.97, top=.86, bottom=.15)

    def update(k):
        ax.clear()
        wk = np.arange(30, k + 1)
        ax.step(wk, [(due <= x).sum() for x in wk], where="post", color=SECONDARY, ls="--", lw=1.4, label="Due")
        for p, c in zip(range(3), colors):
            ax.step(wk, [(fins[p] <= x).sum() for x in wk], where="post", color=c if p else "#999999", label=POLICIES[p])
        ax.set(xlim=(30, 95), ylim=(0, N_ORDERS + 2), xlabel="Week", ylabel="Orders delivered (cumulative)")
        ax.legend(loc="upper left", fontsize=8.5)
        ax.set_title(f"Week {k}: orders delivered against due dates, one supplier scenario", fontsize=10)

    save_gif(fig, update, list(range(31, 96)) + [95] * 8, fps=8)

    build_workbook(RESULTS / "material_planning_model.xlsx", mrp_rec, score, tracker, table, REVIEW_WEEK)
    for name, df in {"items": items, "bom": bom, "orders": orders, "supplier_scorecard": score, "planned_orders": pos,
                     "shortage_tracker_week45": tracker, "policy_results": table.round(3).reset_index(names="policy")}.items():
        df.to_csv(RESULTS / f"{name}.csv", index=False)

    a, b, c = table.iloc[0], table.iloc[1], table.iloc[2]
    save_metrics({
        "parts": int((items.type == "Buy").sum()), "sub_assemblies": int((items.type == "Make").sum()), "bom_lines": len(bom),
        "orders": N_ORDERS, "order_book_cr": round(float(orders.value_cr.sum()), 1), "planned_po_lines": len(pos), "scenarios": REPS,
        "history_lines": len(history), "suppliers": len(sup),
        "worst_supplier_otd": float(score.on_time_pct.min()), "best_supplier_otd": float(score.on_time_pct.max()),
        "ratings": score.rating.value_counts().to_dict(),
        "on_time_quoted": round(a.on_time_pct, 1), "on_time_history": round(b.on_time_pct, 1), "on_time_tracker": round(c.on_time_pct, 1),
        "weeks_late_quoted": round(a.avg_weeks_late, 2), "weeks_late_history": round(b.avg_weeks_late, 2), "weeks_late_tracker": round(c.avg_weeks_late, 2),
        "inventory_cr_quoted": round(a.avg_inventory_cr, 2), "inventory_cr_history": round(b.avg_inventory_cr, 2), "inventory_cr_tracker": round(c.avg_inventory_cr, 2),
        "short_lines_quoted": round(a.short_lines, 1), "short_lines_tracker": round(c.short_lines, 1), "expedites_tracker": round(c.expedites, 1),
        "on_time_p10_p90_quoted": [round(float(np.percentile(dist[0], 10)), 1), round(float(np.percentile(dist[0], 90)), 1)],
        "on_time_p10_p90_tracker": [round(float(np.percentile(dist[2], 10)), 1), round(float(np.percentile(dist[2], 90)), 1)],
        "tracker_lines_week45": len(tracker), "tracker_red": int((tracker.weeks_late >= 4).sum()),
        "mrp_part": seal, "mrp_orders_using": int(d.order_id.nunique()), "mrp_planned_receipts": int((pr > 0).sum()),
    })


if __name__ == "__main__":
    main()
