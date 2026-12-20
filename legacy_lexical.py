"""ARC Finder v3.8 lexical fallback, limited to explicit ABC practice data.
Uses literal token keys in this small pool. Does not load the original corpus or learned model.
"""
from collections import Counter
from html import unescape
from html.parser import HTMLParser
import math
import re
import unicodedata

def fingerprint(token):
    return token

_HTML = re.compile(r'<(?:!doctype\b|/?(?:html|body|div|span|section|p|h[1-6]|li|ul|ol|var|code|pre|br|nav|script|style|img|math|svg|table|article|a|main|head|header|footer|textarea)\b(?:\s[^<>]*)?/?>)', re.I)

_VOID = frozenset('area base br col embed hr img input link meta param source track wbr'.split())

_HIDDEN = frozenset('script style noscript nav aside head footer header template iframe svg object button form textarea select'.split())

_BREAKS = frozenset('p h1 h2 h3 h4 h5 h6 section article pre li div tr br hr ul ol blockquote'.split())

_STOP = re.compile(r'^(?:入力例|出力例|サンプル|入力(?:形式)?$|出力(?:形式)?$|解説|配点|注意事項|sample\s*(?:input|output)|output(?:\s*format)?$|input(?:\s*format)?$|editorial|explanation|examples?$)',re.I)

_START = re.compile(r'^(?:問題文|問題概要|問題設定|問題|problem\s*statement|statement|description)$',re.I)

