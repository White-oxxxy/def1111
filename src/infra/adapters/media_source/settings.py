from dataclasses import dataclass, field


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class CollectorMediaSettings:
    url: str
    timeout_seconds: int = 30
    follow_redirects: bool = False
    trust_env: bool = False
    token: str | None = field(default=None, repr=False)
