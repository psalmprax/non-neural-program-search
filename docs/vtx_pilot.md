# VTX pilot — what can be tested now?

The [Huntington archive announcement](https://www.huntington.org/watch-read-listen/news/huntington-acquires-archive-integratron-and-ufo-movement)
documents Van Tassel's claims, six blueprints and an incomplete machine.
The [National Register filing, pages 5 and 34](https://integratron.com/wp-content/uploads/2018/12/Integratron-National-Register-of-Historic-Places-Registration.pdf)
describes the building and attributes the frequency equation to the 1964
interview. The pilot uses those public accounts. It has no blueprint set,
calibrated recordings, field maps or measurements of an operating machine.

**Site findings remain unresolved.** None of the following controls supplies
experimental evidence for time manipulation, antigravity, cellular
rejuvenation or excess energy from the Integratron.

## Reproduce

```sh
python scripts/bench_vtx.py
python scripts/bench_vtx.py --geometry --apedp
PYTHONPATH=src python -m pytest -q src/test_scientia_x_vtx.py
cargo test --offline --manifest-path axiom_x/Cargo.toml --test vtx
```

The two flags are independent. Geometry uses SciPy. The wave comparison uses
the external `apedp_dyn` package from the science-quantum-discovery project.
Omitting either flag emits a null result for that component. CI runs geometry
and the native Rust tests. The APEDP test skips when the package is absent.

## Results and limitations

**Frequency.** For a positive oscillation period T and a single
[photon of energy E = hf](https://phys.libretexts.org/Bookshelves/College_Physics/College_Physics_1e_%28OpenStax%29/29%3A_Introduction_to_Quantum_Physics/29.03%3A_Photon_Energies_and_the_Electromagnetic_Spectrum),
SCIENTIA-X verified the polynomial identity
`ET − h = T(E − hf) + h(fT − 1)`. The two premises make the right side zero.
The variant ET = 2h has the same units and fails, for example when f = 2 Hz
and T = 0.5 s. Native AXIOM-X checked four rational periods in scaled units.
An unchanged oscillator can run for different durations. These premises
contain no equation for the rate of an independent clock.

**External measurements.** [Bothwell et al., pp. 5–6](https://arxiv.org/pdf/2109.12238)
report two corrected fractional frequency gradients. In their sign convention,
the weak-field estimate with standard gravity is −1.091 × 10⁻¹⁹ per mm.
The two reported estimates, −0.98 ± 0.23 and −1.28 ± 0.27 in units of
10⁻¹⁹ per mm, differ from it by +0.48 and −0.70 reported uncertainties.
This comparison uses published summaries separately. It does not reanalyse
raw data or estimate an effect of any device.

**Vacuum fields.** RDTE fitted the normalized energy density
`2u/ε₀ = E² + (cB)²` from nine synthetic observations with E and cB in
the same units. It passed five disjoint points, exact identity verification
and replay. Adding one to every held-out label caused rejection.
[Electromagnetic momentum](https://phys.libretexts.org/Bookshelves/University_Physics/University_Physics_%28OpenStax%29/University_Physics_II_-_Thermodynamics_Electricity_and_Magnetism_%28OpenStax%29/16%253A_Electromagnetic_Waves/16.07%253A_Electromagnetic_Waves_%28Summary%29)
gives 3.34 nN per incident watt for normal incidence on a perfect absorber.
At a hypothetical energy density of 1 J/m³ the
[Einstein equation](https://www.mit.edu/~ashrstnv/einstein-field-equation.html)
source term `8πGu/c⁴` is about 2.08 × 10⁻⁴³ m⁻² in a local orthonormal frame
using [CODATA constants](https://physics.nist.gov/cuu/pdf/all.pdf).
Computing an observable gravitational effect requires a full source and
boundary model. Neither scale predicts lift from a closed machine.

**Waves and energy.** APEDP selected the coupled model by training loss for
a synthetic two-node damped wave with unit masses and fixed ends. Held-out
RMSE was 0.0000948 for the coupled model and 2.23 when coupling was omitted.
For displacements x,z and velocities v,w the normalized stored energy is
`(v²+w²+x²+z²+(x−z)²)/2`. The polynomial checker verified that its derivative
equals drive power minus `d(v²+w²)` for damping d ≥ 0. Omitting that loss
failed the identity check. A resonant amplitude alone cannot measure net power.

**Geometry.** A finite-volume approximation to the
[acoustic cavity eigenproblem](https://dukespace.lib.duke.edu/server/api/core/bitstreams/ac8df108-5be5-4fce-a9e0-e00fa244483b/content#page=54)
models a cylinder capped by a hemisphere with rigid walls, sound speed
343 m/s, no interior floor, losses or openings. Only axisymmetric pressure
modes are included. Each published exterior size is treated as an assumed
interior envelope to examine sensitivity.

| Source | Diameter × height | First nonconstant axisymmetric mode, 32 radial cells | 64 cells |
| --- | --- | ---: | ---: |
| National Register | 43 × 33 ft | 19.64 Hz | 19.70 Hz |
| Huntington | 55 × 38 ft | 16.88 Hz | 16.96 Hz |

Both straight-cylinder controls agree with the axial solution c/(2H) to
within 0.03%. The two envelope estimates differ far more than the mesh
refinement changes. These are hypothetical mode estimates. Neither is a
measured building resonance or a prediction of biological activity.

**Diagnostic planning.** A hypothetical swap can distinguish a device shift
from a readout artifact. With equal priors, 90% assumed accuracy, test cost
1 and failure penalty 100, the acquisition planner buys the swap at cost
5 and declines at 60. These are declared costs and probabilities.

## What would distinguish explanations?

First reconcile inner dimensions and floor location against the drawings.
Compare predictions with calibrated room impulse responses from multiple
positions, keeping some microphone positions out of model fitting. For a
clock claim, separate field-sensitive shifts from common readout errors by
using independent references, swapped channels, matched heights, environmental
logs and blinded sham runs. A residual calls for replication and uncertainty
analysis before assigning a new mechanism. No biological experiment was run.
