# Decision record: route lateness, week of 3–9 Aug 2026

**For:** Priya, Ops Lead (Mumbai North) · **Data:** `trips.csv` (5,292 trips, 40 routes), `schedule_v2.csv`, `ops_log.txt`
**Tool:** `cityflo-trips` MCP server (`trips_server.py`); every number here comes from its `list_routes`, `get_trips` and `flag_suspicious` tools.

## Verdict

**Three routes were late this week. Worst first: R-14, R-35, R-33.** The other 37 routes were on time.

| | Route | Why it's late | Trips >10 min late | Median lateness |
|---|---|---|---|---|
| 1 | **R-14** | Late on both tests | 23.7% (28 of 118) | +8 min |
| 2 | **R-35** | 10-minute test; every one of its 19 trips on Wed 5 Aug ran 36–61 min late (weather noted separately, see call 3) | 15.9% (21 of 132) | +2 min |
| 3 | **R-33** | Median test; about half its trips (49 of 104) were more than 5 min late | 7.7% (8 of 104) | +5 min |

**On time does not mean no problems.** A route marked on time simply doesn't meet the lateness criteria below. **R-26 is kept under observation:** its median is +4 min (one minute short of the line), and 43% of its trips (44) were more than 5 minutes late. See call 1.

**Lateness of a trip** = arrival (converted to IST) − (scheduled departure + the export's `scheduled_runtime_min`), in minutes. Positive means late.

---

## Call 1: what counts as late, and how routes are ranked

**The rule.** A route is **late** for the week if *either*:
- its **median** trip lateness is **5 minutes or more**, or
- **at least 10%** of its trips were **more than 10 minutes late**.

Rank all routes by the share of trips more than 10 minutes late, highest first; break ties by median. Error rows are left out (see call 4). Both tests are needed because a route can fail riders in two different ways: a few minutes late on most trips, or badly late on some of them. Neither should be ignored.

**The case it breaks on.** **R-35.** It's late only because of Wednesday 5 Aug. Its 19 trips that day ran a median of +52 min, against about +1 on every other day, on a day the ops log records waterlogging and a festival surge. So R-35's depot head can lose the on-time incentive for delays that were probably outside his control. We keep the rule because it measures what riders experienced, and *who is responsible* is a separate question (call 3 handles it with a cause note, not by changing the numbers).

**A second edge: R-33 sits exactly on the median line** (+5.0). Under "more than 5" it would be on time and out of the worst three. We keep "5 or more": small delays become a problem when they happen regularly, and R-33 had 49 trips more than 5 minutes late. On the other test it's 3 trips short of the line (8 over 10 minutes; 11 would reach 10%).

**A third edge: R-26 is on time with a pattern close to R-33's.** R-26 has a median of +4 min and 44 trips (43%) more than 5 minutes late; R-33 has +5 and 49 trips (47%). R-37 (+4, 40%) and R-31 (+4, 33%) are similar. We keep the line at 5 minutes for every route. Their delay patterns are similar, but changing the threshold for one route would make the evaluation inconsistent. R-26 is kept under observation instead. Being on time here doesn't mean it has no performance issues; it means it doesn't meet the selected lateness criteria.

**The cost, and who pays.**
- **Three depot heads lose the on-time incentive** (R-14, R-35, R-33), out of 40 routes.
- **Clearing R-35 instead** (median-only rule) would leave 21 trips more than 10 minutes late unrecognised, 19 of them on the rainy Wednesday. That cost falls on the refund queue and app ratings.
- **Clearing R-33 instead** (10-minute-only rule) would ignore 49 trips more than 5 minutes late.

**What would change our mind.** Passenger feedback or historical data showing that delays of around 5 minutes don't significantly affect riders. Or an agreed service standard that sets different thresholds; we'd adopt it.

## Call 2: R-14 is measured against the export's runtimes, not REC-114

**The rule.** REC-114 applies to "trips on the 4xx vehicle series". We apply the revised timetable only to trips whose vehicle is shown to be 4xx. No trip in this export is: every R-14 trip has `vehicle_series` = `14` (all 5,292 rows carry a two-digit series equal to their route number). R-14 is therefore measured against `scheduled_runtime_min`, like every other route.

**The case it breaks on.** DATA_GUIDE defines `vehicle_series` as the *last two digits* of the vehicle class, so a class-414 bus would also appear as `14`. If R-14 does run 4xx buses, this rule ignores a signed-off directive. We keep it because applying a directive whose condition can't be confirmed could give misleading results. The only link between R-14 and REC-114 is a note on a route row in `schedule_v2.csv`, not a vehicle record.

**The cost, and who pays.** Small, because **R-14 is late either way.**

| R-14 against | Median | Trips >10 min late | Verdict | Rank |
|---|---|---|---|---|
| Export runtimes (our rule) | +8 | 23.7% (28) | Late | 1 |
| Revised 53 min from 5 Aug | +4 | 15.3% (18) | Late | 2, behind R-35 |

The only thing this call changes is whether R-14 or R-35 is ranked first. R-14's depot head loses the incentive under both. Note also that the revised runtime gives every trip 53 minutes when the export plans them at 35–55. That makes 41 of R-14's 85 trips from Wed–Sun look early, one by 18 minutes.

**What would change our mind.** An official vehicle record confirming that R-14's buses belong to the 4xx series. We would then reconsider using the revised timetable.

## Call 3: R-35's Wednesday is kept as real lateness, with the weather noted

**The rule.** A trip is removed only when its data is shown to be wrong (call 4). A day of unusually late trips stays in when its rows are clean. A probable cause is recorded beside the verdict, not subtracted from it.

**The case it breaks on.** R-35 on 5 Aug: trips T1-04505 to T1-04523, every one +36 to +61 min. All 19 rows parse, carry `+05:30` and show plausible travel times (72–110 min). The ops log has "SV Road waterlogged, western corridor diverted ~35min all AM" and an 18:20 festival surge. But it doesn't name R-35, and it doesn't explain the midday trips, which were just as late. We keep the trips because no data error has been shown, and removing them would ignore delays riders actually experienced.

**Cause note for the review:** R-35's verdict rests on one day. Without 5 Aug, R-35 has a median of +1 and 1.8% of trips over 10 min, and would be on time. The probable cause is weather/traffic on 5 Aug. Whether R-35's depot head is exempted from the incentive penalty is a responsibility decision for the review, made in the open.

**The cost, and who pays.** R-35's depot head carries a late verdict for what was probably a weather day. The alternative, dropping the day, would clear the route riders stood in the rain for. That leaves 19 trips at about +50 min unrecognised, and the cost lands on the refund queue and app ratings.

**What would change our mind.** Reliable evidence that the recorded delays were caused by incorrect timestamps or a device fault rather than actual delays. We would then reconsider including Wednesday's data; removing it clears R-35. Evidence of that kind could be:
- a device-fault record for R-35's bus;
- a second source showing normal times that day;
- no complaint or refund tickets for R-35 on 5 Aug despite 19 trips about 50 minutes late.

## Call 4: bad rows

**The rule.** Two kinds of rows are left out of every statistic, as errors:
- **24 unparseable rows:** arrival time `08:60`.
- **18 implausible trips:** arrival less than 15 minutes after scheduled departure. In fact all 18 arrive 5 minutes *before* their scheduled departure, which is impossible.

We exclude them because invalid timestamps and impossible trip durations would distort the analysis. Every excluded row is listed by trip ID in the appendix, so the exclusions are transparent and can be checked.

One row stamped `+00:00` (T1-02864, R-23) is converted to IST and kept. Rows flagged only as warnings or info (outliers, duplicate departures, repeated arrivals) are kept.

**The case it breaks on, and the cost.** Leaving the implausible rows *in* would move no route across either line. R-33 stays at +5.0, and R-14 and R-35 stay above 10%. So this call costs nothing in verdicts; it only keeps impossible values out of the statistics.

**What would change our mind.** A device-team explanation of the 18 early-arrival rows showing what they really record. For example, if departure and arrival were swapped or the departure time was wrong, the rows could be corrected and counted.

## Data retention (directive a)

No rider phone numbers or complaint text appear in any tool output or in this record. `trips.csv` contains none. The one complaint in `ops_log.txt` is referred to by category ("AC complaint", Thu) only.

## Re-running on next week's data

`TRIPS_CSV=path/to/next_week.csv uv run trips_server.py`, then apply calls 1–4 as written. No threshold here was tuned to this week's routes.

## All routes

| Rank | Route | Verdict | Median (min) | Trips >10 min | Trips >5 min | p90 (min) | Trips counted |
|---|---|---|---|---|---|---|---|
| 1 | R-14 | **Late** (both tests) | +8 | 23.7% (28) | 72% (85) | +14 | 118 |
| 2 | R-35 | **Late** (10-min test) | +2 | 15.9% (21) | 24% (32) | +50 | 132 |
| 3 | R-33 | **Late** (median test) | +5 | 7.7% (8) | 47% (49) | +10 | 104 |
| 4 | R-37 | On time | +4 | 4.8% (5) | 40% (42) | +9 | 105 |
| 5 | R-17 | On time | +3 | 4.8% (7) | 28% (41) | +8 | 147 |
| 6 | R-26 | On time | +4 | 3.9% (4) | 43% (44) | +9 | 103 |
| 7 | R-27 | On time | +2 | 3.5% (5) | 22% (32) | +8 | 143 |
| 8 | R-20 | On time | +2 | 3.4% (5) | 17% (24) | +7 | 145 |
| 9 | R-15 | On time | +3 | 3.4% (4) | 21% (25) | +8 | 119 |
| 10 | R-11 | On time | +2 | 2.9% (4) | 17% (23) | +8 | 137 |
| 11 | R-05 | On time | +2 | 2.9% (3) | 19% (20) | +7 | 105 |
| 12 | R-09 | On time | +2 | 2.7% (4) | 23% (33) | +8 | 146 |
| 13 | R-22 | On time | +2 | 2.7% (3) | 16% (18) | +6 | 112 |
| 14 | R-25 | On time | +1 | 2.2% (3) | 14% (20) | +7 | 139 |
| 15 | R-38 | On time | +1 | 2.1% (3) | 16% (24) | +7 | 146 |
| 16 | R-24 | On time | +1 | 2.1% (3) | 11% (16) | +6 | 146 |
| 17 | R-07 | On time | +3 | 2.0% (3) | 22% (32) | +8 | 147 |
| 18 | R-40 | On time | +3 | 2.0% (3) | 22% (33) | +7 | 152 |
| 19 | R-01 | On time | +1 | 2.0% (3) | 8% (13) | +5 | 153 |
| 20 | R-18 | On time | +2 | 1.9% (3) | 21% (32) | +7 | 154 |
| 21 | R-39 | On time | +2 | 1.9% (3) | 16% (25) | +6 | 154 |
| 22 | R-12 | On time | +2 | 1.8% (2) | 13% (15) | +6 | 112 |
| 23 | R-19 | On time | +3 | 1.6% (2) | 18% (23) | +7 | 125 |
| 24 | R-08 | On time | +3 | 1.6% (2) | 21% (26) | +7 | 126 |
| 25 | R-10 | On time | +1 | 1.6% (2) | 14% (18) | +7 | 126 |
| 26 | R-34 | On time | +3 | 0.8% (1) | 23% (28) | +8 | 124 |
| 27 | R-32 | On time | +1 | 0.8% (1) | 16% (21) | +7 | 133 |
| 28 | R-30 | On time | -1 | 0.7% (1) | 7% (11) | +5 | 147 |
| 29 | R-28 | On time | +1 | 0.7% (1) | 10% (15) | +5 | 151 |
| 30 | R-31 | On time | +4 | 0.0% (0) | 33% (37) | +8 | 112 |
| 31 | R-21 | On time | +2 | 0.0% (0) | 21% (26) | +7 | 124 |
| 32 | R-03 | On time | +2 | 0.0% (0) | 20% (21) | +7 | 103 |
| 33 | R-02 | On time | +2 | 0.0% (0) | 14% (15) | +6 | 105 |
| 34 | R-36 | On time | +1 | 0.0% (0) | 10% (13) | +5 | 132 |
| 35 | R-04 | On time | +0 | 0.0% (0) | 10% (14) | +5 | 144 |
| 36 | R-23 | On time | +0 | 0.0% (0) | 6% (8) | +5 | 132 |
| 37 | R-16 | On time | +0 | 0.0% (0) | 5% (7) | +4 | 146 |
| 38 | R-13 | On time | -1 | 0.0% (0) | 6% (8) | +5 | 133 |
| 39 | R-29 | On time | -1 | 0.0% (0) | 4% (6) | +4 | 151 |
| 40 | R-06 | On time | -2 | 0.0% (0) | 5% (6) | +4 | 117 |

## Appendix: the 42 excluded rows

Left out of every statistic above (call 4). Source: `flag_suspicious(min_severity="error")`.

| # | Trip | Route | Day | Scheduled departure | Reported arrival | Reason |
|---|---|---|---|---|---|---|
| 1 | T1-00361 | R-03 | 2026-08-09 | 2026-08-09 20:22 | 2026-08-09 20:17 | Arrives 5 min before its scheduled departure |
| 2 | T1-00392 | R-04 | 2026-08-04 | 2026-08-04 10:55 | 2026-08-04 10:50 | Arrives 5 min before its scheduled departure |
| 3 | T1-00417 | R-04 | 2026-08-05 | 2026-08-05 18:23 | 2026-08-05 18:18 | Arrives 5 min before its scheduled departure |
| 4 | T1-00673 | R-06 | 2026-08-06 | 2026-08-06 10:47 | 2026-08-06 10:42 | Arrives 5 min before its scheduled departure |
| 5 | T1-01111 | R-09 | 2026-08-07 | 2026-08-07 19:30 | 2026-08-07 19:25 | Arrives 5 min before its scheduled departure |
| 6 | T1-01303 | R-11 | 2026-08-04 | 2026-08-04 07:22 | 2026-08-04 07:17 | Arrives 5 min before its scheduled departure |
| 7 | T1-01419 | R-11 | 2026-08-09 | 2026-08-09 06:47 | 2026-08-09 06:42 | Arrives 5 min before its scheduled departure |
| 8 | T1-01691 | R-14 | 2026-08-04 | 2026-08-04 08:55 | 2026-08-04 08:50 | Arrives 5 min before its scheduled departure |
| 9 | T1-02488 | R-20 | 2026-08-03 | 2026-08-03 21:56 | 2026-08-03 21:51 | Arrives 5 min before its scheduled departure |
| 10 | T1-02697 | R-21 | 2026-08-06 | 2026-08-06 21:10 | 2026-08-06 21:05 | Arrives 5 min before its scheduled departure |
| 11 | T1-02730 | R-21 | 2026-08-08 | 2026-08-08 06:18 | 2026-08-08 06:13 | Arrives 5 min before its scheduled departure |
| 12 | T1-03142 | R-24 | 2026-08-09 | 2026-08-09 08:37 | 2026-08-09 08:32 | Arrives 5 min before its scheduled departure |
| 13 | T1-03377 | R-26 | 2026-08-09 | 2026-08-09 11:58 | 2026-08-09 11:53 | Arrives 5 min before its scheduled departure |
| 14 | T1-03491 | R-27 | 2026-08-07 | 2026-08-07 12:04 | 2026-08-07 11:59 | Arrives 5 min before its scheduled departure |
| 15 | T1-03636 | R-28 | 2026-08-07 | 2026-08-07 07:27 | 2026-08-07 07:22 | Arrives 5 min before its scheduled departure |
| 16 | T1-04381 | R-34 | 2026-08-05 | 2026-08-05 06:14 | 2026-08-05 06:09 | Arrives 5 min before its scheduled departure |
| 17 | T1-04540 | R-35 | 2026-08-06 | 2026-08-06 20:00 | 2026-08-06 19:55 | Arrives 5 min before its scheduled departure |
| 18 | T1-05264 | R-40 | 2026-08-08 | 2026-08-08 17:03 | 2026-08-08 16:58 | Arrives 5 min before its scheduled departure |
| 19 | T1-00136 | R-01 | 2026-08-09 | 2026-08-09 16:51 | 2026-08-09 08:60 | Arrival time has minute 60 (not a valid time) |
| 20 | T1-00352 | R-03 | 2026-08-09 | 2026-08-09 16:33 | 2026-08-09 08:60 | Arrival time has minute 60 (not a valid time) |
| 21 | T1-00470 | R-04 | 2026-08-08 | 2026-08-08 10:02 | 2026-08-08 08:60 | Arrival time has minute 60 (not a valid time) |
| 22 | T1-00734 | R-06 | 2026-08-09 | 2026-08-09 18:29 | 2026-08-09 08:60 | Arrival time has minute 60 (not a valid time) |
| 23 | T1-01372 | R-11 | 2026-08-07 | 2026-08-07 10:28 | 2026-08-07 08:60 | Arrival time has minute 60 (not a valid time) |
| 24 | T1-02034 | R-16 | 2026-08-09 | 2026-08-09 20:18 | 2026-08-09 08:60 | Arrival time has minute 60 (not a valid time) |
| 25 | T1-02470 | R-19 | 2026-08-09 | 2026-08-09 20:26 | 2026-08-09 08:60 | Arrival time has minute 60 (not a valid time) |
| 26 | T1-02585 | R-20 | 2026-08-08 | 2026-08-08 16:51 | 2026-08-08 08:60 | Arrival time has minute 60 (not a valid time) |
| 27 | T1-02930 | R-23 | 2026-08-06 | 2026-08-06 19:06 | 2026-08-06 08:60 | Arrival time has minute 60 (not a valid time) |
| 28 | T1-03274 | R-25 | 2026-08-09 | 2026-08-09 11:08 | 2026-08-09 08:60 | Arrival time has minute 60 (not a valid time) |
| 29 | T1-03297 | R-26 | 2026-08-03 | 2026-08-03 18:19 | 2026-08-03 08:60 | Arrival time has minute 60 (not a valid time) |
| 30 | T1-03396 | R-27 | 2026-08-03 | 2026-08-03 18:47 | 2026-08-03 08:60 | Arrival time has minute 60 (not a valid time) |
| 31 | T1-03414 | R-27 | 2026-08-04 | 2026-08-04 21:37 | 2026-08-04 08:60 | Arrival time has minute 60 (not a valid time) |
| 32 | T1-03490 | R-27 | 2026-08-07 | 2026-08-07 20:29 | 2026-08-07 08:60 | Arrival time has minute 60 (not a valid time) |
| 33 | T1-03641 | R-28 | 2026-08-07 | 2026-08-07 06:29 | 2026-08-07 08:60 | Arrival time has minute 60 (not a valid time) |
| 34 | T1-03669 | R-28 | 2026-08-09 | 2026-08-09 09:57 | 2026-08-09 08:60 | Arrival time has minute 60 (not a valid time) |
| 35 | T1-03716 | R-29 | 2026-08-04 | 2026-08-04 20:18 | 2026-08-04 08:60 | Arrival time has minute 60 (not a valid time) |
| 36 | T1-03733 | R-29 | 2026-08-04 | 2026-08-04 06:30 | 2026-08-04 08:60 | Arrival time has minute 60 (not a valid time) |
| 37 | T1-03822 | R-29 | 2026-08-09 | 2026-08-09 13:27 | 2026-08-09 08:60 | Arrival time has minute 60 (not a valid time) |
| 38 | T1-04337 | R-33 | 2026-08-09 | 2026-08-09 16:49 | 2026-08-09 08:60 | Arrival time has minute 60 (not a valid time) |
| 39 | T1-04466 | R-34 | 2026-08-09 | 2026-08-09 06:30 | 2026-08-09 08:60 | Arrival time has minute 60 (not a valid time) |
| 40 | T1-04646 | R-36 | 2026-08-05 | 2026-08-05 19:19 | 2026-08-05 08:60 | Arrival time has minute 60 (not a valid time) |
| 41 | T1-04846 | R-38 | 2026-08-03 | 2026-08-03 09:19 | 2026-08-03 08:60 | Arrival time has minute 60 (not a valid time) |
| 42 | T1-05210 | R-40 | 2026-08-06 | 2026-08-06 11:14 | 2026-08-06 08:60 | Arrival time has minute 60 (not a valid time) |
