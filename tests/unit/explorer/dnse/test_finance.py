"""
Unit tests for DNSE Finance provider.

DNSE's OpenAPI has no financial-statement endpoints, so the provider is a
stub. Since VNBROKER-HARDEN-0120 it fails honestly with
``NotImplementedError`` instead of returning an empty DataFrame.
"""

from __future__ import annotations

import os
from unittest.mock import patch

import pytest

from vnbroker.explorer.dnse.finance import DNSEFinance

DATA_METHODS = ["balance_sheet", "income_statement", "cash_flow", "ratio"]


def _make_finance():
    """Create a DNSEFinance instance with mocked credentials."""
    with patch.dict(os.environ, {"DNSE_API_KEY": "test-key", "DNSE_API_SECRET": "test-secret"}):
        return DNSEFinance("VNM", show_log=True)


class TestDNSEFinanceInit:
    """Tests for DNSEFinance initialization."""

    def test_raises_without_credentials(self, monkeypatch):
        """Should raise ValueError when credentials are missing."""
        monkeypatch.delenv("DNSE_API_KEY", raising=False)
        monkeypatch.delenv("DNSE_API_SECRET", raising=False)
        with pytest.raises(ValueError, match="DNSE cần api_key và api_secret"):
            DNSEFinance("VNM")

    def test_accepts_direct_credentials(self):
        """Should accept api_key and api_secret as direct parameters."""
        finance = DNSEFinance("VNM", api_key="key", api_secret="secret")
        assert finance.symbol == "VNM"

    def test_accepts_env_credentials(self):
        """Should use environment variables when direct params not provided."""
        with patch.dict(os.environ, {"DNSE_API_KEY": "env-key", "DNSE_API_SECRET": "env-secret"}):
            finance = DNSEFinance("VNM")
            assert finance.symbol == "VNM"

    def test_symbol_uppercase(self):
        """Symbol should be converted to uppercase."""
        with patch.dict(os.environ, {"DNSE_API_KEY": "k", "DNSE_API_SECRET": "s"}):
            finance = DNSEFinance("vnm")
            assert finance.symbol == "VNM"

    def test_period_stored(self):
        """Period parameter should be stored."""
        with patch.dict(os.environ, {"DNSE_API_KEY": "k", "DNSE_API_SECRET": "s"}):
            finance = DNSEFinance("VNM", period="year")
            assert finance.period == "year"

    def test_get_all_stored(self):
        """get_all parameter should be stored."""
        with patch.dict(os.environ, {"DNSE_API_KEY": "k", "DNSE_API_SECRET": "s"}):
            finance = DNSEFinance("VNM", get_all=False)
            assert finance.get_all is False

    def test_show_log_flag(self):
        """show_log flag should be stored."""
        with patch.dict(os.environ, {"DNSE_API_KEY": "k", "DNSE_API_SECRET": "s"}):
            finance = DNSEFinance("VNM", show_log=True)
            assert finance.show_log is True


class TestDNSEFinanceMethods:
    """Data methods fail honestly instead of returning an empty DataFrame."""

    @pytest.mark.parametrize("method", DATA_METHODS + ["financial_ratios"])
    def test_method_raises_not_implemented(self, method):
        finance = _make_finance()
        with pytest.raises(NotImplementedError) as caught:
            getattr(finance, method)()

        message = str(caught.value)
        assert "VCI" in message and "KBS" in message

    @pytest.mark.parametrize("method", DATA_METHODS)
    def test_method_never_returns_a_silent_empty_dataframe(self, method):
        finance = _make_finance()
        try:
            result = getattr(finance, method)()
        except NotImplementedError:
            return
        raise AssertionError(
            f"{method}() returned {type(result).__name__} instead of raising"
        )

    def test_all_methods_accept_kwargs(self):
        """Kwargs must not turn the honest error into a TypeError."""
        finance = _make_finance()
        for method, kwargs in [
            ("balance_sheet", {"period": "year", "lang": "vi", "dropna": False, "display_mode": "all"}),
            ("income_statement", {"period": "quarter", "lang": "en", "dropna": True}),
            ("cash_flow", {"period": "year", "display_mode": "vi"}),
            ("ratio", {"period": "quarter", "lang": "en", "dropna": False}),
        ]:
            with pytest.raises(NotImplementedError):
                getattr(finance, method)(**kwargs)


class TestDNSEFinanceLogging:
    """Tests for logging behavior."""

    def test_logs_info_on_init_when_show_log_true(self, caplog):
        with patch.dict(os.environ, {"DNSE_API_KEY": "k", "DNSE_API_SECRET": "s"}):
            with caplog.at_level("INFO"):
                DNSEFinance("VNM", show_log=True)

        assert any("DNSEFinance initialized for VNM" in record.message for record in caplog.records)


class TestDNSEFinanceProviderRegistry:
    """Tests for ProviderRegistry integration."""

    def test_provider_registered(self):
        from vnbroker import _ensure_explorer_modules_loaded
        from vnbroker.core.registry import ProviderRegistry

        _ensure_explorer_modules_loaded()
        assert ProviderRegistry.is_registered("financial", "dnse")

    def test_provider_class_correct(self):
        from vnbroker import _ensure_explorer_modules_loaded
        from vnbroker.core.registry import ProviderRegistry

        _ensure_explorer_modules_loaded()
        provider_class = ProviderRegistry.get("financial", "dnse")
        assert provider_class is DNSEFinance


class TestFinanceFacade:
    """Finance(source='DNSE') loads KBS directly - it never touches the stub."""

    def test_finance_source_dnse_loads_kbs(self, monkeypatch):
        from vnbroker.common.data import Finance
        import vnbroker.explorer.kbs.financial as kbs_financial

        class FakeKBSFinance:
            def __init__(self, *args, **kwargs):
                self.args = args
                self.kwargs = kwargs

        monkeypatch.setattr(kbs_financial, "Finance", FakeKBSFinance)
        finance = Finance("VNM", source="DNSE")
        assert isinstance(finance.data_source, FakeKBSFinance)

    def test_financial_shim_still_aliases_the_stub(self):
        import warnings

        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)
            from vnbroker.explorer.dnse.financial import Finance

        assert issubclass(Finance, DNSEFinance)
