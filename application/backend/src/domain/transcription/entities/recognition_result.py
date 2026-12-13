from dataclasses import dataclass


@dataclass(frozen=True)
class RecognitionResult:
    """文字認識の結果。

    text は読む順に連結した本文、raw_json は認識サービスの応答の JSON
    (ページ画像を除く)。JSON にできなかった場合は None。
    """

    text: str
    raw_json: bytes | None
