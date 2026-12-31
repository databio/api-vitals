# api-vitals

The lab's two health routes, the same in every app. The Python package is `vitals`.

- `GET /health/live`: the process is up. Never touches the database.
- `GET /health/ready`: the app can do its work (the database, and anything else it cannot run without).

The shape is [MicroProfile Health 4.0.1](https://download.eclipse.org/microprofile/microprofile-health-4.0.1/microprofile-health-spec-4.0.1.html): no sign-in; 200 when UP, 503 when DOWN, 500 when the check itself could not run.

```json
{"status": "UP", "checks": [{"name": "database", "status": "UP"}]}
```

Replies carry only each check's name and status: no `data`, versions, hostnames or error text. Why a check failed goes to the app's log.

## Use it in an app

Copy `src/vitals` in byte-for-byte, the way snapgate is vendored. Never edit the copy; change it here and copy again. Each app keeps a `scripts/vendor-vitals.sh` that copies from `W/webdev/api-vitals`.

Where the copy goes:

- An app nothing else installs (tendra, deadliner, sierra-api): `src/vitals`, a top-level package.
- A package other lab apps install (grantary, lumenoia, rp-sdk): `<pkg>/_vendor/vitals`. Two installs of a top-level `vitals` in one environment would write the same folder. The files import nothing from each other, so the copy works at any path; import it as `<pkg>._vendor.vitals`.

Add the copy to the wheel's packages (for `src/vitals`) and to ruff's `extend-exclude`. Then:

```python
from vitals.routes import Health, database_check

health = Health()                       # timeout per check: 2 s
health.add_ready("database", database_check(engine))
app.include_router(health.router())
health.add_ready("scheduler", scheduler.is_running)   # may be added later
```

A check is a callable (sync or `async`) that returns a truthy value for UP. A sync ready check runs in vitals' own two threads, not the app's thread pool. A check that raises, returns falsy, or runs past its timeout counts as DOWN. Live checks (`add_live`) run on the event loop and may read only in-process state.

If the app serves its web page for unknown paths, reserve `health` so `/health/*` never gets the page.

## The container check

Docker `HEALTHCHECK`, the Swarm stack and the ECS task definition all run the same probe from the image. It ships with the app, so the app and its check always change together:

```python
# deployment/healthcheck.py
import sys
from vitals.probe import main
sys.exit(main(["http://127.0.0.1:8138/health/live"]))
```

It passes only on 200 with `"status": "UP"`, so a web page answering 200 does not pass. Point it at `/health/live`, never `/health/ready`: a database outage must not get a working container restarted. Deploy checks and people read `/health/ready`.

## Tests

```bash
uv venv && uv pip install -e '.[dev]' && .venv/bin/pytest
```
