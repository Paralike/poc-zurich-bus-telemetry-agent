"""Offline data preparation: raw ZTBus CSVs + GTFS -> compact, schedule-matched tables.

    python -m monitoring.data

Produces in data/cache/:
    bins.parquet      one row per vehicle and 10 s (speed, GPS, doors, power)
    stops.parquet     stop events, matched to a scheduled trip, with the delay in seconds
    schedule.parquet  stop-by-stop timetable of every matched trip
    shapes.parquet    route geometry of every matched trip
    weather.parquet   hourly observations (only if data/weather exists)
"""
import math
from collections import defaultdict

import duckdb
import pandas as pd

from .config import BIN_S, CACHE, DATA, ROUTES, TIMEZONE

ROUTE_LIST = ",".join(f"'{r}'" for r in ROUTES)


def extract_telemetry(con):
    """Reduce the 1 Hz mission files to 10 s bins and stop events (single scan)."""
    src = f"""read_csv('{(DATA / 'ZTBus').as_posix()}/*.csv', header=true, all_varchar=true)"""
    con.execute(f"""
        CREATE TEMP TABLE raw AS
        SELECT mission_code AS mission, time_unix::BIGINT AS t,
               try_cast(odometry_vehicleSpeed AS FLOAT) AS v,
               degrees(try_cast(gnss_latitude AS DOUBLE)) AS lat,
               degrees(try_cast(gnss_longitude AS DOUBLE)) AS lon,
               (status_doorIsOpen = 'true')::INT::FLOAT AS door,
               (status_gridIsAvailable = 'true')::INT::FLOAT AS grid,
               try_cast(electric_powerDemand AS FLOAT) / 1000 AS kw,
               nullif(itcs_busRoute, '') AS route,
               nullif(itcs_stopName, '') AS stop,
               try_cast(itcs_numberOfPassengers AS FLOAT) AS pax
        FROM {src}""")
    con.execute(f"""
        COPY (SELECT mission, t // {BIN_S} * {BIN_S} AS t, avg(v)::FLOAT AS v,
                     avg((v < 0.5)::INT)::FLOAT AS still, last(lat ORDER BY t) AS lat,
                     last(lon ORDER BY t) AS lon, avg(door)::FLOAT AS door,
                     avg(grid)::FLOAT AS grid, avg(kw)::FLOAT AS kw
              FROM raw GROUP BY ALL ORDER BY mission, t)
        TO '{(CACHE / 'bins.parquet').as_posix()}' (FORMAT parquet)""")
    return con.execute("""
        SELECT mission, t, regexp_replace(route, '\\.0$', '') AS route, stop, pax
        FROM raw WHERE stop IS NOT NULL AND route IS NOT NULL ORDER BY mission, t""").df()


def load_timetable(con, year):
    """Return {service_id: rule}, and {(route): [trip, ...]} for one timetable year."""
    g = (DATA / "GTFS" / f"{year}_google_transit").as_posix()
    rd = lambda f: f"read_csv('{g}/{f}.txt', header=true, all_varchar=true)"
    cal = con.execute(f"SELECT * FROM {rd('calendar')}").df()
    days = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
    services = {r.service_id: dict(week=[getattr(r, d) == "1" for d in days],
                                   start=r.start_date, end=r.end_date, add=set(), drop=set())
                for r in cal.itertuples()}
    for r in con.execute(f"SELECT service_id, date, exception_type FROM {rd('calendar_dates')}").fetchall():
        s = services.setdefault(r[0], dict(week=[False] * 7, start="0", end="0", add=set(), drop=set()))
        s["add" if r[2] == "1" else "drop"].add(r[1])
    rows = con.execute(f"""
        SELECT r.route_short_name, t.trip_id, t.service_id, t.trip_headsign, t.shape_id,
               list(s.stop_name ORDER BY st.stop_sequence::INT),
               list(st.departure_time ORDER BY st.stop_sequence::INT),
               list(s.stop_lat::DOUBLE ORDER BY st.stop_sequence::INT),
               list(s.stop_lon::DOUBLE ORDER BY st.stop_sequence::INT)
        FROM {rd('trips')} t JOIN {rd('routes')} r USING (route_id)
        JOIN {rd('stop_times')} st USING (trip_id) JOIN {rd('stops')} s USING (stop_id)
        WHERE r.route_short_name IN ({ROUTE_LIST}) GROUP BY ALL""").fetchall()
    trips = defaultdict(list)
    for route, trip, service, head, shape, names, deps, lats, lons in rows:
        secs = [int(h) * 3600 + int(m) * 60 + int(s) for h, m, s in (d.split(":") for d in deps)]
        trips[route].append(dict(id=f"{year}:{trip}", service=service, head=head, names=names,
                                 shape=f"{year}:{shape}", secs=secs, lats=lats, lons=lons))
    return services, trips


