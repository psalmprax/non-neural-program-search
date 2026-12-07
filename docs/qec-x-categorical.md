# QEC-X exact categorical circuit-fault model

## Motivation

The temporal detector error model enumerates the Pauli alternatives of a
depolarizing gate as separate events. The events carry a common event_group
identifying their physical circuit location. They are mutually exclusive
outcomes of that location. Treating them as independent Bernoulli variables
creates impossible combinations (for example, two different Pauli errors
from one gate in the same shot).

## Implemented correction

The new qec_x_categorical module provides
exact_categorical_ml_decoder_table. It:

1. groups event alternatives by event_group;
2. aggregates identical detector/observable outcomes within a group;
3. verifies that the categorical probabilities at each location sum to no
   more than one, with only a tiny floating-point tolerance;
4. includes the residual no-fault probability for each location;
5. XOR-convolves independent location groups over detector and observable
   signatures;
6. constructs an exact maximum-likelihood observable decision for every
   detector record, subject to an explicit state budget.

This is exact for the finite event set supplied by the existing temporal
model. It does not claim that locations are physically independent in a real
device, and it does not model leakage, coherent errors, or non-Pauli dynamics.
The ideal final stabilizer readout assumption of the temporal circuit model
also remains.

## Required validation

The test suite includes an analytic one-location counterexample where two
mutually exclusive Pauli alternatives share a detector signature but have
different logical effects. It also checks independent convolution across
locations, aggregation of identical outcomes, invalid probability mass,
malformed event records, state-budget abstention and normalization.

The legacy exact_ml_decoder_table remains unchanged so existing baseline
results are reproducible. New categorical results must be compared against
it explicitly; do not silently relabel old outputs as categorical-exact.
