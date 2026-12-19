"""
vnbroker/explorer/dnse/finance.py

DNSE Finance provider stub.

DNSE's OpenAPI does not expose financial-statement endpoints. Every data
method raises ``NotImplementedError`` instead of returning an empty
DataFrame: an empty frame looked like "no data" and hid the unsupported
provider.

Use VCI, KBS or TCBS for financial data. The ``Finance`` facade loads KBS
directly for ``source="DNSE"`` (``common/data.py``), so only direct callers of
``DNSEFinance`` see the new error.
"""

from __future__ import annotations

import os
from typing import NoReturn, Optional

import pandas as pd

from vnbroker.core.utils.logger import get_logger

logger = get_logger(__name__)


class DNSEFinance:
    """
    DNSE Finance provider stub.

    DNSE OpenAPI has no financial-statement endpoints, so every data method
    raises ``NotImplementedError``. The constructor still validates
    credentials for ``ProviderRegistry`` compatibility.

    Migration: code that called ``DNSEFinance`` directly used to receive an
    empty DataFrame; it now receives ``NotImplementedError``. Catch it or use
    another source.

    Usage:
        >>> finance = DNSEFinance("VNM", api_key="...", api_secret="...")
        >>> finance.balance_sheet()  # raises NotImplementedError
    """

    def __init__(
        self,
        symbol: str,
        api_key: Optional[str] = None,
        api_secret: Optional[str] = None,
        period: str = "quarter",
        get_all: bool = True,
        show_log: bool = False,
        **kwargs,
    ):
        """
        Initialize DNSE Finance provider.

        Args:
            symbol: Stock symbol (e.g., "VNM")
            api_key: DNSE API key (required for consistency with other providers)
            api_secret: DNSE API secret (required for consistency with other providers)
            period: Report period ('year' or 'quarter') - kept for compatibility
            get_all: Whether to get all fields - kept for compatibility
            show_log: Whether to show log messages
            **kwargs: Additional arguments for compatibility with ProviderRegistry
        """
        self.symbol = symbol.upper() if symbol else ""
        self.period = period
        self.get_all = get_all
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
                "DNSEFinance initialized for %s (stub - DNSE OpenAPI has no financial endpoints)",
                self.symbol,
            )

    def _raise_unsupported(self, method: str) -> NoReturn:
        """Fail honestly: the provider has no endpoint for this data."""
        raise NotImplementedError(
            f"DNSEFinance.{method}() is not supported: DNSE OpenAPI has no "
            f"financial statement endpoints. Use VCI, KBS or TCBS instead "
            f"(the Finance facade loads KBS directly for source='DNSE')."
        )

    def balance_sheet(
        self,
        period: Optional[str] = None,
        lang: Optional[str] = "en",
        dropna: Optional[bool] = True,
        show_log: Optional[bool] = False,
        display_mode=None,
        **kwargs,
    ) -> pd.DataFrame:
        """Retrieve balance sheet data (unsupported on DNSE)."""
        self._raise_unsupported("balance_sheet")

    def income_statement(
        self,
        period: Optional[str] = None,
        lang: Optional[str] = "en",
        dropna: Optional[bool] = True,
        show_log: Optional[bool] = False,
        display_mode=None,
        **kwargs,
    ) -> pd.DataFrame:
        """Retrieve income statement data (unsupported on DNSE)."""
        self._raise_unsupported("income_statement")

    def cash_flow(
        self,
        period: Optional[str] = None,
        lang: Optional[str] = "en",
        dropna: Optional[bool] = True,
        show_log: Optional[bool] = False,
        display_mode=None,
        **kwargs,
    ) -> pd.DataFrame:
        """Retrieve cash flow statement data (unsupported on DNSE)."""
        self._raise_unsupported("cash_flow")

    def ratio(
        self,
        period: Optional[str] = None,
        lang: Optional[str] = "en",
        dropna: Optional[bool] = True,
        show_log: Optional[bool] = False,
        display_mode=None,
        **kwargs,
    ) -> pd.DataFrame:
        """Retrieve financial ratios data (unsupported on DNSE)."""
        self._raise_unsupported("ratio")

    def financial_ratios(self, *args, **kwargs) -> pd.DataFrame:
        """Alias for ratio() for backward compatibility (unsupported on DNSE)."""
        self._raise_unsupported("financial_ratios")


# Register provider
from vnbroker.core.registry import ProviderRegistry  # noqa: E402, F401

ProviderRegistry.register("financial", "dnse", DNSEFinance)
