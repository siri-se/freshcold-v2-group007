"""Static analysis ของ coldstore_legacy.py ด้วยโมดูล ast (LAB-ENGSE209-W04)

วิธีรัน (จากโฟลเดอร์หลักของ repo):
    python docs/analyze_legacy.py

สคริปต์อ่านซอร์สโค้ดอย่างเดียว ไม่ได้รันโปรแกรมเดิม
ผลลัพธ์แสดงบนหน้าจอและบันทึกลง docs/static_analysis_summary.txt (UTF-8)
"""

import ast
import sys
from pathlib import Path

DOCS_DIR = Path(__file__).resolve().parent
SOURCE_FILE = DOCS_DIR.parent / "coldstore_legacy.py"
OUTPUT_FILE = DOCS_DIR / "static_analysis_summary.txt"
DECISION_KINDS = ("if", "elif", "for", "while", "except")


def find_module_globals(tree):
    """คืนชื่อตัวแปรระดับโมดูล พร้อมบรรทัดที่ประกาศ"""
    found = {}
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    found[target.id] = node.lineno
    return found


def count_decisions(func):
    """นับจุดตัดสินใจ โดยแยก elif ออกจาก if"""
    counts = dict.fromkeys(DECISION_KINDS, 0)
    # elif ใน ast คือ If ตัวเดียวใน orelse ที่เริ่มคอลัมน์เดียวกับ if ตัวแม่
    elif_ids = set()
    for node in ast.walk(func):
        if isinstance(node, ast.If) and len(node.orelse) == 1:
            child = node.orelse[0]
            if isinstance(child, ast.If) and child.col_offset == node.col_offset:
                elif_ids.add(id(child))
    for node in ast.walk(func):
        if isinstance(node, ast.If):
            counts["elif" if id(node) in elif_ids else "if"] += 1
        elif isinstance(node, ast.For):
            counts["for"] += 1
        elif isinstance(node, ast.While):
            counts["while"] += 1
        elif isinstance(node, ast.ExceptHandler):
            counts["except"] += 1
    return counts


def analyze_function(func, module_globals, function_names):
    """รวบรวมข้อมูลของฟังก์ชันหนึ่งตัว"""
    declared, used, calls = set(), {}, []
    for node in ast.walk(func):
        if isinstance(node, ast.Global):
            declared.update(node.names)
        elif isinstance(node, ast.Name) and node.id in module_globals:
            used.setdefault(node.id, set()).add(node.lineno)
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id in function_names:
                calls.append((node.lineno, node.func.id))
    return {
        "name": func.name,
        "start": func.lineno,
        "end": func.end_lineno,
        "loc": func.end_lineno - func.lineno + 1,
        "declared": sorted(declared),
        "used": {name: sorted(lines) for name, lines in sorted(used.items())},
        "decisions": count_decisions(func),
        "calls": sorted(calls),
    }


def build_report(source):
    """สร้างรายงานทั้งหมดเป็นข้อความ"""
    tree = ast.parse(source)
    module_globals = find_module_globals(tree)
    functions = [n for n in tree.body if isinstance(n, ast.FunctionDef)]
    names = {f.name for f in functions}
    results = [analyze_function(f, module_globals, names) for f in functions]

    out = ["STATIC ANALYSIS SUMMARY: " + SOURCE_FILE.name, "=" * 78]
    out.append(f"Total lines: {len(source.splitlines())} | Functions: {len(results)}"
               f" | Module-level variables: {len(module_globals)}")

    out += ["", "[1] FUNCTIONS (start-end, LOC)", "-" * 78]
    for r in results:
        out.append(f"{r['name']:<28} lines {r['start']:>3}-{r['end']:<3}  LOC {r['loc']:>3}")

    out += ["", "[2] GLOBAL VARIABLES PER FUNCTION", "-" * 78]
    for r in results:
        out.append(r["name"])
        out.append("    global statement : " + (", ".join(r["declared"]) or "-"))
        if not r["used"]:
            out.append("    referenced       : -")
        for name, lines in r["used"].items():
            out.append(f"    referenced       : {name} @ {', '.join(map(str, lines))}")

    out += ["", "[3] DECISION POINTS", "-" * 78]
    out.append(f"{'function':<28}" + "".join(f"{k:>8}" for k in DECISION_KINDS) + f"{'total':>8}")
    for r in results:
        d = r["decisions"]
        out.append(f"{r['name']:<28}" + "".join(f"{d[k]:>8}" for k in DECISION_KINDS)
                   + f"{sum(d.values()):>8}")

    out += ["", "[4] INTERNAL CALLS (line -> callee)", "-" * 78]
    for r in results:
        text = ", ".join(f"{line} -> {callee}()" for line, callee in r["calls"])
        out.append(f"{r['name']:<28} {text or '-'}")
    saves = sum(c == "save_data_to_disk" for r in results for _, c in r["calls"])
    out.append(f"\nCall sites of save_data_to_disk(): {saves}")

    everywhere = {name for r in results for name in r["used"]}
    unused = [f"{n} (line {ln})" for n, ln in module_globals.items() if n not in everywhere]
    out += ["", "[5] MODULE-LEVEL VARIABLES NEVER REFERENCED IN ANY FUNCTION", "-" * 78]
    out.append(", ".join(unused) or "-")
    return "\n".join(out) + "\n"


def main():
    """รันการวิเคราะห์ แสดงผล และบันทึกไฟล์"""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    report = build_report(SOURCE_FILE.read_text(encoding="utf-8"))
    print(report)
    OUTPUT_FILE.write_text(report, encoding="utf-8")
    print("Saved to", OUTPUT_FILE.name)


if __name__ == "__main__":
    main()
