# Computational inheritance: executable parameter ports

Compile a learned template once, mapping parameter leaves to disjoint variable slots after the ordinary input variables. The immutable reusable cell accepts explicit variable and parameter vectors. Arity, overflow and fuel failures remain explicit.

Development comparison: train on 3(x+2), 5(x+2), 7(x+2); instantiate 100 parameter values 20 through 119 at x=4. Baseline recompiles each instantiated expression; reuse compiles once. Expected static compile-node counts 500 vs 5; both execute 500 planned instructions. Tests compare results and check negative controls. These are designed controls, not blind evidence.

The comparison deliberately excludes learning, verification, allocation, input copying and timing costs, so cannot establish net computational benefit. Baseline is naive repeated compilation, not a strong caching or parameterised compiler baseline. Next experiment must measure end-to-end acquisition and reuse, compare against manual parameterisation and caching, and report actual elapsed time and memory on frozen task families. No persistence or independent proof yet.
