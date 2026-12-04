import hashlib
import unittest
from strataloop.external_dimacs import parse, verify, solve


def read(raw):
    return parse(raw,hashlib.sha256(raw).hexdigest())


class ExternalDimacsTests(unittest.TestCase):
    def test_multiline_and_multiple_clauses(self):
        t=read(b"c example\np cnf 3 2\n1 -2\n3 0 -1 0\n")
        self.assertEqual(t["clauses"],[[1,-2,3],[-1]])
        self.assertTrue(verify(t,[0,0,0]))
        self.assertFalse(verify(t,[1,0,0]))
        self.assertFalse(verify(t,[False,0,0]))

    def test_digest_mismatch(self):
        with self.assertRaises(ValueError):
            parse(b"p cnf 1 0\n","0"*64)

    def test_malformed(self):
        for raw in (b"1 0",b"p cnf 1 1\n2 0",b"p cnf 1 1\n1",
                    b"p cnf 1 0\n1 0",b"p cnf 1 2\n1 0",
                    b"p cnf 1 0\np cnf 1 0"):
            with self.subTest(raw=raw),self.assertRaises(ValueError):
                read(raw)

    def test_empty_clause(self):
        self.assertFalse(verify(read(b"p cnf 1 1\n0"),[0]))

    def test_solver(self):
        try:
            import pysat
        except ImportError:
            self.skipTest("optional SAT dependency")
        sat=read(b"p cnf 3 2\n1 0\n-2 0\n")
        r=solve(sat)
        self.assertEqual(r["status"],"SAT_VERIFIED")
        self.assertTrue(verify(sat,r["witness"]))
        unsat=read(b"p cnf 1 2\n1 0\n-1 0\n")
        self.assertEqual(solve(unsat)["status"],"UNSAT_UNVERIFIED")

    def test_invalid_budget(self):
        for budget in (0,-1,True,1000001):
            with self.assertRaises(ValueError):
                solve(read(b"p cnf 1 0"),budget)

    def test_non_dimacs_numeric_tokens(self):
        for raw in (b"p cnf 1_0 0\n",b"p cnf +1 0\n",
                    b"p cnf 1 1\n+1 0",b"p cnf 1 1\n0_1 0",
                    b"p cnf 1 1\n0000000000001 0"):
            with self.subTest(raw=raw),self.assertRaises(ValueError):
                read(raw)
