import threading
from collections.abc import Callable, Sequence
from typing import Any, LiteralString

from neo4j import Driver, ManagedTransaction, Query, Record, RoutingControl
from neo4j.exceptions import DriverError, Neo4jError

from domain.knowledge_graph.errors import GraphUnavailableError

_QUERY_TIMEOUT_SECONDS = 20

_CONSTRAINTS = (
    "CREATE CONSTRAINT source_id IF NOT EXISTS FOR (n:Source) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT note_id IF NOT EXISTS FOR (n:Note) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT tag_name IF NOT EXISTS FOR (n:Tag) REQUIRE n.name IS UNIQUE",
)


class Neo4jExecutor:
    """クエリを実行し、ドライバの例外を GraphUnavailableError にする。"""

    def __init__(self, driver: Driver, database: str) -> None:
        self._driver = driver
        self._database = database
        self._constraints_lock = threading.Lock()
        self._constraints_ready = False

    def read(self, query: LiteralString, **parameters: Any) -> list[Record]:
        try:
            result = self._driver.execute_query(
                Query(query, timeout=_QUERY_TIMEOUT_SECONDS),
                parameters,
                routing_=RoutingControl.READ,
                database_=self._database,
            )
        except (Neo4jError, DriverError) as e:
            raise GraphUnavailableError("Failed to read from Neo4j") from e
        return result.records

    def read_transaction[T](self, work: Callable[[ManagedTransaction], T]) -> T:
        """複数の読み取りを、1つのトランザクションで実行する。"""
        try:
            with self._driver.session(
                database=self._database,
                bookmark_manager=self._driver.execute_query_bookmark_manager,
            ) as session:
                return session.execute_read(work)
        except (Neo4jError, DriverError) as e:
            raise GraphUnavailableError("Failed to read from Neo4j") from e

    def ensure_indexes(
        self, definitions: Sequence[LiteralString], await_query: LiteralString, timeout: int
    ) -> None:
        """インデックスを作り、構築が終わるまで待つ。作成済みなら何もしない。"""
        try:
            for definition in definitions:
                self._driver.execute_query(definition, database_=self._database)
            self._driver.execute_query(await_query, {"timeout": timeout}, database_=self._database)
        except (Neo4jError, DriverError) as e:
            raise GraphUnavailableError("Failed to prepare Neo4j indexes") from e

    def write[T](self, work: Callable[..., T], *args: Any) -> T:
        """一意制約を用意してから、work を1つのトランザクションで実行する。"""
        try:
            self._ensure_constraints()
            # 直後の読み取り(execute_query)に書き込みが反映されるようにする。
            with self._driver.session(
                database=self._database,
                bookmark_manager=self._driver.execute_query_bookmark_manager,
            ) as session:
                return session.execute_write(work, *args)
        except (Neo4jError, DriverError) as e:
            raise GraphUnavailableError("Failed to write to Neo4j") from e

    def _ensure_constraints(self) -> None:
        """インスタンスごとに最初の書き込みで、一意制約を作る。失敗した場合は次回やり直す。"""
        if self._constraints_ready:
            return
        with self._constraints_lock:
            if not self._constraints_ready:
                for constraint in _CONSTRAINTS:
                    self._driver.execute_query(constraint, database_=self._database)
                self._constraints_ready = True
