import re
import unicodedata

from domain.markdown_conversion.entities.chapter_candidate import ChapterCandidate, Line
from domain.markdown_conversion.utils.preprocess import heading_offset

_NUM = r"[0-9一二三四五六七八九十百〇零]+"
CHAPTER = re.compile(
    rf"^(?:第?{_NUM}章|第{_NUM}部|[0-9]+部|[0-9]+年目(?=[「『]|$)|"
    r"part[0-9]+|序論|あとがき|おわりに|序章|終章|最終章|chapter[0-9]+)",
    re.I,
)
_FRAGMENT = re.compile(rf"(?:第|第?{_NUM}|chapter)", re.I)
_EXCLUDE = re.compile(r"(?:では|は、|で紹介|について|を参照|のまとめ|の実践|の練習問題)")
_NOISE = re.compile(r"(?:\d+/\d+ページ(?:\d+%)?|←Kindle)", re.I)
MAX_LINES = 200_000


def normalize(text: str) -> str:
    return "".join(unicodedata.normalize("NFKC", text).split())


def _excerpt(lines: list[str], numbers: list[int], budget: int, before=False) -> list[Line]:
    result = []
    for n in numbers:
        raw = lines[n - 1].strip()
        snippet = raw[-budget:] if before else raw[:budget]
        result.append(Line(n, snippet, len(snippet) < len(raw)))
        budget -= len(snippet)
        if not budget:
            break
    return result[::-1] if before else result


def extract(lines: list[str]) -> tuple[list[ChapterCandidate], str | None]:
    # 行番号は原文のまま。ページ情報をまたいだ範囲は変換時に拒否する。
    valid = [
        i
        for i, s in enumerate(lines, 1)
        if s.strip() and not _NOISE.fullmatch(normalize(s.strip()[:256]))
    ]
    candidates = []
    i = 0
    while i < len(valid):
        j = i
        line = lines[valid[i] - 1]
        offset = heading_offset(line)
        token = normalize(line[offset:].strip()[:256])
        while _FRAGMENT.fullmatch(token) and j + 1 < min(i + 3, len(valid)):
            j += 1
            token += normalize(lines[valid[j] - 1].strip()[:256])
        match = CHAPTER.match(token)
        if not match or _EXCLUDE.match(token, match.end()):
            i += 1
            continue
        if len(candidates) >= 200:
            return [], "章候補が200件を超えています。"
        candidate = _excerpt(lines, valid[i : j + 1], 100)
        if offset:
            raw = line[offset:].strip()
            candidate[0] = Line(valid[i], raw[:100], len(raw) > 100)
        candidates.append(
            ChapterCandidate(
                len(candidates) + 1,
                round(valid[i] / len(lines), 5),
                valid[i],
                valid[j],
                match.group()[:100],
                _excerpt(lines, valid[max(0, i - 2) : i][::-1], 100, before=True),
                candidate,
                _excerpt(lines, valid[j + 1 : j + 4], 150),
            )
        )
        i = j + 1

    if not candidates:
        return [], "章見出しの候補が見つかりませんでした。"
    excerpts = [s for c in candidates for s in c.previous + c.candidate + c.following]
    if sum(len(s.text) for s in excerpts) > 50_000:
        return [], "判定用の抜粋が50,000文字を超えています。"
    if len({s.line for s in excerpts}) == len(valid):
        return [], "抜粋が全行に及ぶため、Geminiへの送信を中止しました。"
    return candidates, None
