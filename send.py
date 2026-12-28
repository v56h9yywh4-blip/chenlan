"""PushPlus one-to-one only. Run with isolated stdlib, no external dependencies."""
import json,os,sys
from pathlib import Path
from urllib.request import build_opener,HTTPRedirectHandler,ProxyHandler,Request
from datetime import datetime,timedelta,timezone

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

def deliver():
    if os.environ.get('GITHUB_REPOSITORY')!='v56h9yywh4-blip/chenlan' or os.environ.get('GITHUB_REF')!='refs/heads/main':
        raise SystemExit('Delivery restricted to the main repository.')
    secret=os.environ.pop('PUSHPLUS_TOKEN','').strip()
    if not secret or len(secret)>180 or any(c.isspace() for c in secret):
        raise SystemExit('Check the repository secret.')
    if os.environ.get('GITHUB_EVENT_NAME')=='workflow_dispatch':
        title='晨览 · 云端连接测试'
        content='<p>这是来自 GitHub Actions 的个人测试消息。</p><p><a href="https://v56h9yywh4-blip.github.io/chenlan/">打开晨览，查看最新榜单 ↗</a></p><p>早报计划于每天北京时间 08:30 开始生成。</p>'
    elif os.environ.get('GITHUB_EVENT_NAME')=='schedule':
        path=Path(os.environ['RUNNER_TEMP'])/'chenlan-message.json'
        message=json.loads(path.read_text(encoding='utf8'))
        title=message['title'];content=message['content']
        if datetime.now(timezone(timedelta(hours=8))).date().isoformat() not in title or not 30<len(content)<18000:raise SystemExit('Message missing or expired.')
    else:raise SystemExit('Unexpected trigger.')
    payload={'token':secret,'title':title,'channel':'wechat','template':'html','content':content}
    req=Request('https://www.pushplus.plus/send',data=json.dumps(payload,ensure_ascii=False).encode(),headers={'Content-Type':'application/json; charset=utf-8'},method='POST')
    try:
        with build_opener(ProxyHandler({}),NoRedirect()).open(req,timeout=22) as response:
            result=json.loads(response.read(16384))
        code=result.get('code')
        if type(code)!=int:raise ValueError()
        if code!=200:raise SystemExit('PushPlus rejected request, code '+str(code))
        receipt=result.get('data')
        if not isinstance(receipt,str) or not receipt:raise ValueError()
        if ',' in receipt:raise SystemExit('Multiple receipts returned. Review personal forwarding settings.')
    except Exception:raise SystemExit('Request status unknown. Check the phone before attempting another delivery.') from None
    print('PushPlus accepted one request. Confirm receipt on the phone.')
if __name__=='__main__':deliver()
