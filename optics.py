"""Directional deconvolution and conservative recovery around specular highlights."""
import cv2
import numpy as np

def deblur(image, strong=False):
    h,w=image.shape[:2]
    if h<12 or w<48 or w>1100 or h>600:return None
    g=cv2.cvtColor(image,cv2.COLOR_BGR2GRAY).astype(np.float32)
    best=None
    for dy in [0,1,-1]:
        x=g if dy>=0 else g[::-1]
        d=x[abs(dy):,1:]-x[:h-abs(dy),:-1]
        energy=np.mean(d*d)
        if energy<2:continue
        for k in range(3,min(32,w//10,h//3 if dy else 32)+1):
            j=k*abs(dy)
            strength=-float(np.mean(d[:len(d)-j,:-k]*d[j:,k:])/energy)
            if strength>.18 and (best is None or strength>best[0]):best=strength,k,dy
    if best is None:return None
    strength,k,dy=best
    # Replicate the observed line spread, with the integer anchor used by discrete convolution.
    if dy<0:g=g[::-1]
    x=cv2.copyMakeBorder(g,k,k,k,k,cv2.BORDER_REFLECT_101)
    a=np.zeros_like(x)
    offsets=np.arange(k)-k//2
    if strong:offsets=-offsets
    a[offsets*abs(dy),offsets]=1/k
    spec=np.fft.rfft2(a)
    reg=.008 if strength>.28 else .025
    if strong:reg=.0007 if strength>.28 else .003
    restored=np.fft.irfft2(np.fft.rfft2(x)*spec.conj()*(1+reg)/(abs(spec)**2+reg),s=x.shape)
    result=restored[k:-k,k:-k]
    return np.clip(result[::-1] if dy<0 else result,0,255).astype(np.uint8)

def highlight_view(image):
    # Use the least saturated channel and lift residual local stroke contrast.
    least=image.min(axis=2)
    gray=cv2.cvtColor(image,cv2.COLOR_BGR2GRAY)
    least=np.where(gray>=215,least,gray).astype(np.uint8)
    return cv2.createCLAHE(2.,(6,3)).apply(least)

def layout_probabilities(image):
    from regional import session,EG
    g=cv2.cvtColor(image,cv2.COLOR_BGR2GRAY)
    strip=g[int(len(g)*.31):]
    x=cv2.resize(strip,(128,32),interpolation=cv2.INTER_AREA).astype(np.float32)
    x=(x-x.mean())/max(12.,float(x.std()))
    logits=session('eg-layout').run(None,{'image':x[None,None]})[0][0]
    e=np.exp(logits-logits.max(1,keepdims=True))
    layout=e/e.sum(1,keepdims=True)
    return layout

def layout_read(image,prob,glare):
    from regional import EG
    layout=layout_probabilities(image)
    digits,letters=layout.argmax(1)
    if min(layout.max(1))<.94 or not (1<=digits<=4 and 1<=letters<=3):return [],[]
    # Nominal centers inferred from training annotation medians, in 32-bin coordinates.
    centers=list(9.2+(np.arange(digits)-(digits-1)/2)*3.3)+list(23.3+(np.arange(letters)-(letters-1)/2)*4.4)
    slots=[]
    for i,p in enumerate(centers):
        span=1.65 if i<digits else 2.1
        region=prob[np.abs(np.arange(32)+.5-p)<=span,:-1]
        scores=region.max(0)
        c=EG[int(scores.argmax())]
        v=float(scores.max())
        covered=np.any(np.abs((np.flatnonzero(glare)+2)/48-p/32)<.079)
        if covered or c.isdigit()!=(i<digits) or v<.86 or np.partition(scores,-2)[-2]>.65:
            slots.append(('?',0.))
        else:slots.append((c,v))
    valid=[p for c,p in slots if c!='?']
    if not any(c.isdigit() for c,p in slots) or not any(c.isalpha() for c,p in slots):return [],[]
    if len(valid)<max(2,len(slots)//2) or not any(c=='?' for c,_ in slots):return [],[]
    return [dict(text=''.join(c for c,p in slots),score=float(np.prod(valid)),view='Glare · visible positions only')],slots

def verify_positions(gray,prior,merged):
    """Check uncertain Iranian positions against small changes of scale and crop."""
    from regional import logits
    h,w=gray.shape
    if min(h,w)<12:return
    # The last two digits are in a shorter, separate field. Keep their registration
    # independent of changes to the left margin.
    variants=[]
    for sx,sy in [(.024,.06),(-.024,-.06),(0,.105),(0,-.09)]:
        m=np.float32([[1-2*sx,0,w*sx],[0,1-2*sy,h*sy]])
        patch=cv2.warpAffine(gray,m,(w,h),borderMode=cv2.BORDER_REPLICATE)
        variants.append(logits(patch,'ir'))
    other=np.stack(variants)
    for i,row in enumerate(merged):
        candidate=int(row.argmax())
        support=other[:,i,candidate]
        rivals=other[:,i].copy()
        rivals[:,candidate]=0.
        if row[candidate]>=.8:
            if (rivals>.85).sum(0).max()>=2 and prior[i,candidate]<.88:
                row[:]=1/len(row)
        elif row[candidate]>=.52 and (support>.9).sum()>=3 and rivals.max()<.5:
            merged[i]=(row+other[:,i].sum(0))/5
