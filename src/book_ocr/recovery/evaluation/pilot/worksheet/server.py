"""Loopback-only HTTP interface for the page worksheet. No external assets or services."""

import logging
from http import HTTPStatus
from http.server import HTTPServer
from importlib.resources import files
from urllib.parse import parse_qs, urlsplit

from book_ocr.contracts.blocks import BLOCK_KINDS
from book_ocr.recovery.evaluation.pilot.session import (
    AGENT_VERSION,
    Review,
    SaveRequest,
    StaleRevision,
)
from book_ocr.support.worksheet_http import LOOPBACK, LocalWorksheetHandler, serve_locally

_ASSETS = {
    "/": ("worksheet.html", "text/html; charset=utf-8"),
    "/worksheet.css": ("worksheet.css", "text/css; charset=utf-8"),
    "/worksheet.js": ("worksheet.js", "text/javascript; charset=utf-8"),
    "/flow.js": ("flow.js", "text/javascript; charset=utf-8"),
}
_BODY_LIMIT = 8 * 1024 * 1024


class _ReviewServer(HTTPServer):
    def __init__(self, review: Review, port: int) -> None:
        self.review = review
        super().__init__((LOOPBACK, port), WorksheetHandler)


class WorksheetHandler(LocalWorksheetHandler):
    server: _ReviewServer

    def do_GET(self) -> None:
        if not self._local_request():
            return
        try:
            self._get()
        except (FileNotFoundError, KeyError):
            self._json(HTTPStatus.NOT_FOUND, {"error": "Page or revision not found."})
        except ValueError as exc:
            self._json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})

    def do_POST(self) -> None:
        if not self._local_request():
            return
        try:
            self._save()
        except StaleRevision as exc:
            self._json(HTTPStatus.CONFLICT, {"error": str(exc)})
        except (FileNotFoundError, KeyError):
            self._json(HTTPStatus.NOT_FOUND, {"error": "Page or revision not found."})
        except ValueError as exc:
            self._json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})

    def _get(self) -> None:
        url = urlsplit(self.path)
        if url.path in _ASSETS:
            name, media = _ASSETS[url.path]
            self._reply(HTTPStatus.OK, media, files(__package__).joinpath(name).read_bytes())
        elif url.path == "/api/pages":
            self._json(HTTPStatus.OK, {"pages": self.server.review.status(), "kinds": BLOCK_KINDS})
        elif url.path.startswith("/api/page/"):
            page = url.path.removeprefix("/api/page/")
            version = parse_qs(url.query).get("version", [])
            if version:
                chosen = version[0] if version[0] == AGENT_VERSION else int(version[0])
                self._json(HTTPStatus.OK, self.server.review.earlier_page(page, chosen))
            else:
                self._json(HTTPStatus.OK, self.server.review.worksheet(page))
        elif url.path.startswith("/scan/"):
            page = url.path.removeprefix("/scan/")
            self._reply(HTTPStatus.OK, "image/png", self.server.review.scan(page).read_bytes())
        else:
            self._json(HTTPStatus.NOT_FOUND, {"error": "Unknown worksheet URL."})

    def _save(self) -> None:
        if not self.path.startswith("/api/page/"):
            raise ValueError("unknown worksheet write URL")
        if self.headers.get_content_type() != "application/json":
            raise ValueError("page revisions must be JSON")
        length = int(self.headers.get("Content-Length", "0"))
        if not 0 < length <= _BODY_LIMIT:
            raise ValueError("page revision exceeds the request size limit or is empty")
        page = self.path.removeprefix("/api/page/")
        request = SaveRequest.model_validate_json(self.rfile.read(length))
        self._json(HTTPStatus.OK, {"version": self.server.review.save(page, request)})


def serve(review: Review, port: int) -> None:
    """Serve one review locally until interrupted."""
    serve_locally(_ReviewServer(review, port), logging.getLogger(__name__))
