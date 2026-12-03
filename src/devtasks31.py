"""Synthetic development tasks for study 31's date, time and number views (seed 100; written here, not taken from any
benchmark): 60 tasks, 10 examples each (3 for training, 7 held out).
python3 devtasks31.py -> <cache>/tasks31_dates.json"""
import calendar
import datetime as dt
import json
import math
import os
import random

import run30

SEPS = ["/", "-", ".", " ", ", "]


def _fmt_date(d, tpl):
    h12 = d.hour % 12 or 12
    rep = {"Y": f"{d.year}", "y": f"{d.year % 100:02d}", "M": f"{d.month}", "MM": f"{d.month:02d}", "MMM": calendar.month_abbr[d.month],
           "MMMM": calendar.month_name[d.month], "D": f"{d.day}", "DD": f"{d.day:02d}", "EEE": calendar.day_abbr[d.weekday()],
           "EEEE": calendar.day_name[d.weekday()], "H": f"{d.hour}", "HH": f"{d.hour:02d}", "h": f"{h12}", "mm": f"{d.minute:02d}",
           "a": "AM" if d.hour < 12 else "PM", "Q": f"Q{(d.month - 1) // 3 + 1}"}
    return "".join(rep.get(t, t) for t in tpl)


def make(seed=100, n=60):
    rng = random.Random(seed)
    in_dates = [["M", "/", "D", "/", "Y"], ["Y", "-", "MM", "-", "DD"], ["DD", ".", "MM", ".", "Y"], ["MMM", " ", "D", ", ", "Y"],
                ["MMMM", " ", "D", ", ", "Y"], ["D", " ", "MMM", " ", "Y"], ["MM", "/", "DD", "/", "y"]]
    out_dates = [["MMMM", " ", "D", ", ", "Y"], ["Y", "-", "MM", "-", "DD"], ["EEEE"], ["EEE", ", ", "MMM", " ", "D"], ["MMM", " ", "Y"],
                 ["Q", " ", "Y"], ["D", "/", "M"], ["MM", "/", "DD", "/", "Y"], ["Y"], ["MMMM"], ["DD", "-", "MMM", "-", "Y"]]
    in_times = [["H", ":", "mm"], ["h", ":", "mm", " ", "a"]]
    tasks = []
    for i in range(n):
        kind = rng.choice(["date", "date", "time", "num", "num"])
        rows, outs = [], []
        if kind == "date":
            fi, fo = rng.choice(in_dates), rng.choice(out_dates)
            for _ in range(10):
                d = dt.datetime(rng.randint(1990, 2030), rng.randint(1, 12), rng.randint(1, 28))
                rows.append([_fmt_date(d, fi)]); outs.append(_fmt_date(d, fo))
        elif kind == "time":
            fi = rng.choice(in_times); k = rng.choice([15, 30, 60]); mode = rng.choice(["floor", "ceil"])
            fo = rng.choice([["HH", ":", "mm"], ["h", ":", "mm", " ", "a"], ["H"]])
            for _ in range(10):
                d = dt.datetime(2000, 1, 1, rng.randint(0, 22), rng.randint(0, 59))
                m = d.hour * 60 + d.minute
                lo = m - m % k
                t = dt.datetime(2000, 1, 1) + dt.timedelta(minutes=lo if mode == "floor" or m % k == 0 else lo + k)
                rows.append([_fmt_date(d, fi)]); outs.append(_fmt_date(t, fo))
        else:
            op = rng.choice(["round2", "commas", "floor10", "range10", "int", "round100", "dollars"])
            for _ in range(10):
                v = round(rng.uniform(0, 5000), rng.choice([0, 1, 2, 3]))
                s = f"{v:g}" if rng.random() < 0.7 else f"{v:.2f}"
                rows.append([s])
                f = {"round2": lambda: f"{v:.2f}", "commas": lambda: f"{round(v):,}", "floor10": lambda: f"{math.floor(v / 10) * 10}",
                     "range10": lambda: f"{math.floor(v / 10) * 10}-{math.floor(v / 10) * 10 + 9}", "int": lambda: f"{math.trunc(v)}",
                     "round100": lambda: f"{math.floor(v / 100 + 0.5) * 100}", "dollars": lambda: f"${v:,.2f}"}[op]
                outs.append(f())
        tasks.append({"name": f"{kind}{i:02d}", "train_in": rows[:3], "train_out": outs[:3], "test_in": rows[3:], "test_out": outs[3:]})
    return tasks


if __name__ == "__main__":
    path = os.path.join(run30.CACHE, "tasks31_dates.json")
    json.dump(make(), open(path, "w"), indent=1)
    print(path)
