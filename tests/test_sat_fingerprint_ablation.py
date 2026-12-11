import unittest
from strataloop.sat_fingerprint_ablation import component_sizes,key,residual_fixture,experiment
from strataloop.sat_knowledge_pressure import fixture
from strataloop.sat_encoding_economics import reencode
from strataloop.sat_encoding_match import discover_mapping

class FingerprintAblationTests(unittest.TestCase):
    def test_components_separate_prior_collision(self):
        a,b=fixture()
        self.assertEqual(component_sizes(a["n"],a["clauses"]),(12,))
        self.assertEqual(component_sizes(b["n"],b["clauses"]),(6,6))
        self.assertEqual(key(a,False),key(b,False))
        self.assertNotEqual(key(a,True),key(b,True))
    def test_residual_collision_is_not_proof(self):
        a,b=residual_fixture()
        self.assertEqual(key(a,True),key(b,True))
        self.assertEqual(discover_mapping(a["n"],a["clauses"],b["clauses"])["status"],"NOT_PROVEN")
    def test_unused_variables_and_permutation(self):
        a={"n":5,"clauses":[[1,-2],[2,3],[]]}
        b,_=reencode(a,17)
        self.assertEqual(component_sizes(5,a["clauses"]),(1,1,3))
        self.assertEqual(key(a,True),key(b,True))
    def test_ablation_retains_positive_control(self):
        r=experiment()
        self.assertEqual(len(r["rows"]),12)
        for row in r["rows"]:
            a,b=row["arms"]["base"],row["arms"]["enhanced"]
            if row["kind"]=="separable":
                self.assertEqual(a["checked"],64)
                self.assertEqual(b["checked"],0)
            elif row["kind"]=="residual":
                self.assertEqual(a["checked"],64)
                self.assertEqual(b["checked"],64)
            else:
                self.assertEqual(a["hits"],8)
                self.assertEqual(b["hits"],8)
            self.assertEqual(row["arms"]["lazy"]["hits"],a["hits"])
        self.assertFalse(r["deployment_authorized"])


    def test_lazy_skips_sparse_bucket(self):
        from strataloop.sat_fingerprint_ablation import cohort,run_lazy
        archive,targets=cohort(88101,"positive")
        r=run_lazy(archive[:4],targets)
        self.assertEqual(r["hits"],8)
        self.assertEqual(r["refined_queries"],0)
        self.assertEqual(r["archive_signatures_computed"],0)

    def test_lazy_memoizes_crowded_bucket(self):
        from strataloop.sat_fingerprint_ablation import cohort,run_lazy
        archive,targets=cohort(88101,"separable")
        r=run_lazy(archive,targets)
        self.assertEqual(r["checked"],0)
        self.assertEqual(r["refined_queries"],8)
        self.assertEqual(r["archive_signatures_computed"],16)
