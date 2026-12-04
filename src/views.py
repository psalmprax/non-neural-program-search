"""Derived columns ("views") of text inputs for the string search (study 31): dates, times and numbers parsed from the
text, and their parts, offered as extra input columns, so that a program can be, say, Concatenate(month_name, ...) of
a date. A view of a column exists when the column parses on every training row; on other rows it is the parsed value,
or "" where that row does not parse. Only views whose value on some training row occurs inside that row's output are
kept (the training outputs decide; no test output is used).

    cols, names = views(rows, n_train, outputs)    # cols[k] = the k-th view's value on every row
"""
import calendar
import datetime as dt
import math
import re

DATE_FORMATS = ["%m/%d/%Y", "%d/%m/%Y", "%Y-%m-%d", "%m/%d/%y", "%d/%m/%y", "%m-%d-%Y", "%d-%m-%Y", "%d.%m.%Y", "%Y/%m/%d",
                "%Y%m%d", "%b %d, %Y", "%B %d, %Y", "%b %d %Y", "%B %d %Y", "%d %b %Y", "%d %B %Y", "%d-%b-%Y", "%d-%b-%y",
                "%a, %b %d, %Y", "%A, %B %d, %Y", "%a %b %d %Y", "%Y-%m", "%m/%Y", "%b %Y", "%B %Y", "%m/%d"]
TIME_FORMATS = ["%H:%M", "%H:%M:%S", "%I:%M %p", "%I:%M:%S %p", "%I:%M%p", "%I %p", "%I%p", "%H%M"]
DATETIME_FORMATS = [d + sep + t for d in ["%m/%d/%Y", "%Y-%m-%d", "%d/%m/%Y", "%m/%d/%y", "%b %d, %Y", "%d.%m.%Y"]
                    for sep in (" ", "T", ", ") for t in ["%H:%M", "%H:%M:%S", "%I:%M %p", "%I:%M:%S %p"]]
NUM = re.compile(r"^\s*([-+]?)\s*[$€£]?\s*([0-9][0-9,]*(?:\.[0-9]*)?|\.[0-9]+)\s*(%?)\s*$")


def _parse_all(texts, fmts):
    """the formats under which every text parses (strptime, after stripping)"""
    ok = []
    for f in fmts:
        try:
            for s in texts:
                dt.datetime.strptime(s.strip(), f)
            ok.append(f)
        except (ValueError, TypeError):
            pass
    return ok


def _date_parts(d, has_date, has_time):
    p = {}
    if has_date:
        p.update({"year": f"{d.year}", "yy": f"{d.year % 100:02d}", "month": f"{d.month}", "mm": f"{d.month:02d}",
                  "mon": calendar.month_abbr[d.month], "monthname": calendar.month_name[d.month], "day": f"{d.day}",
                  "dd": f"{d.day:02d}", "wkday": calendar.day_abbr[d.weekday()], "weekday": calendar.day_name[d.weekday()],
                  "quarter": f"{(d.month - 1) // 3 + 1}", "quarterQ": f"Q{(d.month - 1) // 3 + 1}", "ordday": f"{d.day}{_suffix(d.day)}",
                  "monthlastday": f"{calendar.monthrange(d.year, d.month)[1]}", "dayofyear": f"{d.timetuple().tm_yday}",
                  "isodate": d.strftime("%Y-%m-%d"), "usdate": f"{d.month}/{d.day}/{d.year}", "usdate0": d.strftime("%m/%d/%Y")})
        ws = d - dt.timedelta(days=d.weekday())
        we = ws + dt.timedelta(days=6)
        p.update({"weekstart_day": f"{ws.day}", "weekstart_month": f"{ws.month}", "weekend_day": f"{we.day}", "weekend_month": f"{we.month}"})
    if has_time:
        p.update(_time_parts(d, ""))
        for k in (60, 30, 15, 10, 5):                 # coarser first: when two agree on the training rows, the coarser is kept
            m = d.hour * 60 + d.minute
            lo = m - m % k
            hi = lo if m % k == 0 and d.second == 0 else lo + k
            for tag, mm in (("floor", lo), ("ceil", hi), ("round", lo if (m % k) * 2 < k else lo + k)):
                t = dt.datetime(2000, 1, 1) + dt.timedelta(minutes=mm)
                p.update(_time_parts(t, f"{tag}{k}_"))
    return p


def _time_parts(d, pre):
    h12 = d.hour % 12 or 12
    return {pre + "hour": f"{d.hour}", pre + "hh": f"{d.hour:02d}", pre + "h12": f"{h12}", pre + "hh12": f"{h12:02d}",
            pre + "min": f"{d.minute:02d}", pre + "sec": f"{d.second:02d}", pre + "ampm": "AM" if d.hour < 12 else "PM",
            pre + "time": f"{d.hour:02d}:{d.minute:02d}", pre + "time12": f"{h12}:{d.minute:02d} {'AM' if d.hour < 12 else 'PM'}"}


def _suffix(n):
    return "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")


def _num(s):
    m = NUM.match(s)
    if not m:
        return None
    try:
        v = float(m.group(2).replace(",", ""))
    except ValueError:
        return None
    return -v if m.group(1) == "-" else v


def _fmt(v, dec=0, commas=False):
    if not math.isfinite(v):
        return ""
    s = f"{v:,.{dec}f}" if commas else f"{v:.{dec}f}"
    return "0" if s in ("-0", "-0.0", "-0.00") and dec == 0 else s


