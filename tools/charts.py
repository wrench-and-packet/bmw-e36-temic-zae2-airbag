#!/usr/bin/env python3
"""Draws crash-curves.svg and crash-map.svg from the emulated program.

It RUNS the program from your own dump (through crashsim.py). Offline; nothing talks to a module.
The map needs the result of sweep.py first. Output and input default to the dump folder
(<repo>/dump or ZAE2_DUMP), so the committed figures/ are never overwritten by accident."""
import argparse
import json
import os
from crashsim import run,pulse
from emu11 import D,stopped
OUT=D
SWEEP=os.path.join(D,'sweep.json')
BL,OR,AQ='#257de0','#f47230','#00b894'; INK,SEC,GRID='#191919','#666666','#e6e6e6'
def T(x,y,s,sz=14,c=INK,a='start',w='400',extra=''): return f'<text x="{x:.1f}" y="{y:.1f}" font-size="{sz}" fill="{c}" text-anchor="{a}" font-weight="{w}" {extra}>{s}</text>'
def L(x1,y1,x2,y2,c=GRID,w=1): return f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{c}" stroke-width="{w}"/>'
def head(w,h,title): return [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" font-family="DejaVu Sans, Verdana, Arial, sans-serif" role="img"><title>{title}</title><rect width="{w}" height="{h}" fill="#ffffff"/>']
def curves():
    W,H=1200,640; o=head(W,H,'Three simulated crash pulses and the crash sum of the airbag program')
    o.append(T(20,28,'Simulated: the real program, made-up pulses, same pulse on both sensors',16,w='700'))
    x0=20
    for c,s in ((BL,'Crash sum'),(OR,'Base limit (US airbag level)'),(AQ,'European airbag limit')):
        o.append(L(x0,52,x0+26,52,c,3)); o.append(T(x0+34,57,s,13)); x0+=70+len(s)*8
    cases=(('Hard crash',50,80),('Long soft crash, near the limit',20,120),('Hard knock',15,50))
    pw,gap,left=325,55,60; N=150; facts=[]
    for i,(nm,p,d) in enumerate(cases):
        r,f,_=run(pulse(p,d),pulse(p,d),N+1); r=[q for q in r if q[0]>=0]; facts.append((nm,p,d,f,max(q[3] for q in r)))
        X=left+i*(pw+gap); fx=lambda t:X+t*pw/N
        o.append(T(X,92,nm,15,w='700')); o.append(T(X,111,f'peak {p} units, {d} ms',12,SEC))
        at,ab=125,225; fa=lambda v:ab-v*(ab-at)/60
        for v in (0,30,60): o.append(L(X,fa(v),X+pw,fa(v))); o.append(T(X-8,fa(v)+4,v,12,SEC,'end'))
        o.append('<polyline fill="none" stroke="#666666" stroke-width="2" points="'+' '.join(f'{fx(q[0]):.1f},{fa(q[1]):.1f}' for q in r)+'"/>')
        st,sb=275,580; fs=lambda v:sb-v*(sb-st)/900
        for v in range(0,901,100): o.append(L(X,fs(v),X+pw,fs(v))); o.append(T(X-8,fs(v)+4,v,12,SEC,'end'))
        for t in range(0,151,50): o.append(T(fx(t),sb+20,t,12,SEC,'middle'))
        def step(k,c,ok):
            pts=[]; prev=None
            for q in r:
                if not ok(q): continue
                if prev is not None and prev!=q[k]: pts.append((fx(q[0]),fs(prev)))
                pts.append((fx(q[0]),fs(q[k]))); prev=q[k]
            if pts: o.append(f'<polyline fill="none" stroke="{c}" stroke-width="2" points="'+' '.join(f'{a:.1f},{b:.1f}' for a,b in pts)+'"/>')
        step(4,OR,lambda q:True); l2=f.get('L2'); step(5,AQ,lambda q:l2 is not None and q[0]>=l2 and q[3]>q[4])
        o.append('<polyline fill="none" stroke="%s" stroke-width="2.5" points="'%BL+' '.join(f'{fx(q[0]):.1f},{fs(q[3]):.1f}' for q in r)+'"/>')
        y=st+14; tx=X+pw-4
        for k,s in (('L1','Tensioners'),('L2','US airbag level'),('L3','European airbag level')):
            o.append(T(tx,y,f'{s}: '+(f'{f[k]} ms' if k in f else 'not reached'),12.5,INK,'end',extra='paint-order="stroke" stroke="#ffffff" stroke-width="4"')); y+=18
        if 'L1' in f: q=next(q for q in r if q[0]==f['L1']); o.append(f'<circle cx="{fx(q[0]):.1f}" cy="{fs(q[3]):.1f}" r="5" fill="{BL}" stroke="#ffffff" stroke-width="2"/>')
    o.append(T(20,130,'',1)); o.append(f'<text transform="translate(18,175) rotate(-90)" font-size="12" fill="{SEC}" text-anchor="middle">Sensor, units</text>')
    o.append(f'<text transform="translate(18,428) rotate(-90)" font-size="12" fill="{SEC}" text-anchor="middle">Crash sum, units x ms</text>')
    o.append(T(left+1.5*pw+gap,624,'Time in ms. The dot marks the moment when the tensioners are allowed',13,SEC,'middle')); o.append('</svg>')
    open(os.path.join(OUT,'crash-curves.svg'),'w',encoding='utf-8',newline='\n').write('\n'.join(o)); return facts
def cmap():
    R=[x for x in json.load(open(SWEEP)) if x[0]=='sine' and x[1]<=44]
    W,H=900,640; o=head(W,H,'Which level a smooth pulse reaches'); C={'':'#e9e9e9','L1':'#84b9f3','L2':'#338ced','L3':'#0f4a96'}
    o.append(T(20,28,'Simulated: what this car fires, by size and length of the pulse',16,w='700'))
    x=20
    for k,s in (('','Nothing'),('L1','Tensioners only'),('L2','Tensioners; US setting: airbags too'),('L3','Tensioners and airbags')):
        o.append(f'<rect x="{x}" y="44" width="16" height="16" rx="3" fill="{C[k]}"/>'); o.append(T(x+23,57,s,13)); x+=52+len(s)*7.7
    X0,Y0,cw,ch=80,80,52,23
    for _,p,d,f in R:
        k='L3' if 'L3' in f else 'L2' if 'L2' in f else 'L1' if 'L1' in f else ''
        o.append(f'<rect x="{X0+(d//10-1)*cw+1}" y="{Y0+(44-p)//2*ch+1}" width="{cw-2}" height="{ch-2}" rx="3" fill="{C[k]}"/>')
    for p in range(4,45,4): o.append(T(X0-8,Y0+(44-p)//2*ch+ch/2+4,p,12,SEC,'end'))
    for d in range(10,151,10): o.append(T(X0+(d//10-.5)*cw,Y0+21*ch+18,d,12,SEC,'middle'))
    o.append(T(X0+7.5*cw,Y0+21*ch+42,'Length of the pulse in ms',13,SEC,'middle'))
    o.append(f'<text transform="translate(28,{Y0+10.5*ch}) rotate(-90)" font-size="13" fill="{SEC}" text-anchor="middle">Peak on each sensor, units</text></svg>')
    open(os.path.join(OUT,'crash-map.svg'),'w',encoding='utf-8',newline='\n').write('\n'.join(o))
if __name__=='__main__':
    ap=argparse.ArgumentParser(add_help=False, description='Draw the two crash figures from your own dump.')
    ap.add_argument('-help', '-h', action='help', help='show this help and exit')
    ap.add_argument('-out',default=OUT,help='folder for the two SVG files (default: dump folder)')
    ap.add_argument('-sweep',default=SWEEP,help='result file of sweep.py (default: <dump folder>/sweep.json)')
    args=ap.parse_args(); OUT,SWEEP=args.out,args.sweep
    if not os.path.isfile(SWEEP): ap.error('%s not found: run sweep.py first' % SWEEP)
    os.makedirs(OUT,exist_ok=True)
    try:
        for f in curves(): print(f)
    except RuntimeError as e: stopped(e)
    cmap()
