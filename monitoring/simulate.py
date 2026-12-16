"""Run the whole system on the replayed fleet and write everything the website and video need.

    python -m monitoring.simulate [--llm]

Output in simulation/output/: run.js (website data), summary.json, triggers.jsonl, alerts.jsonl,
knowledge_base.json and one Markdown report per incident.
"""
import argparse
import datetime as dt
import json
import shutil
from zoneinfo import ZoneInfo

from .agent import DATA_RULES, History, InvestigationAgent, OfflineBulletins, report_markdown, rule_order
from .config import BIN_S, HORIZON_S, MODEL_CARD, OUTPUT, TIMEZONE
from .model import DisruptionModel, load_weather
from .pipeline import RealtimePipeline
from .replay import BULLETINS, END, FAULTS, FLEET, START, WARMUP, RouteGeometry, build_streams, corrupt_features
from .rules import RULES
from .stream import Timetable

APPROVAL_DELAY_S = 900      # the simulated on-call engineer approves a proposed fix after 15 min
FAULT_TAIL_S = {"road_block": 2400, "features_zero": 1500}      # how long a fault keeps causing triggers
DATA_FAULTS = ("stale", "missing", "gps_jump", "detour")


def clock(t):
    return f"{t // 3600:02d}:{t % 3600 // 60:02d}:{t % 60:02d}"


def attribute(triggers, clean, faults=FAULTS):
    """-> {trigger id: fault id or None}. Used for evaluation only, the agent never sees it.

    `clean` holds the triggers of a second run without any fault. A trigger that also occurs there
    (same rule, common vehicle, within five minutes) comes from the real data, not from a fault.
    """
    organic = lambda t: any(c.rule == t.rule and abs(c.t - t.t) <= 300 and set(c.vehicles) & set(t.vehicles) for c in clean)
    return {t.id: None if organic(t) else fault_behind(t, faults) for t in triggers}


def fault_behind(trigger, faults):
    for f in reversed(faults):
        in_time = f.start <= trigger.t <= f.end + FAULT_TAIL_S.get(f.kind, 420)
        involved = not f.vehicles or set(trigger.vehicles) & set(f.vehicles)
        if in_time and involved and (trigger.rule in DATA_RULES) == (f.kind in DATA_FAULTS):
            return f.id
    return None


def run(analyst=None, faults=FAULTS, bulletins=BULLETINS):
    streams, midnights = build_streams(faults=faults)
    trips = {m.trip for ms in streams.values() for m in ms if m.trip}
    timetable = Timetable(trips)
    weekday = {v: dt.datetime.fromtimestamp(m + 43200, ZoneInfo(TIMEZONE)).weekday() for v, m in midnights.items()}
    pipe = RealtimePipeline(list(FLEET), timetable, RouteGeometry(timetable, trips), DisruptionModel.load(), midnights,
                            weekday, load_weather(), feature_hook=lambda r, v, t, fixed: corrupt_features(r, v, t, fixed, faults))
    pipe.agent = InvestigationAgent(pipe, History(), OfflineBulletins(bulletins), analyst, APPROVAL_DELAY_S)
    frames, triggers = [], []
    for now in range(START - WARMUP, END + 1, BIN_S):
        result = pipe.step(now, streams.get(now, []))
        if result is None:
            continue
        triggers += result["triggers"]
        row = {}
        for p in result["predictions"]:
            delay = pipe.monitor.trusted_delay(p.vehicle, now)
            row[p.vehicle] = [round(p.p, 3), p.severity, None if delay is None else round(delay),
                              round(pipe.states[p.vehicle].data_quality(now), 2)]
        frames.append(dict(t=now, rolling=pipe.hindsight.rolling(), total=pipe.hindsight.overall(), v=row,
                           settled=[[s["t"], s["vehicle"], s["result"]] for s in result["settled"]]))
    return pipe, frames, triggers, streams


def evaluate(pipe, triggers, origin, faults=FAULTS):
    """Did the system find the faults it was never told about, and did it name the right cause?

    The cause only counts if an investigation started by one of the fault's own triggers reached it,
    with evidence about a vehicle the fault really affected.
    """
    incident_of, rows = {t.id: i for i in pipe.agent.incidents for t in i.triggers}, []
    def explained(t, f):
        c = incident_of[t.id].conclusions.get(t.id)
        return bool(c) and c["cause"] == f.truth and (
            not f.vehicles or any(v in text for v in f.vehicles for text in c["evidence"]))

    for f in faults:
        own = [t for t in triggers if origin[t.id] == f.id]
        rows.append(dict(id=f.id, label=f.label, truth=f.truth, start=f.start, end=f.end, detected=bool(own),
                         latency_s=own[0].t - f.start if own else None, rules=rule_order(t.rule for t in own),
                         incidents=sorted({incident_of[t.id].id for t in own}),
                         cause_correct=any(explained(t, f) for t in own)))
    return rows


