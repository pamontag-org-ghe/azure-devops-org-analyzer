"""Tests for the Azure DevOps API fetcher."""

import base64

from ado_analyzer.fetcher import AzureDevOpsFetcher


def test_fetcher_initialization():
    fetcher = AzureDevOpsFetcher(organization="test-org", pat="test-pat")
    assert fetcher.organization == "test-org"
    assert fetcher.pat == "test-pat"
    assert fetcher.base_url == "https://dev.azure.com/test-org"


def test_fetcher_headers_with_pat():
    fetcher = AzureDevOpsFetcher(organization="test-org", pat="test-pat")
    headers = fetcher.headers
    assert "Authorization" in headers
    expected = base64.b64encode(b":test-pat").decode()
    assert headers["Authorization"] == f"Basic {expected}"


def test_fetcher_headers_without_pat():
    fetcher = AzureDevOpsFetcher(organization="test-org")
    headers = fetcher.headers
    assert "Authorization" not in headers
    assert headers["Accept"] == "application/json"


def test_fetcher_base_url():
    fetcher = AzureDevOpsFetcher(organization="mycompany", pat="pat123")
    assert fetcher.base_url == "https://dev.azure.com/mycompany"
