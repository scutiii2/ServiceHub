# Changelog

## Unreleased

- New look, from ConsoleTemplate: a sidebar that folds to icons, an overview of all services, dialogs in place of the drawer, and a phone layout. The page is now built from `frontend/` into `web/`.
- A service that does not answer shows a message with Start or "Open anyway" instead of a broken frame.
- A service that does not answer is red, "Not answering", also when some of its containers run. "Degraded" now means it answers but not all of its containers run.
- Set the admin password at `/setup` with a one-time code from the logs. Docker control stays locked until setup completes. Use `reset-password` to issue a new code.
- Store the admin password hash and service registry in SQLite. Import the old JSON registry without changing it.
- Run without `.env`. The deployment menu no longer copies `.env`.