def summarise(pipe, frames, triggers, streams, clean, origin):
    latency = sorted(pipe.latency_ms)
    incidents = pipe.agent.incidents
    return dict(
        vehicles=len(FLEET), window=[clock(START), clock(END)], messages=sum(map(len, streams.values())),
        predictions=sum(len(f["v"]) for f in frames),
        scoring_ms_median=round(latency[len(latency) // 2], 1), scoring_ms_p95=round(latency[int(len(latency) * 0.95)], 1),
        hindsight=pipe.hindsight.overall(), triggers={r: sum(t.rule == r for t in triggers) for r in RULES},
        triggers_from_real_data=sum(o is None for o in origin.values()), triggers_in_fault_free_run=len(clean),
        incidents=len(incidents), resolved=sum(i.status == "resolved" for i in incidents), faults=evaluate(pipe, triggers, origin))


def site_data(pipe, frames, triggers, streams, summary, origin):
    shapes, stops, track = {}, {}, {v: [] for v in FLEET}
    for trip, shape in pipe.geometry.by_trip.items():
        x = pipe.timetable.trips[trip]
        shapes.setdefault(x["route"], set()).add(shape)
        for name, la, lo in zip(x["stops"], x["lats"], x["lons"]):
            stops.setdefault(name.replace("Zürich, ", ""), [round(la, 5), round(lo, 5)])
    for t in sorted(streams):
        for m in streams[t]:
            if m.lat is not None and t >= START - 60:
                track[m.vehicle].append([t, round(m.lat, 5), round(m.lon, 5)])
    line = lambda s: [[round(a, 5), round(b, 5)] for a, b in pipe.geometry.latlon[s]]
    return dict(
        start=START, end=END, horizon=HORIZON_S, threshold=pipe.model.threshold, fleet={v: m[:15] for v, m in FLEET.items()},
        shapes={r: [line(s) for s in sorted(ss) if s in pipe.geometry.latlon] for r, ss in shapes.items()},
        stops=stops, track=track, frames=[f for f in frames if f["t"] >= START], rules={k: v[0] for k, v in RULES.items()},
        triggers=[dict(id=t.id, rule=t.rule, t=t.t, vehicles=t.vehicles, routes=t.routes, data=t.data,
                       injected=origin[t.id]) for t in triggers],
        incidents=[dict(id=i.id, opened=i.opened, closed=i.closed, vehicles=sorted(i.vehicles), routes=sorted(i.routes),
                        triggers=[t.id for t in i.triggers], cause=i.cause, cause_text=i.report["cause_text"],
                        confidence=i.confidence, status=i.status, action=i.action,
                        steps=[{k: s[k] for k in ("t", "n", "title", "text", "revision")} for s in i.steps])
                   for i in pipe.agent.incidents],
        summary=summary, model=json.loads(MODEL_CARD.read_text(encoding="utf-8")))


def main():
    args = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    args.add_argument("--llm", action="store_true",
                      help="send incident evidence to the Claude API for web research and a second opinion")
    analyst = None
    if args.parse_args().llm:
        from .claude_analyst import ClaudeAnalyst
        analyst = ClaudeAnalyst()
    print("Replaying the fleet ...", flush=True)
    pipe, frames, triggers, streams = run(analyst)
    print("Replaying it again without faults, as a reference ...", flush=True)
    clean_pipe, _, clean, _ = run(faults=(), bulletins=())
    origin = attribute(triggers, clean)
    summary = summarise(pipe, frames, triggers, streams, clean, origin)
    summary["hindsight_fault_free"] = clean_pipe.hindsight.overall()

    if OUTPUT.exists():
        shutil.rmtree(OUTPUT)
    (OUTPUT / "incidents").mkdir(parents=True)
    write = lambda name, text: (OUTPUT / name).write_text(text, encoding="utf-8")
    lines = lambda rows: "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    for i in pipe.agent.incidents:
        write(f"incidents/{i.id}.md", report_markdown(i, clock))
    write("triggers.jsonl", lines(t.as_dict() | dict(injected_fault=origin[t.id]) for t in triggers))
    write("alerts.jsonl", lines(pipe.agent.alerts))
    write("knowledge_base.json", json.dumps(pipe.agent.knowledge, indent=1, ensure_ascii=False))
    write("summary.json", json.dumps(summary, indent=1))
    write("run.js", "window.RUN=" + json.dumps(site_data(pipe, frames, triggers, streams, summary, origin),
                                               ensure_ascii=False, separators=(",", ":")) + ";\n")
    print(json.dumps({k: v for k, v in summary.items() if k != "faults"}, indent=1))
    for f in summary["faults"]:
        print(f"{f['id']} {clock(f['start'])} {f['label']}: detected={f['detected']} after {f['latency_s']} s, "
              f"rules {f['rules']}, cause correct={f['cause_correct']} {f['incidents']}")
    for i in pipe.agent.incidents:
        print(clock(i.opened), i.id, i.status, ",".join(sorted(i.vehicles)), [t.rule for t in i.triggers],
              i.cause, i.confidence, i.verdict)


if __name__ == "__main__":
    main()
