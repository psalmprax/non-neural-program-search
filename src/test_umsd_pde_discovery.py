"""Numerical PDE discovery tests, with independent held-out validation."""
import numpy as np
import pytest

from umsd.pde_discovery import (
    FIT_NOT_VALIDATED,
    NO_SPARSE_MODEL,
    RECOVERED_ON_HOLDOUT,
    UNRESOLVED_BUDGET,
    UNRESOLVED_IDENTIFIABILITY,
    PDEDiscoveryInputError,
    discover_pde_rhs,
)


def _advection_diffusion_samples():
    # A two-wavenumber analytic solution of u_t = -c*u_x + nu*u_xx.
    # Multiple modes prevent u and u_xx from being collinear.
    times = np.linspace(0.0, 0.8, 24)
    space = np.linspace(0.0, 2.0 * np.pi, 37, endpoint=False)
    t, x = np.meshgrid(times, space, indexing="ij")
    speed, diffusivity = 0.63, 0.14
    k1, k2 = 1.0, 2.0
    phase1 = k1 * (x - speed * t)
    phase2 = k2 * (x - speed * t)
    mode1 = 0.8 * np.exp(-diffusivity * k1**2 * t)
    mode2 = 0.35 * np.exp(-diffusivity * k2**2 * t)
    u = mode1 * np.sin(phase1) + mode2 * np.cos(phase2)
    ux = mode1 * k1 * np.cos(phase1) - mode2 * k2 * np.sin(phase2)
    uxx = -(k1**2) * mode1 * np.sin(phase1) - (k2**2) * mode2 * np.cos(phase2)
    ut = -speed * ux + diffusivity * uxx
    rows = u.size
    samples = {
        ("u", (0, 0)): u.reshape(rows),
        ("u", (0, 1)): ux.reshape(rows),
        ("u", (0, 2)): uxx.reshape(rows),
        ("u", (1, 0)): ut.reshape(rows),
    }
    # The last eight time slices are a future-time holdout.
    train = np.arange(16 * space.size)
    test = np.arange(16 * space.size, rows)
    return samples, train, test, speed, diffusivity


def test_recovers_advection_diffusion_rhs_and_validates_on_future_time_slices():
    samples, train, test, speed, diffusivity = _advection_diffusion_samples()
    result = discover_pde_rhs(
        samples,
        independent_variables=("t", "x"),
        dependent_fields=("u",),
        time_variable="t",
        target=("u", (1, 0)),
        candidate_jets=(("u", (0, 0)), ("u", (0, 1)), ("u", (0, 2))),
        train_indices=train,
        test_indices=test,
        max_degree=1,
        threshold=1e-9,
        max_relative_test_rmse=1e-8,
    )
    assert result.status == RECOVERED_ON_HOLDOUT
    assert len(result.terms) == 2
    coefficients = {term.monomial[0]: term.coefficient for term in result.terms}
    assert set(coefficients) == {("u", (0, 1)), ("u", (0, 2))}
    assert coefficients[("u", (0, 1))] == pytest.approx(-speed, abs=1e-10)
    assert coefficients[("u", (0, 2))] == pytest.approx(diffusivity, abs=1e-10)
    assert result.test_relative_rmse < 1e-8
    assert "u_{x}" in result.to_expression(("t", "x"))


def test_collinear_candidate_jets_fail_closed_as_unidentifiable():
    n = 120
    x = np.linspace(0, 4 * np.pi, n, endpoint=False)
    u = np.sin(x)
    ut = 2.0 * u
    samples = {
        ("u", (0, 0)): u,
        ("v", (0, 0)): u.copy(),
        ("u", (1, 0)): ut,
    }
    result = discover_pde_rhs(
        samples,
        independent_variables=("t", "x"),
        dependent_fields=("u", "v"),
        time_variable="t",
        target=("u", (1, 0)),
        candidate_jets=(("u", (0, 0)), ("v", (0, 0))),
        train_indices=np.arange(80),
        test_indices=np.arange(80, 120),
        threshold=1e-10,
    )
    assert result.status == UNRESOLVED_IDENTIFIABILITY
    assert result.terms == ()
    assert any("rank" in item for item in result.diagnostics)


