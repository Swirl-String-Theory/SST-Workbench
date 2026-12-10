"""Unreduced even Khovanov homology over F2, exact integer-bit elimination.
Diagram: crossing ports (over-in, under-in/out, over-out, under-out/in).
A smoothing pairs (0,3),(1,2), B pairs (0,1),(2,3).
Positive crossing has oriented A smoothing. No torsion information over F2 alone.
"""
from dataclasses import dataclass
from collections import Counter, defaultdict

@dataclass(frozen=True)
class Diagram:
    signs: tuple
    edges: tuple
    free: int = 0
    def __post_init__(self):
        if any(s not in (-1,1) for s in self.signs) or self.free<0: raise ValueError('invalid signs/free circles')
        if sorted(p for e in self.edges for p in e)!=list(range(4*len(self.signs))): raise ValueError('ports must be matched exactly once')

def braid(n, word):
    if n<1: raise ValueError('n')
    top=[None]*n; last=[None]*n; edges=[]; signs=[]
    for k,w in enumerate(word):
        i=abs(w)-1
        if not 0<=i<n-1: raise ValueError('bad braid generator')
        # TL,TR,BR,BL for positive; rotate to over-in for negative.
        a,b,c,d=range(4*k,4*k+4)
        tl,tr,br,bl=(a,b,c,d) if w>0 else (d,a,b,c)
        for lane,port in ((i,tl),(i+1,tr)):
            if last[lane] is None: top[lane]=port
            else: edges.append((last[lane],port))
        last[i],last[i+1]=bl,br
        signs.append(1 if w>0 else -1)
    free=0
    for a,b in zip(last,top):
        if a is None: free+=1
        else: edges.append((a,b))
    return Diagram(tuple(signs),tuple(edges),free)

def circles(d,s):
    n=4*len(d.signs)+d.free; parent=list(range(n))
    def root(a):
        while parent[a]!=a: a=parent[a]
        return a
    def union(a,b):
        a,b=root(a),root(b)
        if a!=b: parent[b]=a
    for a,b in d.edges: union(a,b)
    for k in range(len(d.signs)):
        a,b,c,e=range(4*k,4*k+4)
        for p,q in (((a,b),(c,e)) if s>>k&1 else ((a,e),(b,c))): union(p,q)
    out=defaultdict(set)
    for a in range(n): out[root(a)].add(a)
    return tuple(sorted((frozenset(x) for x in out.values()),key=min))

def transitions(src,dst,labels):
    # bit 0 = 1 (degree +1), bit 1 = x (degree -1)
    si=[i for i,a in enumerate(src) if a not in dst]; di=[i for i,a in enumerate(dst) if a not in src]
    fixed=sum(((labels>>src.index(a))&1)<<j for j,a in enumerate(dst) if a in src)
    if len(si)==2 and len(di)==1:
        x,y=((labels>>i)&1 for i in si)
        return [] if x+y==2 else [fixed|((x+y)<<di[0])]
    if len(si)==1 and len(di)==2:
        a,b=di
        return [fixed|(1<<a)|(1<<b)] if labels>>si[0]&1 else [fixed|(1<<a),fixed|(1<<b)]
    raise ValueError('not a planar merge/split; invalid diagram')

def rank(columns):
    piv={}
    for c in columns:
        while c:
            k=c.bit_length()-1
            if k in piv: c^=piv[k]
            else: piv[k]=c; break
    return len(piv)

def compute(d,max_crossings=10,max_generators=250000):
    n=len(d.signs); neg=d.signs.count(-1); pos=n-neg
    if n>max_crossings: raise ValueError('crossing budget exceeded')
    cs=[circles(d,s) for s in range(1<<n)]
    if sum(1<<len(c) for c in cs)>max_generators: raise ValueError('generator budget exceeded')
    groups=defaultdict(list)
    for s,c in enumerate(cs):
        h=s.bit_count()-neg
        for l in range(1<<len(c)):
            q=s.bit_count()+pos-2*neg+len(c)-2*l.bit_count()
            groups[h,q].append((s,l))
    idx={g:{x:i for i,x in enumerate(v)} for g,v in groups.items()}
    diffs={}; ranks={}
    for (h,q),v in groups.items():
        target=idx.get((h+1,q),{}); cols=[]
        for s,l in v:
            c=0
            for k in range(n):
                if s>>k&1: continue
                t=s|(1<<k)
                for m in transitions(cs[s],cs[t],l): c ^= 1<<target[t,m]
            cols.append(c)
        diffs[h,q]=cols; ranks[h,q]=rank(cols)
    # Check d^2 = 0 for every generator, not only ranks.
    for (h,q),cols in diffs.items():
        nxt=diffs.get((h+1,q),[])
        for c in cols:
            v=0
            while c:
                bit=c&-c; v^=nxt[bit.bit_length()-1]; c^=bit
            if v: raise ArithmeticError('d^2 != 0')
    kh={f'{h},{q}':len(v)-ranks[h,q]-ranks.get((h-1,q),0) for (h,q),v in sorted(groups.items())}
    kh={k:v for k,v in kh.items() if v}
    j=Counter()
    for k,v in kh.items():
        h,q=map(int,k.split(',')); j[q]+=(-1 if h%2 else 1)*v
    return {'kh':kh,'jones_unnormalized':{str(k):v for k,v in sorted(j.items()) if v},'rank_total':sum(kh.values()),'chain_generators':sum(map(len,groups.values())),'d2_zero':True}

def linking_braid(n,word):
    lanes=list(range(n)); encounters=[]
    for w in word:
        i=abs(w)-1; encounters.append((lanes[i],lanes[i+1],1 if w>0 else -1)); lanes[i],lanes[i+1]=lanes[i+1],lanes[i]
    comp={}; k=0
    for i in range(n):
        if i in comp: continue
        j=i
        while j not in comp: comp[j]=k; j=lanes[j]
        k+=1
    links=Counter()
    for a,b,s in encounters:
        a,b=comp[a],comp[b]
        if a!=b: links[tuple(sorted((a,b)))]+=s
    if any(v%2 for v in links.values()): raise ArithmeticError('odd crossing sum')
    return k, {f'{a},{b}':links[a,b]//2 for a in range(k) for b in range(a+1,k)}
