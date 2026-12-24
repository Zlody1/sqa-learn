import logging


class HideHealthChecks(logging.Filter):
    """Drop successful container health checks from Uvicorn's access log.

    The health check in compose.yaml runs inside the container, so it comes from loopback.
    Failed checks and requests for the same path from elsewhere are still logged.
    """

    def filter(self, record: logging.LogRecord) -> bool:
        match record.args:
            case (str(client), "GET", "/api/openapi.json", _, 200):
                return not client.startswith("127.0.0.1:")
        return True


def hide_health_checks() -> None:
    logging.getLogger("uvicorn.access").addFilter(HideHealthChecks())
