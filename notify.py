"""Compose public-source headlines. This process has no access to the notification key."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timedelta
from pathlib import Path
import json,html,re
from urllib.parse import urlsplit
from china import news,same_event,SITES
from collect import clean,projects,merge,read,ARCH,NAMES
from feeds import get,now

URL='https://v56h9yywh4-blip.github.io/chenlan/'
LINKS={urlsplit(x).hostname for x in SITES.values()}|{'github.com','v56h9yywh4-blip.github.io'}

def safeurl(url):
    p=urlsplit(url)
    return p.scheme=='https' and p.netloc in LINKS and not p.query and not p.fragment and re.fullmatch(r'/[A-Za-z0-9_./%+-]+',p.path)
def link(url,label):
    t=html.escape(clean(label,130))
    return '<a href="'+html.escape(url,quote=True)+'">'+t+'</a>' if safeurl(url) else t
def shortlist(rows,field,n):
    taken=[];remaining=[];seen=set()
    for x in rows:
        k=x[field]
        if k not in seen:seen.add(k);taken.append(x)
        else:remaining.append(x)
    return (taken+remaining)[:n]
def github():
    try:
        data=get(URL+'latest.json').json()
        age=(now()-datetime.fromisoformat(data['at'])).total_seconds()
        if 0<=age<=3*3600 and any(x.get('weekly') for x in data['repos']):return data
    except Exception:pass
    return {'at':now().isoformat(),'repos':merge(projects())}
def chosen(items):
    seen=set(); found=[]
    weeks=[x for x in items if x.get('weekly') and NAMES.fullmatch(x['name'])]
    weeks.sort(key=lambda x:x['weekly'],reverse=True)
    preferred=[x for x in weeks if set(x['tags'])&{'AI','自动化','实用软件'}]
    for x in weeks[:2]+preferred+weeks:
        if x['name'].lower() in seen:continue
        found.append((x,'周增',x['weekly']));seen.add(x['name'].lower())
        if len(found)>=5:break
    for key,label,score in [('daily','日增','daily'),('created','新仓累计','stars')]:
        more=[x for x in items if x.get(key) and NAMES.fullmatch(x['name']) and x['name'].lower() not in seen]
        if more:
            x=max(more,key=lambda r:r[score]);found.append((x,label,x[score]));seen.add(x['name'].lower())
    return found
def recap(day,items,days):
    start=ARCH/((day-timedelta(days=days)).isoformat()+'.json')
    if not start.exists():return ''
    previous=read(start)
    delta=now()-datetime.fromisoformat(previous['at'])
    if abs(delta.total_seconds()-days*86400)>3600:return ''
    known={i['name'].lower():i['stars'] for i in previous['repos']}
    pairs=[(i['stars']-known[i['name'].lower()],i) for i in items if i['name'].lower() in known]
    pairs.sort(key=lambda p:-p[0])
    if not pairs:return ''
    return '<h3>近 '+str(days)+' 天回顾</h3><p>同一时间段可比较的 '+str(len(pairs))+' 个项目中，以下项目按净增排名靠前。</p>'+''.join('<p>'+link('https://github.com/'+x['name'],x['name'])+'　'+format(gain,'+,')+' ★</p>' for gain,x in pairs[:3])
def build(data,items):
    today=now().date()
    out=['<p>'+link(URL,'打开晨览 · 全部榜单与历史趋势 ↗')+'</p>']
    repos=data['repos']
    if repos:
        out.append('<h3>GitHub 精选</h3>')
        for x,label,num in chosen(repos):
            out.append('<p><strong>'+link('https://github.com/'+x['name'],x['name'])+'</strong>　'+label+' '+format(num,',')+' ★<br>'+html.escape(clean(x['summary'],88))+'</p>')
        if today.weekday()==0:out.append(recap(today,repos,7))
        if today.day==1:out.append(recap(today,repos,30))
    else:out.append('<p>GitHub 榜单暂时无法更新。</p>')
    items=sorted(items,key=lambda i:-i['priority'])
    seen=[]
    for item in items:
        if any(same_event(item['title'],old['title']) for old in seen):continue
        if not safeurl(item['url']):continue
        if not now()-timedelta(hours=24)<=datetime.fromisoformat(item['published'])<=now():continue
        item['angle']=next((k for k,v in [('治理','法草案|治理|安全|监管|立法'),('机器人','机器人|机器狗|具身'),('算力','算力|芯片'),('应用','视频|生成式|产业|工业|制造')] if re.search(v,item['title'])),'研究与产品')
        seen.append(item)
    for ai,title,group,n in [(False,'国内要闻','cat',4),(True,'AI 专栏','angle',3)]:
        part=shortlist([x for x in seen if (x['cat']=='AI')==ai],group,n)
        out.append('<h3>'+title+'</h3>')
        for item in part:
            out.append('<p>'+html.escape(item[group])+' · '+link(item['url'],item['title'])+'<br><small>'+html.escape(item['source'])+'　'+html.escape(item['published'][5:16].replace('T',' '))+'</small></p>')
        if not part:out.append('<p>过去 24 小时暂无核实发布时间的报道。</p>')
    if not repos and not seen:raise SystemExit('No current content. Notification skipped.')
    out.append('<p><small>北京时间 '+now().strftime('%m-%d %H:%M')+' 整理。周增和日增分开统计，报道时间以原站为准。</small></p>')
    return {'title':'晨览 · '+str(today)+' 开源与科技早报','content':''.join(out)}
def prepare():
    with ThreadPoolExecutor(2) as ex:
        gh=ex.submit(github);cn=ex.submit(news)
        try:data=gh.result()
        except Exception:data={'repos':[]}
        try:items=[x for f in cn.result() for x in f['items']]
        except Exception:items=[]
    result=build(data,items)
    print('Prepared digest from',len(data['repos']),'projects and',len(items),'articles.')
    return result
if __name__=='__main__':
    import os
    path=Path(os.environ['RUNNER_TEMP'])/'chenlan-message.json'
    path.write_text(json.dumps(prepare(),ensure_ascii=False),encoding='utf8')
