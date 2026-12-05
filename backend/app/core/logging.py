"""Application logging: stdlib `logging` to stdout, "time level logger message".

`setup_logging()` is called by the CLI entry point and at app startup; calling it again is
harmless. The level comes from LOG_LEVEL (default INFO). Loggers are named `kestrel.<area>`
(request, build, freight, ask), so `grep kestrel.freight` finds one area.

Secrets: nothing logs a header, the API keys, or a question's text. As a second line of defence
the handler redacts the configured ANTHROPIC_API_KEY and PARTNER_API_KEY values from every
record it writes.
"""

import logging
import os
import sys

FORMAT = "%(asctime)s %(levelname)s %(name)s %(message)s"
SECRET_ENV = ("ANTHROPIC_API_KEY", "PARTNER_API_KEY")
_HANDLER_NAME = "kestrel-stdout"


class RedactSecrets(logging.Filter):
    """Replace configured key values in the formatted message with [redacted]."""

    def filter(self, record: logging.LogRecord) -> bool:
        secrets = [v for k in SECRET_ENV if (v := os.environ.get(k)) and len(v) >= 8]
        if not secrets:
            return True
        message = record.getMessage()
        redacted = message
        for s in secrets:
            redacted = redacted.replace(s, "[redacted]")
        if record.exc_info and not record.exc_text:
            record.exc_text = logging.Formatter().formatException(record.exc_info)
        if record.exc_text:
            for s in secrets:
                record.exc_text = record.exc_text.replace(s, "[redacted]")
        if redacted != message:
            record.msg, record.args = redacted, None
        return True


def level_from_env() -> int:
    name = os.environ.get("LOG_LEVEL", "INFO").strip().upper()
    level = logging.getLevelName(name)
    return level if isinstance(level, int) else logging.INFO


def setup_logging() -> None:
    root = logging.getLogger()
    root.setLevel(level_from_env())
    if any(h.get_name() == _HANDLER_NAME for h in root.handlers):
        return
    handler = logging.StreamHandler(sys.stdout)
    handler.set_name(_HANDLER_NAME)
    handler.setFormatter(logging.Formatter(FORMAT))
    handler.addFilter(RedactSecrets())
    root.addHandler(handler)
