"""Excel planning model with live formulas: an MRP record, a supplier scorecard and a weekly shortage tracker."""
from openpyxl import Workbook
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter as L

HEAD, INPUT = PatternFill("solid", fgColor="1F4E8C"), PatternFill("solid", fgColor="FFF4CC")
RED, AMBER, GREEN = PatternFill("solid", fgColor="F8D0C8"), PatternFill("solid", fgColor="FCE8B2"), PatternFill("solid", fgColor="D5EFE3")


def header(ws, row, names, col=1):
    for c, name in enumerate(names, col):
        cell = ws.cell(row, c, name)
        cell.font, cell.fill = Font(bold=True, color="FFFFFF"), HEAD
        cell.alignment = Alignment(wrap_text=True, vertical="center")


def widths(ws, sizes):
    for i, w in enumerate(sizes, 1):
        ws.column_dimensions[L(i)].width = w


def build_workbook(path, rec, score, tracker, table, review_week):
    wb = Workbook()
    dash = wb.active
    dash.title = "Dashboard"
    tk, mr, sc, po = wb.create_sheet("Shortage tracker"), wb.create_sheet("MRP record"), wb.create_sheet("Supplier scorecard"), wb.create_sheet("Policy test")

    # MRP record: change on hand, safety stock, MOQ or lead time and the plan recalculates
    mr["A1"] = f"MRP record: {rec['name']} ({rec['item']})"
    mr["A1"].font = Font(bold=True, size=14)
    for r, (label, v) in enumerate([("On hand at week 0", rec["on_hand"]), ("Safety stock", rec["safety"]), ("Minimum order quantity", rec["moq"]),
                                    ("Planned lead time (weeks)", rec["lt"])], 2):
        mr.cell(r, 1, label)
        mr.cell(r, 2, v).fill = INPUT
    n = len(rec["gross"])
    first, last = 3, 2 + n                                   # week columns C..
    rows = {"Week": 8, "Gross requirement": 9, "Scheduled receipts": 10, "Projected on hand": 11, "Net requirement": 12,
            "Planned order receipt": 13, "Planned order release": 14}
    for label, r in rows.items():
        mr.cell(r, 1, label).font = Font(bold=True)
    mr.cell(11, 2, "=B2")
    for k in range(n):
        c, col, prev = first + k, L(first + k), L(first + k - 1)
        mr.cell(8, c, k).font = Font(bold=True)
        mr.cell(9, c, float(rec["gross"][k]))
        mr.cell(10, c, 0).fill = INPUT
        mr.cell(12, c, f"=IF({prev}11+{col}10-{col}9<$B$3,$B$3-({prev}11+{col}10-{col}9),0)")
        mr.cell(13, c, f"=IF({col}12>0,MAX({col}12,$B$4),0)")
        mr.cell(11, c, f"={prev}11+{col}10+{col}13-{col}9")
        mr.cell(14, c, f"=IF({c}+$B$5>{last},0,OFFSET({col}13,0,$B$5))")
    mr["A16"] = "Receipts needed sooner than one lead time from today (release is already late)"
    mr["B16"] = f"=SUMPRODUCT(({L(first)}8:{L(last)}8<$B$5)*({L(first)}13:{L(last)}13))"
    mr["A17"] = "Lowest projected on hand"
    mr["B17"] = f"=MIN({L(first)}11:{L(last)}11)"
    mr.conditional_formatting.add(f"{L(first)}13:{L(last)}14", CellIsRule(operator="greaterThan", formula=["0"], fill=GREEN))
    mr.conditional_formatting.add(f"{L(first)}11:{L(last)}11", CellIsRule(operator="lessThan", formula=["$B$3"], fill=RED))
    mr.column_dimensions["A"].width = 30
    mr.column_dimensions["B"].width = 9
    for k in range(n):
        mr.column_dimensions[L(first + k)].width = 5.5
    mr.freeze_panes = "C9"

    # Supplier scorecard: rating is a formula on on-time % and rejected %
    sc["A1"] = "Supplier scorecard (2 years of purchase order lines)"
    sc["A1"].font = Font(bold=True, size=14)
    sc["A2"], sc["B2"], sc["C2"], sc["D2"] = "Rating A: on time at least", 85, "and rejected at most", 2
    sc["E2"], sc["F2"] = "Rating B: on time at least", 70
    for cell in ("B2", "D2", "F2"):
        sc[cell].fill = INPUT
    header(sc, 4, ["Supplier", "Category", "PO lines", "Quoted lead time (wk)", "On time %", "Avg weeks late", "Rejected %", "Extra weeks to plan (P85)", "Planned lead time (wk)", "Rating"])
    for r, x in enumerate(score.itertuples(), 5):
        for c, v in enumerate([x.supplier_id, x.category, int(x.po_lines), float(x.quoted_lt_weeks), float(x.on_time_pct), float(x.avg_weeks_late), float(x.rejected_pct), int(x.p85_extra_weeks)], 1):
            sc.cell(r, c, v)
        sc.cell(r, 9, f"=D{r}+H{r}")
        sc.cell(r, 10, f'=IF(AND(E{r}>=$B$2,G{r}<=$D$2),"A",IF(E{r}>=$F$2,"B","C"))')
    end = 4 + len(score)
    sc.conditional_formatting.add(f"J5:J{end}", CellIsRule(operator="equal", formula=['"C"'], fill=RED))
    sc.conditional_formatting.add(f"J5:J{end}", CellIsRule(operator="equal", formula=['"B"'], fill=AMBER))
    sc.conditional_formatting.add(f"J5:J{end}", CellIsRule(operator="equal", formula=['"A"'], fill=GREEN))
    widths(sc, [10, 15, 9, 11, 9, 10, 10, 12, 11, 8])

    # Shortage tracker
    tk["A1"] = f"Shortage tracker, review week {review_week}"
    tk["A1"].font = Font(bold=True, size=14)
    tk["A2"], tk["B2"], tk["C2"], tk["D2"] = "Red if weeks late at least", 4, "Amber if at least", 2
    tk["B2"].fill = tk["D2"].fill = INPUT
    header(tk, 4, ["PO", "Part", "Description", "Supplier", "Qty", "Need week", "Expected week", "Weeks late", "Orders waiting",
                   "Value at risk (Rs cr)", "Priority score", "Priority rank", "Status", "Action / owner", "Next follow-up"])
    t0 = 5
    t1 = t0 + len(tracker) - 1
    for r, x in enumerate(tracker.itertuples(), t0):
        for c, v in enumerate([x.po_id, x.item_id, x.name, x.supplier_id, int(x.qty), int(x.need_week), int(x.expected_week)], 1):
            cell = tk.cell(r, c, v)
            if c == 7:
                cell.fill = INPUT
        tk.cell(r, 8, f"=G{r}-F{r}")
        tk.cell(r, 9, int(x.orders_waiting))
        tk.cell(r, 10, float(x.value_at_risk_cr)).number_format = "0.0"
        tk.cell(r, 11, f"=H{r}*J{r}").number_format = "0.0"
        tk.cell(r, 12, f"=RANK(K{r},$K${t0}:$K${t1})")
        tk.cell(r, 13, f'=IF(H{r}>=$B$2,"Red",IF(H{r}>=$D$2,"Amber","Green"))')
    tk.conditional_formatting.add(f"M{t0}:M{t1}", CellIsRule(operator="equal", formula=['"Red"'], fill=RED))
    tk.conditional_formatting.add(f"M{t0}:M{t1}", CellIsRule(operator="equal", formula=['"Amber"'], fill=AMBER))
    tk.conditional_formatting.add(f"M{t0}:M{t1}", CellIsRule(operator="equal", formula=['"Green"'], fill=GREEN))
    tk.conditional_formatting.add(f"A{t0}:L{t1}", FormulaRule(formula=[f"$L{t0}<=5"], font=Font(bold=True)))
    tk.auto_filter.ref = f"A4:O{t1}"
    tk.freeze_panes = "A5"
    widths(tk, [10, 9, 16, 9, 6, 8, 9, 8, 8, 10, 9, 8, 8, 22, 12])

    # Policy test
    po["A1"] = "Tested results: same orders, 300 supplier-delay scenarios per policy"
    po["A1"].font = Font(bold=True, size=13)
    header(po, 3, ["Policy", "On time %", "Avg weeks late", "Weeks late when late", "Part lines short", "Avg parts inventory (Rs cr)", "Expedites"])
    for r, (name, x) in enumerate(table.iterrows(), 4):
        for c, v in enumerate([name, x.on_time_pct, x.avg_weeks_late, x.late_weeks_when_late, x.short_lines, x.avg_inventory_cr, x.expedites], 1):
            cell = po.cell(r, c, v if c == 1 else round(float(v), 2))
    widths(po, [34, 10, 11, 12, 11, 14, 10])

    dash["A1"] = "Subsea material planning: weekly review"
    dash["A1"].font = Font(bold=True, size=16)
    dash["A2"] = "Simulated data"
    header(dash, 4, ["Measure", "Value"])
    items = [("Late PO lines on the tracker", f"=COUNTA('Shortage tracker'!A{t0}:A{t1})", "0"),
             ("  of which Red", f"=COUNTIF('Shortage tracker'!M{t0}:M{t1},\"Red\")", "0"),
             ("  of which Amber", f"=COUNTIF('Shortage tracker'!M{t0}:M{t1},\"Amber\")", "0"),
             ("Order value waiting on late parts (Rs cr, may double count)", f"=SUM('Shortage tracker'!J{t0}:J{t1})", "0.0"),
             ("Suppliers rated C", f"=COUNTIF('Supplier scorecard'!J5:J{end},\"C\")", "0"),
             ("On time %: quoted + flat 1-week buffer", "='Policy test'!B4", "0.0"),
             ("On time %: lead times from history", "='Policy test'!B5", "0.0"),
             ("On time %: history + shortage tracker", "='Policy test'!B6", "0.0"),
             ("MRP record: lowest projected on hand", "='MRP record'!B17", "0")]
    for r, (name, f, fmt) in enumerate(items, 5):
        dash.cell(r, 1, name)
        dash.cell(r, 2, f).number_format = fmt
    widths(dash, [52, 14])
    wb.save(path)
