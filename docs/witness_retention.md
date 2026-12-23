# Retaining verified search experience

[Archive](../src/scientia_x/witness_archive.py) keeps a bounded number of independent recursive regression memories. A caller supplies the task domain. A write first verifies a complete search receipt with the scalar interpreter, aggregates first failures by formula class, then reconstructs each example's before and after counts. The new model replaces the old one only after the whole trace succeeds. No raw examples are needed in the snapshot.

Reads return copies and do not affect replacement order. The least recently written domain is evicted when the caller's capacity is exceeded. The return value of `learn` names any eviction. Unknown reads raise KeyError. The archive stores labels, order and capacity inside the digest. Obtain the expected digest independently from a trusted source. The hash alone does not establish who trained the model.

```python
from scientia_x.witness_archive import Archive
from scientia_x.witness_search import search, verify

bank = Archive(2)
bank.learn("binary", training, search(training).receipt)
raw, pin = bank.snapshot()
bank = Archive.restore(raw, expected_digest=pin)
result = search(held_out, policy="predict", memory=bank.read("binary"))
survivors = verify(held_out, result.receipt)
```

## Retention experiment

Each of three seeds trained on 64 three-variable binary tasks, followed by 448 two-variable tasks using repository formulas. All 24 examples were replayed for each task. Each seed therefore supplied 1,536 initial writes and 10,752 intervening writes. The two-domain archive was serialized and reloaded before evaluation. Each domain used 48 separate evaluation tasks per seed. The forecast metric uses the same fixed input-order trace for every model. Candidate checks use the model's own order for the first three decisions. All returned survivors were verified.

| 144 evaluation tasks per row | Routed checks | Pooled checks | Cold checks |
| --- | ---: | ---: | ---: |
| Binary | 441,446 | 455,386 | 563,778 |
| Repository | 195,695 | 195,798 | 266,898 |

Binary model bytes, transition errors and candidate checks were unchanged after the intervening writes. Pooling increased binary error on all three seeds. Routing saved 3.06% of checks relative to pooling and 21.70% relative to the cold model on that domain. The second domain changed little compared with pooling. This measures checks, independent of interpreter and verification overhead.

The archive used 155,196 serialized bytes versus 77,584 for one model. Isolation explains exact retention. This does not demonstrate retention after eviction, automatic domain inference, unlimited lifelong recall or retention inside a large language model. Data are synthetic and formulas can recur across tasks.

```sh
export PYTHONPATH=src OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -m unittest discover -s src -p 'test_witness*.py'
python scripts/bench_retention.py
```

[Per-seed results and checkpoint digests](../results/witness_search/retention.json) were generated under Python 3.12 and NumPy 2.3.5. Floating-point bytes may vary with BLAS.
