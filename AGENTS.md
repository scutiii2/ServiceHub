# ServiceHub

One admin web page for all model and tool services. Sidebar lists registered services with a health dot; the selected service's admin UI loads in an iframe. Port 29880 (workspace block 29600–29899).

## Agent instructions
This file is the one instruction file for every coding agent; `CLAUDE.md` only imports it (`@AGENTS.md`). Edit this file, never `CLAUDE.md`.

## Commands (from this folder, venv `.venv`, managed by uv)
- Install: `uv sync`
- Test: `uv run pytest -q`
- Page, in `frontend/` (pnpm only): `pnpm dev` (port 29916, needs the hub on 29880), `pnpm exec vitest run src/<file>.test.ts`, `pnpm build` (type check, writes `../web`)
- Run: `run.bat`, or `uv run python src/app.py`, or `docker compose up -d --build`

## Rules
- `src/state.py` stores the registry and admin password hash in SQLite next to `HUB_DATA` (legacy JSON import path, default `data/services.json`). In `src/app.py`, health = `GET <url>/health`, reverse proxy at `/s/<id>/...`.
- Services must use relative URLs in their admin UI (all current ones do) or the proxy breaks them; "direct" mode skips the proxy; `new_tab` never frames the page and shows an "Open in new tab" link (for pages that send `frame-ancestors 'none'`).
- Start/stop/restart (`DockerControl`) uses the mounted Docker socket, like Citadel's server_manager. Nothing is configured per service: the container is the one publishing the URL's port (`HostConfig.PortBindings`); if it has a `com.docker.compose.project` label the whole project is the target. Relies on unique ports per service (workspace rule). Services outside Docker get no controls.
- `src/docker_control.py` holds `DockerControl`: containers of a service, usage, logs, actions. `src/monitor.py` checks every service every 30 s, writes the history and sends alerts. A new state counts only when two checks in a row see it.
- Auth on `POST /api/services/{id}/{start|stop|restart}`, `GET /api/services/{id}/logs` and `PUT /api/alerts`: verify `X-Hub-Password` against the stored hash. Control stays disabled until the log code is consumed at `/setup`. Provide `reset-password` in the CLI and runner menu. The registry and proxy stay open (trusted networks only). The Docker socket is root-equivalent on the host.
- The page is `frontend/` (Vue 3) with the look and the parts of `Templates/ConsoleTemplate`; its `AGENTS.md` holds the UI rules. Exception: the darkest background is `#0f0f0f`. Relative URLs only. `ui/`, `lib/` and `styles/` come from the template; `pages/`, `services/` and `api/` are the hub's own.
- `web/` is build output kept in git, because the image and the `live` branch copy it without Node. Never edit it; run `pnpm build` after a change in `frontend/` and commit both.
- `/setup` serves the same `index.html` with its own headers; `main.ts` shows the setup page there.
- A service that is down when it opens, or that is stopped in the hub, shows a message instead of its frame. One that goes down by itself keeps its frame, so nothing typed there is lost.
- Logs can show secrets: they need the password, only for containers of that service, and the page keeps the password in memory only.
- The alert address is a secret. It is encrypted in SQLite with `secret.key` beside the database. `GET /api/alerts` never returns it, and no log or error may show it.
- UI: the Start / Stop / Restart dialog names the compose project, its container count and every other service it reaches.
- No websocket proxying. Add it only if a service admin needs one.
- Deploy: same flow as the tool services. `py tools\publish_live.py` pushes only the deploy paths to the `live` branch; the device clones `live` and runs `docker compose up -d --build`. Set optional startup overrides on the deployment device, never copy `.env` from the runner. Add a path to `DEPLOY_PATHS` when the image needs a new file. Details: `deployment.md`.
- Commit with the noreply author email `214214011+scutiii2@users.noreply.github.com` (another address is rejected on push). Push `main`, then run `py tools\publish_live.py`.
- Discover (`GET /api/discover`): lists containers with published host ports from the Docker socket (loopback-only bindings and the hub's own port skipped), probes `/health` from the hub, adds via the normal `POST /api/services`. Open to anyone like adding a service (LAN only).
