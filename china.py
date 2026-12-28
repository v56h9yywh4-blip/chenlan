"""China-based indexes. Count only articles with a verified publication timestamp."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timedelta
from difflib import SequenceMatcher
from urllib.parse import urljoin,urlparse
import re
from bs4 import BeautifulSoup
from urllib.parse import unquote_plus,urlsplit
# URL normalisation from Horizon v2.1.0 (see HORIZON-LICENSE)
_TRACKING_QUERY_PARAMETERS = {
    "_ga",
    "dclid",
    "fbclid",
    "gclid",
    "igshid",
    "li_fat_id",
    "mc_cid",
    "mc_eid",
    "msclkid",
    "ttclid",
    "twclid",
    "vero_id",
}


def deduplication_url_key(url: str) -> tuple[str, str, str, str, int | None, str, str]:
    """Ignore fragments and tracking, preserving other query parts in order."""
    parsed = urlsplit(url)
    scheme = parsed.scheme.lower()
    host = (parsed.hostname or "").lower()
    port = parsed.port
    if (scheme, port) in {("http", 80), ("https", 443)}:
        port = None

    query_parts = []
    for part in parsed.query.split("&") if parsed.query else []:
        name = unquote_plus(part.partition("=")[0]).lower()
        if name.startswith("utm_") or name in _TRACKING_QUERY_PARAMETERS:
            continue
        query_parts.append(part)

    return (
        scheme,
        parsed.username or "",
        parsed.password or "",
        host,
        port,
        parsed.path.rstrip("/") or "/",
        "&".join(query_parts),
    )



from feeds import CN,now,get,feed,fail

SITES={'新华要闻':'https://www.news.cn/','新华时政':'https://www.news.cn/politics/',
 '新华科技':'https://www.news.cn/tech/','国家统计局':'https://www.stats.gov.cn/sj/zxfb/',
 '中国政府网':'https://www.gov.cn/','中国新闻网':'https://www.chinanews.com.cn/scroll-news/news1.html','央视新闻':'https://news.cctv.com/china/'}
RULES={'AI':r'人工智能|(?<![a-z])ai(?![a-z])|大模型|智能体|具身智能|机器狗|人形机器人|算力|多模态|deepseek|深度求索|通义千问|生成式|智谱|自动驾驶|机器学习|智能机器人',
 '政策':r'草案|立法|修法|审议|人大常委会|印发|国务院|监管规定|条例|法规|全国政协|法律|出台|办法|新规|改革|政策解读|部署',
 '民生':r'民生|就业|医疗|医保|住房|铁路|列车|出入境|护照|社保|居民|交通|养老|补贴|教育|出行|气温|天气|降雪|出境|旅游|台风|暴雨|高铁|票价|缴费|网办|快递|签注|地铁|学位',
 '经济':r'国内生产总值|GDP|工业|投资|融资|消费|企业|进出口|外贸|央行|物价|信贷|经济|生产指数|税收|金融|财政|利率|制造业|证券|资本市场|长三角|数字人民币',
 '科技':r'卫星|火箭|科学|科技|航天|光伏|能源|芯片|无人机|量子|航空|材料|数字化|突破|实验室|科研|工业软件|电池|空间站|创新成果|集成电路|5G|6G|新能源|半导体|望远镜'}
def category(t):return next((k for k,v in RULES.items() if re.search(v,t,re.I)),'综合')

def index(key):
    url=SITES[key]
    try:
        soup=BeautifulSoup(get(url).content,'html.parser',from_encoding='utf-8'); links={}
        for a in soup.select('a[href]'):
            u=urljoin(url,a['href']).split('#')[0].replace('http://','https://',1)
            if urlparse(u).netloc!=urlparse(url).netloc or not u.startswith('https://') or u in links:continue
            title=' '.join((a.get('title') or a.get_text(' ',strip=True)).split())
            if not 9<=len(title)<=54 or re.search(r'\.\.\.|专题|AI创意|企业风采|广告|股价|收盘|市值|港股|早盘',title):continue
            if key.startswith('新华') and not re.search(r'news.cn/(?:politics|local|fortune|tech|legal|health|energy|edu|finance|science|enterprise|city|food|gongyi|gangao|auto|digital|info)/\d{8}/',u):continue
            if key=='中国新闻网' and not re.search(r'cn/(?:gn|cj|sh|edu|jk|it|auto)/20\d\d/',u):continue
            if key=='中国政府网' and not re.search(r'/20\d{4}/content_\d+\.htm',u):continue
            if key=='国家统计局' and not re.search(r't\d{8}_\d+.html',u):continue
            if key=='央视新闻' and 'ARTI' not in u:continue
            if key not in ('国家统计局','中国政府网') and not any((now()-timedelta(days=n)).strftime('%Y%m%d') in re.sub('[-/]','',u) for n in (0,1)):continue
            cat=category(title)
            if cat=='综合':cat={'新华科技':'科技','国家统计局':'经济','中国政府网':'政策'}.get(key,cat)
            if cat=='综合' and key=='中国新闻网':continue
            links[u]=dict(title=title,url=u,cat=cat,source=key,order=len(links))
        return feed(key,url,list(links.values()),note='' if links else '未找到近期候选')
    except Exception as e:return feed(key,url,error=fail(e))

def publication(soup):
    for value in [m.get('content','') for m in soup.select('meta[name=publishdate],meta[name=pubdate],meta[name=publish_time],meta[property="article:published_time"],meta[name=PubDate]')]+[' '.join(soup.stripped_strings)[:2200]]:
        m=re.search(r'(20\d\d)\s*[-年/]?\s*(\d{1,2})\s*[-月/]\s*(\d{1,2})\s*日?[ T\s]*(\d{1,2}):(\d\d)(?::(\d\d))?',value)
        if m:return datetime(*[int(n or 0) for n in m.groups()],tzinfo=CN)

def detail(item):
    try:
        soup=BeautifulSoup(get(item['url']).content,'html.parser',from_encoding='utf-8'); date=publication(soup)
        if not date:return 'undated'
        if not now()-timedelta(hours=24)<=date<=now()+timedelta(minutes=1):return 'old'
        if soup.title:
            headline=re.split(r'-新华网| - 国家统计局|__中国政府网|_新闻频道|[-_]中新网| - 中国新闻网|_政策解读_',soup.title.get_text(strip=True))[0].strip()
            if 9<len(headline)<60:item['title']=headline
        if category(item['title'])=='AI':item['cat']='AI'
        return {**item,'published':date.isoformat()}
    except Exception:return 'unavailable'

def priority(i):
    bonus=0
    for v,k in [(12,'全国|发布|实施|今起|我国|首个|新规|新增|出台|重要|开始|公布|印发|草案|人形机器人|重大|调图|新列车|正式|通知|扩大'),(9,'国家|国务院|网办|补贴|GDP|国内生产总值|施行|人工智能法|审议|铁路|首批|科技部|成功|落地|医保|调整'),(4,'财政|政策|算力|央行|中国|生成式|通报|工业|工资|安全')]:
        if re.search(k,i['title']):bonus+=v
    return round(bonus+dict(国家统计局=12,中国政府网=8,新华科技=6,新华时政=5,新华要闻=5,央视新闻=4).get(i['source'],0)-min(i['order'],50)*.09,1)

def same_event(a,b):
    def key(t):return re.sub('[^0-9a-zA-Z\u4e00-\u9fff]','',t.split('丨')[-1]).lower()
    x,y=key(a),key(b)
    for p in ('铁路.*运行图|动车组.*车次变更','GDP.*核实|国内生产总值.*核实','出入境证件.*网办','人工智能法.*草案','京沪.*直达|北京至上海.*直达','往来港澳.*人才签注','教师法.*(修订|修法)|修法.*教师队伍'):
        if re.search(p,a,re.I) and re.search(p,b,re.I):return True
    return x in y or y in x or SequenceMatcher(None,x,y).ratio()>.65

def news():
    with ThreadPoolExecutor(5) as ex:
        sites=list(ex.map(index,SITES)); pool={}
        for f in sites:
            for it in f.pop('items'):pool.setdefault(deduplication_url_key(it['url']),it)
            f.update(items=[],checked=0,missed=0)
        selected=[]
        for cat,quota in [('AI',9),('经济',6),('政策',8),('科技',6),('民生',7),('综合',2)]:
            group=sorted([it for it in pool.values() if it['cat']==cat],key=priority,reverse=True)
            # Sample across outlets before filling by score. Prefer the primary publisher.
            leads=[next(i for i in group if i['source']==s) for s in dict.fromkeys(i['source'] for i in group)]
            selected+=(leads+[i for i in group if i not in leads])[:quota]
        selected.sort(key=lambda i:(i['source'] in ('中国政府网','国家统计局'),priority(i)),reverse=True)
        byname={f['name']:f for f in sites}; seen=[]
        for it,result in zip(selected,ex.map(detail,selected)):
            record=byname[it['source']]; record['checked']+=1
            if not isinstance(result,dict):
                if result!='old':record['missed']+=1
                continue
            if any(same_event(result['title'],o['title']) for o in seen):continue
            result['priority']=priority(result); record['items'].append(result); seen.append(result)
    return sites
