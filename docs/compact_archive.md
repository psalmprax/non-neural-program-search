# Three retained models within one checkpoint budget

[Compact](../src/scientia_x/compact_archive.py) chooses a slot from the number of input variables and whether every observed input is binary. Outputs, candidate programs and problem names play no role in routing. Use it when that distinction is meaningful. Two tasks with identical input types can still require different predictive behavior. An unusual nonbinary value can change the route.

The archive stores the lower triangle of a Cholesky factor of each inverse precision matrix and its regression weights in little-endian float32. Each receipt is verified through the original scalar interpreter before learning. Training and prediction use float64 after decoding. The factor and covariance are validated before publishing a write to the in-memory bank. Checkpoint restoration requires an independently trusted digest. Unseen routes raise KeyError and the fourth distinct route evicts the least recently written one. The write returns the evicted route ID.

## Evidence

Three training seeds each supplied 64 binary tasks, 448 two-variable repository tasks and 96 three-variable dense tasks. The first model survived 13,056 intervening writes in the other two slots. Each domain had 32 separate evaluation tasks per seed. The archived bytes survived unrelated writes and restart. Solutions were checked by independent survivor replay.

| Evaluation domain | Compact checks | Three full models | One pooled model |
| --- | ---: | ---: | ---: |
| Binary | 293,523 | 293,523 | 290,967 |
| Repository | 130,366 | 130,366 | 130,456 |
| Dense | 218,689 | 218,689 | 218,760 |
| **Total** | **642,578** | **642,578** | **640,183** |

Serialized size was 61,667 bytes compared with 77,584 for one original model and 232,752 for three standalone models. That is a 73.5% saving against three, excluding working arrays, Python object overhead and runtime. Forecast error after compression stayed close to the uncompressed model in this experiment. Lossy compression does not guarantee bitwise equivalence with float64 or preservation of rankings in future data.

The pooled model used 2,395 fewer checks in total, despite higher mean forecast error in each domain. Choose compact storage for retained domain-specific forecasts, and keep pooling as a benchmark when the priority is minimizing candidate checks. For explicit domain isolation, the original [named archive](witness_retention.md) remains available.

```python
from scientia_x.compact_archive import Compact
from scientia_x.witness_search import search, verify

bank = Compact()
bank.learn(training, search(training).receipt)
blob, digest = bank.snapshot()
bank = Compact.load(blob, digest)
result = search(evaluation, policy="predict", memory=bank.read(evaluation))
survivors = verify(evaluation, result.receipt)
```

Reproduce from non-neural-program-search with the commands below.

```sh
export PYTHONPATH=src OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -m unittest discover -s src -p test_compact_archive.py
python scripts/bench_compact_archive.py
```

[Per-seed results](../results/witness_search/compact_archive.json) include forecast errors, checks, checkpoint digests, routing keys and write counts.
