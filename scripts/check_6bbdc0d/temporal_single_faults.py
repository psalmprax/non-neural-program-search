"""Single-fault analysis of the repeated-round Bacon-Shor loop (qec_x_temporal).

For each single fault in the circuit-derived detector model:
  * decode its detector signature with the module's own BP+OSD (same settings as its Monte Carlo),
  * apply the correction to the fault's final data Pauli,
  * score it (a) the module's way: residual must lie in the gauge group,
             (b) with an ideal final round: X and Z parts of the residual are each allowed
                 one more single-qubit correction before asking whether a logical acted.
A fault-tolerant distance-3 scheme has zero single faults that fail under (b).
"""
import sys, json, math, time
SRC = sys.argv[1]
sys.path.insert(0, SRC)
import qec_x_advanced as qa
import qec_x_temporal as qt

rounds = int(sys.argv[3]) if len(sys.argv) > 3 else 3
code = qa.bacon_shor_3x3()
n = code["n_qubits"]
G = code["gauge_generators"]
ext = qt.build_subsystem_extraction_circuit(G, n_data_qubits=n, rounds=rounds)
print("stabilizers:", ext["stabilizer_generators"])
print("schedule:", ext["schedule"], "ops:", len(ext["circuit"]))
# CNOT order per ancilla in round 0
order = {}
for op in ext["circuit"]:
    if op["op"] == "CX":
        a = max(op["qubits"]); d = min(op["qubits"])
        order.setdefault(a, []).append(d)
print("data-qubit order per ancilla (all rounds concatenated):", {a: v[:6] for a, v in order.items()})

p = 1e-3
noise = qa.CircuitNoiseModel(two_qubit_depolarizing=p, measurement_flip=p, reset_error=p, idle_depolarizing=p)
dem = qt.build_temporal_detector_error_model(ext, noise=noise)
events = dem["fault_events"]
probs = [e["probability"] for e in events]
matrix = dem["detector_matrix"]
print("fault events:", len(events), "detectors:", dem["detector_count"])


def masks(s):
    return qt._frame_masks(s)


def to_str(x, z):
    return "".join("Y" if (x >> q) & 1 and (z >> q) & 1 else "X" if (x >> q) & 1 else "Z" if (z >> q) & 1 else "I" for q in range(n))


def in_gauge(x, z):
    return qt._is_gauge_equivalent(to_str(x, z), G)


def ideal_round_ok(x, z):
    """True if X part and Z part can each be brought into the gauge group by <= 1 single-qubit fix."""
    okx = in_gauge(x, 0) or any(in_gauge(x ^ (1 << q), 0) for q in range(n))
    okz = in_gauge(0, z) or any(in_gauge(0, z ^ (1 << q)) for q in range(n))
    return okx and okz


cache = {}
stats = {"n": 0, "undetected": 0, "fail_module": 0, "fail_ideal": 0,
         "w_fail_module": 0.0, "w_fail_ideal": 0.0, "w_all": 0.0,
         "undetected_fail_module": 0, "undetected_fail_ideal": 0}
by_type = {}
examples = []
t0 = time.time()
for e in events:
    sig = e["detector_signature"]
    key = e["detector_signature_mask"]
    if key not in cache:
        cache[key] = qt.decode_temporal_detector_bp_osd(matrix, sig, probs, osd_order=2, osd_window=20)
    dec = cache[key]
    x, z = masks(e["data_pauli"])
    if dec.get("status") == "DECODED":
        for i in dec["correction_event_indices"]:
            ex, ez = masks(events[i]["data_pauli"])
            x ^= ex; z ^= ez
        fm = not in_gauge(x, z)
    else:
        fm = True
    fi = not ideal_round_ok(x, z)
    stats["n"] += 1
    stats["w_all"] += e["probability"]
    und = (key == 0)
    stats["undetected"] += und
    t = by_type.setdefault(e["fault_type"], {"n": 0, "fail_module": 0, "fail_ideal": 0})
    t["n"] += 1
    if fm:
        stats["fail_module"] += 1; stats["w_fail_module"] += e["probability"]; t["fail_module"] += 1
        stats["undetected_fail_module"] += und
    if fi:
        stats["fail_ideal"] += 1; stats["w_fail_ideal"] += e["probability"]; t["fail_ideal"] += 1
        stats["undetected_fail_ideal"] += und
        if len(examples) < 6:
            examples.append({"location": e["location"], "op": ext["circuit"][e["location"]], "type": e["fault_type"],
                             "pauli": e["pauli"], "data_pauli": e["data_pauli"], "detectors_fired": sum(sig),
                             "residual_after_decode": to_str(x, z)})
print("seconds:", round(time.time() - t0, 1))
print(json.dumps(stats, indent=1))
print(json.dumps(by_type, indent=1))
for ex in examples:
    print(ex)
out = {"rounds": rounds, "p": p, "stats": stats, "by_type": by_type, "examples": examples,
       "schedule": ext["schedule"], "ops": len(ext["circuit"]),
       "first_order_rate_module": stats["w_fail_module"], "first_order_rate_ideal": stats["w_fail_ideal"]}
json.dump(out, open(sys.argv[2], "w"), indent=1, default=str)