class _Text(HTMLParser):
    """Select task scope/lang, never interpret markup or load external content."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.parts = {}
        self.count = 0
        self.skip_depth = 0

    def emit(self, s):
        scope, language, hidden = self.stack[-1][1:] if self.stack else (0, '', False)
        if not hidden and not self.skip_depth:
            self.parts.setdefault((scope,language), []).append(s)

    def handle_starttag(self, tag, attrs):
        if self.skip_depth or len(self.stack) >= 256:
            self.skip_depth += int(tag not in _VOID)
            return
        a = dict(attrs)
        scope, lang, hidden = self.stack[-1][1:] if self.stack else (0, '', False)
        classes = (a.get("class") or "").split()
        if not scope and a.get("id") == "task-statement":
            self.count += 1
            scope = self.count
        if 'lang-ja' in classes:
            lang = 'ja'
        elif 'lang-en' in classes:
            lang = 'en'
        hidden = hidden or tag in _HIDDEN or bool(set(classes) & {'navbar','breadcrumb','editorial','MathJax_Preview','MJX_Assistive_MathML','katex-html','katex-mathml-hidden'})
        if tag == "script" and (a.get("type") or "").startswith("math/tex"):
            hidden = self.stack[-1][-1] if self.stack else False
        if tag != 'br' and tag in _VOID:
            return
        if tag not in _VOID:
            self.stack.append((tag,scope,lang,hidden))
        if tag in _BREAKS:
            self.emit('\n')
        elif tag in ('code','var','math'):
            self.emit(' ')

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if tag in _VOID:
            return
        if self.skip_depth:
            self.skip_depth -= 1
            return
        for i in range(len(self.stack)-1,-1,-1):
            if self.stack[i][0] == tag:
                if tag in _BREAKS:
                    self.emit('\n')
                elif tag in ('code','var','math'):
                    self.emit(' ')
                del self.stack[i:]
                return

    def handle_data(self, data):
        self.emit(data)

    def selected(self):
        for scope in ([1] if self.count else [0]):
            for language in ('ja','en',''):
                s = ''.join(self.parts.get((scope,language), ()))
                if s.strip():
                    return s
        return ''

def normalize_input(raw: str) -> str:
    """Japanese statement + constraints; English fallback. First task on a print page."""
    if not isinstance(raw,str):
        raise TypeError("問題文を文字列で入力してください。")
    if len(raw)>2_000_000:
        raise ValueError("入力が長すぎます。問題文と制約の部分だけを貼ってください。")
    if _HTML.search(raw):
        parser = _Text()
        try:
            parser.feed(raw)
            parser.close()
        except (ValueError, AssertionError):
            raise ValueError("HTMLを読み取れません。問題文をテキストで貼ってください。") from None
        raw = parser.selected()
    else:
        raw = unescape(raw)
    lines = [' '.join(s.split()) for s in raw.replace('\u200b','').splitlines() if s.strip()]
    start = next((i+1 for i,s in enumerate(lines) if _START.fullmatch(s.strip(' :：#'))),0)
    result = []
    for line in lines[start:]:
        header = line.strip(' :：#')
        if _STOP.search(header) or _START.fullmatch(header):
            if header.startswith('配点') and not result:
                continue
            break
        if header in ('制約','Constraints','制限'):
            result.append('制約' if header!='Constraints' else header)
        else:
            result.append(line)
    return '\n'.join(result).strip()

_CONCEPTS = {
 'グラフ': r'無向|有向|グラフ|頂点|辺で|頂点間|各辺|graph|vertices|vertex|edges?',
 '連結': r'連結|つなが|繋が|結ばれ|友人|友達|connected|friends?',
 '木構造': r'根付き木|二分木|辺からなる木|頂点の木|木が|木上|tree\b',
 '経路':r'距離|最短|最小歩数|道順|到達|始点|終点|ゴール|最短路|shortest|distance|reach',
 '格子':r'マス|グリッド|方眼|迷路|上下左右|盤面|grid|square|cell|maze',
 '座標':r'座標|平面|行と列|行目|列目|何行|何列|coordinate|plane',
 'カード':r'カード|トランプ|cards?',
 '関係':r'友達|友人|友だち|friends?',
 '乗り物':r'列車|電車|鉄道|発車|乗車|到着|交通|バス|train|station',
 '文字列':r'文字|英小文字|アルファベット|文字列|string|letters?|characters?',
 '連続部分':r'連続.{0,9}部分|部分文字列|連続する.{0,8}項|contiguous|substring|subarray',
 '列':r'数列|整数列|配列|sequence|array',
 '順列':r'順列|並べ[替か]|入れ替|交換|swap|permutation',
 '単調':r'単調|昇順|降順|増加部分列|非減少|非増加|increasing|decreasing',
 '絶対値':r'絶対値|絶対偏差|\|[^|\n]{0,45}[-−][^|\n]{0,45}\||absolute',
 '区間':r'区間|番目から|範囲|interval|ranges?',
 '更新':r'クエリ|変更|更新|書き換え|置き換え|queries|query|update',
 '合計':r'総和|合計|の和|和が|足し|sum\b|total',
 '個数':r'個数|何通り|何種類|数え|何個|選び方|count|how many|number of',
 '余り':r'余り|あまり|余る|割り切|割って|倍数|約数|因数|剰余|divis|multiple|remainder|gcd|lcm',
 '排他的論理和':r'排他的論理和|xor|oplus',
 '累乗':r'べき乗|累乗|冪乗|指数|power of',
 '組合せ':r'組み合わせ|組合せ|部分集合|組を|組の|subsets?|pairs?',
 '操作':r'操作|繰り返|何回でも|operations?',
 '勝敗':r'勝者|勝ち|勝つ|負け|ゲーム|交互|game|wins?',
 '箱':r'箱|入れられ|収める|容量|ボックス|boxes?|capacity',
 '報酬':r'報酬|利益|価値|給料|稼ぐ|reward|profit|value of',
 '最小化':r'最小|最低|最も小|最短|最も少|minimi|minimum|smallest|fewest',
 '最大化':r'最大|最高|最長|最も大|最も多|maximi|maximum|largest|longest',
 '構築':r'構築|構成せよ|一例|1つ出力|1組求|construct|one such',
 '存在判定':r'判定|可能か|存在するか|できますか|determine|whether',
 '多重集合':r'多重集合|multiset',
 '円周':r'円周|円環|時計回り|円上|円形|circular|circle',
 '二進':r'二進|2進|ビット|01列|binary|bits?',
 'チーム':r'チーム|グループ|group|team',
 '重み':r'重み|重さ|重量|weight',
 '合同計算':r'998244353|1000000007|10\^\{?9\}?\+7|modulo|mod\b',
}

_PATTERNS = [(k,re.compile(p,re.I)) for k,p in _CONCEPTS.items()]

_COMMON = re.compile(r'高橋君|高橋くん|青木君|すぬけ君|すぬけくん|与えられ(?:ます|る|た|ている)|求め(?:てください|よ|る)|出力し(?:てください|なさい)|してください|されます|のです|とする|ただし|について|とき|以下の|このとき|入力はすべて整数|入力は全て整数|を満たす')

def _features(s):
    s = unicodedata.normalize('NFKC',s).casefold()
    s = re.split(r'\n(?:制約|constraints?|制限)\s*(?:\n|$)',s,maxsplit=1)[0]
    s = _COMMON.sub(' ',s)
    f = Counter()
    compact = re.sub(r'\s+', '', s)
    for key,rx in _PATTERNS:
        if rx.search(s) or rx.search(compact):
            f['#'+key] = 1
    for part in re.findall(r'[一-龯々ぁ-んァ-ヶー]+|[a-z]{3,}',s):
        if part.isascii():
            if part not in {'the','and','are','you','for','that','there','has','with','can','given','leq','geq','dots','ldots','cdots','times','frac','mathrm','left','right'}:
                f[part]+=1
            continue
        for n in (2,3):
            for i in range(len(part)-n+1):
                token=part[i:i+n]
                if re.search(r'[一-龯々ァ-ヶ]',token):
                    f[token]+=1
    return f

class _Index:
    def __init__(self, rows, bulk=()):
        self.rows = rows + [row for row,_ in bulk]
        self.features = [Counter({fingerprint(k):v for k,v in _features(row['summary']).items()}) for row in rows]
        self.features += [dict(keys) for _,keys in bulk]
        counts = Counter()
        for c in self.features:
            counts.update(c.keys())
        self.idf = {k:math.log1p((len(self.rows)-v+.5)/(v+.5)) for k,v in counts.items()}
        self.lengths = [sum(c.values()) for c in self.features]
        self.avg = max(1,sum(self.lengths)/max(1,len(self.rows)))

    def rank(self,statement,k,exclude):
        q = {fingerprint(key):key for key in _features(statement)}
        result = []
        for row,c,dl in zip(self.rows,self.features,self.lengths):
            if row['id'] in exclude:
                continue
            common = sorted(c.keys() & q.keys())
            if not common:
                continue
            norm = 1.2*(.35+.65*dl/self.avg)
            parts = []
            for key in common:
                word=q[key]
                factor = 2.0 if word.startswith('#') else (.8 if len(word)==2 else 1.)
                parts.append((factor*self.idf[key]*(2.2*c[key])/(norm+c[key]),word))
            score = sum(v for v,_ in parts)
            evidence = []
            for _,key in sorted(parts,reverse=True):
                key = key.lstrip('#')
                if not any(key in prev or prev in key for prev in evidence):
                    evidence.append(key)
                if len(evidence)>=5:
                    break
            result.append({**row,'tags':list(row['tags']),'score':round(score,4),'evidence':evidence})
        return sorted(result,key=lambda row:(-row['score'],row['id']))[:k]

def rank(rows, statement, k=3):
    # Accept only the passed, curated training pool. No other index is loaded.
    pool = [dict(id=r["id"], summary=r["statement"], tags=[]) for r in rows]
    return [r["id"] for r in _Index(pool).rank(normalize_input(statement), k, set())]
