# api-vitals

This repository holds two tiny Python packages for an existing FastAPI app. `vitals` adds standard health checks. `paging` adds list paging based on the [paging guide](https://github.com/ga4gh/TASC/blob/main/recommendations/GA4GH-REC-01%20API%20Pagination%20Guide.md) of the Global Alliance for Genomics and Health (GA4GH). With them, every app answers health checks and pages lists the same way. They are not on PyPI. You copy a package into your app, so your app never waits on a release.

## Copying a package into your app

Copy `src/vitals` or `src/paging` into your app's `src/` folder, and never edit your copy. To update it, copy it again. You can copy `paging` like this:

```bash
mkdir -p src/paging && rsync -a --delete --exclude=__pycache__ path/to/api-vitals/src/paging/ src/paging/
```

If other apps install your package, copy it to `<your_package>/_vendor/paging` instead. Then import it from `<your_package>._vendor.paging`. That way two apps never install the same top-level folder.

## Adding health checks

`vitals` adds two routes. `GET /health/live` says the process is up. `GET /health/ready` says the database and anything else the app needs are up. The replies follow [MicroProfile Health](https://download.eclipse.org/microprofile/microprofile-health-4.0.1/microprofile-health-spec-4.0.1.html). With `engine` as your synchronous SQLAlchemy engine, you add them like this:

```python
from vitals.database import database_check
from vitals.routes import Health

health = Health()
health.add_ready("database", database_check(engine))
app.include_router(health.router())
```

`add_live` adds a check to `/health/live` in the same way. Such a check may read only in-process state.

A container health check runs the probe like this:

```bash
python -m vitals.probe http://127.0.0.1:8000/health/live
```

It exits 0 only when the app answers UP. Point it at `/health/live`, never `/health/ready`. Then a database outage does not restart a working container.

## Adding paging

A page-based list takes `page`, counted from 0, and `page_size`. Every page-based list replies the same way:

```json
{"results": [], "pagination": {"page": 0, "page_size": 50, "total": 812, "total_pages": 17}, "note": null}
```

`note` says when the server lowered `page_size`. The GA4GH guide asks a public API to refuse a `page_size` that is too big. This package lowers it instead, which suits internal apps and MCP (Model Context Protocol) tools.

A route names the other query parameters it reads in `filters`. Any other parameter, such as an old `limit`, then gets a 400. A page-based route over a list in memory looks like this:

```python
from fastapi import Depends, FastAPI

from paging.models import Paged
from paging.server import PageRequest, page_params, paginate

app = FastAPI()
PEOPLE = [{"name": "Ada"}, {"name": "Grace"}]


@app.get("/people")
def list_people(
    paging: PageRequest = Depends(page_params(50, 200, filters={"q"})), q: str | None = None
) -> Paged[dict[str, str]]:
    return paginate([p for p in PEOPLE if not q or q in p["name"]], paging)
```

For a database query, `sql_window(paging)` gives the `LIMIT` and `OFFSET`. Then `paged_from_sql(rows, total, paging)` builds the reply.

For a large or changing list, use `token_params` and `token_page`. They page with `page_token` and `next_page_token`, and the `token_params` docstring shows a route. The GA4GH guide calls the request parameter `token`. We use `page_token` to match `next_page_token`.

The docstrings in [src/paging](src/paging) cover the rest. They include a guard that makes your MCP tools refuse unknown arguments, and a client that reads every page.

## Testing

You can run the tests, which need no database or network, from the repository root with [uv](https://docs.astral.sh/uv/) like this:

```bash
uv venv && uv pip install -e '.[test,full]' && .venv/bin/pytest
```
