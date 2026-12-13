class UnsupportedImageType(Exception):
    """PNG、JPEG、WebP 以外の画像である。"""


class ImageTooLarge(Exception):
    """画像が上限の大きさを超えている。"""


class EmptyImage(Exception):
    """画像の内容が空である。"""


class RecognitionFailed(Exception):
    """文字認識に失敗した(タイムアウトを含む)。"""


class RecognitionRateLimited(Exception):
    """文字認識の利用上限に達している。時間をおけば再試行できる。"""


class ArchiveFailed(Exception):
    """認識結果を保存できなかった。"""


class TooManyPages(Exception):
    """連結するページ数が上限を超えている。"""


class InvalidPage(Exception):
    """ページの内容に矛盾がある(失敗したページに本文があるなど)。"""
