import unittest
from scientia_x.axiom_bridge import PolynomialCandidate
from scientia_x.axiom_submission import export_candidate,validate_submission

class SubmissionTests(unittest.TestCase):
    def test_content_binding_and_no_self_promotion(self):
        p=PolynomialCandidate("local",1,1,0)
        r=export_candidate(p,training_digest="a"*64,source_commit="b"*40)
        self.assertEqual(validate_submission(r),r)
        self.assertIsNone(r["strategy_archetype"])
        self.assertEqual(r["status"],"PROPOSED_ONLY")
        for changed in (dict(r,status="VERIFIED"),dict(r,coefficients=[2,1,0]),dict(r,holdout=[1]),dict(r,strategy_archetype="physical_invariant")):
            with self.assertRaises(ValueError):
                validate_submission(changed)
        self.assertNotEqual(r["candidate_id"],export_candidate(p,training_digest="c"*64,source_commit="b"*40)["candidate_id"])
