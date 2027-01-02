#!/usr/bin/env python3
"""Runs many made-up pulses (smooth and flat) through the crash calculation and stores which
level each one reaches. Input for charts.py. Takes a while; uses all CPU cores.

It RUNS the program from your own dump (through crashsim.py). Offline; nothing talks to a module."""
import argparse
import json
import os
from multiprocessing import Pool
from crashsim import run,pulse
from emu11 import D,load,stopped
def flat(p,d):
    return lambda t: 0 if t<0 or t>=d else p*min(1,t/10,(d-t)/10)
def one(a):
    k,p,d=a; g=(pulse if k=='sine' else flat)(p,d); r,f,c=run(g,g,d+40,settle=20); return k,p,d,f
if __name__=='__main__':
    ap=argparse.ArgumentParser(add_help=False, description='Sweep made-up pulses through the crash calculation of your own dump.')
    ap.add_argument('-help', '-h', action='help', help='show this help and exit')
    ap.add_argument('-out',default=os.path.join(D,'sweep.json'),help='result file (default: <dump folder>/sweep.json)')
    args=ap.parse_args()
    load()   # stop here on a missing or short dump: an exit inside a pool worker hangs the pool
    J=[(k,p,d) for k in('sine','flat') for p in range(4,62,2) for d in range(10,160,10)]
    try:
        with Pool() as q: R=q.map(one,J,chunksize=8)
    except RuntimeError as e: stopped(e)
    with open(args.out,'w') as f: json.dump(R,f)
    for k in('sine','flat'):
        print(k); S=[x for x in R if x[0]==k]
        for p in range(44,2,-2): print('%3d'%p,' '.join('%2s'%('L3' if 'L3' in f else 'L2' if 'L2' in f else 'L1' if 'L1' in f else '.') for a,b,d,f in S if b==p))
        g=[(f['L3']-f['L2'],p,d) for a,p,d,f in S if 'L3' in f]; n=sum('L2' in f and 'L3' not in f for *_,f in S); print('fired L3',len(g),'L2 only',n,'L1 only',sum('L1' in f and 'L2' not in f for *_,f in S),'gap median/max',sorted(g)[len(g)//2],max(g))
