from collections.abc import Sized

from domain.knowledge_graph.errors import InvalidKnowledgeError


def check_limit(name: str, value: Sized, limit: int) -> None:
    """文字数または件数が上限を超える場合は拒否する。"""
    if len(value) > limit:
        # 長い値がエラーに残らないよう、値は含めない。
        raise InvalidKnowledgeError(f"{name} exceeds the limit of {limit}")
