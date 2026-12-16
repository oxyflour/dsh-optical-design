"""Regression checks for the finite perturbation objective."""
import json
import unittest
from test_ad import HAS, SINGLET, ROOT
from backends import settings_normalize
from optimize import optimize


@unittest.skipUnless(HAS, 'Optiland + torch required')
class SensitivityTests(unittest.TestCase):
    def setUp(self):
        self.target = json.loads((ROOT/'examples/7p-target.json').read_text(encoding='utf8'))

    def test_symmetric_single_perturbations(self):
        import torch
        from sensitivity import scenarios, penalty
        dr, dt = scenarios(14, self.target['sensitivity'], torch.zeros(1))
        offsets = torch.cat([dr,dt], dim=1)
        self.assertEqual(offsets.shape, (57,28))
        self.assertEqual(offsets[0].count_nonzero(), 0)
        self.assertTrue((offsets[1:].count_nonzero(dim=1)==1).all())
        self.assertTrue(torch.equal(offsets[1:29],-offsets[29:]))
        m = torch.ones(57,4,2)
        self.assertEqual(float(penalty(m,self.target)),0)
        m[10,2,1] = .6
        self.assertGreater(float(penalty(m,self.target)),0)

    def test_robust_optimizer(self):
        import torch
        from sensitivity import Screen
        from model import patch
        import ad
        torch.set_num_threads(2)
        st = settings_normalize(dict(pupil_grid=16, pixel_pitch_um=20))
        self.target.update(pixel_pitch_um=20,efl_mm=25,f_number=12.5,ttl_mm=50)
        screen = Screen(SINGLET,self.target,st)
        with torch.no_grad():
            _, (_,_,_,m,_,_) = screen.evaluate(screen.base)
            lens = patch(SINGLET,[dict(surface=1,parameter='curvature',value=.04/1.001)])
            ref = ad.batched_analyze(lens,st,'mtf',screen.fields)
            self.assertAlmostEqual(float(m[1,2,0]),ref['mtf'][2]['sagittal'],places=7)
        child, result = optimize(SINGLET,self.target,'optiland',st,'mtf',
            [dict(surface=1,parameter='curvature',min=.039,max=.041)],5,method='ad_robust',steps=2)
        self.assertLessEqual(result['best_merit'],result['initial_merit'])
        self.assertTrue(.039 <= child['surfaces'][0]['curvature'] <= .041)
