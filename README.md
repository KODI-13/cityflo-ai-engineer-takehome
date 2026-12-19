# cityflo-trips MCP server

Read-only MCP server over `data/trips.csv` (`trips_server.py`, Python 3.12+, MCP Python SDK 2.x).

## Run

```sh
uv run trips_server.py            # stdio transport; uv installs deps from pyproject.toml
claude mcp add cityflo-trips -- uv run --directory /path/to/cityflo-takehome trips_server.py
```

`TRIPS_CSV` / `SCHEDULE_CSV` env vars point it at another export (e.g. a fresh week's data).

## Tools

| tool | what it returns |
|---|---|
| `list_routes()` | each route: trips, days, unparseable rows, flag counts by severity, revised schedule if any |
| `get_trips(route, day, include_flagged=True)` | one route-day's trips with `travel_min`, `lateness_min` (vs export runtime), `lateness_vs_revised_min` (schedule_v2, from its effective date), flags, and a median/mean/p90/max summary excluding error rows |
| `flag_suspicious(route?, day?, min_severity?, rule?, limit?)` | flagged rows with rule id, severity and reason |

`route` accepts `R-12`, `12` or `r12`; `day` accepts `YYYY-MM-DD` or a weekday name (`Wed`).

Lateness = arrival (converted to IST using `tz_offset`) − (scheduled departure + runtime), minutes, positive = late.

Flag rules: `unparseable` and `implausible_travel_time` (<15 min) are errors; `non_ist_offset`,
`lateness_outlier` (≥30 min and ≥5 MADs from the route median) and `route_day_shift` (a day's median
≥20 min off the route's other days) are warnings; `duplicate_departure` and `repeated_arrival` are info.
Thresholds are constants at the top of `trips_server.py`.
