"""Envoi optionnel du SQLite vers le relais distant — jamais requis pour vendre."""

from __future__ import annotations

import os
import threading
from dataclasses import dataclass
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

DEFAULT_RELAY_INTERVAL_SEC = 15 * 60


@dataclass(frozen=True)
class RelayConfig:
    url: str | None
    token: str | None

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None) -> RelayConfig:
        source = env if env is not None else os.environ
        url = (source.get("TRINITA_RELAY_URL") or "").strip() or None
        token = (source.get("TRINITA_RELAY_TOKEN") or "").strip() or None
        return cls(url=url, token=token)

    @property
    def enabled(self) -> bool:
        return bool(self.url and self.token)


@dataclass
class PushResult:
    ok: bool
    skipped: bool = False
    error: str | None = None


class PeriodicRelayHandle:
    """Boucle d'envoi périodique (daemon) — stoppable pour les tests."""

    def __init__(
        self,
        db_path: Path,
        config: RelayConfig,
        *,
        interval_seconds: int,
    ) -> None:
        self._db_path = db_path
        self._config = config
        self._interval = max(30, int(interval_seconds))
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def tick_once(self) -> PushResult:
        return push_sqlite_to_relay(self._db_path, self._config)

    def _loop(self) -> None:
        while not self._stop.wait(self._interval):
            try:
                push_sqlite_to_relay(self._db_path, self._config)
            except Exception:
                pass


def push_sqlite_to_relay(db_path: Path | str, config: RelayConfig) -> PushResult:
    """Poste le fichier SQLite. N'élève jamais d'exception vers l'appelant métier."""
    try:
        if not config.enabled:
            return PushResult(ok=True, skipped=True)
        path = Path(db_path)
        if not path.is_file():
            return PushResult(ok=False, error="Fichier SQLite introuvable")

        data = path.read_bytes()
        req = Request(
            config.url,  # type: ignore[arg-type]
            data=data,
            method="POST",
            headers={
                "Authorization": f"Bearer {config.token}",
                "Content-Type": "application/octet-stream",
                "Content-Length": str(len(data)),
                "X-Trinita-Filename": path.name,
            },
        )
        with urlopen(req, timeout=60) as resp:
            status = getattr(resp, "status", None) or resp.getcode()
            if int(status) >= 400:
                return PushResult(ok=False, error=f"HTTP {status}")
        return PushResult(ok=True)
    except (HTTPError, URLError, OSError, TimeoutError, ValueError) as exc:
        return PushResult(ok=False, error=str(exc))
    except Exception as exc:  # noqa: BLE001 — le comptoir ne doit jamais planter
        return PushResult(ok=False, error=str(exc))


def start_periodic_relay_push(
    db_path: Path | str,
    config: RelayConfig,
    *,
    interval_seconds: int | None = None,
) -> PeriodicRelayHandle | None:
    """Démarre un envoi périodique si le relais est configuré. Sinon None."""
    if not config.enabled:
        return None
    if interval_seconds is None:
        raw = (os.environ.get("TRINITA_RELAY_INTERVAL_SEC") or "").strip()
        try:
            interval_seconds = int(raw) if raw else DEFAULT_RELAY_INTERVAL_SEC
        except ValueError:
            interval_seconds = DEFAULT_RELAY_INTERVAL_SEC
    handle = PeriodicRelayHandle(
        Path(db_path),
        config,
        interval_seconds=interval_seconds,
    )
    handle.start()
    return handle
