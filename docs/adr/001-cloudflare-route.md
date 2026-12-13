# ADR-001: Cloudflare deploy route serves the UI and proxies the API

- **Status:** proposed (needs the owner's call)
- **Context:** FastAPI with a SQLite file doesn't run on Cloudflare Workers as-is. Workers run JS or Python on Pyodide, and a local SQLite file isn't persistent there; the Cloudflare-native equivalent is D1.
- **Decision:** the `cloudflare` target puts the built React app on Workers static assets and proxies `/api/*` to the same Docker image running wherever `API_ORIGIN` points (the VPS, or Cloudflare Containers). The `vps` target runs the whole image behind your reverse proxy.
- **Consequences:** one codebase and one image for both routes. The Cloudflare route still needs a container host for the API. If you want an app fully on Cloudflare, add a second template (Workers + D1) rather than bending this one.
