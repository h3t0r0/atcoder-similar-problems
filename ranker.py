"""Offline practice retrieval: infer rankings from the statement, never query ID labels."""
from collections import Counter
from math import log1p,sqrt
from pathlib import Path
import gzip
import argparse,json
from legacy_lexical import _features,normalize_input,_CONCEPTS
from bulk_safe import fingerprint

HERE=Path(__file__).resolve().parent
FEATURE_NAMES=('lexical','same_concept','concept_query_coverage','concept_ref_coverage',
               'token_query_coverage','token_ref_coverage','relative_length',
               'candidate_prior','lex_times_prior','shared_concept_two','length_word_match')
PRIOR_SMOOTH=20.
MIN_LENGTH=1

def raw_text(text):
    return _features(normalize_input(text))

def from_literal(counts):
    out={fingerprint(k):v for k,v in counts.items()}
    if len(out)!=len(counts): raise ValueError('local feature collision')
    return out

CONCEPT_KEYS=frozenset(fingerprint('#'+k) for k in _CONCEPTS)
def raw(text):
    return from_literal(raw_text(text))

def tfidf(counts,idf):
    a={k:log1p(v)*idf[k] for k,v in counts.items() if k in idf}
    norm=sqrt(sum(v*v for v in a.values()))
    return {k:v/norm for k,v in a.items()} if norm else {}

def encode(counts,idf):
    return tfidf(counts,idf), CONCEPT_KEYS & counts.keys(), sum(counts.values())

def features(q,c,p):
    qv,qc,ql=q; cv,cc,cl=c
    short,long=(qv,cv) if len(qv)<=len(cv) else (cv,qv)
    lexical=sum(v*long.get(k,0.) for k,v in short.items())
    n=len(qc&cc); terms=len(qv.keys()&cv.keys())
    return (lexical,n/max(1,len(qc|cc)),n/max(1,len(qc)),n/max(1,len(cc)),
            terms/max(1,len(qv)),terms/max(1,len(cv)),min(ql,cl)/max(1,ql,cl),
            p,lexical*p,float(n>=2),min(ql,cl)/max(1,ql,cl)*lexical)

class Ranker:
    def __init__(self,data):
        self.data=data
        self.refs=[(d,(d['v'],set(d['concept']),d['n'])) for d in data['candidates']]

    def rank(self,text,top=10):
        q=encode(raw(text),self.data['idf'])
        if not q[0] and not q[1]: raise ValueError('検索に使える語句が見つかりません。問題文と制約を入力してください。')
        scored=[]
        for d,c in self.refs:
            f=features(q,c,d['prior'])
            merit=sum(w*(x-m)/s for w,x,m,s in zip(self.data['coef'],f,self.data['mean'],self.data['scale']))
            scored.append((merit,f[0],d['id'],d['title'],d['url']))
        return [dict(id=pid,title=title,url=url,score=round(s+self.data['intercept'],5))
                for s,lex,pid,title,url in sorted(scored,key=lambda x:(-x[0],-x[1],x[2]))[:top]]

def main():
    p=argparse.ArgumentParser(description='ABC Finder: 終了済みの問題を復習するためのオフライン検索')
    source=p.add_mutually_exclusive_group(required=True)
    source.add_argument('--file',type=Path,help='問題文テキスト、または保存した問題HTML')
    source.add_argument('--text',help='問題文を直接入力')
    p.add_argument('--top',type=int,default=10,choices=range(1,51),metavar='1-50')
    a=p.parse_args()
    try:
        data=json.loads(gzip.decompress((HERE/'model.json.gz').read_bytes()))
        if a.file:
            with a.file.open(encoding='utf-8-sig') as f: stmt=f.read(2_000_001)
        else: stmt=a.text
        print(json.dumps(Ranker(data).rank(stmt,a.top),ensure_ascii=False,indent=2))
    except (ValueError,OSError) as e: p.error(str(e))

if __name__=='__main__': main()
