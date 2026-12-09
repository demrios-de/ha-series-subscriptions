"""Kleine Hilfsfunktion, um die Benutzerliste aus Seerr/Overseerr/Jellyseerr zu holen."""
import aiohttp

PAGE_SIZE = 100


async def fetch_users(session, url: str, api_key: str) -> tuple[list[str], str | None]:
    """Gibt (Namen, Fehlercode) zurück. Fehlercode ist None, "invalid_auth_seerr" oder "cannot_connect_seerr"."""
    names: list[str] = []
    skip = 0
    try:
        while skip <= 5000:
            async with session.get(
                f"{url}/api/v1/user",
                params={"take": PAGE_SIZE, "skip": skip},
                headers={"X-Api-Key": api_key},
                timeout=aiohttp.ClientTimeout(total=10),
            ) as resp:
                if resp.status in (401, 403):
                    return [], "invalid_auth_seerr"
                if resp.status != 200:
                    return [], "cannot_connect_seerr"
                data = await resp.json()
            results = data.get("results") or []
            for user in results:
                name = (
                    user.get("displayName")
                    or user.get("username")
                    or user.get("plexUsername")
                    or user.get("jellyfinUsername")
                    or user.get("email")
                )
                if name and name not in names:
                    names.append(name)
            if len(results) < PAGE_SIZE:
                break
            skip += PAGE_SIZE
    except Exception:
        return [], "cannot_connect_seerr"
    return sorted(names, key=str.lower), None
