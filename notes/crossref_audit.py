import csv,json,urllib.request,urllib.parse,re,time
rows=[r for r in csv.DictReader(open('carlquist_publications.csv',encoding='utf-8')) if r['DOI']]
got={}
d=[r['DOI'].lower() for r in rows]
def fetch(chunk):
    u='https://api.crossref.org/works?'+urllib.parse.urlencode({'filter':','.join('doi:'+x for x in chunk),'rows':100,'select':'DOI,volume,issue,page'})
    for t in range(3):
        try:
            q=urllib.request.Request(u,headers={'User-Agent':'dataset-check/1.0'})
            for m in json.load(urllib.request.urlopen(q,timeout=20))['message']['items']: got[m['DOI'].lower()]=m
            return
        except Exception as e: print('retry',e); time.sleep(3)
for i in range(0,len(d),40): fetch(d[i:i+40]); time.sleep(.5)
print('DOIs',len(d),'returned',len(got),'not returned',[x for x in d if x not in got])
n=lambda s:re.sub(r'[\u2010-\u2015]','-',(s or '')).strip()
for k in('volume','issue','page'):
    fill=[];diff=[]
    for r in rows:
        m=got.get(r['DOI'].lower())
        if not m: continue
        v=n(m.get(k)); c=n(r[k])
        if v and not c: fill.append((r['wikidata-id'],v))
        elif v and v!=c and not(k=='page' and c.split('-')[0]==v): diff.append((r['wikidata-id'],r['container-title'][:30],c,v))
    print('==',k,'fillable',len(fill),fill); print('   differs',len(diff),*diff,sep='\n   ')
