import os
from typing import Any

import httpx

ROOT_URL = "https://api.surplusintelligence.ai"
API_KEY = "inf_d16c2d2f729940838999e649b6f04318"

HEADERS = {
    "Authorization": f"Bearer {API_KEY}",
    "Accept": "application/json",
}

SCHEMA_PATHS = ["/openapi.json", "/v1/openapi.json", "/docs/openapi.json"]
CANDIDATE_ROUTES = [
    "/spend/logs",
    "/v1/spend/logs",
    "/key/info",
    "/user/info",
    "/v1/auth/key",
    "/v1/organization/usage/completions",
    "/api/log/",
    "/api/usage/token",
]


def discover_usage_routes() -> None:
    with httpx.Client(base_url=ROOT_URL, headers=HEADERS, timeout=10.0) as client:
        for schema_path in SCHEMA_PATHS:
            resp = client.get(schema_path)
            if resp.status_code == 200 and "paths" in resp.text:
                spec: dict[str, Any] = resp.json()
                matches = {
                    route: list(methods.keys())
                    for route, methods in spec.get("paths", {}).items()
                    if any(k in route.lower() for k in ("usage", "spend", "billing", "key", "budget", "quota", "log"))
                }
                print(f"OpenAPI schema found at {schema_path}:")
                for route, methods in sorted(matches.items()):
                    print(f"  {','.join(m.upper() for m in methods)} {route}")
                return

        for route in CANDIDATE_ROUTES:
            resp = client.get(route)
            print(f"GET {route} -> HTTP {resp.status_code}")


if __name__ == "__main__":
    discover_usage_routes()
