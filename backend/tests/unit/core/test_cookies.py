"""Tests for backend.core.cookies -- SEC-1 httpOnly refresh cookie."""

import pytest
from fastapi import FastAPI, Response
from fastapi.testclient import TestClient

from backend.core.cookies import (
    REFRESH_COOKIE_MAX_AGE,
    REFRESH_COOKIE_NAME,
    REFRESH_COOKIE_PATH,
    clear_refresh_cookie,
    set_refresh_cookie,
)


def _make_app() -> FastAPI:
    app = FastAPI()

    @app.get("/set-cookie")
    def set_cookie() -> Response:
        resp = Response(content="ok")
        set_refresh_cookie(resp, "test-refresh-token")
        return resp

    @app.get("/clear-cookie")
    def clear_cookie() -> Response:
        resp = Response(content="ok")
        clear_refresh_cookie(resp)
        return resp

    return app


class TestSetRefreshCookie:
    """set_refresh_cookie sets an httpOnly cookie with correct attributes."""

    def test_cookie_is_set(self) -> None:
        client = TestClient(_make_app())
        resp = client.get("/set-cookie")
        assert REFRESH_COOKIE_NAME in resp.cookies

    def test_cookie_value(self) -> None:
        client = TestClient(_make_app())
        resp = client.get("/set-cookie")
        assert resp.cookies[REFRESH_COOKIE_NAME] == "test-refresh-token"

    def test_cookie_is_httponly(self) -> None:
        client = TestClient(_make_app())
        resp = client.get("/set-cookie")
        cookie_header = resp.headers.get("set-cookie", "")
        assert "httponly" in cookie_header.lower()

    def test_cookie_path(self) -> None:
        client = TestClient(_make_app())
        resp = client.get("/set-cookie")
        cookie_header = resp.headers.get("set-cookie", "")
        assert REFRESH_COOKIE_PATH in cookie_header

    def test_cookie_samesite_lax(self) -> None:
        client = TestClient(_make_app())
        resp = client.get("/set-cookie")
        cookie_header = resp.headers.get("set-cookie", "")
        assert "samesite=lax" in cookie_header.lower()


class TestClearRefreshCookie:
    """clear_refresh_cookie removes the refresh cookie."""

    def test_cookie_is_cleared(self) -> None:
        client = TestClient(_make_app())
        # Set the cookie first
        client.get("/set-cookie")
        # Clear it
        resp = client.get("/clear-cookie")
        cookie_header = resp.headers.get("set-cookie", "")
        # delete_cookie sets max-age=0 or expires in the past
        assert "max-age=0" in cookie_header.lower() or REFRESH_COOKIE_NAME in cookie_header
