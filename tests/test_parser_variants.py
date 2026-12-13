"""Parser tests for markup variants and redirects."""

from __future__ import annotations

import base64
from typing import Any
from unittest.mock import MagicMock

from custom_components.cookit_recipes.api import (
    async_fetch_recipe,
    build_app_link,
    parse_share_page,
    parse_share_url,
)

from tests.helpers import SHARE_URL, SOURCE_ID, make_share_html


def _qr_link() -> str:
    return build_app_link(SOURCE_ID)


async def test_reversed_meta_attribute_order() -> None:
    html = make_share_html(include_og_url=False) + (
        f'<meta content="{_qr_link()}" property="og:url">'
    )
    assert parse_share_page(html, SHARE_URL).source_id == SOURCE_ID


async def test_single_quoted_uppercase_meta() -> None:
    html = make_share_html(include_og_url=False) + (
        f"<meta CONTENT='{_qr_link()}' PROPERTY='OG:URL'>"
    )
    assert parse_share_page(html, SHARE_URL).source_id == SOURCE_ID


async def test_base64_with_whitespace() -> None:
    link = _qr_link()
    query = link.split("?", 1)[1]
    spaced = "\n".join(query[i : i + 16] for i in range(0, len(query), 16))
    html = make_share_html(include_og_url=False) + (
        f'<meta property="og:url" content="https://qr.home-connect.com/?{spaced}">'
    )
    assert parse_share_page(html, SHARE_URL).source_id == SOURCE_ID


async def test_trailing_slash_url() -> None:
    url, code = parse_share_url(SHARE_URL + "/")
    assert code == "ua1438f4"
    assert url == SHARE_URL


async def test_missing_locale() -> None:
    html = make_share_html(include_locale=False)
    record = parse_share_page(html, SHARE_URL)
    assert record.language is None


async def test_redirect_on_same_host(hass) -> None:
    class Content:
        async def iter_chunked(self, size: int):
            yield make_share_html().encode()

    class Response:
        status = 200
        url = SHARE_URL
        content = Content()

    class Request:
        async def __aenter__(self) -> Response:
            return Response()

        async def __aexit__(self, *args: Any) -> bool:
            return False

    session = MagicMock()
    session.get.return_value = Request()
    record = await async_fetch_recipe(session, SHARE_URL)
    assert record.source_id == SOURCE_ID


async def test_base64_padding_is_added() -> None:
    payload = b"homeconnect://openRecipe?sourceId=" + SOURCE_ID.encode() + b"&shared"
    unpadded = base64.b64encode(payload).decode().rstrip("=")
    html = make_share_html(include_og_url=False) + (
        f'<meta property="og:url" content="https://qr.home-connect.com/?{unpadded}">'
    )
    assert parse_share_page(html, SHARE_URL).source_id == SOURCE_ID
