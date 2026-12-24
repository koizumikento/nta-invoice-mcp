"""Verify MCP results with offline upstream fixtures, including empty and error cases."""

import json

import httpx
import pytest
import respx
from mcp import Client
from mcp.types import TextContent

from nta_invoice_mcp import create_server
from nta_invoice_mcp.client import HISTORY_URL


@pytest.mark.asyncio
@respx.mock
async def test_history_tool_payload_and_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NTA_INVOICE_APP_ID", "fixture-app-id")
    number = "T0000000000000"
    route = respx.get(HISTORY_URL).mock(
        side_effect=[
            httpx.Response(
                200,
                json={
                    "count": "1",
                    "lastUpdateDate": "2025-04-02",
                    "announcement": [
                        {
                            "registratedNumber": number,
                            "name": "fixture-company",
                            "registrationDate": "2024-10-01",
                        }
                    ],
                },
            ),
            httpx.Response(200, json={"count": "0", "lastUpdateDate": "2025-04-02"}),
            httpx.Response(503, text="fixture-app-id"),
        ]
    )
    async with Client(create_server()) as client:
        async def request():
            return await client.call_tool(
                "get_invoice_registration_history", {"registration_number": number}
            )

        found = await request()
        missing = await request()
        failed = await request()

    assert route.call_count == 3
    for result in (found, missing):
        assert not result.is_error
        assert isinstance(result.content[0], TextContent)
        payload = json.loads(result.content[0].text)
        assert payload == result.structured_content
        assert payload["registration_number"] == number
    assert found.structured_content is not None
    assert found.structured_content["items"][0]["name"] == "fixture-company"
    assert missing.structured_content is not None
    assert missing.structured_content["items"] == []
    assert failed.is_error
    assert isinstance(failed.content[0], TextContent)
    assert "HTTP 503" in failed.content[0].text
    assert "fixture-app-id" not in failed.content[0].text
