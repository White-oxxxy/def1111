from dataclasses import dataclass

from httpx2 import AsyncClient

from src.infra.adapters.media_source.settings import CollectorMediaSettings


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class CollectorMediaClientFactory:
    _settings: CollectorMediaSettings

    def create(self) -> AsyncClient:
        settings = self._settings
        headers = (
            {"Authorization": f"Bearer {settings.token}"} if settings.token else {}
        )
        return AsyncClient(
            base_url=settings.url,
            headers=headers,
            follow_redirects=settings.follow_redirects,
            trust_env=settings.trust_env,
            timeout=settings.timeout_seconds,
        )