def runs_on(service, day):
    d = day.strftime("%Y%m%d")
    if d in service["drop"]:
        return False
    return d in service["add"] or (service["start"] <= d <= service["end"] and service["week"][day.weekday()])


def match_run(events, i, trips):
    """Best scheduled trip for the stop events starting at i.

    The trip covering the most consecutive stops wins (a bus may skip stops but never visits
    them out of order); ties go to the most plausible start. Leaving early is much rarer than
    leaving late, so an early start costs three times as much.
    """
    best = None
    for trip in trips:
        names, secs = trip["names"], trip["secs"]
        try:
            j = names.index(events[i][1])
        except ValueError:
            continue
        start = events[i][0] - secs[j]
        if not -300 <= start <= 1200:
            continue
        hits, k, prev = [(i, j)], i + 1, events[i][0]
        while k < len(events) and events[k][0] - prev < 1500:
            if events[k][1] == names[j]:             # repeated record at the same stop
                prev, k = events[k][0], k + 1
                continue
            nxt = next((n for n in range(j + 1, min(j + 4, len(names))) if names[n] == events[k][1]), None)
            if nxt is None:
                break
            j = nxt
            hits.append((k, j))
            prev, k = events[k][0], k + 1
        early = [events[a][0] - secs[b] for a, b in hits[:3]]
        offset = sorted(early)[len(early) // 2]
        cost = offset if offset >= 0 else -3 * offset
        key = (-len(hits), cost)
        if best is None or key < best[0]:
            best = (key, trip, hits)
    return best and best[1:]


def match_missions(stops, con):
    """Attach trip, stop sequence and delay to every stop event that fits the timetable."""
    timetables, out, sched = {}, [], {}
    local = pd.to_datetime(stops.t, unit="s", utc=True).dt.tz_convert(TIMEZONE)
    stops = stops.assign(day=local.dt.date, year=local.dt.year, month=local.dt.month, dom=local.dt.day)
    stops = stops[stops.route.isin(ROUTES)]
    active = {}
    for mission, grp in stops.groupby("mission", sort=True):
        day = grp.day.iloc[0]
        # The yearly timetable changes on the second Saturday/Sunday of December.
        year = day.year + (day.month == 12 and day.day >= {2019: 15, 2020: 13, 2021: 12}.get(day.year, 32))
        if year not in timetables:
            print(f"  loading GTFS {year}", flush=True)
            timetables[year] = load_timetable(con, year)
        services, trips = timetables[year]
        midnight = int(pd.Timestamp(day, tz=TIMEZONE).timestamp())
        for route, rg in grp.groupby("route", sort=False):
            key = (day, route)
            if key not in active:
                active[key] = [t for t in trips[route] if runs_on(services[t["service"]], day)]
            events = [(int(t) - midnight, s, p) for t, s, p in zip(rg.t, rg.stop, rg.pax)]
            i = 0
            while i < len(events) - 1:
                m = match_run(events, i, active[key])
                if not m or len(m[1]) < 4:
                    i += 1
                    continue
                trip, hits = m
                sched[trip["id"]] = trip | {"route": route}
                last = len(trip["names"]) - 1
                for a, b in hits:
                    if b == last:   # recorded on departure, so it contains the layover: not a delay
                        continue
                    t, name, pax = events[a]
                    out.append((mission, midnight + t, midnight, route, trip["id"], b, name, pax, t - trip["secs"][b]))
                i = hits[-1][0] + (hits[-1][1] != last)
    cols = ["mission", "t", "midnight", "route", "trip", "seq", "stop", "pax", "delay"]
    matched = pd.DataFrame(out, columns=cols)
    rows = [(s["id"], s["route"], s["head"], s["shape"], n, name, sec, la, lo) for s in sched.values()
            for n, (name, sec, la, lo) in enumerate(zip(s["names"], s["secs"], s["lats"], s["lons"]))]
    schedule = pd.DataFrame(rows, columns=["trip", "route", "headsign", "shape", "seq", "stop", "sec", "lat", "lon"])
    return matched, schedule


def export_shapes(con, schedule):
    parts = []
    for year in sorted({s.split(":")[0] for s in schedule["shape"].unique()}):
        g = (DATA / "GTFS" / f"{year}_google_transit").as_posix()
        parts.append(f"""SELECT '{year}:' || shape_id AS shape, shape_pt_sequence::INT AS n,
                     shape_pt_lat::DOUBLE AS lat, shape_pt_lon::DOUBLE AS lon
                     FROM read_csv('{g}/shapes.txt', header=true, all_varchar=true)""")
    con.execute(f"""COPY (SELECT * FROM ({' UNION ALL '.join(parts)})
                    WHERE shape IN (SELECT DISTINCT shape FROM schedule) ORDER BY shape, n)
                    TO '{(CACHE / 'shapes.parquet').as_posix()}' (FORMAT parquet)""")


def export_weather(con):
    if not any((DATA / "weather").glob("*.json")):
        print("No weather files: weather features stay empty.")
        return
    con.execute(f"""COPY (
        SELECT valid_time_gmt // 3600 AS hour, avg((temp - 32) / 1.8)::FLOAT AS temp_c,
               avg(wspd * 1.609)::FLOAT AS wind_kmh, any_value(wx_phrase) AS phrase,
               max(wx_phrase ILIKE '%rain%' OR wx_phrase ILIKE '%drizzle%')::INT AS rain,
               max(wx_phrase ILIKE '%snow%' OR wx_phrase ILIKE '%freezing%')::INT AS snow
        FROM (SELECT unnest(observations, recursive := true)
              FROM read_json('{(DATA / 'weather').as_posix()}/*.json', maximum_object_size=100000000))
        GROUP BY 1 ORDER BY 1) TO '{(CACHE / 'weather.parquet').as_posix()}' (FORMAT parquet)""")


def haversine_m(lat1, lon1, lat2, lon2):
    p = math.pi / 180
    a = (math.sin((lat2 - lat1) * p / 2) ** 2
         + math.cos(lat1 * p) * math.cos(lat2 * p) * math.sin((lon2 - lon1) * p / 2) ** 2)
    return 12742000 * math.asin(math.sqrt(a))


def main():
    CACHE.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute(f"SET temp_directory='{CACHE.as_posix()}/tmp'; SET memory_limit='12GB'")
    raw_stops = CACHE / "raw_stops.parquet"
    if not (CACHE / "bins.parquet").exists() or not raw_stops.exists():
        print("Scanning raw telemetry ...", flush=True)
        stops = extract_telemetry(con)
        con.execute(f"COPY stops TO '{raw_stops.as_posix()}' (FORMAT parquet)")
        con.execute("DROP TABLE raw")
    stops = con.execute(f"FROM '{raw_stops.as_posix()}' ORDER BY mission, t").df()
    print(f"{len(stops):,} stop events; matching to the timetable ...", flush=True)
    matched, schedule = match_missions(stops, con)
    con.execute(f"COPY matched TO '{(CACHE / 'stops.parquet').as_posix()}' (FORMAT parquet)")
    con.execute(f"COPY schedule TO '{(CACHE / 'schedule.parquet').as_posix()}' (FORMAT parquet)")
    export_shapes(con, schedule)
    export_weather(con)
    on_routes = stops.route.isin(ROUTES).sum()
    print(f"matched {len(matched):,} of {on_routes:,} events on modelled routes "
          f"({len(matched) / on_routes:.1%}); delay quantiles (s):")
    print(matched.groupby("route").delay.describe(percentiles=[.05, .5, .9, .95, .99]).round().to_string())


if __name__ == "__main__":
    main()
