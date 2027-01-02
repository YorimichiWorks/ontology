import re

# OCR が本文と連結したページ境界だけを使用する。本文の「第○章」は分割しない。
_BOUNDARY = re.compile(
    r"(?:ページ\s*\d+\s*[/／]\s*\d+(?:[.．]\d+)?\s*[%％]"
    r"|\d+\s*[/／]\s*\d+ページ(?:[ \t●]*\d+(?:[.．]\d+)?[%％])?"
    r"|【リフロー型】|←Kindle)[ \t　:：]*",
    re.I,
)


def heading_offset(line: str) -> int:
    """原文上の位置を返すため正規化前に境界を探す。"""
    match = _BOUNDARY.search(line, 0, 256)
    return match.end() if match else 0
