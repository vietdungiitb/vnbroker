"""
vnbroker/explorer/dnse/company.py

DNSE Company provider stub.

DNSE's OpenAPI does not expose company-information endpoints. Every data
method raises ``NotImplementedError`` instead of returning an empty
DataFrame: an empty frame is indistinguishable from "the company has no
data" and hid the fact that the provider is unsupported.

Use VCI, KBS or TCBS for company data. The ``Company`` facade already falls
back automatically (``common/data.py`` catches ``NotImplementedError``), so
``Company(source="DNSE")`` keeps working; only direct callers of
``DNSECompany`` see the new error.
"""

from __future__ import annotations

import os
from typing import NoReturn, Optional

import pandas as pd

from vnbroker.core.utils.logger import get_logger

logger = get_logger(__name__)


class DNSECompany:
    """
    DNSE Company provider stub.

    DNSE OpenAPI has no company endpoints, so every data method raises
    ``NotImplementedError``. The constructor still validates credentials so
    ``ProviderRegistry`` construction behaves exactly as before.

    Migration: code that called ``DNSECompany`` directly used to receive an
    empty DataFrame; it now receives ``NotImplementedError``. Catch it or use
    another source.

    Usage:
        >>> company = DNSECompany("VNM", api_key="...", api_secret="...")
        >>> company.overview()  # raises NotImplementedError
    """

    def __init__(
        self,
        symbol: str,
        api_key: Optional[str] = None,
        api_secret: Optional[str] = None,
        show_log: bool = False,
        **kwargs,
    ):
        """
        Initialize DNSE Company provider.

        Args:
            symbol: Stock symbol (e.g., "VNM")
            api_key: DNSE API key (required for consistency with other providers)
            api_secret: DNSE API secret (required for consistency with other providers)
            show_log: Whether to show log messages
            **kwargs: Additional arguments for compatibility with ProviderRegistry
        """
        self.symbol = symbol.upper() if symbol else ""
        self.show_log = show_log

        # Validate credentials (same pattern as Quote/Listing)
        resolved_key = api_key or os.environ.get("DNSE_API_KEY", "")
        resolved_secret = api_secret or os.environ.get("DNSE_API_SECRET", "")

        if not resolved_key or not resolved_secret:
            raise ValueError(
                "DNSE cần api_key và api_secret. "
                "Đặt biến môi trường DNSE_API_KEY và DNSE_API_SECRET hoặc truyền trực tiếp. "
                "Đăng ký tại: https://developers.dnse.com.vn/"
            )

        if self.show_log:
            logger.info(
                "DNSECompany initialized for %s (stub - DNSE OpenAPI has no company endpoints)",
                self.symbol,
            )

    def _raise_unsupported(self, method: str) -> NoReturn:
        """Fail honestly: the provider has no endpoint for this data."""
        raise NotImplementedError(
            f"DNSECompany.{method}() is not supported: DNSE OpenAPI has no "
            f"company information endpoints. Use VCI, KBS or TCBS instead "
            f"(the Company facade falls back automatically)."
        )

    def overview(self, **kwargs) -> pd.DataFrame:
        """Retrieve company overview data (unsupported on DNSE)."""
        self._raise_unsupported("overview")

    def shareholders(self, **kwargs) -> pd.DataFrame:
        """Retrieve company shareholders data (unsupported on DNSE)."""
        self._raise_unsupported("shareholders")

    def officers(self, **kwargs) -> pd.DataFrame:
        """Retrieve company officers data (unsupported on DNSE)."""
        self._raise_unsupported("officers")

    def subsidiaries(self, **kwargs) -> pd.DataFrame:
        """Retrieve company subsidiaries data (unsupported on DNSE)."""
        self._raise_unsupported("subsidiaries")

    def affiliate(self, **kwargs) -> pd.DataFrame:
        """Retrieve company affiliate data (unsupported on DNSE)."""
        self._raise_unsupported("affiliate")

    def news(self, **kwargs) -> pd.DataFrame:
        """Retrieve company news (unsupported on DNSE)."""
        self._raise_unsupported("news")

    def events(self, **kwargs) -> pd.DataFrame:
        """Retrieve company events (unsupported on DNSE)."""
        self._raise_unsupported("events")

    def trading_stats(self, **kwargs) -> pd.DataFrame:
        """Retrieve company trading statistics (unsupported on DNSE)."""
        self._raise_unsupported("trading_stats")

    def ratio_summary(self, **kwargs) -> pd.DataFrame:
        """Retrieve company financial ratio summary (unsupported on DNSE)."""
        self._raise_unsupported("ratio_summary")


# Register provider
from vnbroker.core.registry import ProviderRegistry  # noqa: E402, F401

ProviderRegistry.register("company", "dnse", DNSECompany)
