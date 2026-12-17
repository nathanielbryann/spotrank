"""Check of the India gap filling (scripts/fetch_apac_gen_monthly.py) against the live CEA files.

    python scripts/check_india_gaps.py
"""
import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fetch_apac_gen_monthly as F  # noqa: E402

reps = F.cea_re_reports()
for k in ("2018-11", "2018-12", "2019-01", "2019-02", "2019-03", "2019-11"):
    print(k, "listed" if k in reps else "NOT LISTED")
    if k not in reps:
        continue
    try:
        t = F.pdf_text(F.http_get("https://cea.nic.in/api/dashboardReports/download-pdf/en/" + reps[k], ref=F.CEA_RE_LIST))
        print("  parse:", F.parse_cea_re(t))
        print("  fy:", {i: {s: v[0] for s, v in r.items()} for i, r in (F.parse_cea_re_fy(t) or {}).items()})
        if k in ("2018-11", "2018-12"):
            import re
            for i, l in enumerate(t.splitlines()):
                if re.search(r"Apr-1\d|All India|Wind|Total", l):
                    print("   ", i, l[:200])
    except Exception:
        traceback.print_exc()
for k in ("2020-03", "2020-04", "2020-05"):
    try:
        print(k, "exec:", F.cea_exec_month(k))
    except Exception:
        traceback.print_exc()
    y, m = int(k[:4]), int(k[5:])
    try:
        print(k, "gap:", F.in_gap_month(y, m, {}))
    except Exception:
        traceback.print_exc()
from datetime import date
for d in (date(2020, 6, 1), date(2020, 3, 19), date(2020, 3, 15)):
    print(d, F.dgr_day(d))
