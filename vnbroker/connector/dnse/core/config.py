from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass
class DNSEConfig:
    """DNSE OpenAPI credentials and connection settings.

    Attributes:
        api_key: HMAC OpenAPI key (``DNSE_API_KEY``).
        api_secret: HMAC OpenAPI secret (``DNSE_API_SECRET``). Never logged.
        base_url: REST base URL; a trailing slash is stripped
            (``DNSE_BASE_URL`` overrides the default).
        api_version: Value of the ``version`` request header.
        algorithm: HMAC algorithm name used to sign requests.
        hmac_nonce_enabled: Send a nonce with the signature.
        timeout_seconds: Per-request timeout.
        show_log: Verbose connector logging.

    Example:
        >>> config = DNSEConfig.from_env()  # reads DNSE_API_KEY, DNSE_API_SECRET
    """

    api_key: str
    api_secret: str
    base_url: str = "https://openapi.dnse.com.vn"
    api_version: str = "2026-07-23"
    algorithm: str = "hmac-sha256"
    hmac_nonce_enabled: bool = True
    timeout_seconds: float = 30.0
    show_log: bool = False

    def __post_init__(self) -> None:
        self.base_url = self.base_url.rstrip("/")
        if not self.api_key:
            raise ValueError("api_key is required")
        if not self.api_secret:
            raise ValueError("api_secret is required")

    @classmethod
    def from_env(cls) -> "DNSEConfig":
        """Build a config from environment variables.

        Reads ``DNSE_API_KEY`` and ``DNSE_API_SECRET`` (required) and
        ``DNSE_BASE_URL`` (optional).

        Raises:
            ValueError: When a required variable is missing or blank; the
                message names the variable.
        """
        api_key = os.environ.get("DNSE_API_KEY", "").strip()
        if not api_key:
            raise ValueError(
                "DNSE_API_KEY is required. Set it in the environment or pass "
                "api_key directly."
            )
        api_secret = os.environ.get("DNSE_API_SECRET", "").strip()
        if not api_secret:
            raise ValueError(
                "DNSE_API_SECRET is required. Set it in the environment or pass "
                "api_secret directly."
            )
        base_url = os.environ.get("DNSE_BASE_URL", "").strip()
        if base_url:
            return cls(api_key=api_key, api_secret=api_secret, base_url=base_url)
        return cls(api_key=api_key, api_secret=api_secret)
