"""Checks for the material planning model. Run: python test_project.py"""
import json
import unittest

import numpy as np
from openpyxl import load_workbook

import run
from style import RESULTS


class Setup(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sup, cls.items, cls.bom, cls.orders = run.make_master()
        cls.demand = run.explode(cls.items, cls.bom, cls.orders).sort_values(["item_id", "need_week", "order_id"]).reset_index(drop=True)
        cls.q = run.query({"items": cls.items, "bom": cls.bom, "orders": cls.orders, "suppliers": cls.sup, "history": run.make_history(cls.sup, cls.items)})
        pos = run.plan(cls.items, cls.demand).merge(cls.items[["item_id", "supplier_id", "lead_time", "unit_cost"]]).rename(columns={"lead_time": "quoted_lt"})
        cls.pos = pos.assign(value_at_risk_cr=1.0)


class TestPlanning(Setup):
    def test_sql_bom_explosion_matches_python(self):
        py = self.demand.groupby(["item_id", "need_week"]).qty.sum()
        sql = self.q["bom_explosion"].set_index(["item_id", "need_week"]).qty
        self.assertTrue(py.sort_index().equals(sql.sort_index().astype(py.dtype)))

    def test_mrp_keeps_safety_stock_and_lot_size(self):
        gross = np.zeros(30)
        gross[[5, 9, 10, 20]] = [12, 30, 4, 50]
        poh, pr = run.mrp(gross, on_hand=20, safety=5, moq=10)
        self.assertTrue((poh >= 5).all())
        self.assertTrue(((pr == 0) | (pr >= 10)).all())
        self.assertAlmostEqual(20 + pr.sum() - gross.sum(), poh[-1])

    def test_plan_covers_every_demand(self):
        for item, d in self.demand.groupby("item_id"):
            supply = self.items.set_index("item_id").on_hand[item] + self.pos[self.pos.item_id == item].qty.sum()
            self.assertGreaterEqual(supply, d.qty.sum(), item)

    def test_no_delays_means_every_order_on_time(self):
        sup0 = self.sup.assign(p_late=0.0, reject_rate=0.0)
        g = run.groups_for(self.demand, self.pos, self.items)
        res = run.simulate(0, self.pos, self.demand, self.orders, self.items, sup0, {s: 0 for s in self.sup.supplier_id}, np.random.default_rng(1), g)
        self.assertEqual(res["on_time_pct"], 100)
        self.assertEqual(res["short_lines"], 0)

    def test_scorecard_counts_all_history(self):
        self.assertEqual(self.q["supplier_scorecard"].po_lines.sum(), 2400)


class TestOutputs(unittest.TestCase):
    def test_policies_rank_as_expected(self):
        m = json.loads((RESULTS / "metrics.json").read_text())
        self.assertLess(m["on_time_quoted"], m["on_time_history"])
        self.assertLess(m["on_time_history"], m["on_time_tracker"])
        self.assertLess(m["inventory_cr_history"] / m["inventory_cr_quoted"], 1.1)

    def test_workbook_has_formulas(self):
        wb = load_workbook(RESULTS / "material_planning_model.xlsx")
        self.assertTrue(str(wb["MRP record"]["D13"].value).startswith("=IF"))
        self.assertTrue(str(wb["Shortage tracker"]["L5"].value).startswith("=RANK"))
        self.assertTrue(str(wb["Supplier scorecard"]["J5"].value).startswith("=IF"))


if __name__ == "__main__":
    unittest.main(verbosity=1)
