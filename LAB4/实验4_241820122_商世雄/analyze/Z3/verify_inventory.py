"""Translate the supported SQL guards into Z3 integer constraints and check invariants."""

import ast
import json
from pathlib import Path

import z3

HERE = Path(__file__).resolve().parent
UPDATE = "UPDATE room_day SET reserved=reserved+?,version=version+1 WHERE room_type_id=?"
BOUNDS = "AND reserved+? BETWEEN 0 AND supply"
SALES = "AND (?<=0 OR sold_out=0)"


def find_update(path):
    scope = next(node for node in ast.parse(path.read_text(encoding="utf-8")).body
                 if isinstance(node, ast.ClassDef) and node.name == "InventoryService")
    replace = next(method for method in scope.body
                   if isinstance(method, ast.FunctionDef) and method.name == "replace")
    candidates = [node for node in ast.walk(replace) if isinstance(node, ast.Constant)
                  and isinstance(node.value, str) and node.value.startswith(UPDATE)]
    if len(candidates) != 1:
        raise ValueError("Inventory UPDATE changed; update the model before claiming a proof")
    update = candidates[0]
    prefix = f"{UPDATE} AND stay_date=? {BOUNDS} "
    if update.value not in (prefix + SALES, prefix + "AND (?=?)"):
        raise ValueError("Unknown inventory predicate")
    return update


def verify(path):
    update = find_update(path)
    supply, reserved, delta = z3.Ints("supply reserved delta")
    sold_out = z3.Bool("sold_out")
    candidate = reserved + delta
    gate = z3.Or(delta <= 0, z3.Not(sold_out)) if update.value.endswith(SALES) else z3.BoolVal(True)
    assumptions = [supply >= 0, reserved >= 0, reserved <= supply, delta != 0,  # skip no-op
                   candidate >= 0, candidate <= supply, gate]
    checks = {
        "nonnegative": candidate >= 0,
        "within_supply": candidate <= supply,
        "sold_out_not_increased": z3.Implies(sold_out, delta <= 0),
    }
    results = {}
    for name, invariant in checks.items():
        solver = z3.Solver()
        solver.add(*assumptions, z3.Not(invariant))
        outcome = solver.check()
        row = {"violation_satisfiability": str(outcome)}
        if outcome == z3.sat:
            model = solver.model()
            row["counterexample"] = {str(v): str(model.eval(v, model_completion=True))
                                     for v in (supply, reserved, delta, sold_out)}
            row["counterexample"]["new_reserved"] = str(model.eval(candidate))
        results[name] = row
    return {"tool_version": z3.get_version_string(), "source": "src/stay/inventory.py",
            "line": update.lineno, "sql": update.value, "properties": results}


if __name__ == "__main__":
    path = HERE.parents[1] / "project/src/stay/inventory.py"
    print(json.dumps(verify(path), ensure_ascii=False, indent=2))
