import argparse
import sys
from pathlib import Path

from app.core.config import get_settings
from app.core.container import build_import_knowledge, build_neo4j_driver
from app.domain.knowledge_graph.errors import GraphUnavailableError, InvalidKnowledgeError


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="ナレッジの YAML を Neo4j に取り込む。")
    parser.add_argument("directory", type=Path, help="sources/ と notes/ を含むディレクトリ")
    args = parser.parse_args(argv)

    settings = get_settings()
    try:
        with build_neo4j_driver(settings) as driver:
            use_case = build_import_knowledge(driver, settings, args.directory)
            source_count, note_count = use_case.execute()
    except (ValueError, InvalidKnowledgeError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    except GraphUnavailableError as e:
        print(f"error: {e}: {e.__cause__}", file=sys.stderr)
        return 1

    print(f"Imported {source_count} sources and {note_count} notes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
