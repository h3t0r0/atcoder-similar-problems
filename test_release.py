import json, unittest
from pathlib import Path
import gzip
from ranker import Ranker, raw
from app import page

HERE=Path(__file__).resolve().parent
ORDINARY='N 個の配列の要素について、それぞれ整数を加え、二つの区間の要素の総和を比較してください。区間はクエリとして指定されます。'
class ReleaseTest(unittest.TestCase):
    def test_statement_only(self):
        a='<div id="task-statement"><section><h3>問題文</h3><p>'+ORDINARY+'</p></section><section class="editorial"><p>hiddentoken</p></section></div>'
        self.assertEqual(raw(ORDINARY),raw(a))
    def test_rank(self):
        model=json.loads(gzip.decompress((HERE/'model.json.gz').read_bytes()))
        r=Ranker(model)
        for p in model['candidates']:
            self.assertTrue(set(p).isdisjoint({'statement','editorial','technique'}))
        self.assertNotIn('labels',model)
        results=r.rank(ORDINARY)
        self.assertEqual(10,len(results))
        self.assertTrue(all(s['url'].startswith('https://atcoder.jp/') for s in results))
        self.assertEqual(results,r.rank(ORDINARY))
    def test_page_sanitization(self):
        out=page('<b>sample</b>',[dict(id='test',title='<i>markup</i>',url='https://atcoder.jp/')])
        self.assertIn('&lt;b&gt;sample',out)
        self.assertIn('&lt;i&gt;markup',out)
if __name__=='__main__':unittest.main()
