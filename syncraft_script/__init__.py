"""Syncraft command-script client.

The current transport is a local Unix socket owned by the daemon.  The
``Transport`` boundary is intentionally small so an authenticated remote
transport (for example HTTPS with a server-scoped token) can be added later
without changing scripts.

Typical use inside a ``.py`` script started by ``syncraft server script``:

    from syncraft_script import Server

    server = Server()
    server.command("say hello from Python")
    server.command("save-all", wait_for="Saved the game", timeout=60)

``Server()`` reads ``SYNCRAFT_SERVER_ID`` and ``SYNCRAFT_SOCKET`` from the
environment.  The daemon sets both when it launches a Python script.
"""

from __future__ import annotations

import json
import os
import socket
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any


def _t(en: str, zh: str) -> str:
    locale = os.environ.get("SYNCRAFT_LANG") or os.environ.get("SYNCRAFT_LOCALE") or os.environ.get("LANG", "")
    return zh if locale.lower().startswith("zh") else en


class SyncraftError(RuntimeError):
    """Raised when the daemon rejects or cannot complete a request."""


class Transport(ABC):
    """A request/response transport to one Syncraft daemon."""

    @abstractmethod
    def request(self, payload: dict[str, Any]) -> dict[str, Any]:
        raise NotImplementedError


class UnixTransport(Transport):
    """Newline-delimited JSON over the daemon's local Unix socket."""

    def __init__(self, socket_path: str | Path, timeout: float = 300.0) -> None:
        self.socket_path = str(socket_path)
        self.timeout = timeout

    def request(self, payload: dict[str, Any]) -> dict[str, Any]:
        encoded = (json.dumps(payload, separators=(",", ":")) + "\n").encode()
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
            client.settimeout(self.timeout)
            client.connect(self.socket_path)
            client.sendall(encoded)
            response = bytearray()
            while not response.endswith(b"\n"):
                chunk = client.recv(65536)
                if not chunk:
                    break
                response.extend(chunk)
        if not response:
            raise SyncraftError(_t("empty response from syncraft daemon", "syncraft 守护进程返回了空响应"))
        try:
            data = json.loads(response.decode())
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise SyncraftError(
                _t(
                    f"invalid response from syncraft daemon: {error}",
                    f"syncraft 守护进程响应无效：{error}",
                )
            ) from error
        if data.get("type") == "error":
            message = data.get("message", "syncraft daemon error")
            raise SyncraftError(message)
        return data


class HttpTransport(Transport):
    """Reserved transport for future authenticated remote access.

    The server-side architecture keeps server selection in every request, so
    this transport can be implemented without changing the script API.  It is
    intentionally not wired to an unauthenticated endpoint.
    """

    def __init__(self, base_url: str, token: str, timeout: float = 300.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.timeout = timeout

    def request(self, payload: dict[str, Any]) -> dict[str, Any]:
        raise NotImplementedError(
            _t(
                "remote script transport is not enabled; use the local daemon socket",
                "远程脚本传输尚未启用；请使用本地 daemon socket",
            )
        )


def _default_socket() -> str:
    explicit = os.environ.get("SYNCRAFT_SOCKET")
    if explicit:
        return explicit

    data_dir = os.environ.get("SYNCRAFT_DATA_DIR")
    if not data_dir:
        xdg = os.environ.get("XDG_DATA_HOME")
        if xdg:
            data_dir = os.path.join(xdg, "syncraft")
        else:
            data_dir = os.path.join(os.path.expanduser("~"), ".local", "share", "syncraft")
    return os.path.join(data_dir, "daemon.sock")


class Server:
    """A handle to one server registered with the daemon."""

    def __init__(
        self,
        id: str | None = None,
        *,
        socket_path: str | Path | None = None,
        transport: Transport | None = None,
        timeout: float = 300.0,
    ) -> None:
        self.id = id or os.environ.get("SYNCRAFT_SERVER_ID")
        if not self.id:
            raise SyncraftError(
                _t(
                    "server id is missing; set SYNCRAFT_SERVER_ID or pass Server(id=...)",
                    "缺少服务器 id；请设置 SYNCRAFT_SERVER_ID 或传入 Server(id=...)",
                )
            )
        self.transport = transport or UnixTransport(socket_path or _default_socket(), timeout)

    def _request(self, payload: dict[str, Any]) -> dict[str, Any]:
        payload = dict(payload)
        payload.setdefault("id", self.id)
        return self.transport.request(payload)

    def command(
        self,
        line: str,
        *,
        wait_for: str | None = None,
        timeout: float = 30.0,
    ) -> str:
        """Send one Minecraft console command and optionally wait for output."""
        response = self._request(
            {
                "type": "server_send",
                "line": line,
                "wait_for": wait_for,
                "timeout_secs": max(1, int(timeout)),
            }
        )
        return "\n".join(item.get("line", "") for item in response.get("lines", []))

    def status(self) -> dict[str, Any]:
        response = self.transport.request({"type": "status"})
        for server in response.get("servers", []):
            if server.get("id") == self.id:
                return server
        raise SyncraftError(
            _t(
                f"server id `{self.id}` is not registered",
                f"服务器 id `{self.id}` 未注册",
            )
        )

    def logs(self, lines: int = 50) -> list[str]:
        response = self._request({"type": "server_logs", "lines": max(0, int(lines))})
        return [item.get("line", "") for item in response.get("lines", [])]

    def start(self, *, no_authlib: bool = False) -> dict[str, Any]:
        response = self._request(
            {"type": "server_start", "no_authlib": bool(no_authlib)}
        )
        return response.get("status", response)

    def stop(self, *, force: bool = False) -> dict[str, Any]:
        response = self._request({"type": "server_stop", "force": bool(force)})
        return response.get("status", response)

    def restart(self, *, no_authlib: bool = False) -> dict[str, Any]:
        response = self._request(
            {"type": "server_restart", "no_authlib": bool(no_authlib)}
        )
        return response.get("status", response)

    def script(self, name: str) -> None:
        self._request({"type": "server_script", "name": name})


__all__ = [
    "HttpTransport",
    "Server",
    "SyncraftError",
    "Transport",
    "UnixTransport",
]
