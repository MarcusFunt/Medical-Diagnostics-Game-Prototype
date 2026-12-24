"""Synthetic profiles: deterministic variety without perfect single-marker separation."""
from collections import defaultdict
import unittest
import adrenal_pathology as mech
import adrenal_population as pop

class AdrenalPopulationTests(unittest.TestCase):
    def test_seed_bounds_and_pinned_profile(self):
        for seed in (0,1,2,2**30,2**31-1):
            self.assertEqual(pop.profile(seed),pop.profile(seed))
        for seed in (-1,2**31,True,1.2):
            with self.assertRaises(ValueError):pop.profile(seed)
        self.assertNotEqual(pop.profile(1),pop.profile(6))
        for t in (True,-1,2**31):
            with self.assertRaises(ValueError):pop.trajectory(pop.profile(0),t)
    def test_component_groups_have_independent_demographics_and_overlapping_markers(self):
        groups=defaultdict(list)
        for seed in range(1200):
            p=pop.profile(seed);groups[tuple(sorted(p['pathologies']))].append((p,pop.trajectory(p,0)))
        self.assertEqual(len(groups),5)
        for key,rows in groups.items():
            self.assertEqual(len(rows),240)
            # Independent hash sampling need not hit every exact age in a finite group.
            self.assertGreaterEqual(len({p['age'] for p,_ in rows}),36)
            self.assertEqual({p['sex'] for p,_ in rows},{'female','male'})
            for k in ('nausea_report','fluid_loss_report','slowed_responses'):
                self.assertEqual({p['phenotype'][k] for p,_ in rows},{False,True})
        primary=groups[(mech.PRIMARY,)];central=groups[(mech.CENTRAL,)];loss=groups[(mech.SOLUTE_LOSS,)]
        def range_(g,k):return min(v[k] for _,v in g),max(v[k] for _,v in g)
        for a,b,k in ((primary,central,'potassium'),(primary,central,'acth'),(primary,central,'cortisol'),(primary,central,'sodium'),(central,loss,'sodium'),(central,loss,'cortisol')):
            a1,a2=range_(a,k);b1,b2=range_(b,k)
            self.assertLess(max(a1,b1),min(a2,b2),f"no overlap {k}: {(a1,a2)} {(b1,b2)}")
    def test_trajectory_is_bounded_and_stops_at_horizon_and_reports_grounded(self):
        for seed in range(180):
            p=pop.profile(seed);a=pop.trajectory(p,0);b=pop.trajectory(p,pop.HORIZON_MS)
            self.assertEqual(b,pop.trajectory(p,2**31-1))
            for time in range(0,pop.HORIZON_MS+1,900000):
                v=pop.trajectory(p,time)
                self.assertGreater(v['systolic_pressure'],v['diastolic_pressure'])
                self.assertEqual(v['effective_osmolarity'],round(2*v['sodium']+v['glucose'],1))
            self.assertEqual(pop.symptom_report(p),pop.symptom_report(p))
            self.assertEqual(set(pop.symptom_report(p)),{'presenting','fatigue','onset','fluid_loss','fluid_intake','thirst','nausea','confusion','weight_change','skin_change','salt_craving','urination'})

if __name__=='__main__':unittest.main()
