from typing import Protocol


class RecognitionArchive(Protocol):
    async def save(self, image_sha256: str, raw_json: bytes) -> None:
        """認識結果の JSON を、画像の SHA-256(16 進)に対応づけて保存する。

        同じ画像の結果が保存済みの場合は、何も変えずに成功とする。
        保存できない場合は ArchiveFailed を送出する。
        """
        ...
