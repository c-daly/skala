"""Bounded body command/result endpoint, independent of ROS and device drivers."""

from __future__ import annotations

import json
import logging
import select
import socket
import socketserver
import threading
import time
from collections.abc import Callable
from typing import Any, Protocol

EXCHANGE = "bounded-v1"
MAX_MESSAGE = 65536
LOG = logging.getLogger(__name__)


class BodyUnavailable(RuntimeError):
    def __init__(self, status: str, reason: str) -> None:
        super().__init__(reason)
        self.status = status


class Body(Protocol):
    """One exclusive body lease and its self-described capabilities."""

    manifest: dict[str, Any]

    def connect(self, *, disconnected: Callable[[], bool]) -> None: ...
    def observe(self) -> dict[str, Any]: ...
    def execute(self, command: dict[str, Any]) -> dict[str, Any]: ...
    def close(self) -> None: ...


class BodyServer(socketserver.ThreadingTCPServer):
    """Serialize access to a body's backend across client connections."""

    allow_reuse_address = True
    daemon_threads = True

    def __init__(
        self,
        address: tuple[str, int],
        create_body: Callable[[], Body],
        *,
        request_timeout: float = 30.0,
    ) -> None:
        self.create_body = create_body
        self.request_timeout = request_timeout
        self.owner = threading.Lock()
        super().__init__(address, Handler)


class Handler(socketserver.StreamRequestHandler):
    server: BodyServer

    def disconnected(self) -> bool:
        """Check for a peer close without consuming the next request."""
        try:
            if hasattr(select, "POLLRDHUP"):
                # On Linux a FIN is visible even behind unread socket data.
                poller = select.poll()
                poller.register(self.request, select.POLLRDHUP)
                return bool(poller.poll(0))
            readable, _, _ = select.select([self.request], [], [], 0)
            return bool(readable) and not self.request.recv(1, socket.MSG_PEEK)
        except OSError:
            return True

    def send(self, value: dict[str, Any]) -> None:
        self.request.settimeout(self.server.request_timeout)
        self.wfile.write(json.dumps(value, allow_nan=False).encode() + b"\n")
        self.wfile.flush()

    def receive(self, buffer: bytearray) -> bytes | None:
        deadline = time.monotonic() + self.server.request_timeout
        while b"\n" not in buffer:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("body request timed out")
            if len(buffer) >= MAX_MESSAGE:
                return None
            self.request.settimeout(remaining)
            chunk = self.request.recv(MAX_MESSAGE - len(buffer))
            if not chunk:
                return None
            buffer.extend(chunk)
        line, _, rest = buffer.partition(b"\n")
        buffer[:] = rest
        return bytes(line)

    def handle(self) -> None:
        if not self.server.owner.acquire(blocking=False):
            self.send({"type": "error", "status": "busy"})
            return
        body: Body | None = None
        try:
            body = self.server.create_body()
            try:
                body.connect(disconnected=self.disconnected)
            except BodyUnavailable as exc:
                self.send({"type": "error", "status": exc.status})
                return
            manifest = body.manifest.copy()
            entity_id = manifest["entity_id"]
            body_id = manifest.get("body_id")
            self.send(manifest)
            last_request = 0
            buffer = bytearray()
            while True:
                line = self.receive(buffer)
                if not line:
                    return
                request = json.loads(line)
                if not isinstance(request, dict):
                    return
                request_id = request.pop("request_id", None)
                kind = request.pop("type", None)
                entity = request.pop("entity_id", None)
                if (
                    type(request_id) is not int
                    or request_id != last_request + 1
                    or entity != entity_id
                ):
                    return
                last_request = request_id
                reply = {
                    "type": "result",
                    "request_id": request_id,
                    "entity_id": entity_id,
                }
                if body_id is not None:
                    reply["body_id"] = body_id
                try:
                    if body.manifest.get("body_id") != body_id:
                        raise BodyUnavailable("unavailable", "body identity changed before dispatch")
                    if kind == "observe" and not request:
                        result = body.observe()
                    elif kind == "cmd":
                        result = body.execute(request)
                    else:
                        raise BodyUnavailable("incompatible", "unknown body request")
                    if (body.manifest.get("body_id") != body_id
                            or result.get("body_id", body_id) != body_id):
                        raise BodyUnavailable("uncertain", "body identity changed during the session")
                    self.send({**result, **reply, "status": "ok"})
                except BodyUnavailable as exc:
                    self.send({**reply, "status": exc.status, "reason": str(exc)})
                    if exc.status != "rejected":
                        return
        except TimeoutError:
            LOG.info("Body session request timed out")
        except (OSError, ValueError, BodyUnavailable):
            LOG.exception("Body session ended")
        finally:
            try:
                if body is not None:
                    body.close()
            finally:
                self.server.owner.release()
