from unittest import TestCase
from scientia_x.linear_discovery import discover, MODULUS


class LinearDiscoveryTests(TestCase):
    def test_fibonacci_and_transient(self):
        seq=[0,1]
        for i in range(30):
            seq.append((seq[-1]+seq[-2])%MODULUS)
        c=discover(seq)
        self.assertEqual(c["lag"],[MODULUS-1,MODULUS-1])
        self.assertEqual(c["initial"],[0,1])
        c=discover([1]+[0]*15)
        self.assertEqual(c["lag"],[0])
        self.assertEqual(discover([0]*16)["lag"],[])
    def test_reject_short_and_noncanonical(self):
        for x in ([0]*7,[0]*7+[MODULUS],[0]*7+[True]):
            with self.assertRaises(ValueError):
                discover(x)
