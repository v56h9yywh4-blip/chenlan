"""Build the public dataset using an allowlist. Source URLs are never executable."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timedelta
from pathlib import Path
from urllib.parse import quote
import json,re,shutil,os
from bs4 import BeautifulSoup
from feeds import now, CN, get, newcomers, check_date, feed, fail
from china import news

NAMES=re.compile(r'[a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+')
DROP=re.compile(r'(?i)nsfw|uncensored|no.filter|18\+|porn|adult.only|access.token|exploit framework|malware|pentest|reverse.api.engineer|bypass|penetration test|trojan|stealer|evasi.on|crack.ed|vulnerability scanner|fullz|漏扫|免杀|脱衣|渗透测试|反检测|裸照|刷星|刷量|翻墙|加群|破解')
RULES={
 'AI':r'\b(?:ai|gpt|llms?|rag|vlms?|mcp|agents?|codex|claude|ml)\b|智能体|人工智能|大模型|machine learning|agentic|deepseek|语言模型|language model|diffusion model|speech recognition|neural|transcription|ai-powered',
 '自动化':r'automat|workflow|agentic|orchestrat|news radar|task runner|pipeline|coding agent|agent skill|assistant|批量|自动化|工作流|新闻雷达|定时',
 '实用软件':r'windows|macos|desktop|notepad|android|iphone|mobile app|task manager|clipboard|notes|calendar|excel|photo management|PDF|office|生产力|效率|笔记|桌面|文件管理|屏幕|剪贴板|工具箱',
 '开发工具':r'\b(?:sdk|cli|ide|api)\b|developer|framework|debugg|terminal|编程|开发|命令行|code review|coding|programming|database|compiler|library',
 '设计创作':r'\bui\b|\bux\b|design|photo|video|animation|3d |diagram|motion|设计|创作|视频|图像|剪辑'}
ARCH=Path('archive')
SITE=Path('_site')
E=json.loads(Path('descriptions.json').read_text(encoding='utf8'))
def write(path,data):
    path.parent.mkdir(exist_ok=True,parents=True)
    path.write_text(json.dumps(data,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf8')
def read(path):
    return json.loads(path.read_text(encoding='utf8'))
def chart(task):
    period,lang=task
    url='https://github.com/trending'+('/'+quote(lang,safe='') if lang else '')+'?since='+period
    name={'daily':'日榜','weekly':'周榜','monthly':'月榜'}[period]+(' · '+lang if lang else '')
    try:
        response=get(url);check_date(response.headers.get('Date'))
        page=BeautifulSoup(response.content,'html.parser',from_encoding='utf8')
        rows=[]
        # Selectors adapted from Horizon GitHubScraper._fetch_trending (MIT).
        for card in page.select('article.Box-row'):
            link=card.select_one('h2 a[href]');stars=card.select_one('a[href$="/stargazers"]')
            label=card.select_one('span.float-sm-right');desc=card.select_one('p')
            language=card.select_one('[itemprop=programmingLanguage]')
            if not (link and stars and label):continue
            repo=link['href'].strip('/')
            if not NAMES.fullmatch(repo):continue
            suffix={'daily':'today','weekly':'this week','monthly':'this month'}[period]
            gain=re.fullmatch(r'(\d+) stars? '+suffix,' '.join(label.stripped_strings).replace(',',''))
            total=stars.get_text(strip=True).replace(',','')
            if not gain or not total.isdigit():continue
            rows.append(dict(name=repo,stars=int(total),lang=language.get_text(strip=True) if language else '',
                 desc=' '.join(desc.stripped_strings)[:260] if desc else '',**{period:int(gain[1])}))
        if not rows:raise ValueError('no valid rows')
        return feed(name,url,rows)
    except Exception as exc:return feed(name,url,error=fail(exc))

def projects():
    rot=[('rust','java'),('c++','javascript'),('ruby','kotlin'),('java','swift'),('rust','c#'),('c++','java'),('rust','javascript')]
    langs=['python','typescript','go',*rot[now().weekday()]]
    todo=[(period,'') for period in ('weekly','daily','monthly')]+[('weekly',lang) for lang in langs]
    with ThreadPoolExecutor(3) as pool:
        feeds=list(pool.map(chart,todo))+[newcomers()]
    return feeds

def clean(s,n=240):
    return ' '.join(re.sub(r'https?://\S+|www\.\S+|[\x00-\x1f\u202a-\u202e\u2066-\u2069]',' ',s or '').split())[:n]
def merge(feeds):
    repos={}
    for f in feeds:
        for row in f['items']:
            key=row['name'].lower()
            if not NAMES.fullmatch(key) or any(t in ('.','..') for t in key.split('/')):continue
            text=clean(row.get('desc'))
            if DROP.search(key+' '+text) or (not text and key not in E):continue
            short=E.get(key,text)
            tags=[label for label,rx in RULES.items() if re.search(rx,key.split('/')[1]+' '+text+' '+short,re.I)]
            if key=='debpalash/voicestudio' and 'AI' not in tags:tags.append('AI')
            rec=repos.setdefault(key,dict(name=row['name'],stars=int(row['stars']),lang=clean(row.get('lang'),36),
                                          summary=short,tags=tags))
            for k in ('weekly','monthly','daily','created'):
                if row.get(k) is not None:rec.setdefault(k,row[k])
    return sorted(repos.values(),key=lambda x:(-x.get('weekly',-1),-x.get('daily',-1),-x['stars']))

def archive(data):
    ARCH.mkdir(exist_ok=True)
    dt=datetime.fromisoformat(data['at']);path=ARCH/(dt.date().isoformat()+'.json')
    if not path.exists() or (datetime.fromisoformat(read(path)['at']).hour<8<=dt.hour):
        write(path,data)
    for p in ARCH.glob('????-??-??.json'):
        if p.stem<(dt.date()-timedelta(days=35)).isoformat():p.unlink()

def publish(data):
    SITE.mkdir(exist_ok=True)
    for asset in ('style.css','brand.svg','mountains.svg','site.js'):
        shutil.copyfile(asset,SITE/asset)
    history=sorted(ARCH.glob('????-??-??.json'),reverse=True)[:36]
    for p in history:
        (SITE/'archive').mkdir(exist_ok=True)
        shutil.copyfile(p,SITE/'archive'/p.name)
    records={x['name'].lower():[] for x in data['repos']}
    for p in reversed(history):
        past=read(p)
        if past['at'][:10]==data['at'][:10]:continue
        for x in past['repos']:
            if x['name'].lower() in records:
                records[x['name'].lower()].append([past['at'],x['stars']])
    for x in data['repos']:
        records[x['name'].lower()].append([data['at'],x['stars']])
    write(SITE/'latest.json',data)
    bundle={'data':data,'history':[p.stem for p in history],'counts':records}
    rendered=Path('index.html').read_text('utf8').replace('@@DATA@@',json.dumps(bundle,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c'))
    (SITE/'index.html').write_text(rendered,encoding='utf8')
    allowed={'at','repos','coverage','chinaCount','aiCount','newsAt'}
    assert set(data)<=allowed
    assert all(set(r)<={'name','stars','summary','lang','tags','weekly','monthly','daily','created'} for r in data['repos'])

def run():
    with ThreadPoolExecutor(2) as pool:
        cn=pool.submit(news);gh=pool.submit(projects)
        feeds=gh.result()
        try:reports=cn.result()
        except Exception:reports=[]
    items=[a for f in reports for a in f['items']]
    data=dict(at=now().isoformat(),repos=merge(feeds),
      coverage=[dict(name=f['name'],count=len(f['items']),error=f['error'] or f.get('note','')) for f in feeds],
      chinaCount=sum(1 for x in items if x['cat']!='AI'),aiCount=sum(1 for x in items if x['cat']=='AI'),newsAt=now().isoformat())
    print('Sources:',[(f['name'],len(f['items'])) for f in feeds],flush=True)
    print('Projects:',len(data['repos']),'Domestic candidates:',len(items),flush=True)
    if not any(r.get('weekly') for r in data['repos']):
        raise SystemExit('No valid weekly chart. Keep the last successful site.')
    archive(data);publish(data)
if __name__=='__main__':run()
