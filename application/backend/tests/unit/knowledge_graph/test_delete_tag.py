from unittest.mock import MagicMock

import pytest

from domain.knowledge_graph.errors import InvalidKnowledgeError
from domain.knowledge_graph.use_cases.delete_tag import DeleteTag


def test_strips_name_and_does_not_force_by_default():
    editor = MagicMock()

    DeleteTag(editor).execute(" 睡眠 ")

    editor.delete_tag.assert_called_once_with("睡眠", False)


@pytest.mark.parametrize("name", ["", "  ", "a" * 51])
def test_rejects_invalid_name(name):
    editor = MagicMock()

    with pytest.raises(InvalidKnowledgeError):
        DeleteTag(editor).execute(name)

    editor.delete_tag.assert_not_called()
