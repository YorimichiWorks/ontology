import pytest
from pydantic import ValidationError

from core.config import Settings


def test_reads_graph_search_hops_from_environment(monkeypatch):
    monkeypatch.setenv("GRAPH_SEARCH_HOPS", "3")

    assert Settings(_env_file=None).graph_search_hops == 3


@pytest.mark.parametrize("hops", [0, 4])
def test_rejects_graph_search_hops_out_of_range(hops):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, graph_search_hops=hops)
