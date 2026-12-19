"""MCP server over the Cityflo GPS export (data/trips.csv).

Tools
  list_routes      - every route with trip counts, days covered and data-quality counts
  get_trips        - the trips on one route for one day, with computed runtime and lateness
  flag_suspicious  - rows (and route-days) that look wrong, each with a rule id and a reason

Lateness here is a computed quantity, not a stored one:
    lateness_min = actual_arrival (converted to IST) - (scheduled_departure + baseline runtime)
Positive means late. The server reports it against the export's scheduled_runtime_min and, for
routes listed in schedule_v2.csv, against revised_runtime_min as a separate field. It does NOT
decide which baseline is "right" (REC-114) or what counts as late: that is the caller's call.

Run:  uv run trips_server.py          (stdio transport)
Data: TRIPS_CSV / SCHEDULE_CSV env vars override the default paths under ./data
"""

from __future__ import annotations

import csv
import os
import statistics
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any

from mcp.server.mcpserver import MCPServer

HERE = Path(__file__).resolve().parent
TRIPS_CSV = Path(os.environ.get("TRIPS_CSV", HERE / "data" / "trips.csv"))
SCHEDULE_CSV = Path(os.environ.get("SCHEDULE_CSV", HERE / "data" / "schedule_v2.csv"))

IST = timezone(timedelta(hours=5, minutes=30))
TS_FMT = "%Y-%m-%d %H:%M"

# Thresholds for flag_suspicious. Kept here so they are visible and easy to change.
MIN_PLAUSIBLE_TRAVEL_MIN = 15      # a trip shorter than this from departure is physically implausible
OUTLIER_MIN_ABS_MIN = 30           # lateness this far from the route's median is an outlier...
OUTLIER_MAD_K = 5                  # ...and also more than K robust deviations (MAD) away
DAY_SHIFT_MIN = 20                 # a route-day whose median lateness differs from the route's other days by this much

SEVERITY_RANK = {"error": 0, "warning": 1, "info": 2}

mcp = MCPServer(
    name="cityflo-trips",
    instructions=(
        "Read-only tools over this week's Cityflo GPS trip export. Lateness is computed as arrival "
        "minus (scheduled departure + baseline runtime), in minutes, positive = late. Use "
        "flag_suspicious before aggregating: some rows are unparseable or physically impossible."
    ),
)


# --------------------------------------------------------------------------- data loading


@dataclass
class Trip:
    trip_id: str
    route: str
    vehicle_series: str
    scheduled_departure_raw: str
    scheduled_runtime_min: int | None
    actual_arrival_raw: str
    tz_offset: str
    departure: datetime | None = None          # naive local (IST) wall clock
    arrival_ist: datetime | None = None        # naive, converted to IST
    parse_errors: list[str] = field(default_factory=list)

    @property
    def day(self) -> str | None:
        return self.departure.date().isoformat() if self.departure else self.scheduled_departure_raw[:10] or None

    @property
    def travel_min(self) -> float | None:
        if self.departure and self.arrival_ist:
            return (self.arrival_ist - self.departure).total_seconds() / 60
        return None

    def lateness(self, runtime: int | None) -> float | None:
        t = self.travel_min
        return None if t is None or runtime is None else t - runtime


def _parse_offset(raw: str) -> timezone:
    raw = raw.strip()
    sign = -1 if raw.startswith("-") else 1
    hh, mm = raw.lstrip("+-").split(":")
    return timezone(sign * timedelta(hours=int(hh), minutes=int(mm)))


def _load_trip(row: dict[str, str]) -> Trip:
    t = Trip(
        trip_id=row["trip_id"].strip(),
        route=row["route"].strip(),
        vehicle_series=row["vehicle_series"].strip(),
        scheduled_departure_raw=row["scheduled_departure"].strip(),
        scheduled_runtime_min=None,
        actual_arrival_raw=row["actual_arrival"].strip(),
        tz_offset=row["tz_offset"].strip(),
    )
    try:
        t.scheduled_runtime_min = int(row["scheduled_runtime_min"])
    except (TypeError, ValueError):
        t.parse_errors.append(f"scheduled_runtime_min not an integer: {row['scheduled_runtime_min']!r}")
    try:
        t.departure = datetime.strptime(t.scheduled_departure_raw, TS_FMT)
    except ValueError:
        t.parse_errors.append(f"scheduled_departure unparseable: {t.scheduled_departure_raw!r}")
    try:
        tz = _parse_offset(t.tz_offset)
    except (ValueError, IndexError):
        tz = None
        t.parse_errors.append(f"tz_offset unparseable: {t.tz_offset!r}")
    try:
        naive = datetime.strptime(t.actual_arrival_raw, TS_FMT)
        if tz is not None:
            t.arrival_ist = naive.replace(tzinfo=tz).astimezone(IST).replace(tzinfo=None)
    except ValueError:
        t.parse_errors.append(f"actual_arrival unparseable: {t.actual_arrival_raw!r}")
    return t


