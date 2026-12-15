"""選択したサイトが ZAP の結果に含まれることを確認する。"""

import json
import os
from collections import Counter
from pathlib import Path

sites = {"frontend": "http://frontend:8080", "backend": "http://backend:8000"}
target = os.environ["TARGET"]
expected = set(sites.values()) if target == "all" else {sites[target]}
report = json.loads((Path(os.environ["REVIEW_DIR"]) / "report.json").read_text())
if {site["@name"] for site in report["site"]} != expected:
    raise RuntimeError("ZAP レポートの対象が選択内容と一致しません")

print(f"### ZAP 受動分析（{os.environ['MODE']}）\n")
print("| 対象 | High | Medium | Low | Info |")
print("| --- | ---: | ---: | ---: | ---: |")
for site in report["site"]:
    counts = Counter(int(alert["riskcode"]) for alert in site["alerts"])
    print(
        f"| {site['@name']} | {counts[3]} | {counts[2]} | {counts[1]} | {counts[0]} |"
    )
