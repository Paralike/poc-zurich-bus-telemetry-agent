"""Rebuild data/weather/weather_YYYYMM.json from public METAR archives.

The original weather_api_fetcher.py used a weather.com API key that no longer
works (HTTP 401). This script downloads the same underlying observations
(METAR reports from Zurich airport, LSZH) from the Iowa Environmental Mesonet
ASOS archive and writes them in the weather.com "historical.json" shape that
preprocess.ipynb reads:

    {"observations": [{"valid_time_gmt", "temp", "rh", "wdir_cardinal",
                       "wspd", "wx_phrase", "vis", ...}, ...]}

Units follow the original request (units=e): temp in °F, wspd in mph,
vis in miles.
"""
import csv
import io
import json
import os
import re
import time
from datetime import datetime, timedelta, timezone

import requests

STATION = "LSZH"
URL = "https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py"
START = datetime(2019, 4, 1)
END = datetime(2022, 12, 10)
OUT_DIR = "./data/weather"

CARDINALS = ["N", "NNE", "NE", "ENE", "E", "ESE", "SE", "SSE",
             "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"]

INTENSITY = {"-": "Light ", "+": "Heavy ", "": ""}
PRECIP = {
    "RA": "Rain", "DZ": "Drizzle", "SN": "Snow", "SG": "Snow Grains",
    "PL": "Ice Pellets", "GR": "Hail", "GS": "Small Hail", "UP": "Precipitation",
}
OBSCURATION = {
    "FG": "Fog", "BR": "Mist", "HZ": "Haze", "FU": "Smoke", "DU": "Widespread Dust",
    "SA": "Sand", "VA": "Volcanic Ash", "SQ": "Squalls", "FC": "Funnel Cloud",
}
SKY = {"CLR": "Fair", "SKC": "Fair", "NSC": "Fair", "NCD": "Fair", "CAVOK": "Fair",
       "FEW": "Fair", "SCT": "Partly Cloudy", "BKN": "Mostly Cloudy",
       "OVC": "Cloudy", "VV": "Cloudy"}


def num(v):
    return None if v in ("M", "", None) else float(v)


def wx_code_to_phrase(code):
    """Translate one METAR weather group (e.g. '-SHRA', 'VCSH', 'TSRA') to text."""
    if code.startswith("VC"):
        rest = code[2:]
        if rest == "SH":
            return "Showers in the Vicinity"
        if rest == "TS":
            return "Thunder in the Vicinity"
        if rest == "FG":
            return "Fog in the Vicinity"
        return wx_code_to_phrase(rest) + " in the Vicinity"
    m = re.fullmatch(r"([+-]?)(MI|BC|PR|DR|BL|SH|TS|FZ)?([A-Z]*)", code)
    if not m:
        return code
    intensity, desc, rest = m.groups()
    precs = [PRECIP[rest[i:i + 2]] for i in range(0, len(rest), 2) if rest[i:i + 2] in PRECIP]
    obsc = [OBSCURATION[rest[i:i + 2]] for i in range(0, len(rest), 2) if rest[i:i + 2] in OBSCURATION]
    base = " and ".join(precs) if precs else " and ".join(obsc)
    if desc == "TS":
        return f"{INTENSITY[intensity]}Thunderstorm" + (f" with {base}" if base else "")
    if desc == "SH":
        return f"{INTENSITY[intensity]}{base or 'Rain'} Shower"
    if desc == "FZ":
        return f"{INTENSITY[intensity]}Freezing {base}"
    if desc == "MI":
        return f"Shallow {base}"
    if desc == "BC":
        return f"Patches of {base}"
    if desc == "PR":
        return f"Partial {base}"
    if desc in ("DR", "BL"):
        return f"{'Drifting' if desc == 'DR' else 'Blowing'} {base}"
    return f"{INTENSITY[intensity]}{base}".strip() or code


def phrase(row):
    wx = row["wxcodes"]
    if wx not in ("M", ""):
        # weather.com reports the dominant (first) phenomenon.
        return wx_code_to_phrase(wx.split()[0])
    if "CAVOK" in row["metar"]:
        return "Fair"
    cover = [row[f"skyc{i}"] for i in range(1, 5) if row[f"skyc{i}"] not in ("M", "")]
    rank = ["CLR", "SKC", "NSC", "NCD", "FEW", "SCT", "BKN", "OVC", "VV"]
    if not cover:
        return "Fair"
    return SKY.get(max(cover, key=lambda c: rank.index(c) if c in rank else 0), "Fair")


def wind_cardinal(row):
    metar = row["metar"]
    if re.search(r"\b00000(G\d+)?KT\b", metar):
        return "CALM"
    if re.search(r"\bVRB\d+", metar):
        return "VAR"
    d = num(row["drct"])
    if d is None:
        return None
    return CARDINALS[int((d % 360) / 22.5 + 0.5) % 16]


def to_obs(row):
    t = datetime.strptime(row["valid"], "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc)
    tmpf, dwpf, rh = num(row["tmpf"]), num(row["dwpf"]), num(row["relh"])
    sknt, gust, vsby = num(row["sknt"]), num(row["gust"]), num(row["vsby"])
    d = num(row["drct"])
    return {
        "key": STATION,
        "class": "observation",
        "obs_id": STATION,
        "obs_name": "Zurich",
        "valid_time_gmt": int(t.timestamp()),
        "temp": None if tmpf is None else round(tmpf),
        "dewPt": None if dwpf is None else round(dwpf),
        "rh": None if rh is None else round(rh),
        "wdir": None if d is None else int(d),
        "wdir_cardinal": wind_cardinal(row),
        "wspd": None if sknt is None else round(sknt * 1.15078),
        "gust": None if gust is None else round(gust * 1.15078),
        "vis": None if vsby is None else float(round(vsby)),
        "wx_phrase": phrase(row),
        "pressure": num(row["alti"]),
        "metar": row["metar"],
    }


def fetch_month(first, last):
    params = [
        ("station", STATION), ("data", "all"),
        ("year1", first.year), ("month1", first.month), ("day1", first.day),
        ("year2", last.year), ("month2", last.month), ("day2", last.day),
        ("tz", "Etc/UTC"), ("format", "onlycomma"), ("latlon", "no"),
        ("missing", "M"), ("trace", "T"), ("direct", "no"),
        ("report_type", "3"), ("report_type", "4"),
    ]
    for attempt in range(5):
        r = requests.get(URL, params=params, timeout=120)
        if r.status_code == 200:
            return list(csv.DictReader(io.StringIO(r.text)))
        time.sleep(5 * (attempt + 1))
    r.raise_for_status()


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    current = START
    while current <= END:
        nxt = (current.replace(day=28) + timedelta(days=4)).replace(day=1)
        # IEM's end date is exclusive; the original ended on 2022-12-10 inclusive.
        last = min(nxt, END + timedelta(days=1))
        rows = fetch_month(current, last)
        obs = [to_obs(r) for r in rows if r["metar"] not in ("M", "")]
        path = os.path.join(OUT_DIR, f"weather_{current:%Y%m}.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"metadata": {"source": "IEM ASOS archive", "station": STATION},
                       "observations": obs}, f, indent=1)
        print(f"Saved {len(obs):5d} observations to {path}")
        current = nxt
        time.sleep(1)  # be polite to the public archive


if __name__ == "__main__":
    main()
