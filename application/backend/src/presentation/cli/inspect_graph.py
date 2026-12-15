import argparse
import json
import logging
import sys
from collections import Counter
from dataclasses import asdict

from core.config import get_settings
from core.container import build_inspect_graph, build_neo4j_driver
from domain.knowledge_graph.errors import GraphUnavailableError, InvalidSnapshotError
from domain.knowledge_graph.use_cases.inspect_graph import InspectionReport


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Neo4j のグラフを検査する(書き込みはしない)。")
    parser.add_argument("--json", action="store_true", help="結果を JSON で出力する")
    args = parser.parse_args(argv)

    # ドライバの警告には接続先が含まれるため、公開ログに出さない。
    logging.getLogger("neo4j").setLevel(logging.CRITICAL + 1)
    settings = get_settings()
    try:
        with build_neo4j_driver(settings) as driver:
            report = build_inspect_graph(driver, settings).execute()
    except (ValueError, OSError, InvalidSnapshotError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    except GraphUnavailableError as e:
        # 原因の詳細には接続先やデータが含まれ得るため、型名だけを出す。
        print(f"error: {e} ({type(e.__cause__).__name__})", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(asdict(report), ensure_ascii=False, indent=2))
    else:
        print(_format_text(report))
    return 0


def _format_text(report: InspectionReport) -> str:
    lines = [
        f"検査対象: ノート {report.note_count}、資料 {report.source_count}、タグ {report.tag_count}"
    ]
    rule_counts = Counter(finding.rule for finding in report.findings)
    current_rule = None
    for finding in report.findings:
        if finding.rule != current_rule:
            current_rule = finding.rule
            lines += ["", f"[{finding.severity}] {current_rule} ({rule_counts[current_rule]}件)"]
        lines.append(f"  {', '.join(finding.targets)}: {finding.message}")

    severity_counts = Counter(finding.severity for finding in report.findings)
    lines += [
        "",
        f"合計: error {severity_counts['error']}、warning {severity_counts['warning']}、"
        f"info {severity_counts['info']}",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    sys.exit(main())
