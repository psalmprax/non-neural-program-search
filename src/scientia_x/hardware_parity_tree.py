"""Dirty-ancilla exact parity tree synthesis and CNOT-block grouping."""
from collections import defaultdict
import random

def linear(n,ops):
    a=[1<<i for i in range(n)]
    for u,v in ops:
        if not 0<=u<n or not 0<=v<n or u==v:raise ValueError("CNOT")
        a[v]^=a[u]
    return a

def tree_word(root,terminals,edges,fanout=False):
    terminals=tuple(terminals);terms=set(terminals);adj=defaultdict(set)
    if len(terms)!=len(terminals):raise ValueError("duplicate terminal")
    if not terms or root in terms:raise ValueError("terminals")
    for a,b in edges:
        if a==b:raise ValueError("self edge")
        adj[a].add(b);adj[b].add(a)
    parent={root:None};order=[root]
    for v in order:
        for u in sorted(adj[v]):
            if u==parent[v]:continue
            if u in parent:raise ValueError("cyclic tree")
            parent[u]=v;order.append(u)
    if not terms<=parent.keys() or set(adj)!=set(parent):raise ValueError("disconnected tree")
    # Top-down pre-copy cancels unselected dirty vertices; bottom-up parity;
    # reverse all operations targeting internal vertices to restore transients.
    pre=[(u,parent[u]) for u in order[1:] if u not in terms]
    post=[(u,parent[u]) for u in reversed(order[1:])]
    seq=pre+post
    seq+=list(reversed([e for e in seq if e[1]!=root]))
    if fanout:seq=[(b,a) for a,b in reversed(seq)]
    n=max(parent)+1
    hoped=[(root,i) if fanout else (i,root) for i in sorted(terms)]
    if linear(n,seq)!=linear(n,hoped):raise AssertionError("dirty parity tree")
    return seq

def pruned_tree(root,terms,edges,weights):
    # Kruskal minimum spanning tree of the union, then remove nonterminal leaves.
    vertices={root,*terms,*[x for edge in edges for x in edge]};p={x:x for x in vertices}
    def find(x):
        while p[x]!=x:x=p[x]
        return x
    tree=set()
    for a,b in sorted(edges,key=lambda e:(weights[e],e)):
        x,y=find(a),find(b)
        if x!=y:p[x]=y;tree.add((a,b))
    while True:
        deg=defaultdict(int)
        for a,b in tree:deg[a]+=1;deg[b]+=1
        leaves={i for i,d in deg.items() if d==1 and i!=root and i not in terms}
        if not leaves:break
        tree={e for e in tree if not leaves.intersection(e)}
    return tree

def route_star(root,terminals,paths,weights,fanout=False,orders=4):
    terminals=tuple(terminals);terms=tuple(sorted(set(terminals)))
    if len(terms)!=len(terminals):raise ValueError("duplicate terminal")
    if not terms or root in terms:raise ValueError("star")
    # Independent per-CNOT route is always available, provides non-regression.
    def pathword(path):
        return tree_word(path[-1],[path[0]],{tuple(sorted(e)) for e in zip(path,path[1:])})
    reference=[]
    for t in terms:
        a,b=(root,t) if fanout else (t,root);reference+=pathword(paths[a,b])
    def value(ops):return sum(weights[tuple(sorted(e))] for e in ops),len(ops),ops
    best=reference
    rng=random.Random((root+1)*131+sum((x+1)*17 for x in terms))
    perms=[terms,tuple(reversed(terms))]
    for _ in range(max(0,orders-2)):
        p=list(terms);rng.shuffle(p);perms.append(tuple(p))
    for perm in perms:
        edges=set();vertices={root}
        for t in perm:
            if t in vertices:continue
            path=min((paths[t,v] for v in vertices),key=lambda path:(sum(weights[tuple(sorted(e))] for e in zip(path,path[1:])),len(path),path))
            # stop at first intersection, avoids cycles by construction.
            prefix=[]
            for a,b in zip(path,path[1:]):
                edges.add(tuple(sorted((a,b))));prefix.append(a)
                if b in vertices:break
            vertices.update(prefix)
        # Also evaluate root-path union, irrespective of attachment order.
        for es in (edges,{tuple(sorted(e)) for t in terms for e in zip(paths[t,root],paths[t,root][1:])}):
            try:ops=tree_word(root,terms,pruned_tree(root,set(terms),es,weights),fanout)
            except ValueError:continue
            if value(ops)<value(best):best=ops
    return best

def groups(ops,preference=0):
    """Topological grouping under exact CNOT commutation dependencies."""
    if not ops:return []
    pred=[]
    for i,(a,b) in enumerate(ops):
        pred.append({j for j,(c,d) in enumerate(ops[:i]) if b==c or a==d})
    left=set(range(len(ops)));done=set();out=[]
    while left:
        ready=sorted(i for i in left if pred[i]<=done)
        choices=[]
        for axis in (0,1):
            for root in sorted(set(ops[i][axis] for i in ready)):
                g=[i for i in ready if ops[i][axis]==root]
                choices.append((-len(g),int(axis!=preference),g[0],root,axis,g))
        _,_,_,_,_,g=min(choices)
        out.append([ops[i] for i in g]);done.update(g);left.difference_update(g)
    n=1+max(max(e) for e in ops)
    if linear(n,ops)!=linear(n,[e for a in out for e in a]):raise AssertionError("CNOT commute schedule")
    return out
