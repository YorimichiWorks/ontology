from collections.abc import Collection


def find_missing_ids(requested_ids: Collection[str], existing_ids: Collection[str]) -> list[str]:
    """要求された ID のうち、存在が確認できなかったものを昇順で返す。"""
    return sorted(set(requested_ids) - set(existing_ids))
