# Selecting memory by verified prediction error

Use one `ValidatedArchive` per project. The checkpoint binds the supplied project identifier and ordered specialist slots. The default capacity is two specialists and one pooled model. Up to 63 specialists can be configured at a higher storage cost. Protection prevents eviction. It still permits training the same specialist with a new verified receipt.

Each public training set routes by schema, binary support, and the strongest signed input column correlation with the supplied training targets. Weak linear dependence has a separate bucket. This is an imperfect heuristic for nonlinear tasks. A project and a slot are different isolation boundaries. Keep unrelated projects in different archives. No test outputs enter the router.

Every accepted update verifies the complete witness receipt. It compares both forecasts against the same transitions before updating either model. A specialist needs three previous tasks and lower exponentially weighted prediction error than the pool. Rejected writes leave the previous checkpoint intact. Both policies only change screening order. Scalar verification determines the surviving programs.

```python
from scientia_x.validated_archive import ValidatedArchive
from scientia_x.witness_search import search

archive = ValidatedArchive("project_one")
archive.learn(training, search(training).receipt)
archive.protect(training)
raw, pin = archive.snapshot()
restored = ValidatedArchive.load(raw, pin, project="project_one")
source, result, survivors = restored.solve(evaluation)
```

Store the expected digest independently. Each study used three training seeds and frozen checkpoints for evaluation.

| Study | Tasks | Specialist reads | Pooled checks | Routed checks | Routed bytes |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Sequential families](../results/witness_search/validated.json) | 120 | 0 | 222,000 | 222,000 | 61,729 |
| [Interleaved families](../results/witness_search/interleaved.json) | 144 | 23 | 241,923 | 241,780 | 123,466 |

All 264 survivor sets matched independent replay. The sequential test protected the first family and forced eviction. The second test used more slots, with no eviction. Its 143 saved comparisons cost additional time. Measured evaluation took 0.457 seconds for routing versus 0.363 for pooling. Checkpoint sizes exclude temporary arrays. These results favor keeping the pooled baseline. An equal-storage comparison across more nonlinear task families remains open.

```sh
export PYTHONPATH=src OPENBLAS_NUM_THREADS=1
python -m unittest discover -s src -p test_validated_archive.py
python scripts/bench_validated.py
python scripts/bench_validated.py --interleaved
```
