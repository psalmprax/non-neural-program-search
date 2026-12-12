# ODE-X operator and experiment co-synthesis — development 007

## Purpose

The earlier graph experiment selected interventions within a supplied action catalog and found no advantage over ordinary active learning. This study constructs algebraic input witnesses and a nonlinear representation from exact observations. It preserves all earlier negative results, does not alter APEDP-X or Lean governance, and keeps stages 3–7 gated.

## Mathematical specification

Start with polynomials of degree at most two with integer coefficients in [-2,2]. The expansion envelope is the implicit linear-in-output relation
```
n0+n1*x+n2*x^2-y*d*x = y
```
with integer numerator coefficients in [-2,2] and d in {0,1,2}. Solving for y constructs an executable rational operator (n0+n1*x+n2*x^2)/(1+d*x). The denominator is positive on the declared nonnegative integer domain 0..37. This expansion is a supplied metagrammar; it is not open-ended operator invention or a newly discovered mathematical primitive. All arms test the polynomial class and then the full expansion envelope, even when the polynomial class is consistent, to avoid a premature uniqueness claim. Canonicalization removes globally equivalent functions by exact cross multiplication; the audit independently deduplicates by evaluation at four distinct points. This is justified because the difference numerator has degree at most three and all denominators are nonzero on the domain.

The relation-lifting solver builds a linear system in (n0,n1,n2,d), solves by exact rational row reduction, enumerates bounded integer free coordinates, and retains canonical admissible solutions. Ordinary rational interpolation and exact elimination are established methods. No priority claim is made.

For two surviving distinct operators f_a and f_b, construct the polynomial P=N_a D_b-N_b D_a. Its degree is at most three; therefore a nonzero P cannot vanish at four distinct points. Generate the first unused integer input with P(x) nonzero within the permitted discovery domain 0..31, or abstain if none exists. Record the pair, coefficients of P, and tested inputs. Generate a witness for each pair, then select among the resulting inputs by minimizing the worst-case remaining model count. This uses a supplied experiment-construction rule, not arbitrary instrument or program invention. It is not necessarily cheaper than grid planning; pairwise synthesis can be quadratic in candidate count.

## Matched comparison

Three arms receive exactly the same observations, rational envelope, query domain, cost units, and budget:
- enumeration_grid: finite canonical rational operator enumeration and minimax query selection over every unused permitted input;
- elimination_grid: exact relation lifting and the same minimax grid selection;
- relation_witness: exact relation lifting and generated algebraic pairwise witnesses with minimax selection over the union of those witnesses.

All arms share the same initial polynomial check. No arm is artificially denied the expanded language. Initial observations at x=0,1, up to five unit-cost additional observations, reserved evaluation at 32,33,37. The public simulator never exposes reserved responses during discovery. Ten cases include polynomial and rational targets, cancellation aliases, a polynomial-language refutation, an out-of-envelope cubic and a reserved-response regime change. Three timing rounds produce ninety records, not ninety independent discoveries.

Report outcomes, total query costs, discovery and end-to-end CPU, logical work and shared grammar compilation CPU separately. The input-independent canonical grammar cache is compiled once per benchmark before timed sessions; cold per-task timings are not claimed. Independent audit cost is included. Physical measurement, source generation, external review, isolated RSS and energy are not measured. The logical work cap is not a matched physical CPU budget; shared grammar construction and independent audit are outside that cap.

## Assurance and decision

Complete finite enumeration by independent signatures and exact cross multiplication checks all surviving operators. Replay checks initial language counts, generated witnesses, their degree-bound certificates, measurements, costs and resulting survivor sets. A report digest is not a trusted external signature; rehashed forged claims must still fail semantic replay. Budget exhaustion cannot emit a unique model without a complete result; reserved mismatches do not rescue or refit the model. The evaluation is finite and conditional on the supplied envelope and trusted simulator.

Require zero wrong unique in-class operators, correct alias deduplication, rejection of out-of-envelope cubic, and detection of the reserved regime change. Compare outcomes, experiment expenditure and CPU against the stronger elimination-grid arm, not enumeration alone. If all recover the same canonical operators, representation separation is absent. If the generated witnesses use more experiments or CPU, record the negative comparison. Passing this study does not demonstrate autonomous mathematical language invention, independent scientific novelty, or grounds to advance stages 3–7.

Run:
```sh
python -m unittest discover -s src -p 'test_axiom_x_coevolution.py' -v
python -m scientia_x.axiom_coevolution_benchmark
```
