"""Cursor pagination, 50 rows maximum."""

from __future__ import annotations

import base64
import json
from datetime import datetime

from django.db.models import Q
from django.utils.dateparse import parse_datetime


def _encode(created_at: datetime, pk) -> str:
    raw = json.dumps({"t": created_at.isoformat(), "id": str(pk)}).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _decode(cursor: str):
    padded = cursor + "=" * (-len(cursor) % 4)
    data = json.loads(base64.urlsafe_b64decode(padded.encode()).decode())
    moment = parse_datetime(data["t"])
    if moment is None:
        raise ValueError("bad cursor time")
    return moment, data["id"]


def cursor_page(queryset, request, order_fields=("-created_at", "-pk")):
    try:
        limit = int(request.query_params.get("limit", 50))
    except (TypeError, ValueError):
        limit = 50
    limit = max(1, min(limit, 50))
    queryset = queryset.order_by(*order_fields)
    cursor = request.query_params.get("cursor")
    if cursor:
        moment, pk = _decode(cursor)
        queryset = queryset.filter(Q(created_at__lt=moment) | Q(created_at=moment, pk__lt=pk))
    rows = list(queryset[: limit + 1])
    next_cursor = None
    if len(rows) > limit:
        rows = rows[:limit]
        last = rows[-1]
        next_cursor = _encode(last.created_at, last.pk)
    return rows, next_cursor