@lru_cache(maxsize=1)
def trips() -> tuple[Trip, ...]:
    with TRIPS_CSV.open(newline="", encoding="utf-8") as f:
        return tuple(_load_trip(r) for r in csv.DictReader(f))


@lru_cache(maxsize=1)
def revised_schedule() -> dict[str, dict[str, Any]]:
    if not SCHEDULE_CSV.exists():
        return {}
    with SCHEDULE_CSV.open(newline="", encoding="utf-8") as f:
        return {
            r["route"].strip(): {
                "revised_runtime_min": int(r["revised_runtime_min"]),
                "effective_date": r["effective_date"].strip(),
                "note": r["note"].strip(),
            }
            for r in csv.DictReader(f)
        }


def _norm_route(route: str) -> str:
    """Accept 'R-12', 'r12', '12' and return the canonical code used in the data."""
    s = route.strip().upper().replace(" ", "")
    if s.startswith("R-"):
        s = s[2:]
    elif s.startswith("R"):
        s = s[1:]
    return f"R-{int(s):02d}" if s.isdigit() else route.strip()


_WEEKDAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


def _norm_day(day: str) -> str:
    """Accept 'YYYY-MM-DD' or a weekday name ('Wed', 'wednesday') within the export's week."""
    s = day.strip().lower()
    if s[:3] in _WEEKDAYS and not s[0].isdigit():
        wanted = _WEEKDAYS.index(s[:3])
        days = sorted({t.departure.date() for t in trips() if t.departure})
        for d in days:
            if d.weekday() == wanted:
                return d.isoformat()
        raise ValueError(f"no {day!r} in the data (days covered: {days[0]} to {days[-1]})")
    return date.fromisoformat(s).isoformat()


# --------------------------------------------------------------------------- flagging


def _route_lateness(route: str) -> list[tuple[Trip, float]]:
    return [
        (t, late)
        for t in trips()
        if t.route == route and not t.parse_errors
        and (late := t.lateness(t.scheduled_runtime_min)) is not None
        and t.travel_min >= MIN_PLAUSIBLE_TRAVEL_MIN
    ]


