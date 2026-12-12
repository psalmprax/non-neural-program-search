# Public benchmark protocol v1
Same fixed training and disjoint evaluation inputs for exact interpolation and QR; degree supplied to both. Report fit and evaluation CPU/wall time separately, RMSE/MAE, statuses and task digest. Public deterministic affine, quadratic, nested quartic, noisy and negative controls. Exact interpolation abstains on noninteger data; QR can fit conflicting noisy observations, which is not an exact consistency verdict. No timing claims from a single run. Acquisition cost and per-arm RSS unavailable and null. The original two-arm design has since been extended by the bounded native quadratic search arm; see NATIVE_BENCHMARK.md. No blind or superiority claim. Future arms must receive identical target observations and account separately for acquired concepts and verification costs.

## Public inheritance development protocol 002

This is a new development control, not a retroactive change to the original transfer fixture or a preregistered blind trial.

- Compare primitive, manual, learned and exact-interpolation arms over seven common tasks: nested, shifted, negated, primitive, unrelated, insufficient and contradictory observations.
- Native arms share depth 2, 100 attempted terms, 1000 observation evaluations per task and the same elementary constructors. Each receives only ordered training pairs. The learned arm selects a recurring concept by saved-node score from three public hand-authored source expressions, not from target data. The manual arm receives the equivalent definition. This is concept extraction from supplied expressions, not learning from raw experimental observations.
- Exact interpolation receives a fixed degree ceiling of four and uses exact rational arithmetic; it is a strong baseline for these polynomial controls, but not a general symbolic search baseline.
- Each arm/session acquires once, then searches all seven tasks. Native execution is a release binary. The Python verifier evaluates expanded candidate syntax independently on training and evaluation inputs; interpolation predictions are checked against the same observations. Unique syntactic candidate within a bounded grammar is required for native prediction. Multiple, incomplete, unresolved, absent or contradictory results abstain. A finite evaluation match is not a proof.
- Five rounds with rotated order; raw paired session records are retained. Measure outer elapsed wall time and process CPU including reaped child CPU, in serial execution. Report internal acquisition/search/verification durations and residual overhead, without adding them again to outer elapsed time. Do not equate Rust attempt counts with interpolation evaluation counts or compare performance without reporting verification coverage.
- Acquisition includes library creation and extraction in the measured executable, not prior human design, source-expression discovery, installation, compilation, or instrument costs. No RSS, energy, independent external adjudication or frozen unseen families. The primitive grammar remains weak and matched limits do not imply equal expressivity. No scientific superiority or cross-domain transfer claim.

Run from repository root after installing the package and building the release binary:
```sh
cargo build --offline --release --manifest-path axiom_x/Cargo.toml --bin inheritance_session
AXIOM_X_INHERITANCE=axiom_x/target/release/inheritance_session python -m unittest discover -s src -p 'test_axiom_x_inheritance_benchmark.py' -v
AXIOM_X_INHERITANCE=axiom_x/target/release/inheritance_session python -m scientia_x.axiom_inheritance_benchmark
```

The native CI publishes the raw session JSON alongside the earlier public benchmark artifacts. Independent APEDP-X governance and human review remain outside this development test.
