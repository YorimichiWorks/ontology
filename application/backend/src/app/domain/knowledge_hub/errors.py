class NoteNotFoundError(Exception):
    def __init__(self, path: str) -> None:
        super().__init__(f"Note not found: {path}")
        self.path = path
