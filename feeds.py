"""Public charts. Keep signal windows separate and date every source."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timedelta,timezone
from email.utils import parsedate_to_datetime
from urllib.parse import quote
import json,re,time,os
import requests
from bs4 import BeautifulSoup

CN=timezone(timedelta(hours=8))
def now():return datetime.now(CN).replace(microsecond=0)
def get(url):
    for attempt in range(2):
        try:
            headers={'User-Agent':'Chenlan/1.1 (public feed reader)','Accept-Language':'en-US,en;q=0.9'}
            if url.startswith('https://api.github.com/') and os.getenv('GITHUB_TOKEN'):
                headers['Authorization']='Bearer '+os.environ['GITHUB_TOKEN']
            r=requests.get(url,timeout=(5,12),allow_redirects=False,headers=headers)
            r.raise_for_status()
            if r.is_redirect:raise ValueError('redirect')
            return r
        except requests.RequestException as exc:
            if attempt or exc.response is not None:raise
            time.sleep(.6)

def fail(exc):
    code=getattr(getattr(exc,'response',None),'status_code',None)
    if code in (403,429): return '访问受限'
    if code:return f'HTTP {code}'
    if isinstance(exc,ValueError):return '数据过期或页面结构变化'
    return '暂时无法连接'

def feed(name,url,items=None,error='',note=''):
    return dict(name=name,url=url,items=items or [],error=error,note=note,at=now().isoformat())

def check_date(value):
    if value and abs((now()-parsedate_to_datetime(value)).total_seconds())>21600:raise ValueError('cache expired')

def newcomers():
    start=(now().astimezone(timezone.utc)-timedelta(days=7)).strftime('%Y-%m-%dT%H:%M:%SZ')
    url=requests.Request('GET','https://api.github.com/search/repositories',params=dict(q=f'created:>={start} stars:>=50 archived:false fork:false',sort='stars',order='desc',per_page=30)).prepare().url
    try:
        r=get(url);check_date(r.headers.get('Date')); body=r.json()
        rows=[dict(name=x['full_name'],stars=x['stargazers_count'],lang=x['language'] or '',desc=(x['description'] or '')[:300],created=x['created_at'],license=(x['license'] or {}).get('spdx_id','')) for x in body['items'] if not x['fork'] and not x['archived'] and re.fullmatch('[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+',x['full_name'])]
        return feed('新仓库',url,rows,note='搜索结果不完整' if body.get('incomplete_results') else '')
    except Exception as e:return feed('新仓库',url,error=fail(e))

