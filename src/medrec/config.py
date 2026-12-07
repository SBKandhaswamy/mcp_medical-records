from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    """Runtime settings. Override with MEDREC_* environment variables."""

    db_url: str = "sqlite:///data/records.db"
    currency: str = "INR"
    timezone: str = "Asia/Kolkata"
    transport: str = "http"  # "http" (streamable HTTP, for remote use) or "stdio" (local clients)
    host: str = "127.0.0.1"
    port: int = 5100

    @staticmethod
    def from_env() -> "Settings":
        d = Settings()
        env = os.environ.get
        return Settings(
            db_url=env("MEDREC_DB_URL", d.db_url),
            currency=env("MEDREC_CURRENCY", d.currency),
            timezone=env("MEDREC_TIMEZONE", d.timezone),
            transport=env("MEDREC_TRANSPORT", d.transport).lower(),
            host=env("MEDREC_HOST", d.host),
            port=int(env("MEDREC_PORT", str(d.port))),
        )
