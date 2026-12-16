"""Optional real integration checks for the batched torch AD optimizer."""
import sys, pathlib, copy, json, math, importlib.util, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'engine'))
from backends import analyze, settings_normalize
from model import geometry

HAS = (importlib.util.find_spec('optiland') is not None
       and importlib.util.find_spec('torch') is not None)

SINGLET = {
    'schema_version': 1, 'name': 'biconvex AD smoke', 'stop_surface': 1,
    'epd_mm': 2.0, 'fov_deg': 2.0, 'image_height_mm': 0.9,
    'surfaces': [
        {'id': 'S1', 'curvature': 0.04, 'conic': 0.0, 'asphere': [0.0],
         'thickness_mm': 2.0, 'semi_diameter_mm': 2.0,
         'material_after': {'nd': 1.5, 'vd': 55}},
        {'id': 'S2', 'curvature': -0.04, 'conic': 0.0, 'asphere': [0.0],
         'thickness_mm': 46.5, 'semi_diameter_mm': 2.0, 'material_after': 'AIR'},
    ],
}


@unittest.skipUnless(HAS, 'Optiland + PyTorch not installed')
class ADTests(unittest.TestCase):
    def setUp(self):
        import torch
        self.torch = torch

    def _settings(self, **kw):
        base = dict(device='cpu', wavelength_um=0.55, pixel_pitch_um=20.0,
                    pupil_grid=16, ray_aiming='robust')
        base.update(kw)
        return settings_normalize(base)

    def test_batched_tracer_spot_matches_optiland(self):
        import ad
        st = self._settings(device='cpu')
        base = analyze(copy.deepcopy(SINGLET), 'optiland', st, 'spot', None)
        n_after = ad._material_indices(SINGLET, st['wavelength_um'])
        N = len(SINGLET['surfaces'])
        c = self.torch.tensor([[s['curvature'] for s in SINGLET['surfaces']]], dtype=self.torch.float64)
        k = self.torch.tensor([[s['conic'] for s in SINGLET['surfaces']]], dtype=self.torch.float64)
        coef = self.torch.zeros((1, N, ad.MAX_COEF), dtype=self.torch.float64)
        for j, s in enumerate(SINGLET['surfaces']):
            for i, v in enumerate(s.get('asphere', [])):
                coef[0, j, i + 1] = v
        thick = self.torch.tensor([[s['thickness_mm'] for s in SINGLET['surfaces']]], dtype=self.torch.float64)
        Px, Py = ad._hexapolar(5)
        tr = ad._trace_full(c, k, coef, thick, SINGLET['epd_mm'], SINGLET['fov_deg'],
                            (0.0, 0.3, 0.5, 0.7, 1.0), Px, Py, n_after, 0,
                            compute_opd=False)
        self.assertTrue(bool(tr['valid'].all()))
        x = tr['x'][0]; y = tr['y'][0]
        rms = [1000 * float(self.torch.sqrt(self.torch.mean(
            (x[i] - x[i].mean()) ** 2 + (y[i] - y[i].mean()) ** 2))) for i in range(5)]
        opt = [r['rms_um'] for r in base['spot_um']]
        for a, b in zip(rms, opt):
            self.assertAlmostEqual(a, b, places=5)
        self.assertAlmostEqual(abs(float(y[4, 0])), abs(base['image_height_real_mm']), places=5)

    def test_ad_multistart_improves_and_returns_optiland_metrics(self):
        from optimize import optimize
        st = self._settings(device='cpu')
        base = analyze(copy.deepcopy(SINGLET), 'optiland', st, 'spot', None)
        target = {'efl_mm': base['efl_mm'] * 1.002, 'f_number': base['f_number'],
                  'ttl_mm': base['ttl_mm'] + 0.01,
                  'image_height_mm': base['image_height_real_mm'], 'mtf': []}
        variables = [{'surface': 1, 'parameter': 'curvature', 'min': 0.0395, 'max': 0.0405}]
        new, res = optimize(copy.deepcopy(SINGLET), target, 'optiland', st, 'spot',
                            variables, 24, method='ad', starts=2, steps=5, seed=1)
        self.assertIn('multi-start AD', res['algorithm'])
        self.assertLessEqual(res['best_merit'], res['initial_merit'])
        self.assertIn('efl_mm', res['metrics'])
        self.assertIn('spot_um', res['metrics'])
        self.assertTrue(geometry(new)['valid'])

    def test_ad_multistart_mtf_returns_mtf_rows(self):
        from optimize import optimize
        st = self._settings(device='cpu')
        base = analyze(copy.deepcopy(SINGLET), 'optiland', st, 'mtf', [0])
        target = {'efl_mm': base['efl_mm'], 'f_number': base['f_number'],
                  'ttl_mm': base['ttl_mm'], 'image_height_mm': base['image_height_real_mm'],
                  'mtf': [{'field': r['field'], 'minimum': 0.5 * (r['sagittal'] + r['tangential']) + 0.001}
                          for r in base['mtf']]}
        variables = [{'surface': 1, 'parameter': 'curvature', 'min': 0.0395, 'max': 0.0405}]
        new, res = optimize(copy.deepcopy(SINGLET), target, 'optiland', st, 'mtf',
                            variables, 24, method='ad', starts=2, steps=2, seed=1)
        self.assertIn('multi-start AD', res['algorithm'])
        self.assertTrue(len(res['metrics']['mtf']) > 0)
        self.assertTrue(geometry(new)['valid'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
