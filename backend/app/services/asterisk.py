import asyncio
import logging
from dataclasses import dataclass

from app.models.asterisk_settings import AsteriskSettings

logger = logging.getLogger(__name__)

TIMEOUT_SECONDS = 5


@dataclass(frozen=True)
class ConnectionResult:
    connected: bool
    error: str | None = None


class AsteriskService:
    def __init__(self, settings: AsteriskSettings) -> None:
        self._settings = settings

    async def test_connection(self) -> ConnectionResult:
        """Check if the SIP server is reachable via TCP."""
        host = self._settings.host
        port = self._settings.port

        try:
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection(host, port),
                timeout=TIMEOUT_SECONDS,
            )
            writer.close()
            try:
                await writer.wait_closed()
            except Exception:
                pass

            return ConnectionResult(connected=True)

        except asyncio.TimeoutError:
            return ConnectionResult(
                connected=False,
                error=f"Connection to {host}:{port} timed out after {TIMEOUT_SECONDS}s.",
            )

        except OSError as exc:
            logger.warning("Cannot reach SIP server at %s:%s - %s", host, port, exc)
            return ConnectionResult(
                connected=False,
                error=f"Cannot reach {host}:{port}. Check host, port, and firewall.",
            )
