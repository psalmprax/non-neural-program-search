"""Size of the events in continuous-inference ledgers, by kind of event.

Usage: event_sizes.py SRC LABEL=LEDGER.sqlite [LABEL=LEDGER.sqlite ...]
SRC is a source tree whose scientia_x.core can read the ledgers; the ledger format is the same in every commit
compared here. A size is the length of the event as JSON text.
"""
import sys, json, statistics
sys.path.insert(0, sys.argv[1])
from scientia_x.core import EvidenceLedger

for argument in sys.argv[2:]:
    label, path = argument.split("=", 1)
    sizes = {}
    for event in EvidenceLedger(path).events:
        sizes.setdefault(event.event_type.rsplit(".", 1)[-1], []).append(len(json.dumps(event.to_dict())))
    total = sum(sum(values) for values in sizes.values())
    print(f"{label}: {sum(len(values) for values in sizes.values())} events, {total:,} bytes")
    for kind, values in sizes.items():
        print(f"    {kind:36s} {len(values):4d} events   smallest {min(values):>9,}   median {int(statistics.median(values)):>9,}"
              f"   largest {max(values):>9,}   together {sum(values):>11,}")
