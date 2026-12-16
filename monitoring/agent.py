"""The investigation agent: wakes up on a trigger, collects evidence, explains and follows up.

The workflow is deterministic, so it runs offline and every conclusion can be traced to a check.
With an `analyst` (see claude_analyst.py) step 8 additionally gets live web research and a written
second opinion from Claude; the deterministic result is kept next to it, never replaced.
"""
import json
from dataclasses import dataclass, field
from datetime import date

import duckdb

from .config import CACHE, MODERATE_DELAY_S
from .data import haversine_m
from .rules import RULES
from .stream import FEATURES, VehicleState

CAUSES = {
    "road_disruption": "Actual disruption on the road",
    "congestion": "Traffic congestion / ordinary operational delay",
    "missing_data": "Vehicle sends incomplete GTFS data",
    "feed_problem": "Vehicle feed interrupted",
    "gps_fault": "Faulty GPS positions",
    "route_diversion": "Vehicle diverted from its route",
    "trip_mismatch": "Vehicle assigned to the wrong scheduled trip",
    "model_input_error": "Model was fed corrupted features",
    "model_limitation": "Model misjudged correct input",
}
RECOMMENDATIONS = {
    "road_disruption": ["Publish a passenger notice and consider short-turning vehicles before the blockage",
                        "Add 'stationary vehicles nearby' as a model feature, so one blocked bus warns the next"],
    "congestion": ["No intervention; keep observing",
                   "If this recurs on the same route and hour, review the scheduled running time"],
    "missing_data": ["Validate messages at ingestion and mark incomplete ones",
                     "Lower the trust in predictions for this vehicle"],
    "feed_problem": ["Check the on-board unit and its radio link", "Suppress predictions once a vehicle is stale"],
    "gps_fault": ["Reject positions that imply more than 90 km/h", "Inspect the GNSS receiver"],
    "route_diversion": ["Confirm the diversion with the control room", "Update the trip geometry while it lasts"],
    "trip_mismatch": ["Re-run trip matching for this vehicle", "Reject matches whose delay jumps between two stops"],
    "model_input_error": ["Rebuild the feature state from the raw message log",
                          "Compare live features with a recomputed sample continuously"],
    "model_limitation": ["Add this episode to the training data", "Review the decision threshold for this route"],
}
CORRECTIVE_ACTIONS = {"model_input_error": "rebuild_features"}
DATA_RULES = {"T4", "T5", "T6", "T7", "T13"}
STEPS = ["Collect evidence", "Combine sources", "Check external news", "Cross-validate prediction",
         "Identify root cause", "Search for known patterns", "Assess impact", "Explain the incident",
         "Recommend actions", "Run validation scripts", "Alert and escalate", "Verify corrective action",
         "Update knowledge base"]
MERGE_WINDOW_S = 600
RECHECK_S = 600


def count(n, noun):
    return f"{n} {noun}" + ("" if n == 1 else "s")


def routes_text(routes):
    return ("route " if len(routes) == 1 else "routes ") + ", ".join(sorted(routes))


def rule_order(rules):
    return sorted(set(rules), key=lambda r: int(r[1:]))


@dataclass
class Incident:
    id: str
    opened: int
    family: str                 # "data" or "service": the two are never merged
    triggers: list
    vehicles: set
    routes: set
    cause: str = ""
    confidence: float = 0.0
    verdict: str = ""
    status: str = "open"
    closed: int | None = None
    steps: list = field(default_factory=list)
    action: dict | None = None
    next_check: int = 0
    revision: int = 0
    report: dict = field(default_factory=dict)
    conclusions: dict = field(default_factory=dict)     # trigger id -> what its investigation found


class OfflineBulletins:
    """News source backed by a fixed list. In the simulation its entries are synthetic and say so."""

    def __init__(self, items=()):
        self.items = list(items)

    def search(self, now, routes):
        return [b for b in self.items if b["t"] <= now <= b["end"] + 900 and set(b["routes"]) & set(routes)]


