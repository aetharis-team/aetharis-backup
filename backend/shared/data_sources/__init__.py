"""Shared data-source clients (CelesTrak, SpaceTrack, VizieR, health checks)."""

# Common User-Agent header for all outgoing HTTP requests.
# CelesTrak blocks IPs with generic bot-like User-Agents; SpaceTrack may
# suspend accounts.  Using an explicit, identifiable UA avoids both issues.
HTTP_USER_AGENT: str = (
    "Aetharis/1.0 (satellite tracking; https://github.com/aetharis-team/aetharis)"
)
HTTP_DEFAULT_HEADERS: dict[str, str] = {"User-Agent": HTTP_USER_AGENT}
