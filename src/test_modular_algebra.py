import time
import unittest
from fractions import Fraction

from scientia_x.modular_algebra import (
    PRIMES_31BIT,
    exact_modular_linear_solve,
    modular_equivalence_screen,
)
from scientia_x.verification import verify_polynomial_equivalence


def _pow_ast(base, exp):
    out = base
    for _ in range(exp - 1):
        out = ("mul", out, base)
    return out


class ModularAlgebraTests(unittest.TestCase):
    def test_validate_all_moduli_before_returning_a_witness(self):
        half = ("div", ("const", 2), ("const", 2))
        one = ("const", 1)
        for primes in ((), (9,), (2,), (True,), (7, 7), (7, 9), (3.0,), (2**31+1,)):
            with self.subTest(primes=primes):
                with self.assertRaises(ValueError):
                    modular_equivalence_screen(half, one, variables=("x",), primes=primes,
                                               escalate_exact=True)
                with self.assertRaises(ValueError):
                    exact_modular_linear_solve([[1]], [3], primes=primes)
        with self.assertRaises(ValueError):
            modular_equivalence_screen(one, ("const", 2), variables=("x",), primes=(7, 9))
        for count in (False, 0, -1):
            with self.assertRaises(ValueError):
                modular_equivalence_screen(one, one, variables=("x",), points_per_prime=count)
        result = modular_equivalence_screen(half, one, variables=("x",), escalate_exact=True)
        self.assertEqual(result.exact_check.status, "VERIFIED_EQUIVALENT")

    def test_matrix_shape_is_checked_before_solving(self):
        for matrix, rhs in (([], []), ([[]], [0]), ([[1]], [3, 4]), ([[1]], []),
                            ([[1, 2], [3]], [1, 2]), ([[1], [1, 2]], [1, 2])):
            with self.subTest(matrix=matrix, rhs=rhs), self.assertRaises(ValueError):
                exact_modular_linear_solve(matrix, rhs)
        self.assertEqual(exact_modular_linear_solve([[1], [2]], [3, 6])[0], (Fraction(3),))

    def test_zero_false_negative_equivalence_screen_and_escalation(self):
        # Equivalent pair: (x + y) * (x - y) == x*x - y*y
        left = ("mul", ("add", ("var", "x"), ("var", "y")), ("sub", ("var", "x"), ("var", "y")))
        right = ("sub", ("mul", ("var", "x"), ("var", "x")), ("mul", ("var", "y"), ("var", "y")))
        s_eq = modular_equivalence_screen(left, right, variables=("x", "y"), escalate_exact=True)
        self.assertEqual(s_eq.status, "CANDIDATE_EQUIVALENT")
        self.assertIsNotNone(s_eq.exact_check)
        self.assertEqual(s_eq.exact_check.status, "VERIFIED_EQUIVALENT")

        # High-degree non-equivalent factored trees: (x+y+z+1)^5 vs (x+y+z+1)^5 + 1.
        # Modular screen refutes in microseconds without multinomial expansion.
        s4 = ("add", ("add", ("var", "x"), ("var", "y")), ("add", ("var", "z"), ("const", 1)))
        p5 = _pow_ast(s4, 5)
        p5_pert = ("add", p5, ("const", 1))
        t0 = time.perf_counter()
        s_neq = modular_equivalence_screen(p5, p5_pert, variables=("x", "y", "z"))
        dt_mod = time.perf_counter() - t0
        self.assertEqual(s_neq.status, "DEFINITELY_NOT_EQUIVALENT")
        self.assertIsNotNone(s_neq.witness_prime)
        self.assertNotEqual(s_neq.left_mod, s_neq.right_mod)

        t1 = time.perf_counter()
        exact = verify_polynomial_equivalence(p5, p5_pert, variables=("x", "y", "z"))
        dt_exact = time.perf_counter() - t1
        self.assertEqual(exact.status, "NOT_EQUIVALENT")
        self.assertLess(dt_mod, dt_exact)

        # Division by zero fails closed as UNRESOLVED.
        bad = ("div", ("var", "x"), ("const", 0))
        s_bad = modular_equivalence_screen(bad, ("var", "x"), variables=("x",))
        self.assertEqual(s_bad.status, "UNRESOLVED")

    def test_exact_modular_crt_solve_hilbert_and_unlucky_prime(self):
        n = 8
        hilb = [[Fraction(1, i + j + 1) for j in range(n)] for i in range(n)]
        rhs = [Fraction(i + 1, i + 3) for i in range(n)]
        sol, primes_used = exact_modular_linear_solve(hilb, rhs)
        self.assertIsNotNone(sol)
        self.assertGreaterEqual(len(primes_used), 1)
        for i in range(n):
            self.assertEqual(sum(hilb[i][j] * sol[j] for j in range(n)), rhs[i])

        # Unlucky prime p=7 dividing det must be skipped safely.
        sol_u, used_u = exact_modular_linear_solve(
            [[7, 0], [0, 1]], [3, 5], primes=(7, PRIMES_31BIT[0], PRIMES_31BIT[1])
        )
        self.assertEqual(sol_u, (Fraction(3, 7), Fraction(5)))
        self.assertNotIn(7, used_u)


if __name__ == "__main__":
    unittest.main()
