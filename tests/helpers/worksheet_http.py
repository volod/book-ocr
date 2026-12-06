"""Exercise a worksheet handler without opening a network socket."""

import json
from http.server import BaseHTTPRequestHandler
from io import BytesIO
from types import SimpleNamespace


class _Connection:
    def __init__(self, request: bytes) -> None:
        self.request = BytesIO(request)
        self.response = bytearray()

    def makefile(self, _mode, _buffer_size):
        return self.request

    def sendall(self, response: bytes) -> None:
        self.response.extend(response)


def worksheet_request(
    handler: type[BaseHTTPRequestHandler],
    session: dict[str, object],
    method: str,
    path: str,
    body: object = None,
    **headers: str,
) -> tuple[int, bytes, bytes]:
    message = f"{method} {path} HTTP/1.1\r\n"
    raw = json.dumps(body).encode() if body is not None else b""
    header = {
        "Host": "127.0.0.1:8765",
        "Connection": "close",
        "Content-Type": "application/json",
        "Content-Length": str(len(raw)),
        **headers,
    }
    message += "".join(f"{key}: {value}\r\n" for key, value in header.items())
    connection = _Connection(message.encode() + b"\r\n" + raw)
    handler(connection, ("127.0.0.1", 42), SimpleNamespace(server_port=8765, **session))
    head, _, payload = connection.response.partition(b"\r\n\r\n")
    return int(head.split()[1]), bytes(head), bytes(payload)
