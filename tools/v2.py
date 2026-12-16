#!/usr/bin/env python3
"""타이머 성경 '읽은 후 정리' v2 작업 도구.
  python3 tools/v2.py next          → 이번 차례에 쓸 장 목록(구약 묶음 + 신약 묶음)
  python3 tools/v2.py check FILE    → 초안 검사만
  python3 tools/v2.py apply FILE    → 검사 통과 시 summaries/*.json 에 병합하고 progress 갱신
  python3 tools/v2.py status        → 진행 현황
초안 FILE 형식: {"19": {"24": {"t":..,"pre":..,"k":..,"m":..,"v2":{...}}, ...}, "40": {...}}
"""
import json, re, sys, os
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OT_N, NT_N = 44, 13   # 한 번에 구약 44장 + 신약 13장 (토큰 여유를 위해 고정 상한)
def bible():
    s=open(os.path.join(ROOT,'index.html'),encoding='utf-8').read()
    i=s.find('[[["태초에'); arr,_=json.JSONDecoder().raw_decode(s,i)
    ko=re.search(r"var KO=(\[[^\]]*\])",s).group(1); ko=json.loads(ko.replace("'",'"'))
    return arr,ko
ARR,KO=bible()
def queue():
    ot=[19,20]+[b for b in range(1,40) if b not in (19,20)]
    nt=list(range(40,67))
    q=lambda bs:[(b,c) for b in bs for c in range(1,len(ARR[b-1])+1)]
    return q(ot),q(nt)
def load(b): return json.load(open(os.path.join(ROOT,f'summaries/{b}.json'),encoding='utf-8'))
def done(b,c):
    try: return 'v2' in load(b)['ch'][str(c)]
    except Exception: return False
def sv2(b,c):
    try: return load(b)['ch'][str(c)]['v2'].get('sv')==2
    except Exception: return False
def pending():
    # 1순위: 아직 v2가 없는 장. 그 쪽(구약/신약)이 다 끝나면 2순위: 예전 문체(sv 없음) v2를 새 문체로 다시 쓰기
    ot,nt=queue()
    def pick(q):
        a=[x for x in q if not done(*x)]
        return a if a else [x for x in q if not sv2(*x)]
    return pick(ot),pick(nt)
def norm(t): return re.sub(r'\s+','',t)
_ALL=None
def alltext():
    global _ALL
    if _ALL is None: _ALL=norm(''.join(v for bk in ARR for ch in bk for v in ch))
    return _ALL
def parse_ref(r,b):
    r=r.replace(' 참고','').strip()
    m=re.match(r'^(.*?)\s*(\d+):(\d+)(?:\s*[~-]\s*(\d+))?$',r)
    if not m: return 'REF 형식 오류: '+r
    name,c,v1,v2=m.group(1).strip(),int(m.group(2)),int(m.group(3)),m.group(4)
    bb=b if not name else (KO.index(name)+1 if name in KO else None)
    if bb is None: return '책 이름 오류: '+r
    if c>len(ARR[bb-1]): return '장 범위 오류: '+r
    n=len(ARR[bb-1][c-1])
    if v1>n or (v2 and int(v2)>n): return '절 범위 오류: '+r
    return None
def check(d):
    errs=[]
    for b,chs in d.items():
        b=int(b)
        for c,s in chs.items():
            c=int(c); p=f'{KO[b-1]} {c}'
            for k in ('t','pre','k','m','v2'):
                if k not in s: errs.append(f'{p}: {k} 없음')
            if not isinstance(s.get('k'),int) or not 1<=s['k']<=len(ARR[b-1][c-1]): errs.append(f'{p}: k 범위 오류')
            v=s.get('v2',{})
            if v.get('sv')!=2: errs.append(f'{p}: v2.sv 가 2가 아님 (새 문체 표시 필요)')
            for k in ('flow','apply','q'):
                if not v.get(k): errs.append(f'{p}: v2.{k} 없음')
            for sec in ('bg','look'):
                for it in v.get(sec,[]):
                    if it[0] not in ('b','i') or len(it)<2: errs.append(f'{p}: {sec} 항목 형식 오류 {it}')
                    if it[0]=='b' and (len(it)<3 or not it[2]): errs.append(f'{p}: 본문 항목에 출처 없음: {it[1][:30]}')
                    if len(it)>2 and it[2]:
                        e=parse_ref(it[2],b);
                        if e: errs.append(f'{p}: {e}')
            for it in v.get('link',[]):
                e=parse_ref(it[0],b)
                if e: errs.append(f'{p}: {e}')
            strs=[]
            def walk(x):
                if isinstance(x,str): strs.append(x)
                elif isinstance(x,list): [walk(y) for y in x]
                elif isinstance(x,dict): [walk(y) for y in x.values()]
            walk(s)
            quotes=[q for t in strs for q in t.split("'")[1::2] if len(norm(q))>=6]
            for t in strs:
                if t.count("'")%2: errs.append(f"{p}: 작은따옴표 짝이 안 맞음 → {t[:40]}")
            for q in quotes:
                if norm(q) not in alltext(): errs.append(f"{p}: 인용문이 개역한글 본문에 없음 → '{q}'")
    return errs
def cmd_next():
    ot,nt=pending()
    for nm,l in (('구약',ot),('신약',nt)):
        if l and done(*l[0]): print(f'※ {nm}: 새로 쓸 장은 끝났고, 예전 문체 장을 새 문체로 다시 쓰는 차례예요 (v2 전체를 가이드대로 새로 씀).')
    print('구약 묶음:',' '.join(f'{KO[b-1]}{c}' for b,c in ot[:OT_N]))
    print('신약 묶음:',' '.join(f'{KO[b-1]}{c}' for b,c in nt[:NT_N]))
    print(f'남은 장: 구약 {len(ot)}, 신약 {len(nt)}')
def cmd_apply(f,write):
    d=json.load(open(f,encoding='utf-8')); e=check(d)
    if e: print('검사 실패 %d건'%len(e)); [print(' -',x) for x in e]; sys.exit(1)
    print('검사 통과')
    if not write: return
    for b,chs in d.items():
        p=os.path.join(ROOT,f'summaries/{b}.json'); data=load(int(b))
        for c,s in chs.items():
            old=data['ch'].get(c,{}); old.update(s); data['ch'][c]=old
        json.dump(data,open(p,'w',encoding='utf-8'),ensure_ascii=False)
    print('병합 완료'); cmd_next()
if __name__=='__main__':
    a=sys.argv[1:] or ['status']
    if a[0] in ('next','status'): cmd_next()
    elif a[0]=='check': cmd_apply(a[1],False)
    elif a[0]=='apply': cmd_apply(a[1],True)
