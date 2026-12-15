"""Run on the user's Optiland machine. Integration test, intentionally not a fake backend."""
import sys,pathlib,json,math,unittest,importlib.util
ROOT=pathlib.Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT/'engine'))
from backends import analyze,settings_normalize
class OptilandIntegration(unittest.TestCase):
    @unittest.skipUnless(importlib.util.find_spec('optiland'),'Optiland not installed')
    def test_7p_first_order(self):
        l=json.loads((ROOT/'examples/7p-seed.json').read_text());s=settings_normalize({'wavelength_um':.58756});m=analyze(l,'optiland',s,'first_order');print('Real Optiland first-order:',m);self.assertAlmostEqual(m['efl_mm'],5.5,delta=.03);self.assertAlmostEqual(m['f_number'],1.85,delta=.02)
    @unittest.skipUnless(importlib.util.find_spec('optiland'),'Optiland not installed')
    def test_sampled_mtf_on_slow_singlet(self):
        # A simple positive singlet at approximate paraxial focus, slow aperture.
        l={'schema_version':1,'name':'singlet smoke','stop_surface':1,'epd_mm':2.,'fov_deg':2.,'image_height_mm':.9,'surfaces':[{'id':'S1','curvature':.04,'conic':0.,'asphere':[0.],'thickness_mm':2.,'semi_diameter_mm':2.,'material_after':{'nd':1.5,'vd':55}},{'id':'S2','curvature':0.,'conic':0.,'asphere':[0.],'thickness_mm':48.66666667,'semi_diameter_mm':2.,'material_after':'AIR'}]}
        m=analyze(l,'optiland',settings_normalize({'wavelength_um':.58756,'pixel_pitch_um':20,'pupil_grid':32}),'mtf');print('Real sampled MTF:',m);self.assertEqual(len(m['mtf']),2);self.assertTrue(all(0<=r['sagittal']<=1.00001 and 0<=r['tangential']<=1.00001 for r in m['mtf']))
if __name__=='__main__':unittest.main(verbosity=2)
