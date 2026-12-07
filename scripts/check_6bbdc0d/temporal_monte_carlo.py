import sys, json, time
sys.path.insert(0, sys.argv[1])
import qec_x_advanced as qa, qec_x_temporal as qt
code = qa.bacon_shor_3x3()
out = []
for p, shots in ((1e-3, 600), (5e-4, 600)):
    noise = qa.CircuitNoiseModel(two_qubit_depolarizing=p, measurement_flip=p, reset_error=p, idle_depolarizing=p)
    t = time.time()
    r = qt.run_subsystem_circuit_monte_carlo(code, rounds=2, shots=shots, noise=noise, seed=20261207, decoder="BP_OSD")
    row = {"p": p, "shots": shots, "status": r["status"], "failures": r.get("logical_failures"),
           "rate": r.get("logical_failure_rate"), "wilson": r.get("wilson_95_interval"),
           "decoder_cache_entries": r.get("decoder_cache_entries"), "seconds": round(time.time() - t, 1),
           "ops": r.get("circuit_resources")}
    out.append(row); print(json.dumps(row), flush=True)
json.dump(out, open(sys.argv[2], "w"), indent=1)