@lru_cache(maxsize=1)
def _all_flags() -> tuple[dict[str, Any], ...]:
    flags: list[dict[str, Any]] = []

    def add(rule: str, severity: str, reason: str, trip: Trip | None = None, **extra: Any) -> None:
        f: dict[str, Any] = {"rule": rule, "severity": severity, "reason": reason}
        if trip is not None:
            f.update(trip_id=trip.trip_id, route=trip.route, day=trip.day)
        f.update(extra)
        flags.append(f)

    by_route: dict[str, list[Trip]] = defaultdict(list)
    for t in trips():
        by_route[t.route].append(t)

    for t in trips():
        for err in t.parse_errors:
            add("unparseable", "error", err, t)
        if t.tz_offset != "+05:30" and t.arrival_ist is not None:
            add(
                "non_ist_offset", "warning",
                f"arrival stamped {t.actual_arrival_raw} {t.tz_offset}; converted to IST "
                f"{t.arrival_ist.strftime(TS_FMT)}. Device clock offset is misconfigured.",
                t,
            )
        tm = t.travel_min
        if tm is not None and tm < MIN_PLAUSIBLE_TRAVEL_MIN:
            add(
                "implausible_travel_time", "error",
                (f"arrived {-tm:.0f} min before scheduled departure" if tm < 0
                 else f"arrived {tm:.0f} min after scheduled departure") + " (scheduled runtime "
                f"{t.scheduled_runtime_min} min); not a real trip duration.",
                t, travel_min=round(tm, 1),
            )

    for route, rows in by_route.items():
        # same route + same scheduled departure: possible duplicate report of one trip
        seen: dict[str, Trip] = {}
        for t in rows:
            if t.scheduled_departure_raw in seen:
                o = seen[t.scheduled_departure_raw]
                add(
                    "duplicate_departure", "info",
                    f"same route and scheduled departure as {o.trip_id} "
                    f"(runtimes {o.scheduled_runtime_min} vs {t.scheduled_runtime_min}, arrivals "
                    f"{o.actual_arrival_raw} vs {t.actual_arrival_raw}); possibly a double report.",
                    t, other_trip_id=o.trip_id,
                )
            else:
                seen[t.scheduled_departure_raw] = t
        # consecutive rows (export order) with an identical arrival: possible stuck unit
        for a, b in zip(rows, rows[1:]):
            if a.actual_arrival_raw == b.actual_arrival_raw and not b.parse_errors:
                add(
                    "repeated_arrival", "info",
                    f"identical arrival {b.actual_arrival_raw} to the previous row {a.trip_id} "
                    f"(departures {a.scheduled_departure_raw} vs {b.scheduled_departure_raw}); "
                    "possible stuck device.",
                    b, other_trip_id=a.trip_id,
                )

        # robust outliers on lateness within the route
        rl = _route_lateness(route)
        if len(rl) >= 5:
            vals = [v for _, v in rl]
            med = statistics.median(vals)
            mad = statistics.median(abs(v - med) for v in vals) or 1.0
            for t, v in rl:
                dev = v - med
                if abs(dev) >= OUTLIER_MIN_ABS_MIN and abs(dev) / mad >= OUTLIER_MAD_K:
                    add(
                        "lateness_outlier", "warning",
                        f"lateness {v:+.0f} min vs route median {med:+.0f} (MAD {mad:.1f}); "
                        "could be a real incident or a bad reading.",
                        t, lateness_min=round(v, 1), route_median_min=round(med, 1),
                    )

            # route-days that sit far from the route's other days
            per_day: dict[str, list[float]] = defaultdict(list)
            for t, v in rl:
                per_day[t.day].append(v)
            for d, dv in sorted(per_day.items()):
                others = [v for od, ov in per_day.items() if od != d for v in ov]
                if not others:
                    continue
                dm, om = statistics.median(dv), statistics.median(others)
                if abs(dm - om) >= DAY_SHIFT_MIN:
                    add(
                        "route_day_shift", "warning",
                        f"median lateness {dm:+.0f} min on {d} ({len(dv)} trips) vs {om:+.0f} on the "
                        "route's other days; one day dominates this route's average.",
                        None, route=route, day=d, trips=len(dv),
                        day_median_min=round(dm, 1), other_days_median_min=round(om, 1),
                    )

    flags.sort(key=lambda f: (SEVERITY_RANK[f["severity"]], f.get("route", ""), f.get("day") or "", f.get("trip_id", "")))
    return tuple(flags)


def _flags_by_trip() -> dict[str, list[str]]:
    out: dict[str, list[str]] = defaultdict(list)
    for f in _all_flags():
        if "trip_id" in f:
            out[f["trip_id"]].append(f["rule"])
    return out


# --------------------------------------------------------------------------- tools


@mcp.tool()
def list_routes() -> dict[str, Any]:
    """List every route in the export with trip counts, days covered, how many rows are flagged
    (error / warning / info), and whether schedule_v2.csv has a revised runtime for it."""
    sched = revised_schedule()
    flag_counts: dict[str, dict[str, int]] = defaultdict(lambda: {"error": 0, "warning": 0, "info": 0})
    for f in _all_flags():
        if "route" in f:
            flag_counts[f["route"]][f["severity"]] += 1

    by_route: dict[str, list[Trip]] = defaultdict(list)
    for t in trips():
        by_route[t.route].append(t)

    routes = []
    for route in sorted(by_route):
        rows = by_route[route]
        routes.append({
            "route": route,
            "vehicle_series": sorted({t.vehicle_series for t in rows}),
            "trips": len(rows),
            "days": sorted({t.day for t in rows if t.day}),
            "unparseable_rows": sum(1 for t in rows if t.parse_errors),
            "flags": flag_counts[route],
            "revised_schedule": sched.get(route),
        })
    days = sorted({t.day for t in trips() if t.day})
    return {
        "source": TRIPS_CSV.name,
        "total_trips": len(trips()),
        "week": {"from": days[0], "to": days[-1]} if days else None,
        "routes": routes,
    }


