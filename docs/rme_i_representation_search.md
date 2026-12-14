# RME I — bounded adaptive representation optimization

The previous residual repair R+(L-R) is algebraically tautological and
does not discover useful representations. This candidate searches
conventional adaptive Horner decompositions of bounded exact polynomials.
It compares the expanded polynomial and every fixed global variable order
(up to 24), then allows different variable orders in different coefficient
subproblems. Proposal memoization is not evaluation-time common-subexpression
elimination. The original expression is included as a no-regression control.
The selected expression must pass the existing PCRG exact identity replay;
budget or grammar failures abstain. No global optimum is asserted, even
within the larger adaptive grammar: locally selected subtrees may interact
with parent simplifications and representation constraints.

Evaluation cost counts additions, multiplications and negations in a tree,
with constants and input reads free, monomial powers by repeated
multiplication, and an explicit pow node evaluating its base once. This
is a declared operation-count model, not bit complexity, memory traffic,
hardware cost, runtime or a CSE-aware straight-line program. Search work
charges bounded structural/arithmetic units and includes independent
certificate replay; serialization, sorting and actual resource use are
not fully metered. The maximum state bound defaults to 2048 and arithmetic
budget to 100000. No hard OS isolation is claimed.

Local tests: 7 passed in 0.29 seconds using the repository-matching PCRG
source. Constructed seeded benchmark (17043, 60 three-variable eight-term
polynomials, coefficients in {-2,-1,1,2}): all 60 verified; 60 improve on
expanded form; 12 improve on best fixed-order baseline; evaluation costs
1552 expanded, 1024 fixed, 1010 selected. This is 34.92% vs expanded but
only 1.37% vs the stronger fixed baseline. No failures on this small suite.
Total counted work 82798, of which fixed search 27104, adaptive search
35324 and final verifier 6681. Search work and evaluation operation counts
are different units and must not be used directly for break-even analysis.
The same cases were used during development; this is not unseen evaluation.

Remaining gates: strong CSE/factorization/equality-saturation baselines,
end-to-end measured acquisition and repeated evaluation costs, frozen unseen
families, non-polynomial rules, independent formal proof checking, resource
isolation, graph-bound persistent knowledge and actual operator invention.
The method is conventional Horner optimization, not new mathematical
primitives or evidence of recursive self-improvement. RME I remains partial;
RDTE V.2, RME II, Experiment 015B and stages 3–7 remain gated.