def _num_parts(v):
    p = {"int": _fmt(math.trunc(v)), "round0": _fmt(round(v)), "round1": _fmt(v, 1), "round2": _fmt(v, 2), "round3": _fmt(v, 3),
         "commas0": _fmt(round(v), 0, True), "commas2": _fmt(v, 2, True), "abs": _fmt(abs(v), 2).rstrip("0").rstrip("."),
         "frac": _fmt(v - math.trunc(v), 2)[1:] if v >= 0 else _fmt(math.trunc(v) - v, 2)[1:]}
    for k in (10, 100, 1000, 5, 50, 25, 0.5):        # rounder first: when two agree on the training rows, the rounder is kept
        lo = math.floor(v / k) * k
        hi = math.ceil(v / k) * k
        rd = math.floor(v / k + 0.5) * k
        dec = 1 if k == 0.5 else 0
        p.update({f"floor{k:g}": _fmt(lo, dec), f"ceil{k:g}": _fmt(hi, dec), f"round{k:g}": _fmt(rd, dec),
                  f"floor{k:g}end": _fmt(lo + k - (0.1 if k == 0.5 else 1), dec), f"floor{k:g}next": _fmt(lo + k, dec)})
    return p


def _parse_texts(texts, fmt):
    parsed = []
    for s in texts:
        try:
            parsed.append(dt.datetime.strptime(s.strip(), fmt))
        except (ValueError, TypeError):
            parsed.append(None)
    return parsed


def views_with_specs(rows, n_train, outputs, full_column=True):
    """rows: input rows (training first, then rows without outputs); returns (columns, names, specs): each column a
    value per row, kept if it occurs inside some training output.
    When full_column=True (default): date/time formats are ranked by parse coverage across ALL rows (dropping formats
    with strictly lower coverage when a higher-coverage format parses all training rows), and views are deduplicated by
    their full-column tuple so competing views that coincide on training rows but differ on unlabeled rows are kept.
    When full_column=False: reproduces study 31's exact training-only behavior."""
    cols, names, specs, seen = [], [], [], set()
    if not rows or n_train <= 0:
        return cols, names, specs
    ncol = len(rows[0])
    for c in range(ncol):
        texts = [r[c] for r in rows]
        train = texts[:n_train]
        found = []                                       # (kind, fmt, tag, parts per row or None)
        for kind, fmts in (("dt", DATETIME_FORMATS), ("date", DATE_FORMATS), ("time", TIME_FORMATS)):
            matched = _parse_all(train, fmts)
            if not matched:
                continue
            if full_column:
                cand = []
                for idx, f in enumerate(matched):
                    parsed = _parse_texts(texts, f)
                    cov = sum(d is not None for d in parsed)
                    cand.append((cov, idx, f, parsed))
                best_cov = max(x[0] for x in cand)
                chosen = [(f, parsed) for cov, _, f, parsed in sorted(cand, key=lambda x: (-x[0], x[1])) if cov == best_cov][:4]
            else:
                chosen = [(f, _parse_texts(texts, f)) for f in matched[:2]]
            for f, parsed in chosen:
                has_date = kind != "time"
                has_time = kind != "date" or "%H" in f or "%I" in f
                found.append((kind, f, f"{kind}[{f}]", [_date_parts(d, has_date, has_time) if d else None for d in parsed]))
            if found:
                break
        if all(_num(s) is not None for s in train):
            found.append(("num", None, "num", [_num_parts(v) if v is not None else None for v in (_num(s) for s in texts)]))
        for kind, fmt, tag, parts in found:
            p0 = next((p for p in parts if p), None)
            if p0 is None:
                continue
            keys = p0.keys()
            for k in keys:
                col = [p[k] if p else "" for p in parts]
                key = tuple(col) if full_column else tuple(col[:n_train])
                if any(col[i] and col[i] in outputs[i] for i in range(n_train)) and key not in seen and col != texts:
                    seen.add(key)
                    cols.append(col)
                    names.append(f"{tag}.{k}(in{c + 1})")
                    specs.append((c, kind, fmt, k))
    return cols, names, specs


def apply_view_specs(rows, specs):
    """Apply saved view specs [(col_idx, kind, fmt, part_key), ...] to arbitrary input rows without needing outputs."""
    if not specs:
        return [list(r) for r in rows]
    cache = {}
    out_cols = []
    for c, kind, fmt, k in specs:
        ckey = (c, kind, fmt)
        if ckey not in cache:
            texts = [r[c] for r in rows]
            if kind == "num":
                cache[ckey] = [_num_parts(v) if v is not None else None for v in (_num(s) for s in texts)]
            else:
                has_date = kind != "time"
                has_time = kind != "date" or "%H" in fmt or "%I" in fmt
                cache[ckey] = [_date_parts(d, has_date, has_time) if d else None for d in _parse_texts(texts, fmt)]
        parts = cache[ckey]
        out_cols.append([p[k] if p else "" for p in parts])
    return [list(r) + [col[i] for col in out_cols] for i, r in enumerate(rows)]


def views(rows, n_train, outputs, full_column=False):
    """rows: input rows (training first, then rows without outputs); returns (columns, names): each column a value per
    row, kept if it occurs inside some training output. Defaults to full_column=False to reproduce study 31 exactly."""
    cols, names, _ = views_with_specs(rows, n_train, outputs, full_column=full_column)
    return cols, names
