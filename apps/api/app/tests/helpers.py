from __future__ import annotations

import datetime as dt

import httpx

from app.core.time import local_today

PASSWORD = "correct horse battery"


class Api:
    """Thin client: adds the API prefix and the bearer token."""

    def __init__(self, client: httpx.AsyncClient) -> None:
        self.http = client
        self.id = ""

    def sign_in(self, token: str, user_id: str) -> None:
        self.http.headers["Authorization"] = f"Bearer {token}"
        self.id = user_id

    async def request(self, method: str, path: str, **kw) -> httpx.Response:
        return await self.http.request(method, f"/api/v1{path}", **kw)

    async def get(self, path: str, **kw) -> httpx.Response:
        return await self.request("GET", path, **kw)

    async def post(self, path: str, **kw) -> httpx.Response:
        return await self.request("POST", path, **kw)

    async def patch(self, path: str, **kw) -> httpx.Response:
        return await self.request("PATCH", path, **kw)

    async def put(self, path: str, **kw) -> httpx.Response:
        return await self.request("PUT", path, **kw)

    async def delete(self, path: str, **kw) -> httpx.Response:
        return await self.request("DELETE", path, **kw)


def trip_day(days: int = 10) -> str:
    return (local_today() + dt.timedelta(days=days)).isoformat()


def order(**changes) -> dict:
    return {"date": trip_day(), "slot": "08:00", "audience": "LOCAL", "adults": 2, "children": 0, **changes}
