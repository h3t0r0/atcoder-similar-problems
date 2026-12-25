"""Standalone local UI for the trained practice snapshot."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from html import escape
from urllib.parse import parse_qs
from pathlib import Path
import argparse
from ranker import Ranker, load_model

ROOT=Path(__file__).resolve().parent
LIMIT=8_000_000

def page(statement='', results=None, error=''):
    context='<p>終了済みの問題の復習用です。問題文と制約を書いたテキストか、保存した問題ページの HTML を入力してください。解答の入力は不要です。検索は端末内で完結し、外部サービスに入力を送信しません。</p>'
    entries=''.join('<li><a target="_blank" rel="noreferrer" href="'+escape(r['url'],quote=True)+'">'+escape(r['id']+' '+r['title'])+'</a></li>' for r in (results or []))
    msg=('<p role="alert">'+escape(error)+'</p>') if error else ''
    return ('<!doctype html><html lang="ja"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>ABC Finder 復習版</title><style>body{max-width:65ch;margin:2rem auto;padding:0 1rem;font:1rem system-ui}textarea{width:100%;box-sizing:border-box;min-height:14rem}button,li{margin-top:.7rem}</style>'
            '<h1>ABC Finder 復習版</h1>'+context+'<form method="post" action="/"><label for="statement">問題文・制約</label><br><textarea required id="statement" name="statement">'+escape(statement)+'</textarea><br><button>類題を検索</button></form>'
            +msg+('<h2>類題候補</h2><ol>'+entries+'</ol>' if results is not None else '')+'</html>')

def handler(ranker):
    class Handler(BaseHTTPRequestHandler):
        def reply(self, content, code=200):
            payload=content.encode('utf-8')
            self.send_response(code)
            self.send_header('Content-Type','text/html; charset=utf-8')
            self.send_header('Content-Length',str(len(payload)))
            self.send_header('Content-Security-Policy',"default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'")
            self.send_header('Cache-Control','no-store')
            self.end_headers();self.wfile.write(payload)
        def do_GET(self):
            self.reply(page(), 200 if self.path=='/' else 404)
        def do_POST(self):
            if self.path!='/': return self.reply(page(error='このページはありません。'),404)
            stmt=''
            try:
                size=int(self.headers.get('Content-Length','0'))
                if not 0<size<=LIMIT: raise ValueError('入力が長すぎるか空欄です。')
                body=self.rfile.read(size)
                if len(body)!=size: raise ValueError('入力を最後まで読み取れませんでした。')
                form=parse_qs(body.decode('utf-8'),max_num_fields=2,keep_blank_values=True)
                fields=form.get('statement',[])
                if len(fields)!=1 or not fields[0].strip(): raise ValueError('問題文を入力してください。')
                stmt=fields[0]
                return self.reply(page(stmt,ranker.rank(stmt)))
            except (ValueError,TypeError) as e: return self.reply(page(stmt,error=str(e)),400)
    return Handler

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--port',type=int,default=8877)
    p.add_argument('--legacy',action='store_true',help='以前の v8 の順位付けを使う（候補は最新版と同じ）')
    a=p.parse_args()
    try:
        ranker=Ranker(load_model(ROOT,legacy=a.legacy))
    except (OSError, ValueError, EOFError) as e:
        p.error(f'モデルを読み込めません。ZIPをフォルダごと解凍してください: {e}')
    try:
        server=ThreadingHTTPServer(('127.0.0.1',a.port),handler(ranker))
    except OSError as e:
        p.error(f'起動できません。ポートを変えるには --port 8878 を指定してください: {e}')
    with server:
        print('http://127.0.0.1:'+str(server.server_address[1]),flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass

if __name__=='__main__':main()
