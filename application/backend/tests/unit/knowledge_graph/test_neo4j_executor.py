from unittest.mock import MagicMock

import pytest
from neo4j.exceptions import DriverError

from domain.knowledge_graph.errors import GraphUnavailableError
from infrastructure.neo4j_store.neo4j_executor import Neo4jExecutor


def _work(tx) -> None:
    pass


def test_constraints_are_created_only_on_first_write():
    driver = MagicMock()
    executor = Neo4jExecutor(driver, "neo4j")

    executor.write(_work)
    executor.write(_work)

    assert driver.execute_query.call_count == 3
    assert driver.session.return_value.__enter__.return_value.execute_write.call_count == 2


def test_constraint_creation_is_retried_after_failure():
    driver = MagicMock()
    driver.execute_query.side_effect = [None, DriverError("down"), None, None, None]
    executor = Neo4jExecutor(driver, "neo4j")

    with pytest.raises(GraphUnavailableError):
        executor.write(_work)
    driver.session.assert_not_called()
    executor.write(_work)

    assert driver.execute_query.call_count == 5
    driver.session.assert_called_once()
