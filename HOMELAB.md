# Homelab fork

This branch (`homelab`) is the RomM 5.4.1 fork used by the homelab. It adds a
native Requests page and nav tab backed by a small server-side client for
ROMarr. The browser calls RomM's authenticated `/api/requests/*` endpoints;
RomM attaches `ROMARR_API_KEY` and talks to `ROMARR_URL`, so the key never
reaches the browser.

Configuration:

```dotenv
ROMARR_URL=http://romarr:6868
ROMARR_API_KEY=...
```

`ROMARR_URL` is included in the SSRF allowlist in `backend/utils/ssrf.py`, so
the backend may reach ROMarr on a private network.

Build the production image with the full target:

```bash
docker build -f docker/Dockerfile --target full-image -t romm:5.4.1-homelab .
```

Pass `SCREENSCRAPER_DEV_ID` / `SCREENSCRAPER_DEV_PASSWORD` as build args when
the upstream image used the project's ScreenScraper developer credentials.

Changed areas:

- `backend/adapters/services/romarr.py`: HTTP client and error mapping.
- `backend/endpoints/requests.py`: authenticated proxy endpoints.
- `backend/config/__init__.py`, `backend/utils/ssrf.py`, `backend/main.py`.
- `frontend/src/services/api/requests.ts`.
- `frontend/src/v2/views/Requests.vue`.
- Router, route name, nav destination, and `common.requests` locale keys.
