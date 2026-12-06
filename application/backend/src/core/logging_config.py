import logging
import sys
from typing import Literal

import structlog

LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR"]

# アプリのコードのロガー。DEBUG はここにだけ適用する。
_APP_LOGGERS = ("core", "domain", "infrastructure", "presentation")
# INFO でリクエスト先の URL を出すため、トークンが載り得る。
_URL_LOGGING_LOGGERS = ("httpx", "httpx2", "httpcore", "httpcore2")
# 独自のハンドラや設定を持つため、ルートのハンドラに流し直す。
_REDIRECTED_LOGGERS = ("fastmcp", "uvicorn", "uvicorn.error", "uvicorn.access")


def configure_logging(level: LogLevel = "INFO") -> None:
    """標準の logging と structlog の出力を、1行1JSON で標準出力にそろえる。"""
    shared = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
    ]
    structlog.configure(
        processors=[
            structlog.stdlib.filter_by_level,
            *shared,
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
    )
    formatter = structlog.stdlib.ProcessorFormatter(
        foreign_pre_chain=shared,
        processors=[
            structlog.stdlib.ProcessorFormatter.remove_processors_meta,
            # ローカル変数の値を含めず、スタックトレースを文字列にする。
            structlog.processors.format_exc_info,
            _to_cloud_logging,
            structlog.processors.JSONRenderer(ensure_ascii=False),
        ],
    )
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(formatter)

    root = logging.getLogger()
    root.handlers = [handler]
    threshold = logging.getLevelNamesMapping()[level]
    root.setLevel(max(threshold, logging.INFO))
    for name in _APP_LOGGERS:
        logging.getLogger(name).setLevel(threshold)
    for name in _URL_LOGGING_LOGGERS:
        logging.getLogger(name).setLevel(max(threshold, logging.WARNING))
    for name in _REDIRECTED_LOGGERS:
        logger = logging.getLogger(name)
        logger.handlers = []
        logger.propagate = True
        logger.setLevel(logging.NOTSET)
    logging.getLogger("uvicorn.access").addFilter(_drop_query_string)
    logging.captureWarnings(True)


def _to_cloud_logging(_logger, _method: str, event: dict) -> dict:
    """Cloud Logging が解釈する項目名にする。"""
    event["severity"] = event.pop("level").upper()
    event["message"] = event.pop("event")
    return event


def _drop_query_string(record: logging.LogRecord) -> bool:
    """アクセスログのパスから、認可コードなどが載り得るクエリ文字列を除く。"""
    # uvicorn の引数は (接続元, メソッド, パス, HTTP のバージョン, ステータス)。
    if isinstance(record.args, tuple) and len(record.args) == 5:
        client, method, path, version, status = record.args
        record.args = (client, method, str(path).split("?", 1)[0], version, status)
    return True