class History:
    """Delay statistics per route and hour from the years before the replay (2019-2021)."""

    def __init__(self):
        rows = duckdb.sql(f"""
            SELECT route, (t - midnight) // 3600, median(delay), quantile_cont(delay, 0.9),
                   avg((delay >= {MODERATE_DELAY_S})::INT), count(*)
            FROM '{(CACHE / 'stops.parquet').as_posix()}'
            WHERE t < epoch(TIMESTAMP '2022-01-01') GROUP BY 1, 2""").fetchall()
        self.stats = {(r, h): dict(median_s=round(m), p90_s=round(q), late_share=round(s, 3), stops=n)
                      for r, h, m, q, s, n in rows}

    def at(self, route, now):
        return self.stats.get((route, now // 3600))


class InvestigationAgent:
    def __init__(self, pipeline, history, news, analyst=None, approval_delay_s=None, knowledge=None):
        self.pipe, self.history, self.news, self.analyst = pipeline, history, news, analyst
        self.approval_delay_s = approval_delay_s        # None: a person has to call approve()
        self.knowledge = knowledge if knowledge is not None else []
        self.incidents, self.alerts = [], []

    # --- entry points --------------------------------------------------------------------------
    def handle(self, trigger):
        family = "data" if trigger.rule in DATA_RULES else "service"
        incident = next((i for i in reversed(self.incidents)
                         if i.family == family and i.status != "resolved"
                         and trigger.t - i.triggers[-1].t <= MERGE_WINDOW_S
                         and i.vehicles & set(trigger.vehicles)), None) or self._same_model_fault(trigger, family)
        if incident:
            known = {(t.rule, v) for t in incident.triggers for v in t.vehicles}
            incident.triggers.append(trigger)
            incident.vehicles |= set(trigger.vehicles)
            incident.routes |= set(trigger.routes)
            if all((trigger.rule, v) in known for v in trigger.vehicles):
                return incident             # nothing new to learn: the next re-check covers it
        else:
            incident = Incident(f"INC-{len(self.incidents) + 1:03d}", trigger.t, family, [trigger],
                                set(trigger.vehicles), set(trigger.routes))
            self.incidents.append(incident)
        self.investigate(incident, trigger.t)
        incident.conclusions[trigger.id] = dict(cause=incident.cause, evidence=incident.report["reasons"])
        return incident

    def _same_model_fault(self, trigger, family):
        """Corrupted model input usually hits many vehicles at once: keep them in one incident."""
        if family != "service" or not any(self._rescore(v, trigger.t)["mismatch"] for v in trigger.vehicles):
            return None
        return next((i for i in self.incidents if i.status != "resolved" and i.cause == "model_input_error"
                     and i.action and i.action["state"] == "proposed"), None)

    def follow_up(self, now):
        """Step 12 for every open incident whose re-check is due."""
        for i in self.incidents:
            if i.status == "resolved":
                continue
            a = i.action
            if (a and a["state"] == "proposed" and self.approval_delay_s is not None
                    and now >= a["t"] + self.approval_delay_s):
                self.approve(i, now)
            elif now >= i.next_check:
                self._verify(i, now)

    def approve(self, incident, now):
        """A person accepted the proposed corrective action: apply it and check the effect."""
        incident.action.update(state="applied", applied=now)
        self.pipe.apply_action(incident.action["name"], incident.vehicles, now)
        incident.next_check = now + 210         # longer than the window the re-check looks at
        self._log(incident, now, 12, f"Approved and applied: {incident.action['name']} "
                                     f"for {', '.join(sorted(incident.vehicles))}")

    # --- workflow ------------------------------------------------------------------------------
    def investigate(self, i, now):
        i.revision += 1
        log = lambda n, text, **data: self._log(i, now, n, text, **data)
        vehicles = sorted(i.vehicles)

        facts = {v: self._facts(v, now) for v in vehicles}
        log(1, f"Loaded messages, predictions and stop events of {count(len(vehicles), 'vehicle')}", facts=facts)

        history = {r: self.history.at(r, now) for r in sorted(i.routes)}
        weather = {v: self.pipe.weather_phrase(v, now) for v in vehicles}
        usual = "; ".join(f"route {r}: {h['late_share']:.0%} of stops late at this hour"
                          for r, h in history.items() if h)
        log(2, usual or "No historical data for these routes", history=history, weather=weather)

        bulletins = self.news.search(now, i.routes)
        log(3, f"{bulletins[0]['source']}: {bulletins[0]['text']}" if bulletins else "No matching report found",
            bulletins=bulletins)

        check = {v: self._rescore(v, now) for v in vehicles}        # step 10 feeds steps 4 and 5
        i.verdict, why = self._cross_validate(facts)
        log(4, f"Prediction is {i.verdict}: {why}")

        ranking = self._root_cause(i, facts, check, bulletins, history, now)
        i.cause, i.confidence, reasons = ranking[0]
        log(5, f"{CAUSES[i.cause]} ({i.confidence:.0%}): {reasons[0]}",
            ranking=[dict(cause=c, confidence=p, reasons=r) for c, p, r in ranking[:3]])

        similar = self._similar(i)
        recurring = sum(s["cause"] == i.cause for s in similar) >= 2
        log(6, f"{count(len(similar), 'similar incident')}, closest {similar[0]['id']}: {CAUSES[similar[0]['cause']]}"
               + (" (recurring)" if recurring else "") if similar else "No comparable incident: new pattern",
            similar=[s["id"] for s in similar], recurring=recurring)

        impact = self._impact(vehicles, facts)
        log(7, f"{count(len(vehicles), 'vehicle')} on {routes_text(i.routes)}, "
               f"about {impact['passengers']} passengers on board", impact=impact)

        explanation = self._explain(i, check, reasons)
        opinion = self._second_opinion(i, now, facts=facts, history=history, weather=weather,
                                       bulletins=bulletins, ranking=ranking, impact=impact)
        log(8, explanation, second_opinion=opinion)

        log(9, RECOMMENDATIONS[i.cause][0], all=RECOMMENDATIONS[i.cause])

        bad = [v for v in vehicles if check[v]["mismatch"]]
        log(10, f"Features recomputed from raw data {'differ for ' + ', '.join(bad) if bad else 'match the model input'}",
            rescore=check)

        self._escalate(i, now, len(vehicles), log)

        action = CORRECTIVE_ACTIONS.get(i.cause)
        if action and (i.action is None or i.action["state"] == "proposed"):
            i.action = i.action or dict(name=action, state="proposed", t=now)
            log(12, f"Proposed '{action}', waiting for human approval")
        else:
            if i.action and i.action["state"] == "proposed":
                i.action = None             # the cause was revised, so the proposal no longer fits
            log(12, f"Re-check scheduled in {RECHECK_S // 60} min")
        i.next_check = now + RECHECK_S

        i.report = dict(id=i.id, revision=i.revision, opened=i.opened, updated=now,
                        rules=rule_order(t.rule for t in i.triggers), vehicles=vehicles, routes=sorted(i.routes),
                        cause=i.cause, cause_text=CAUSES[i.cause], confidence=i.confidence, verdict=i.verdict,
                        explanation=explanation, reasons=reasons, impact=impact, history=history, weather=weather,
                        bulletins=bulletins, recommendations=RECOMMENDATIONS[i.cause],
                        similar=[s["id"] for s in similar], second_opinion=opinion)
        self._remember(i, now)
        log(13, f"Stored {i.id} (knowledge base: {count(len(self.knowledge), 'incident')})")

    def _log(self, i, now, number, text, **data):
        i.steps.append(dict(t=now, n=number, title=STEPS[number - 1], text=text, revision=i.revision, data=data))

    # --- step 1: what one vehicle did in the last ten minutes ------------------------------------
    def _facts(self, v, now):
        log = [m for m in self.pipe.log[v][-70:] if m.t > now - 600]
        state, watch = self.pipe.states[v], self.pipe.monitor.watch[v]
        recent = [m for m in log if m.t > now - 300]    # silence is covered by message_age_s
        fixes = [m for m in log if m.lat is not None]
        jump = max((haversine_m(a.lat, a.lon, b.lat, b.lon) / (b.t - a.t)
                    for a, b in zip(fixes, fixes[1:]) if b.t - a.t <= 60), default=0)
        still = [m.still for m in log[-18:] if m.still is not None]
        distances = [d for m in fixes if m.trip and m.seq >= 0
                     and (d := self.pipe.geometry.distance(m.trip, m.lat, m.lon)) is not None]
        delays = list(state.delays)
        return dict(
            message_age_s=now - state.last.t,
            missing_share=round(sum(m.lat is None for m in recent) / len(recent), 2) if recent else 0,
            implied_speed_kmh=round(jump * 3.6),
            odometer_max_kmh=round(max((m.speed or 0 for m in log), default=0) * 3.6),
            route_distance_m=round(max(distances, default=0)),
            still_3min=round(sum(still) / len(still), 2) if still else None,
            on_trip=state.in_service and state.seq >= 0,
            delay_s=round(state.live_delay(now)) if state.in_service else None,
            delay_step_s=round(max((b - a for a, b in zip(delays, delays[1:])), default=0)),
            passengers=round(log[-1].pax) if log and log[-1].pax is not None else None,
            position=(fixes[-1].lat, fixes[-1].lon) if fixes else None,
            status_changes=len(watch.flips), headsign=self.pipe.headsign(v), next_stops=self.pipe.next_stops(v))

    # --- step 10: independent recomputation from the raw message log ------------------------------
    def _rescore(self, v, now):
        """Replay the raw log through a fresh state and compare with what the model was given."""
        seen = {s[0]: s for s in self.pipe.scored[v][-8:] if s[0] > now - 180}
        result = dict(mismatch=False, features={}, p_seen=None, p_clean=None)
        if not seen:
            return result
        state, log, k, worst = VehicleState(v, self.pipe.timetable), self.pipe.log[v], 0, None
        for t in sorted(seen):
            while k < len(log) and log[k].t <= t:
                state.update(log[k])
                k += 1
            if not state.in_service:
                continue
            row = state.features(t, *self.pipe.context(v, t))
            diff = {name: round(abs(a - b)) for name, a, b in zip(FEATURES[:3], row, seen[t][1]) if abs(a - b) > 1}
            size = max(diff.values(), default=0)
            if worst is None or size >= worst[0]:
                worst = (size, t, row)
            for name, d in diff.items():
                result["features"][name] = max(result["features"].get(name, 0), d)
        if worst:
            result.update(mismatch=bool(result["features"]), p_seen=round(seen[worst[1]][2], 3),
                          p_clean=round(self.pipe.model.score([worst[2]])[0][0], 3))
        return result

    # --- step 4 ------------------------------------------------------------------------------------
    def _cross_validate(self, facts):
        current = self.pipe.monitor.predictions
        usable = {v: f for v, f in facts.items() if f["message_age_s"] <= 60 and f["missing_share"] < 0.2
                  and f["delay_s"] is not None and v in current}
        if not usable:
            return "unverifiable", "the feed is too incomplete to judge it"
        wrong = [v for v, f in usable.items() if current[v].disrupted != (f["delay_s"] >= MODERATE_DELAY_S)]
        if len(wrong) * 2 >= len(usable):
            return "contradicted", f"it disagrees with the observed delay of {', '.join(wrong)}"
        return "supported", f"it matches the observed delay of {len(usable) - len(wrong)} of {count(len(usable), 'vehicle')}"

    # --- step 5 ------------------------------------------------------------------------------------
    def _root_cause(self, i, facts, check, bulletins, history, now):
        """Rank causes by the weight of the evidence. -> [(cause, confidence, reasons), ...]"""
        points = {c: [] for c in CAUSES}
        add = lambda cause, weight, text: points[cause].append((weight, text))
        data_weight = 5 if i.family == "data" else 2    # a feed fault rarely explains a service anomaly
        rules = {t.rule for t in i.triggers}
        for v, f in facts.items():
            if check[v]["mismatch"]:
                add("model_input_error", 5,
                    f"recomputed {', '.join(check[v]['features'])} of {v} differ from the model input")
            if f["implied_speed_kmh"] > 90:
                add("gps_fault", data_weight + 1, f"{v}: GPS implies {f['implied_speed_kmh']} km/h, "
                                    f"the odometer never exceeded {f['odometer_max_kmh']} km/h")
            elif f["route_distance_m"] > 150 and i.family == "data":
                add("route_diversion", 5, f"{v} moved plausibly but was {f['route_distance_m']} m off its route")
            if f["message_age_s"] > 60:
                add("feed_problem", data_weight, f"no message from {v} for {f['message_age_s']} s")
            if f["missing_share"] > 0.1:
                add("missing_data", data_weight, f"{f['missing_share']:.0%} of the recent messages of {v} have no position")
            if f["delay_step_s"] >= 300 and (f["still_3min"] or 0) < 0.5:
                add("trip_mismatch", 2, f"delay of {v} jumped by {f['delay_step_s']} s between two stops")
        if i.family == "service":           # a data fault of one vehicle says nothing about traffic
            fleet = {v: facts.get(v) or self._facts(v, now) for v, s in self.pipe.states.items()
                     if s.last is not None and s.in_service}
            stuck = {v: f for v, f in fleet.items() if f["on_trip"] and f["position"] and (f["still_3min"] or 0) > 0.85}
            cluster = max(([v for v, g in stuck.items() if haversine_m(*f["position"], *g["position"]) < 600]
                           for f in stuck.values()), key=len, default=[])
            if len(cluster) >= 2:
                add("road_disruption", 4 + len(cluster),
                    f"{len(cluster)} vehicles stand still within 600 m: {', '.join(cluster)}")
            if bulletins:
                add("road_disruption", 4, f"matches a report about {bulletins[0]['place']}")
            late = [v for v, f in facts.items() if (f["delay_s"] or 0) >= MODERATE_DELAY_S]
            if late:
                add("congestion", 2, f"{count(len(late), 'vehicle')} late but moving, no common location")
                if any(h and h["late_share"] > 0.08 for h in history.values()):
                    add("congestion", 1, "delays are common on this route at this hour")
            if rules - {"T12"} and not any(c["mismatch"] for c in check.values()):
                add("model_limitation", 3, "the model input was correct, but the prediction did not fit the observations")
        # Repeated evidence of one kind counts little; a standstill and a report are independent and add up.
        score = {c: max((w for w, _ in p), default=0) + 0.5 * max(0, len(p) - 1) for c, p in points.items()}
        score["road_disruption"] = sum(w for w, _ in points["road_disruption"])
        order = [c for c in sorted(score, key=lambda c: -score[c]) if score[c] > 0]
        if not order:
            return [("congestion", 0.2, ["no specific evidence found"])]
        rival = lambda c: score[order[1]] if c == order[0] and len(order) > 1 else 0 if c == order[0] else score[order[0]]
        return [(c, round(min(0.95, score[c] / (score[c] + rival(c) + 0.5)), 2),
                 [text for _, text in sorted(points[c], key=lambda x: -x[0])]) for c in order]

    # --- steps 6, 7, 8, 11, 12, 13 -------------------------------------------------------------------
    def _similar(self, i):
        rules, found = {t.rule for t in i.triggers}, []
        for k in self.knowledge:
            s = 2 * (k["cause"] == i.cause) + len(rules & set(k["rules"])) + 0.5 * bool(i.routes & set(k["routes"]))
            if k["id"] != i.id and s >= 2:
                found.append((s, k["opened"], k))
        return [k for *_, k in sorted(found, key=lambda x: (-x[0], -x[1]))][:5]

    def _impact(self, vehicles, facts):
        return dict(vehicles=len(vehicles), passengers=sum(facts[v]["passengers"] or 0 for v in vehicles),
                    directions=sorted({facts[v]["headsign"] for v in vehicles if facts[v]["headsign"]}),
                    next_stops=sorted({s for v in vehicles for s in facts[v]["next_stops"]}))

    def _explain(self, i, check, reasons):
        rules = ", ".join(f"{r} {RULES[r][0].lower()}" for r in rule_order(t.rule for t in i.triggers))
        text = f"{CAUSES[i.cause]} on {routes_text(i.routes)}. Raised by {rules}. Main evidence: {reasons[0]}."
        wrong = next((v for v in sorted(check) if check[v]["mismatch"]), None)
        if wrong:
            c = check[wrong]
            text += f" With clean input the model gives {wrong} {c['p_clean']:.0%} instead of {c['p_seen']:.0%}."
        return text

    def _second_opinion(self, i, now, **evidence):
        if not self.analyst:
            return None
        return self.analyst.analyse(dict(incident=i.id, local_time=f"{now // 3600:02d}:{now % 3600 // 60:02d}",
                                         recorded_on={v: f"{date.fromtimestamp(self.pipe.midnights[v] + 43200)}" for v in sorted(i.vehicles)},
                                         triggers=[t.as_dict() for t in i.triggers], **evidence))

    def _escalate(self, i, now, n_vehicles, log):
        """Writes an alert record. Delivery (mail, pager, ...) is deliberately left to the operator."""
        model_issue = i.cause.startswith("model")
        high = n_vehicles >= 3 or (model_issue and n_vehicles >= 2)
        team = "ML team" if model_issue else "Data operations" if i.family == "data" else "Control room"
        if not high and i.confidence < 0.6:
            log(11, "Below the escalation threshold, logged only")
            return
        level = "high" if high else "medium"
        if not any(a["incident"] == i.id and a["team"] == team for a in self.alerts):
            self.alerts.append(dict(t=now, incident=i.id, team=team, level=level, cause=i.cause))
        log(11, f"Alert ({level}) for: {team}", team=team, level=level)

    def _verify(self, i, now):
        facts = {v: self._facts(v, now) for v in i.vehicles}
        if i.cause == "model_input_error":
            good = not any(self._rescore(v, now)["mismatch"] for v in i.vehicles)
            what = "model input matches the raw data again" if good else "model input is still corrupted"
        elif i.family == "data":
            good = all(f["message_age_s"] <= 60 and f["missing_share"] < 0.1 for f in facts.values()) and not any(
                self.pipe.monitor.watch[v].offroute_since is not None for v in i.vehicles)
            what = "feed is complete and plausible again" if good else "data problem persists"
        else:
            live = [f for f in facts.values() if f["on_trip"]]
            late = sum((f["delay_s"] or 0) >= MODERATE_DELAY_S for f in live)
            good = late * 2 < max(1, len(live))
            what = f"{late} of {count(len(live), 'affected vehicle')} still late"
        if good:
            i.status, i.closed = "resolved", now
        i.next_check = now + RECHECK_S
        self._log(i, now, 12, f"{'Resolved' if good else 'Not resolved'}: {what}")
        self._remember(i, now)

    def _remember(self, i, now):
        settled = [s for s in self.pipe.settled if s["vehicle"] in i.vehicles and i.opened - 300 <= s["t"] <= now]
        entry = dict(id=i.id, opened=i.opened, updated=now, status=i.status, closed=i.closed, cause=i.cause,
                     confidence=i.confidence, rules=rule_order(t.rule for t in i.triggers),
                     routes=sorted(i.routes), vehicles=sorted(i.vehicles), explanation=i.report.get("explanation", ""),
                     hindsight=dict(predictions=len(settled), wrong=sum(s["result"] in ("fp", "fn") for s in settled)),
                     action=i.action, recommendations=RECOMMENDATIONS[i.cause])
        self.knowledge[:] = [k for k in self.knowledge if k["id"] != i.id] + [entry]


def report_markdown(i, clock):
    r = i.report
    lines = [f"# {i.id}: {r['cause_text']}", "",
             f"Status: **{i.status}** | opened {clock(i.opened)} | routes {', '.join(r['routes'])} | "
             f"vehicles {', '.join(r['vehicles'])} | confidence {r['confidence']:.0%} | prediction {r['verdict']}",
             "", r["explanation"], "", "## Triggers", ""]
    lines += [f"- {clock(t.t)} **{t.rule} {t.name}** ({', '.join(t.vehicles)}): {t.violated}. `{json.dumps(t.data)}`"
              for t in i.triggers]
    lines += ["", "## Evidence for the root cause", ""] + [f"- {x}" for x in r["reasons"]]
    lines += ["", "## Impact", "",
              f"- About {r['impact']['passengers']} passengers on {count(r['impact']['vehicles'], 'vehicle')}",
              f"- Directions: {', '.join(r['impact']['directions']) or 'unknown'}",
              f"- Next stops: {', '.join(r['impact']['next_stops']) or 'unknown'}"]
    lines += ["", "## Recommended actions", ""] + [f"- {x}" for x in r["recommendations"]]
    if r["second_opinion"]:
        lines += ["", "## Second opinion (Claude)", "", "```json",
                  json.dumps(r["second_opinion"], indent=1, ensure_ascii=False), "```"]
    lines += ["", "## Investigation log", ""]
    lines += [f"{n}. {clock(s['t'])} [step {s['n']}] {s['title']}: {s['text']}" for n, s in enumerate(i.steps, 1)]
    return "\n".join(lines) + "\n"
