import unittest,sys,tempfile,pathlib,json,copy
ROOT=pathlib.Path(__file__).resolve().parent.parent;sys.path.insert(0,str(ROOT/'engine'))
from service import App
from model import geometry,validate,sag,digest
class Core(unittest.TestCase):
    def setUp(self):self.temp=tempfile.TemporaryDirectory();self.db=pathlib.Path(self.temp.name)/'db.sqlite';self.app=App(self.db)
    def tearDown(self):self.temp.cleanup()
    def test_seed(self):
        d=self.app.call('get',{'id':'7p-seed'});l=d['lens'];self.assertEqual(len(l['surfaces']),14);self.assertAlmostEqual(geometry(l)['ttl_mm'],7);self.assertGreater(geometry(l)['min_gap_mm'],0.05)
        m=self.app.call('analyze',{'id':d['id'],'backend':'paraxial','mode':'first_order'})['result'];self.assertAlmostEqual(m['efl_mm'],5.5,places=6);self.assertAlmostEqual(m['f_number'],1.85,places=6);self.assertEqual(m['mtf'],[]);self.assertIsNone(m['image_height_real_mm'])
    def test_branch_and_persist(self):
        orig=self.app.call('get',{'id':'7p-seed'});ch=self.app.call('branch',{'id':orig['id'],'changes':[{'surface':1,'parameter':'curvature','value':orig['lens']['surfaces'][0]['curvature']-.02}]});self.assertNotEqual(orig['hash'],ch['hash']);self.assertEqual(orig,self.app.call('get',{'id':orig['id']}));self.assertEqual(ch,App(self.db).call('get',{'id':ch['id']}));self.assertTrue(self.app.call('search',{}))
    def test_failure_and_lesson(self):
        with self.assertRaises(ValueError):self.app.call('analyze',{'id':'7p-seed','backend':'paraxial','mode':'mtf'})
        r=self.app.call('runs',{'id':'7p-seed'})[0];self.assertEqual(r['status'],'error');note=self.app.call('record_lesson',{'run_id':r['id'],'text':'test observation'});self.assertEqual(self.app.call('lessons',{})[0]['id'],note['id'])
    def test_optimize(self):
        orig=self.app.call('get',{'id':'7p-seed'});c=orig['lens']['surfaces'][0]['curvature'];ch=self.app.call('branch',{'id':orig['id'],'changes':[{'surface':1,'parameter':'curvature','value':c-.04}]});r=self.app.call('optimize',{'id':ch['id'],'backend':'paraxial','mode':'first_order','variables':[{'surface':1,'parameter':'curvature','min':c-.06,'max':c+.04}],'budget':36})['result'];self.assertLess(r['best_merit'],r['initial_merit']);self.assertLessEqual(r['evaluations'],36);self.assertEqual(self.app.call('get',{'id':r['child_id']})['parent_id'],ch['id'])
    def test_invalid(self):
        l=copy.deepcopy(self.app.call('get',{'id':'7p-seed'})['lens']);l['surfaces'][0]['thickness_mm']=-1
        with self.assertRaises(ValueError):validate(l)
if __name__=='__main__':unittest.main(verbosity=2)
