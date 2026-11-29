"""HTTP response and loopback request handling shared by local worksheets."""

import json
import logging
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, HTTPServer

LOOPBACK = "127.0.0.1"


class LocalWorksheetHandler(BaseHTTPRequestHandler):
    server: HTTPServer

    def _local_request(self) -> bool:
        host = f"{LOOPBACK}:{self.server.server_port}"
        if self.headers.get("Host") == host and self.headers.get("Origin") in (
            None,
            f"http://{host}",
        ):
            return True
        self._json(HTTPStatus.FORBIDDEN, {"error": "Open the printed loopback URL."})
        return False

    def _reply(self, status: HTTPStatus, media: str, content: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", media)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; style-src 'self'; frame-ancestors 'none'; base-uri 'none'",
        )
        self.end_headers()
        self.wfile.write(content)

    def _json(self, status: HTTPStatus, content: object) -> None:
        self._reply(status, "application/json", json.dumps(content).encode("utf-8"))


def serve_locally(server: HTTPServer, logger: logging.Logger) -> None:
    with server:
        logger.warning(
            "Open http://%s:%d in a browser. Press Ctrl+C here to stop.",
            LOOPBACK,
            server.server_port,
        )
        server.serve_forever()
