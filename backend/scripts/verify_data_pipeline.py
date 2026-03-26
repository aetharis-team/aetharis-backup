#!/usr/bin/env python3
"""Data pipeline verification script.

Probes every layer of the Aetharis data pipeline and reports health:
  Level 1 -- External source reachability (Celestrak, SpaceTrack, VizieR)
  Level 2 -- Redis cache state (freshness, entry counts)
  Level 3 -- PostgreSQL data (satellite catalog integrity)
  Level 4 -- API endpoint responses (status, non-empty, schema)

Usage:
    python3 backend/scripts/verify_data_pipeline.py [--api-base URL]

Exit codes:
    0 -- all checks passed (warnings are acceptable)
    1 -- at least one check failed
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

import httpx

# ---------------------------------------------------------------------------
# Ensure the backend package is importable when running from the repo root.
# ---------------------------------------------------------------------------
_repo_root = Path(__file__).resolve().parent.parent.parent
if str(_repo_root) not in sys.path:
    sys.path.insert(0, str(_repo_root))

from backend.core.config import get_settings  # noqa: E402
from backend.shared.data_sources.health import (  # noqa: E402
    CELESTRAK_BASE_URL,
    SPACETRACK_LOGIN_URL,
    VIZIER_TAP_URL,
)

logger = logging.getLogger("verify_pipeline")


# ---------------------------------------------------------------------------
# Result model
# ---------------------------------------------------------------------------


@dataclass
class CheckResult:
    level: int
    name: str
    status: str  # "OK", "WARN", "FAIL"
    detail: str

    def __str__(self) -> str:
        tag = f"[{self.status}]"
        return f"  {tag:6s} {self.name} : {self.detail}"


@dataclass
class Report:
    results: list[CheckResult] = field(default_factory=list)

    def add(self, level: int, name: str, status: str, detail: str) -> None:
        self.results.append(CheckResult(level, name, status, detail))

    @property
    def has_failures(self) -> bool:
        return any(r.status == "FAIL" for r in self.results)

    def print(self) -> None:
        current_level = 0
        headers = {
            1: "Level 1 : External Reachability",
            2: "Level 2 : Redis Cache State",
            3: "Level 3 : PostgreSQL Data",
            4: "Level 4 : API Endpoints",
        }
        for r in self.results:
            if r.level != current_level:
                current_level = r.level
                print(f"\n{headers.get(current_level, f'Level {current_level}')}")
            print(r)

        ok = sum(1 for r in self.results if r.status == "OK")
        warn = sum(1 for r in self.results if r.status == "WARN")
        fail = sum(1 for r in self.results if r.status == "FAIL")
        print(f"\n--- Summary: {ok} OK, {warn} WARN, {fail} FAIL ---")


# ---------------------------------------------------------------------------
# Level 1 -- External source reachability
# ---------------------------------------------------------------------------


async def check_external_sources(report: Report) -> None:
    """Probe each external data source with a lightweight request."""

    async with httpx.AsyncClient(timeout=15.0) as client:
        # Celestrak
        start = time.monotonic()
        try:
            resp = await client.get(f"{CELESTRAK_BASE_URL}?GROUP=stations&FORMAT=json")
            ms = round((time.monotonic() - start) * 1000)
            if resp.status_code >= 500:
                report.add(1, "Celestrak", "FAIL", f"HTTP {resp.status_code} ({ms}ms)")
            elif "NORAD_CAT_ID" not in resp.text:
                report.add(1, "Celestrak", "WARN", f"200 but no satellite data ({ms}ms)")
            else:
                report.add(1, "Celestrak", "OK", f"200 OK ({ms}ms)")
        except Exception as exc:
            ms = round((time.monotonic() - start) * 1000)
            report.add(1, "Celestrak", "FAIL", f"{type(exc).__name__}: {exc} ({ms}ms)")

        # SpaceTrack
        settings = get_settings()
        start = time.monotonic()
        if not settings.spacetrack_user or not settings.spacetrack_password:
            report.add(1, "SpaceTrack", "WARN", "credentials not configured")
        else:
            try:
                resp = await client.post(
                    SPACETRACK_LOGIN_URL,
                    data={
                        "identity": settings.spacetrack_user,
                        "password": settings.spacetrack_password,
                    },
                )
                ms = round((time.monotonic() - start) * 1000)
                if resp.status_code == 200:
                    report.add(1, "SpaceTrack", "OK", f"login OK ({ms}ms)")
                else:
                    report.add(1, "SpaceTrack", "FAIL", f"HTTP {resp.status_code} ({ms}ms)")
            except Exception as exc:
                ms = round((time.monotonic() - start) * 1000)
                report.add(1, "SpaceTrack", "FAIL", f"{type(exc).__name__}: {exc} ({ms}ms)")

        # VizieR TAP
        start = time.monotonic()
        try:
            resp = await client.get(
                VIZIER_TAP_URL,
                params={
                    "REQUEST": "doQuery",
                    "LANG": "ADQL",
                    "QUERY": "SELECT TOP 1 * FROM TAP_SCHEMA.tables",
                },
                timeout=25.0,
            )
            ms = round((time.monotonic() - start) * 1000)
            if resp.status_code == 200:
                report.add(1, "VizieR TAP", "OK", f"200 OK ({ms}ms)")
            else:
                report.add(1, "VizieR TAP", "FAIL", f"HTTP {resp.status_code} ({ms}ms)")
        except httpx.TimeoutException:
            ms = round((time.monotonic() - start) * 1000)
            report.add(1, "VizieR TAP", "WARN", f"timeout (>{ms}ms)")
        except Exception as exc:
            ms = round((time.monotonic() - start) * 1000)
            report.add(1, "VizieR TAP", "FAIL", f"{type(exc).__name__}: {exc} ({ms}ms)")


# ---------------------------------------------------------------------------
# Level 2 -- Redis cache state
# ---------------------------------------------------------------------------


async def check_redis_cache(report: Report) -> None:
    """Inspect Redis cache entries for freshness and schema validity."""
    import redis.asyncio as aioredis

    settings = get_settings()
    try:
        r = aioredis.from_url(settings.redis_url, decode_responses=True)
        await r.ping()
    except Exception as exc:
        report.add(2, "Redis connection", "FAIL", f"{type(exc).__name__}: {exc}")
        return

    try:
        # Celestrak categories
        celestrak_categories = [
            "stations",
            "active",
            "starlink",
            "oneweb",
            "visual",
            "weather",
            "noaa",
            "gps-ops",
            "galileo",
            "debris",
        ]
        for cat in celestrak_categories:
            key = f"aetharis:celestrak:{cat}"
            raw = await r.get(key)
            if raw is None:
                report.add(2, f"celestrak:{cat}", "WARN", "not cached")
                continue
            try:
                payload = json.loads(raw)
                expires_at = payload.get("_expires_at", 0)
                value = payload.get("_value", [])
                count = len(value) if isinstance(value, list) else "?"
                age_s = time.time() - (expires_at - 21600)  # TTL is 6h = 21600
                age_h = age_s / 3600
                is_stale = time.time() > expires_at
                status = "WARN" if is_stale else "OK"
                detail = f"{count} entries, age {age_h:.1f}h"
                if is_stale:
                    detail += " (STALE)"
                report.add(2, f"celestrak:{cat}", status, detail)
            except (json.JSONDecodeError, KeyError) as exc:
                report.add(2, f"celestrak:{cat}", "FAIL", f"bad envelope: {exc}")

        # SpaceTrack comprehensive catalog
        key = "aetharis:spacetrack:comprehensive_catalog"
        raw = await r.get(key)
        if raw is None:
            report.add(2, "spacetrack:catalog", "WARN", "not cached")
        else:
            try:
                payload = json.loads(raw)
                expires_at = payload.get("_expires_at", 0)
                value = payload.get("_value", [])
                count = len(value) if isinstance(value, list) else "?"
                age_s = time.time() - (expires_at - 21600)
                age_h = age_s / 3600
                is_stale = time.time() > expires_at
                status = "WARN" if is_stale else "OK"
                detail = f"{count} entries, age {age_h:.1f}h"
                if is_stale:
                    detail += " (STALE)"
                report.add(2, "spacetrack:catalog", status, detail)
            except (json.JSONDecodeError, KeyError) as exc:
                report.add(2, "spacetrack:catalog", "FAIL", f"bad envelope: {exc}")

        # VizieR cached queries (scan for any)
        vizier_keys: list[str] = []
        async for k in r.scan_iter(match="aetharis:vizier:*"):
            vizier_keys.append(k)
        if not vizier_keys:
            report.add(2, "vizier:*", "WARN", "no cached queries")
        else:
            report.add(2, "vizier:*", "OK", f"{len(vizier_keys)} cached queries")

        # Health cache
        for source in ("celestrak", "spacetrack", "vizier"):
            key = f"aetharis:health:{source}"
            raw = await r.get(key)
            if raw is None:
                report.add(2, f"health:{source}", "WARN", "no health cache")
            else:
                try:
                    payload = json.loads(raw)
                    value = payload.get("_value", {})
                    healthy = value.get("healthy", "?")
                    latency = value.get("latency_ms", "?")
                    status = "OK" if healthy else "WARN"
                    report.add(
                        2, f"health:{source}", status, f"healthy={healthy}, latency={latency}ms"
                    )
                except (json.JSONDecodeError, KeyError) as exc:
                    report.add(2, f"health:{source}", "FAIL", f"bad envelope: {exc}")

    finally:
        await r.close()


# ---------------------------------------------------------------------------
# Level 3 -- PostgreSQL data
# ---------------------------------------------------------------------------


async def check_postgresql(report: Report) -> None:
    """Check satellite catalog integrity in PostgreSQL."""
    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

    settings = get_settings()
    engine = create_async_engine(settings.database_url, echo=False)

    try:
        async with AsyncSession(engine) as session:
            # Total count
            result = await session.execute(text("SELECT COUNT(*) FROM shared_satellite_catalog"))
            total = result.scalar_one()
            if total == 0:
                report.add(3, "satellite_catalog", "FAIL", "table is empty")
                return
            report.add(3, "satellite_catalog", "OK", f"{total} rows")

            # By source
            result = await session.execute(
                text(
                    "SELECT source, COUNT(*) FROM shared_satellite_catalog "
                    "GROUP BY source ORDER BY source"
                )
            )
            sources = {row[0]: row[1] for row in result.all()}
            detail = ", ".join(f"{s}={c}" for s, c in sources.items())
            report.add(3, "sources", "OK", detail)

            # Epoch freshness
            result = await session.execute(
                text(
                    "SELECT "
                    "  MIN(epoch) AS oldest, "
                    "  MAX(epoch) AS newest, "
                    "  NOW() - MAX(epoch) AS staleness "
                    "FROM shared_satellite_catalog "
                    "WHERE epoch IS NOT NULL"
                )
            )
            row = result.one()
            if row[2] is not None:
                staleness_h = row[2].total_seconds() / 3600
                status = "WARN" if staleness_h > 12 else "OK"
                report.add(3, "epoch freshness", status, f"newest {staleness_h:.1f}h ago")
            else:
                report.add(3, "epoch freshness", "WARN", "no epochs found")

            # Null epochs
            result = await session.execute(
                text("SELECT COUNT(*) FROM shared_satellite_catalog WHERE epoch IS NULL")
            )
            null_epochs = result.scalar_one()
            if null_epochs > 0:
                pct = round(null_epochs / total * 100, 1)
                status = "WARN" if pct > 5 else "OK"
                report.add(3, "null epochs", status, f"{null_epochs} ({pct}%)")

            # Null omm_fields
            result = await session.execute(
                text(
                    "SELECT COUNT(*) FROM shared_satellite_catalog "
                    "WHERE omm_fields IS NULL OR omm_fields = '{}'"
                )
            )
            empty_omm = result.scalar_one()
            if empty_omm > 0:
                report.add(3, "empty omm_fields", "WARN", f"{empty_omm} rows with empty OMM")

    except Exception as exc:
        report.add(3, "PostgreSQL", "FAIL", f"{type(exc).__name__}: {exc}")
    finally:
        await engine.dispose()


# ---------------------------------------------------------------------------
# Level 4 -- API endpoint responses
# ---------------------------------------------------------------------------


async def check_api_endpoints(report: Report, base_url: str) -> None:
    """Probe key API endpoints for status and non-empty responses."""

    endpoints = [
        # (method, path, body_or_params, expected_key, description)
        ("GET", "/modules/launch-risk/tle/categories", None, "categories", "TLE categories"),
        (
            "GET",
            "/modules/launch-risk/data-sources/status",
            None,
            "celestrak",
            "data sources status",
        ),
        ("GET", "/modules/cosmic-queries/catalogs", None, "catalogs", "VizieR catalogs"),
        ("GET", "/modules/launch-risk/sites", None, None, "launch sites"),
        ("GET", "/modules/launch-risk/orbits", None, None, "orbit regimes"),
    ]

    # Try to get a token for authenticated endpoints
    token = await _try_get_token(base_url)

    async with httpx.AsyncClient(
        base_url=base_url,
        timeout=30.0,
        headers={"Authorization": f"Bearer {token}"} if token else {},
    ) as client:
        for method, path, body, expected_key, desc in endpoints:
            start = time.monotonic()
            try:
                if method == "GET":
                    resp = await client.get(path)
                else:
                    resp = await client.post(path, json=body or {})
                ms = round((time.monotonic() - start) * 1000)

                if resp.status_code == 401:
                    report.add(4, desc, "WARN", f"401 Unauthorized ({ms}ms) -- need auth")
                    continue
                if resp.status_code == 403:
                    report.add(4, desc, "WARN", f"403 Forbidden ({ms}ms) -- need premium")
                    continue
                if resp.status_code >= 500:
                    report.add(4, desc, "FAIL", f"HTTP {resp.status_code} ({ms}ms)")
                    continue
                if resp.status_code >= 400:
                    report.add(4, desc, "WARN", f"HTTP {resp.status_code} ({ms}ms)")
                    continue

                # Validate response has expected structure
                try:
                    data = resp.json()
                    if expected_key and expected_key not in data:
                        report.add(
                            4, desc, "WARN", f"200 but missing key '{expected_key}' ({ms}ms)"
                        )
                    else:
                        # Check non-empty
                        if expected_key:
                            val = data[expected_key]
                            if isinstance(val, (list, dict)) and len(val) == 0:
                                report.add(
                                    4, desc, "WARN", f"200 but '{expected_key}' is empty ({ms}ms)"
                                )
                            else:
                                report.add(4, desc, "OK", f"200 OK ({ms}ms)")
                        else:
                            report.add(4, desc, "OK", f"200 OK ({ms}ms)")
                except ValueError:
                    report.add(4, desc, "WARN", f"200 but response is not JSON ({ms}ms)")

            except Exception as exc:
                ms = round((time.monotonic() - start) * 1000)
                report.add(4, desc, "FAIL", f"{type(exc).__name__}: {exc} ({ms}ms)")


async def _try_get_token(base_url: str) -> str | None:
    """Attempt to login with default dev credentials. Returns token or None."""
    try:
        async with httpx.AsyncClient(base_url=base_url, timeout=10.0) as client:
            resp = await client.post(
                "/auth/login",
                json={"email": "admin@aetharis.dev", "password": "admin"},
            )
            if resp.status_code == 200:
                data = resp.json()
                token: str | None = data.get("access_token")
                return token
    except Exception:
        pass
    return None


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


async def main(api_base: str) -> int:
    report = Report()

    print("Aetharis Data Pipeline Verification")
    print("=" * 40)

    await check_external_sources(report)
    await check_redis_cache(report)
    await check_postgresql(report)
    await check_api_endpoints(report, api_base)

    report.print()
    return 1 if report.has_failures else 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Verify Aetharis data pipeline health")
    parser.add_argument(
        "--api-base",
        default="http://localhost:8000/api/v1",
        help="Base URL for API endpoint checks (default: http://localhost:8000/api/v1)",
    )
    args = parser.parse_args()

    logging.basicConfig(level=logging.WARNING)
    exit_code = asyncio.run(main(args.api_base))
    sys.exit(exit_code)
