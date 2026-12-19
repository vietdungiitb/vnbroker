"""
Unit tests for DNSE Company provider.

DNSE's OpenAPI has no company endpoints, so the provider is a stub. Since
VNBROKER-HARDEN-0120 it fails honestly with ``NotImplementedError`` instead
of returning an empty DataFrame that looked like "no data".
"""

from __future__ import annotations

import os
from unittest.mock import patch

import pandas as pd
import pytest

from vnbroker.explorer.dnse.company import DNSECompany

DATA_METHODS = [
    "overview",
    "shareholders",
    "officers",
    "subsidiaries",
    "affiliate",
    "news",
    "events",
    "trading_stats",
    "ratio_summary",
]


def _make_company():
    """Create a DNSECompany instance with mocked credentials."""
    with patch.dict(os.environ, {"DNSE_API_KEY": "test-key", "DNSE_API_SECRET": "test-secret"}):
        return DNSECompany("VNM", show_log=True)


class TestDNSECompanyInit:
    """Tests for DNSECompany initialization."""

    def test_raises_without_credentials(self, monkeypatch):
        """Should raise ValueError when credentials are missing."""
        monkeypatch.delenv("DNSE_API_KEY", raising=False)
        monkeypatch.delenv("DNSE_API_SECRET", raising=False)
        with pytest.raises(ValueError, match="DNSE cần api_key và api_secret"):
            DNSECompany("VNM")

    def test_accepts_direct_credentials(self):
        """Should accept api_key and api_secret as direct parameters."""
        company = DNSECompany("VNM", api_key="key", api_secret="secret")
        assert company.symbol == "VNM"

    def test_accepts_env_credentials(self):
        """Should use environment variables when direct params not provided."""
        with patch.dict(os.environ, {"DNSE_API_KEY": "env-key", "DNSE_API_SECRET": "env-secret"}):
            company = DNSECompany("VNM")
            assert company.symbol == "VNM"

    def test_symbol_uppercase(self):
        """Symbol should be converted to uppercase."""
        with patch.dict(os.environ, {"DNSE_API_KEY": "k", "DNSE_API_SECRET": "s"}):
            company = DNSECompany("vnm")
            assert company.symbol == "VNM"

    def test_show_log_flag(self):
        """show_log flag should be stored."""
        with patch.dict(os.environ, {"DNSE_API_KEY": "k", "DNSE_API_SECRET": "s"}):
            company = DNSECompany("VNM", show_log=True)
            assert company.show_log is True


class TestDNSECompanyMethods:
    """Data methods fail honestly instead of returning an empty DataFrame."""

    @pytest.mark.parametrize("method", DATA_METHODS)
    def test_method_raises_not_implemented(self, method):
        company = _make_company()
        with pytest.raises(NotImplementedError) as caught:
            getattr(company, method)()

        message = str(caught.value)
        assert method in message
        assert "VCI" in message and "KBS" in message

    @pytest.mark.parametrize("method", DATA_METHODS)
    def test_method_never_returns_a_silent_empty_dataframe(self, method):
        company = _make_company()
        try:
            result = getattr(company, method)()
        except NotImplementedError:
            return
        raise AssertionError(
            f"{method}() returned {type(result).__name__} instead of raising"
        )

    def test_all_methods_accept_kwargs(self):
        """Kwargs must not turn the honest error into a TypeError."""
        company = _make_company()
        for method, kwargs in [
            ("overview", {"extra_param": "test"}),
            ("shareholders", {"filter_by": "major"}),
            ("officers", {"filter_by": "working"}),
            ("subsidiaries", {"filter_by": "all"}),
            ("affiliate", {"some_param": 123}),
            ("news", {"page": 1, "size": 10}),
            ("events", {"event_codes": "DIV", "from_date": "2024-01-01"}),
            ("trading_stats", {"period": "1M"}),
            ("ratio_summary", {"period": "quarter"}),
        ]:
            with pytest.raises(NotImplementedError):
                getattr(company, method)(**kwargs)


class TestDNSECompanyLogging:
    """Tests for logging behavior."""

    def test_logs_info_on_init_when_show_log_true(self, caplog):
        with patch.dict(os.environ, {"DNSE_API_KEY": "k", "DNSE_API_SECRET": "s"}):
            with caplog.at_level("INFO"):
                DNSECompany("VNM", show_log=True)

        assert any("DNSECompany initialized for VNM" in record.message for record in caplog.records)


class TestDNSECompanyProviderRegistry:
    """Tests for ProviderRegistry integration."""

    def test_provider_registered(self):
        from vnbroker import _ensure_explorer_modules_loaded
        from vnbroker.core.registry import ProviderRegistry

        _ensure_explorer_modules_loaded()
        assert ProviderRegistry.is_registered("company", "dnse")

    def test_provider_class_correct(self):
        from vnbroker import _ensure_explorer_modules_loaded
        from vnbroker.core.registry import ProviderRegistry

        _ensure_explorer_modules_loaded()
        provider_class = ProviderRegistry.get("company", "dnse")
        assert provider_class is DNSECompany


class TestCompanyFacadeFallback:
    """The public facade keeps falling back - only the direct stub changed."""

    def test_company_source_dnse_falls_back_to_kbs(self, monkeypatch):
        from vnbroker.common.data import Company

        class FakeKBS:
            def overview(self, **kwargs):
                return pd.DataFrame({"symbol": ["VNM"], "organ_name": ["Vinamilk"]})

        monkeypatch.setattr(
            Company, "_load_fallback_provider", lambda self, source: FakeKBS()
        )
        with patch.dict(os.environ, {"DNSE_API_KEY": "k", "DNSE_API_SECRET": "s"}):
            company = Company("VNM", source="DNSE")
            result = company.overview()

        assert list(result["symbol"]) == ["VNM"]
