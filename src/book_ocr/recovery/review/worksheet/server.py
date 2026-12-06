"""Serve one queue worksheet over loopback HTTP."""

import logging
from collections.abc import Callable
from http import HTTPStatus
from http.server import ThreadingHTTPServer
from importlib.resources import files
from urllib.parse import parse_qs, urlsplit

from book_ocr.recovery.review.freshness import StaleQueue
from book_ocr.recovery.review.worksheet.session import DecisionRequest, QueueWorksheet
from book_ocr.support.worksheet_http import LOOPBACK, LocalWorksheetHandler, serve_locally

_ASSETS = {
    "/": ("worksheet.html", "text/html; charset=utf-8"),
    "/worksheet.css": ("worksheet.css", "text/css; charset=utf-8"),
    "/worksheet.js": ("worksheet.js", "text/javascript; charset=utf-8"),
}
_BODY_LIMIT = 1024 * 1024


class QueueServer(ThreadingHTTPServer):
    def __init__(self, worksheet: QueueWorksheet, port: int) -> None:
        self.worksheet = worksheet
        super().__init__((LOOPBACK, port), QueueHandler)


class QueueHandler(LocalWorksheetHandler):
    server: QueueServer

    def do_GET(self) -> None:
        self._handle(self._get)

    def do_POST(self) -> None:
        self._handle(self._save)

    def _handle(self, handler: Callable[[], None]) -> None:
        if not self._local_request():
            return
        try:
            handler()
        except StaleQueue as exc:
            self._json(HTTPStatus.CONFLICT, {"error": str(exc)})
        except (FileNotFoundError, KeyError):
            self._json(HTTPStatus.NOT_FOUND, {"error": "Worksheet item unavailable."})
        except ValueError as exc:
            self._json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        except OSError:
            self._json(
                HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "Could not read or save review."}
            )

    def _get(self) -> None:
        url = urlsplit(self.path)
        path = url.path
        worksheet = self.server.worksheet
        if path in _ASSETS:
            name, media = _ASSETS[path]
            self._reply(HTTPStatus.OK, media, files(__package__).joinpath(name).read_bytes())
        elif path == "/api/queue":
            values = parse_qs(url.query).get("position", [])
            self._json(HTTPStatus.OK, worksheet.state(int(values[0]) if values else None))
        elif path.startswith("/crop/"):
            position = int(path.removeprefix("/crop/"))
            self._reply(HTTPStatus.OK, "image/png", worksheet.crop(position))
        elif path.startswith("/page/") and path.endswith(".pdf"):
            position = int(path.removeprefix("/page/").removesuffix(".pdf"))
            values = parse_qs(url.query).get("evidence", [])
            evidence = int(values[0]) if values else None
            self._reply(
                HTTPStatus.OK, "application/pdf", worksheet.scanned_page(position, evidence)
            )
        else:
            raise KeyError(path)

    def _save(self) -> None:
        if self.path != "/api/decision":
            raise KeyError(self.path)
        if self.headers.get_content_type() != "application/json":
            raise ValueError("Decisions must be JSON.")
        length = int(self.headers.get("Content-Length", "0"))
        if not 0 < length <= _BODY_LIMIT:
            raise ValueError("Decision exceeds the request size limit or is empty.")
        request = DecisionRequest.model_validate_json(self.rfile.read(length))
        self._json(HTTPStatus.OK, self.server.worksheet.save(request))


def serve(worksheet: QueueWorksheet, port: int) -> None:
    """Serve the queue until interrupted, using only the IPv4 loopback."""
    serve_locally(QueueServer(worksheet, port), logging.getLogger(__name__))