def test_term_budget_exhaustion_is_unresolved_not_a_negative_discovery():
    samples, train, test, _, _ = _advection_diffusion_samples()
    result = discover_pde_rhs(
        samples,
        independent_variables=("t", "x"),
        dependent_fields=("u",),
        time_variable="t",
        target=("u", (1, 0)),
        candidate_jets=(("u", (0, 0)), ("u", (0, 1)), ("u", (0, 2))),
        train_indices=train,
        test_indices=test,
        max_degree=3,
        max_terms=5,
    )
    assert result.status == UNRESOLVED_BUDGET
    assert result.terms == ()
    assert result.candidate_count == 20


def test_held_out_mismatch_is_not_reported_as_recovered():
    samples, train, test, _, _ = _advection_diffusion_samples()
    samples[("u", (1, 0))] = samples[("u", (1, 0))].copy()
    samples[("u", (1, 0))][test] *= 1.8
    result = discover_pde_rhs(
        samples,
        independent_variables=("t", "x"),
        dependent_fields=("u",),
        time_variable="t",
        target=("u", (1, 0)),
        candidate_jets=(("u", (0, 0)), ("u", (0, 1)), ("u", (0, 2))),
        train_indices=train,
        test_indices=test,
        max_degree=1,
        threshold=1e-9,
        max_relative_test_rmse=0.01,
    )
    assert result.status == FIT_NOT_VALIDATED
    assert result.test_relative_rmse > 0.01


def test_zero_target_returns_no_sparse_model():
    n = 40
    u = np.linspace(-1, 1, n)
    samples = {
        ("u", (0, 0)): u,
        ("u", (0, 1)): np.ones(n),
        ("u", (1, 0)): np.zeros(n),
    }
    result = discover_pde_rhs(
        samples,
        independent_variables=("t", "x"),
        dependent_fields=("u",),
        time_variable="t",
        target=("u", (1, 0)),
        candidate_jets=(("u", (0, 0)), ("u", (0, 1))),
        train_indices=np.arange(25),
        test_indices=np.arange(25, 40),
        threshold=1e-9,
    )
    assert result.status == NO_SPARSE_MODEL
    assert result.terms == ()


def test_split_overlap_is_rejected_to_prevent_holdout_leakage():
    samples, _, _, _, _ = _advection_diffusion_samples()
    with pytest.raises(PDEDiscoveryInputError, match="disjoint"):
        discover_pde_rhs(
            samples,
            independent_variables=("t", "x"),
            dependent_fields=("u",),
            time_variable="t",
            target=("u", (1, 0)),
            candidate_jets=(("u", (0, 0)), ("u", (0, 1))),
            train_indices=np.arange(10),
            test_indices=np.arange(9, 20),
        )


def test_time_derivatives_cannot_be_smuggled_into_the_candidate_library():
    samples, train, test, _, _ = _advection_diffusion_samples()
    with pytest.raises(PDEDiscoveryInputError, match="time derivatives"):
        discover_pde_rhs(
            samples,
            independent_variables=("t", "x"),
            dependent_fields=("u",),
            time_variable="t",
            target=("u", (1, 0)),
            candidate_jets=(("u", (0, 0)), ("u", (2, 0)), ("u", (0, 1))),
            train_indices=train,
            test_indices=test,
        )


def test_non_finite_sampled_derivatives_are_rejected():
    samples, train, test, _, _ = _advection_diffusion_samples()
    samples[("u", (0, 1))] = samples[("u", (0, 1))].copy()
    samples[("u", (0, 1))][0] = np.nan
    with pytest.raises(PDEDiscoveryInputError, match="finite"):
        discover_pde_rhs(
            samples,
            independent_variables=("t", "x"),
            dependent_fields=("u",),
            time_variable="t",
            target=("u", (1, 0)),
            candidate_jets=(("u", (0, 0)), ("u", (0, 1))),
            train_indices=train,
            test_indices=test,
        )