@mcp.tool()
def get_trips(route: str, day: str, include_flagged: bool = True) -> dict[str, Any]:
    """Get the trips on one route for one day, sorted by scheduled departure.

    route: route code, e.g. "R-12" (also accepts "12" or "r12").
    day:   "YYYY-MM-DD" or a weekday name within the export's week, e.g. "Wed".
    include_flagged: set false to drop rows with error-severity flags.

    Each trip has travel_min (arrival in IST minus scheduled departure), lateness_min against the
    export's scheduled_runtime_min, lateness_vs_revised_min where schedule_v2.csv covers the route
    and the day is on or after its effective_date (null otherwise), and the ids of any flags raised on it. A summary gives count, median, mean and p90 lateness over
    the rows without error flags."""
    r = _norm_route(route)
    d = _norm_day(day)
    known = {t.route for t in trips()}
    if r not in known:
        raise ValueError(f"unknown route {route!r}; known routes: {', '.join(sorted(known))}")

    sched = revised_schedule().get(r)
    # the revised runtime only exists from its effective date; earlier days have no revised baseline
    revised = sched["revised_runtime_min"] if sched and d >= sched["effective_date"] else None
    flags = _flags_by_trip()
    errors = {f["trip_id"] for f in _all_flags() if f["severity"] == "error" and "trip_id" in f}

    rows = sorted(
        (t for t in trips() if t.route == r and t.day == d),
        key=lambda t: t.scheduled_departure_raw,
    )
    out = []
    for t in rows:
        if not include_flagged and t.trip_id in errors:
            continue
        late = t.lateness(t.scheduled_runtime_min)
        out.append({
            "trip_id": t.trip_id,
            "vehicle_series": t.vehicle_series,
            "scheduled_departure": t.scheduled_departure_raw,
            "scheduled_runtime_min": t.scheduled_runtime_min,
            "actual_arrival": t.actual_arrival_raw,
            "tz_offset": t.tz_offset,
            "arrival_ist": t.arrival_ist.strftime(TS_FMT) if t.arrival_ist else None,
            "travel_min": None if t.travel_min is None else round(t.travel_min, 1),
            "lateness_min": None if late is None else round(late, 1),
            "lateness_vs_revised_min": (
                None if revised is None or t.travel_min is None else round(t.travel_min - revised, 1)
            ),
            "flags": flags.get(t.trip_id, []),
        })

    clean = [x["lateness_min"] for x in out if x["lateness_min"] is not None and x["trip_id"] not in errors]
    summary: dict[str, Any] = {"trips": len(out), "trips_used_for_stats": len(clean)}
    if clean:
        q = sorted(clean)
        summary.update(
            median_lateness_min=round(statistics.median(q), 1),
            mean_lateness_min=round(statistics.fmean(q), 1),
            p90_lateness_min=round(q[min(len(q) - 1, int(0.9 * len(q)))], 1),
            max_lateness_min=round(q[-1], 1),
        )
    return {"route": r, "day": d, "revised_schedule": sched, "summary": summary, "trips": out}


@mcp.tool()
def flag_suspicious(
    route: str | None = None,
    day: str | None = None,
    min_severity: str = "info",
    rule: str | None = None,
    limit: int = 200,
) -> dict[str, Any]:
    """Flag rows that look wrong, each with a rule id, severity and reason.

    Rules:
      unparseable             (error)   a timestamp/number does not parse, e.g. minute 60
      implausible_travel_time (error)   arrival < 15 min after scheduled departure
      non_ist_offset          (warning) device stamped a non +05:30 offset; arrival is converted to IST
      lateness_outlier        (warning) lateness >= 30 min and >= 5 MADs from the route's median
      route_day_shift         (warning) one day's median lateness differs from the route's other days by >= 20 min
      duplicate_departure     (info)    same route and scheduled departure as another row
      repeated_arrival        (info)    identical arrival to the previous row on the same route

    Filters: route ("R-12"), day ("YYYY-MM-DD" or weekday), min_severity ("error" | "warning" |
    "info"), rule (one of the ids above). limit caps the rows returned; counts cover everything."""
    if min_severity not in SEVERITY_RANK:
        raise ValueError("min_severity must be 'error', 'warning' or 'info'")
    r = _norm_route(route) if route else None
    d = _norm_day(day) if day else None
    sel = [
        f for f in _all_flags()
        if SEVERITY_RANK[f["severity"]] <= SEVERITY_RANK[min_severity]
        and (r is None or f.get("route") == r)
        and (d is None or f.get("day") == d)
        and (rule is None or f["rule"] == rule)
    ]
    counts: dict[str, int] = defaultdict(int)
    for f in sel:
        counts[f["rule"]] += 1
    return {
        "filters": {"route": r, "day": d, "min_severity": min_severity, "rule": rule},
        "total": len(sel),
        "by_rule": dict(sorted(counts.items())),
        "flags": sel[: max(0, limit)],
        "truncated": len(sel) > limit,
    }


if __name__ == "__main__":
    mcp.run()
