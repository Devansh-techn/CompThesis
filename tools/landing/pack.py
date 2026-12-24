"""Turn the renders of `light.py` into the files the front page loads: web/src/landing/*.webp and scene.json."""
import json, os
import cv2, numpy as np
ROOT=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); D=os.environ.get("COMPTHESIS_SCENE",os.path.join(ROOT,"out","landing"))+"/"; OUT=os.path.join(ROOT,"web/src/landing")
R=['sales','costs','tax','plants','files','cash','debt','price']; J=json.load(open(D+'regions.json')); W=J['W']; H=W*9//16
rd=lambda n:(cv2.imread(D+n+'.png',-1)/257.).astype(np.uint8)
def save(name,img,q):
    ok,b=cv2.imencode('.webp',img,[cv2.IMWRITE_WEBP_QUALITY,q]); open(os.path.join(OUT,name+'.webp'),'wb').write(b); print(name,img.shape,len(b)//1024,'KB')
pm=lambda i:cv2.convertScaleAbs(i[...,:3].astype(np.float32)*(i[...,3:]/255.))
dec=lambda c:np.where(c<=.04045,c/12.92,((c+.055)/1.055)**2.4)
enc=lambda c:np.where(c<=.0031308,c*12.92,1.055*np.power(np.maximum(c,1e-9),1/2.4)-.055)
def soft(c):                                      # roll the highlights off without changing their hue
    m=c.max(2,keepdims=True); return c/np.power(1+np.power(m,5),.2)
day=rd('day'); h,w=day.shape[:2]; X0=round(J['main'][0]*W); save('day',day,90); L=[]; glow=dec(day[...,:3]/255.)
for r in R:
    c=pm(rd(r)); save('lamp-'+r,c,95); glow=glow+1.9*dec(c/255.); L.append(cv2.resize(c,(100,round(100*h/w)),interpolation=cv2.INTER_AREA).max(2))
save('still',np.dstack([(np.clip(enc(soft(glow)),0,1)*255+.5).astype(np.uint8),day[...,3]]),88)     # for browsers without WebGL
L=np.stack(L); m=L.argmax(0); m[L.max(0)<12]=9; al=cv2.resize(day[...,3],(m.shape[1],m.shape[0]),interpolation=cv2.INTER_AREA); m[al<200]=9; m=cv2.medianBlur(m.astype(np.uint8),3)
dp=rd('depth'); d=dp[...,0].copy(); d[dp[...,3]<128]=0; save('depth',cv2.resize(cv2.GaussianBlur(cv2.dilate(d,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(29,29))),(0,0),8),(w//2,h//2)),85)
save('shade',cv2.GaussianBlur(cv2.resize(day[...,3],(w//6,h//6),interpolation=cv2.INTER_AREA),(0,0),3.2),90)
for a,p,n in(('gears','g',12),('belt','b',16)):
    for t,k in(('day','day'),('lamp','plants' if p=='g' else 'sales')): save(f'{a}-{t}',np.vstack([pm(rd(f'{p}{q:02d}_{k}')) for q in range(n)]),90)
i=cv2.imread(D+'close.png',-1).astype(np.float32)/65535; c=enc(soft(dec(i[...,:3])*4.)); o=(np.clip(np.dstack([c,i[...,3]]),0,1)*255+.5).astype(np.uint8); o[o[...,3]==0]=0; save('rooms',o,93)
reg=lambda q:[(round(q[0]*W)-X0)/w,(H-round(q[3]*H))/h,(round(q[1]*W)-X0)/w,(H-round(q[2]*H))/h]
json.dump(dict(w=w,h=h,hang=(J['top'][0]*W-X0)/w,gears=reg(J['gears']),belt=reg(J['belt']),map=dict(w=m.shape[1],h=m.shape[0],d=''.join(map(str,m.ravel()))),close=dict(w=o.shape[1],h=o.shape[0],rooms=json.load(open(D+'rooms.json')))),open(os.path.join(OUT,'scene.json'),'w'))
