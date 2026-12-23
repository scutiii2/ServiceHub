# ServiceHub

Central admin UI for the model and tool services. Register each service by URL; click it to open its admin page inside the hub.

- Register: name + base URL (e.g. `http://192.168.1.10:29202`). Admin path defaults to `/admin/`.
- Overview: what is down or degraded comes first, with the reason, how long, the log and a Start or Restart button. Below: one card per compose project with its containers, CPU, memory and the last 24 hours, then the list of what happened. The hub opens on the service you used last.
- Go to a service: `Ctrl K`, then type a name, project or port. Pin a service to put it first (kept in this browser).
- Service page: the tabs Page, Containers, Logs and History. The admin page stays loaded while you look at another tab.
- Logs: the last 300 lines of a container. They need the admin password, because logs can show secrets. A page reload locks them again.
- History: the hub checks every service every 30 s and keeps 24 hours and the last 200 changes.
- Alerts: the bell on the overview. The hub posts a plain text message to one web address (an [ntfy](https://ntfy.sh) topic, for example) when a service is down for the minutes you set, and again when it is back. Saving sends a test message and needs the admin password. The address is stored encrypted.
- Discover: the Discover page lists Docker containers that publish a port (one row per compose project), probes `/health`, and adds one with a click. URLs use `HUB_DOCKER_HOST` (default `host.docker.internal`).
- Edit: the ✎ button above the page of a service. Remove is in the same dialog.
- Health dot: `GET <url>/health`, refreshed every 15 s.
- Default mode proxies through the hub (`/s/<id>/...`), so the browser only needs the hub port. Tick "Open directly" to iframe the service URL itself, or "Open in a new tab" (with an optional "Link address" when the browser reaches the service under another name than the hub container does, e.g. `host.docker.internal` vs `scutiserver1.local`) for pages that refuse framing (`frame-ancestors 'none'`, like the Citadel admin apps): the hub then shows a link instead of a frame.
- Start / Stop / Restart require admin setup: the hub finds the Docker container that publishes the port in the service URL. If it belongs to a compose project, the whole project is the target (replicas, load balancer, Ollama). The dialog names the project, its container count and every other service it reaches. Needs `/var/run/docker.sock` (already in `docker-compose.yml`). Services outside Docker, or on another machine, show no controls. Ports must be unique per service.
- Start / Stop / Restart stay disabled until admin setup. Listing, opening and adding services still need no password. Use ServiceHub only on a trusted network.
- The registry, history, alert settings and admin password hash live in `services.json.sqlite3` (`/data/services.json.sqlite3` in Docker). The key for the alert address is `secret.key` beside it. On first start, the hub imports the old registry and leaves the JSON file unchanged.

## Run
```bash
uv sync
uv run python src/app.py   # http://localhost:29880
```

The page is built from `frontend/` into `web/`, which is in git, so running the hub needs no Node. After a change there: `pnpm install` and `pnpm build` in `frontend/`.

## Zima
See [deployment.md](deployment.md): publish to the `live` branch with `run.bat deploy`, clone it on the device, `docker compose up -d --build`, then create one Zima app pointing at `http://<zima-ip>:29880`. Register services by the device's LAN IP, or `http://host.docker.internal:<port>` for services on the same Docker host.

## Admin setup
Open `/setup` and enter the one-time code from the startup logs. Choose an admin password. On Windows, use `run.bat` option 3 or `run.bat reset-password` to clear it and issue a new code. For Docker, see [deployment](deployment.md#reset-the-admin-password).

## Startup overrides
`.env` is optional. Compose reads `HUB_BIND` (default `0.0.0.0`) and `HUB_DOCKER_HOST` (default `host.docker.internal`). For a native run, set `HUB_PORT` (default `29880`), `HUB_DATA` (default `data/services.json`), or `HUB_DOCKER_HOST` in the shell. Keep the same `HUB_DATA` path when upgrading.

See [CHANGELOG.md](CHANGELOG.md) for changes.
