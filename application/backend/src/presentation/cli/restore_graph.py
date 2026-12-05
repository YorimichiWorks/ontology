import argparse
import logging
import sys
from pathlib import Path

from core.config import get_settings
from core.container import build_neo4j_driver, build_restore_graph
from domain.knowledge_graph.errors import (
    GraphNotEmptyError,
    GraphUnavailableError,
    InvalidSnapshotError,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="ファイルから Neo4j のグラフを復元する。")
    parser.add_argument("path", type=Path, help="スナップショットのファイル(.jsonl.gz)")
    parser.add_argument(
        "--replace", action="store_true", help="復元先の全データを削除してから復元する"
    )
    args = parser.parse_args(argv)

    # ドライバの警告には接続先が含まれるため、公開ログに出さない。
    logging.getLogger("neo4j").setLevel(logging.CRITICAL + 1)
    settings = get_settings()
    try:
        with build_neo4j_driver(settings) as driver:
            use_case = build_restore_graph(driver, settings, args.path)
            node_count, relationship_count = use_case.execute(replace=args.replace)
    except (ValueError, OSError, InvalidSnapshotError, GraphNotEmptyError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    except GraphUnavailableError as e:
        # 原因の詳細には接続先やデータが含まれ得るため、公開ログには型名だけを出す。
        print(f"error: {e} ({type(e.__cause__).__name__})", file=sys.stderr)
        return 1

    print(f"Restored {node_count} nodes and {relationship_count} relationships")
    return 0


if __name__ == "__main__":
    sys.exit(main())
