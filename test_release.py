import json, unittest
from pathlib import Path
import gzip
from ranker import Ranker, raw, load_model
from app import page

HERE=Path(__file__).resolve().parent
ORDINARY='N 個の配列の要素について、それぞれ整数を加え、二つの区間の要素の総和を比較してください。区間はクエリとして指定されます。'
class ReleaseTest(unittest.TestCase):
    def test_statement_only(self):
        a='<div id="task-statement"><section><h3>問題文</h3><p>'+ORDINARY+'</p></section><section class="editorial"><p>hiddentoken</p></section></div>'
        self.assertEqual(raw(ORDINARY),raw(a))
    def test_rank(self):
        model=load_model(HERE)
        r=Ranker(model)
        for p in model['candidates']:
            self.assertTrue(set(p).isdisjoint({'statement','editorial','technique'}))
        self.assertNotIn('labels',model)
        results=r.rank(ORDINARY)
        self.assertEqual(10,len(results))
        self.assertTrue(all(s['url'].startswith('https://atcoder.jp/') for s in results))
        self.assertEqual(results,r.rank(ORDINARY))
    def test_legacy_ranking(self):
        archived=json.loads(gzip.decompress((HERE/'model.json.gz').read_bytes()))
        legacy=load_model(HERE,legacy=True)
        self.assertEqual(legacy['coef'],archived['coef'])
        self.assertEqual({r['id'] for r in legacy['candidates']},{r['id'] for r in load_model(HERE)['candidates']})
        self.assertEqual(Ranker(legacy).rank(ORDINARY),Ranker(archived).rank(ORDINARY))
    def test_refit_active(self):
        fit=json.loads((HERE/'learned.json').read_text())
        data=load_model(HERE)
        self.assertEqual(data['coef'],fit['coef'])
        self.assertEqual(len(data['candidates']),sum(p is not None for p in fit['prior_1e6']))
        self.assertTrue(all(0<=d['prior']<=1 for d in data['candidates']))
    def test_page_sanitization(self):
        out=page('<b>sample</b>',[dict(id='test',title='<i>markup</i>',url='https://atcoder.jp/')])
        self.assertIn('&lt;b&gt;sample',out)
        self.assertIn('&lt;i&gt;markup',out)
if __name__=='__main__':unittest.main()
