from pathlib import Path
from unittest.mock import MagicMock

import pytest

from app.domain.knowledge_graph.entities.note import Note, Reference
from app.domain.knowledge_graph.errors import InvalidKnowledgeError
from app.domain.knowledge_graph.use_cases.import_knowledge import ImportKnowledge
from app.infrastructure.yaml_knowledge_loader import YamlKnowledgeLoader

SAMPLE_DIR = Path(__file__).parents[3] / "data" / "sample"


def _note(note_id: str = "note-1", **fields) -> Note:
    return Note(id=note_id, title="t", kind="k", body="b", **fields)


def test_imports_sample_data():
    writer = MagicMock()

    counts = ImportKnowledge(YamlKnowledgeLoader(SAMPLE_DIR), writer).execute()

    assert counts == (3, 8)
    writer.save.assert_called_once()


@pytest.mark.parametrize(
    "notes",
    [
        [_note(), _note()],
        [_note(references=(Reference("missing"),))],
        [_note(related_notes=("missing",))],
    ],
)
def test_does_not_save_invalid_knowledge(notes):
    loader, writer = MagicMock(), MagicMock()
    loader.load.return_value = ([], notes)

    with pytest.raises(InvalidKnowledgeError):
        ImportKnowledge(loader, writer).execute()

    writer.save.assert_not_called()


@pytest.mark.parametrize("fields", [{"tags": (" ",)}, {"related_notes": ("note-1",)}])
def test_note_rejects_invalid_state(fields):
    with pytest.raises(InvalidKnowledgeError):
        _note(**fields)


@pytest.mark.parametrize(
    "content",
    ["- item", "id: note-1", "id: [", "id: 1\ntitle: t\nkind: k\nbody: b"],
)
def test_loader_reports_broken_file(tmp_path, content):
    (tmp_path / "sources").mkdir()
    (tmp_path / "notes").mkdir()
    (tmp_path / "notes" / "broken.yaml").write_text(content, encoding="utf-8")

    with pytest.raises(InvalidKnowledgeError, match="broken.yaml"):
        YamlKnowledgeLoader(tmp_path).load()
