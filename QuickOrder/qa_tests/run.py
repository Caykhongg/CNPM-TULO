import sys, json, os
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fw
from fw import *
import cases_auth, cases_admin, cases_orders, cases_more, cases_ui, cases_s3, cases_pay, cases_s4

only = sys.argv[1] if len(sys.argv) > 1 else None
out = sys.argv[2] if len(sys.argv) > 2 else ("results.json" if not only else "results_partial.json")
start_server()
try:
    seed()
    res = run_all(only)
finally:
    try: cases_ui.close_browser()
    except Exception: pass
    stop_server()
json.dump(res, open(os.path.join(HERE, out), "w"), ensure_ascii=False, indent=1)
json.dump(fw.METRICS, open(os.path.join(HERE, out.replace(".json", "_metrics.json")), "w"), ensure_ascii=False, indent=1)
p = sum(r["status"] == "Pass" for r in res)
print(f"TOTAL {len(res)}  PASS {p}  FAIL {sum(r['status']=='Fail' for r in res)}  SKIP {sum(r['status']=='Chưa chạy' for r in res)}")
for r in res:
    if r["status"] == "Fail":
        print("FAIL", r["id"], r["title"], "\n   ", r["actual"][:500])
