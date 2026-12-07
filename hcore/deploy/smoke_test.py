#!/usr/bin/env python3
"""Post-deploy smoke test for H-CORE. No secrets are required.

  hcore/deploy/smoke_test.sh https://hcore-api.onrender.com https://hcore.vercel.app

Optional authenticated tenant check (all three, or none):

  SMOKE_ACCESS_TOKEN  bearer access token
  SMOKE_TENANT_A      tenant UUID this token may open
  SMOKE_TENANT_B      tenant UUID this token must not open
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from urllib.parse import urlparse

TIMEOUT = 30


def _base(value: str, label: str) -> str:
    raw = value.strip().rstrip("/")
    parsed = urlparse(raw)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise SystemExit(f"{label} must be an http(s) URL.")
    if parsed.username or parsed.password:
        raise SystemExit(f"{label} must not contain credentials.")
    return raw


def _fetch(url: str, method: str = "GET", body: dict | None = None, headers: dict | None = None):
    data = None
    hdrs = dict(headers or {})
    if body is not None:
        data = json.dumps(body).encode()
        hdrs.setdefault("Content-Type", "application/json")
    request = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()


def _json(raw: bytes):
    try:
        return json.loads(raw.decode())
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None


def _error_code(raw: bytes) -> str | None:
    payload = _json(raw)
    if not isinstance(payload, dict):
        return None
    error = payload.get("error")
    if not isinstance(error, dict):
        return None
    code = error.get("code")
    return code if isinstance(code, str) else None


def main(argv: list[str]) -> int:
    api = argv[1] if len(argv) > 1 else os.environ.get("API_URL", "")
    frontend = argv[2] if len(argv) > 2 else os.environ.get("FRONTEND_URL", "")
    if not api or not frontend:
        raise SystemExit("Usage: smoke_test.sh API_URL FRONTEND_URL")
    api = _base(api, "API_URL")
    frontend = _base(frontend, "FRONTEND_URL")
    failures: list[str] = []

    def check(name: str, ok: bool, detail: str) -> None:
        print(f"{'PASS' if ok else 'FAIL'}  {name}  {detail}")
        if not ok:
            failures.append(name)

    status, raw = _fetch(f"{api}/api/v1/health/")
    payload = _json(raw)
    check(
        "health",
        status == 200 and isinstance(payload, dict) and payload.get("status") == "ok" and payload.get("service") == "H-CORE API",
        f"HTTP {status}",
    )

    for locale in ("ar", "en"):
        status, raw = _fetch(f"{frontend}/{locale}/login")
        text = raw.decode("utf-8", errors="replace")
        check(f"login page /{locale}/login", status == 200 and "H-CORE" in text, f"HTTP {status}")

    status, raw = _fetch(f"{api}/api/v1/me/")
    # DRF turns a missing challenge header into 403. Either status is a rejection.
    check(
        "anonymous /me rejected",
        status in {401, 403} and _error_code(raw) in {"AUTH_REQUIRED", "PERMISSION_DENIED"} and b'"results"' not in raw,
        f"HTTP {status} code={_error_code(raw)}",
    )

    status, raw = _fetch(f"{api}/api/v1/platform/tenants/")
    check(
        "anonymous platform list rejected",
        status == 401 and b'"results"' not in raw,
        f"HTTP {status}",
    )

    tenant_bodies = []
    for tenant in ("00000000-0000-0000-0000-000000000001", "00000000-0000-0000-0000-000000000002"):
        status, raw = _fetch(
            f"{api}/api/v1/core/members/",
            headers={"X-Tenant-ID": tenant, "Accept-Language": "en"},
        )
        tenant_bodies.append((status, _error_code(raw), raw))
    same = tenant_bodies[0][0] == tenant_bodies[1][0] == 401 and tenant_bodies[0][1] == tenant_bodies[1][1]
    leaked = any(b'"results"' in body or b"00000000-0000-0000-0000-000000000001" in body for _, _, body in tenant_bodies)
    check("tenant header without a token leaks nothing", same and not leaked, f"HTTP {tenant_bodies[0][0]}/{tenant_bodies[1][0]}")

    status, raw = _fetch(
        f"{api}/api/v1/manage/projects/",
        headers={
            "Authorization": "Bearer not-a-real-token",
            "X-Tenant-ID": "00000000-0000-0000-0000-000000000001",
            "Accept-Language": "en",
        },
    )
    check("forged token rejected", status == 401 and _error_code(raw) == "AUTH_INVALID", f"HTTP {status} code={_error_code(raw)}")

    status, raw = _fetch(
        f"{api}/api/v1/auth/login/",
        method="POST",
        body={"email": "nobody@example.com", "password": "not-a-real-password-1"},
        headers={"Accept-Language": "en"},
    )
    login_body = _json(raw) or {}
    check(
        "bad login rejected",
        status == 401 and _error_code(raw) == "AUTH_INVALID" and "access" not in login_body and "refresh" not in login_body,
        f"HTTP {status}",
    )

    token = os.environ.get("SMOKE_ACCESS_TOKEN", "")
    tenant_a = os.environ.get("SMOKE_TENANT_A", "")
    tenant_b = os.environ.get("SMOKE_TENANT_B", "")
    provided = [bool(token), bool(tenant_a), bool(tenant_b)]
    if any(provided) and not all(provided):
        check("authenticated tenant isolation", False, "set SMOKE_ACCESS_TOKEN, SMOKE_TENANT_A, and SMOKE_TENANT_B together")
    elif all(provided):
        headers_a = {"Authorization": f"Bearer {token}", "X-Tenant-ID": tenant_a, "Accept-Language": "en"}
        headers_b = {"Authorization": f"Bearer {token}", "X-Tenant-ID": tenant_b, "Accept-Language": "en"}
        status_a, raw_a = _fetch(f"{api}/api/v1/core/organization/", headers=headers_a)
        status_b, raw_b = _fetch(f"{api}/api/v1/core/organization/", headers=headers_b)
        status_projects, raw_projects = _fetch(f"{api}/api/v1/manage/projects/", headers=headers_b)
        isolated = (
            status_a == 200
            and status_b == 403
            and status_projects in {403, 404}
            and tenant_a.encode() not in raw_b
            and tenant_a.encode() not in raw_projects
        )
        check(
            "authenticated tenant isolation",
            isolated,
            f"organization {status_a}/{status_b} projects {status_projects}",
        )
    else:
        print("SKIP  authenticated tenant isolation  (set SMOKE_ACCESS_TOKEN, SMOKE_TENANT_A, SMOKE_TENANT_B)")

    if failures:
        print(f"{len(failures)} failed: {', '.join(failures)}")
        return 1
    print("smoke test passed")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main(sys.argv))
    except urllib.error.URLError as exc:
        print(f"FAIL  network  {exc.reason}")
        raise SystemExit(1) from exc
