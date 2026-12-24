import logging

import pytest

from app.access_log import HideHealthChecks


@pytest.mark.parametrize(
    ("client", "method", "path", "status", "logged"),
    [
        ("127.0.0.1:5000", "GET", "/api/openapi.json", 200, False),
        ("127.0.0.1:5000", "GET", "/api/openapi.json", 500, True),
        ("172.18.0.3:5000", "GET", "/api/openapi.json", 200, True),
        ("127.0.0.1:5000", "POST", "/api/echo", 200, True),
    ],
    ids=["health check", "failed health check", "outside request", "other path"],
)
def test_hides_only_successful_health_checks(
    client: str, method: str, path: str, status: int, logged: bool
) -> None:
    record = logging.LogRecord(
        "uvicorn.access",
        logging.INFO,
        __file__,
        1,
        '%s - "%s %s HTTP/%s" %d',
        (client, method, path, "1.1", status),
        None,
    )

    assert HideHealthChecks().filter(record) is logged
