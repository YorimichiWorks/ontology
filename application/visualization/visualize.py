from pathlib import Path

from pyvis.network import Network
from rdflib import Graph, Literal

BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
OUTPUT_PATH = BASE_DIR / "output" / "knowledge_graph.html"


def load_graph() -> Graph:
    g = Graph()
    for ttl in sorted(DATA_DIR.glob("*.ttl")):
        g.parse(ttl, format="turtle")
    return g


def build_network(g: Graph) -> Network:
    net = Network(height="750px", width="100%", directed=True, cdn_resources="in_line")

    def label(term) -> str:
        if isinstance(term, Literal):
            return str(term)
        return g.namespace_manager.normalizeUri(term)

    for subject, predicate, obj in g:
        for term in (subject, obj):
            net.add_node(
                term.n3(),
                label=label(term),
                title=term.n3(),
                shape="box" if isinstance(term, Literal) else "ellipse",
            )
        net.add_edge(subject.n3(), obj.n3(), label=label(predicate), title=str(predicate))
    return net


def main() -> None:
    g = load_graph()
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    build_network(g).write_html(str(OUTPUT_PATH), notebook=False)
    print(f"{len(g)} triples -> {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
