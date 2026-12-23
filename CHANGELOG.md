# Changelog

## Unreleased

- The overview is a control panel: what is down comes first with its reason and a Start or Restart button, then one card per compose project, then the list of what happened.
- A service has the tabs Page, Containers, Logs and History. Containers show state, exit reason, CPU and memory. Logs need the admin password.
- `Ctrl K` opens a quick switcher, and services can be pinned.
- The hub checks every service every 30 s, keeps 24 hours of history, and can send an alert to one web address when a service is down and when it is back.
- "Not answering for …" shows a time only when the hub saw the service go down, not when it was already down at the first check.
- The start, stop and restart dialog names every other service it reaches. The warning box above each service page is gone.
- A request to a service page may take 10 minutes, was 30 seconds. Image builds and large files no longer end in "service unreachable".
- New dependency: `cryptography`. The image must be built again.
- New look, from ConsoleTemplate: a sidebar that folds to icons, an overview of all services, dialogs in place of the drawer, and a phone layout. The page is now built from `frontend/` into `web/`.
- A service that does not answer shows a message with Start or "Open anyway" instead of a broken frame.
- A service that does not answer is red, "Not answering", also when some of its containers run. "Degraded" now means it answers but not all of its containers run.
- Set the admin password at `/setup` with a one-time code from the logs. Docker control stays locked until setup completes. Use `reset-password` to issue a new code.
- Store the admin password hash and service registry in SQLite. Import the old JSON registry without changing it.
- Run without `.env`. The deployment menu no longer copies `.env`.
