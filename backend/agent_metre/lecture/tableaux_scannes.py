"""Local detection of lined BET nomenclature tables.

Experimental, generic visual grid extraction; never guesses ouvrage counts.
Inputs are scanned grayscale pages and path to Tesseract.
"""
import re
import cv2
import numpy as np
import subprocess
import tempfile
from itertools import pairwise
from pathlib import Path


def clusters(values, tolerance=5):
    groups=[]
    for value in sorted(map(int,values)):
        if not groups or value-groups[-1][-1]>tolerance:groups.append([value])
        else:groups[-1].append(value)
    return [round(np.mean(g)) for g in groups]


def grid_candidates(gray):
    h,w=gray.shape
    _,binary=cv2.threshold(gray,0,255,cv2.THRESH_BINARY_INV+cv2.THRESH_OTSU)
    horizontal=cv2.morphologyEx(binary,cv2.MORPH_OPEN,cv2.getStructuringElement(cv2.MORPH_RECT,(max(28,w//24),1)))
    vertical=cv2.morphologyEx(binary,cv2.MORPH_OPEN,cv2.getStructuringElement(cv2.MORPH_RECT,(1,max(28,h//35))))
    hp=np.count_nonzero(horizontal,axis=1)
    yp=clusters(np.where(hp>max(180,w*.22))[0],4)
    # Grid rows are regularly spaced, unlike the title, headers or detailed drawings.
    sequences=[]
    for i in range(len(yp)-5):
        for j in range(i+6,len(yp)+1):
            run=yp[i:j]
            steps=np.diff(run)
            if np.min(steps)<22 or np.max(steps)>max(150,h//10):break
            median=np.median(steps)
            if np.max(np.abs(steps-median))>max(7,median*.15):continue
            sequences.append(run)
    if not sequences:return []
    rows=max(sequences,key=lambda r:len(r))
    # Long rule at a central row establishes the table bounds.
    y=rows[len(rows)//2]
    profile=np.max(horizontal[max(0,y-2):y+3],axis=0)
    coords=np.where(profile>0)[0]
    groups=[]
    for x in coords:
        if not groups or x-groups[-1][-1]>2:groups.append([int(x)])
        else:groups[-1].append(int(x))
    lines=[g for g in groups if g[-1]-g[0]>w*.18]
    if not lines:return []
    segment=max(lines,key=lambda g:len(g));left,right=segment[0],segment[-1]
    vp=np.count_nonzero(vertical[rows[0]:rows[-1]+1,:],axis=0)
    xs=clusters(np.where(vp>(rows[-1]-rows[0])*.42)[0],4)
    xs=[x for x in xs if left-8<=x<=right+8]
    if len(xs)<5:return []
    # Use only fully bounded grid; the caller still checks headings and cell meanings.
    return [{'rows':rows,'cols':xs,'bbox':[left,rows[0],right,rows[-1]]}]


def cell_ocr(crop,exe,psm):
    if crop.size==0:return ''
    crop=cv2.resize(crop,None,fx=3,fy=3,interpolation=cv2.INTER_CUBIC)
    with tempfile.TemporaryDirectory() as tmp:
        file=Path(tmp)/'cell.png';cv2.imwrite(str(file),crop)
        proc=subprocess.run([exe,str(file),'stdout','-l','eng','--psm',str(psm)],capture_output=True,text=True,encoding='utf8',errors='replace',timeout=15)
        return proc.stdout.strip().replace('\n',' ') if proc.returncode==0 else ''


def normalized_number(txt,kind):
    # Only clean obvious OCR punctuation; ambiguous values are not silently certified.
    raw=txt.strip().replace(',','.').replace(' ','').upper()
    raw=raw.strip('().[]|')
    # e.g., L.80 is a plausible OCR confusion, but must remain flagged.
    uncertain=any(ch in raw for ch in 'LIO')
    candidate=raw.replace('L','1').replace('I','1').replace('O','0')
    if not re.fullmatch(r'\d+(?:\.\d+)?',candidate):return None,True
    n=float(candidate)
    if kind in ('a','b'):
        if 30<=n<=1500 and '.' not in candidate:
            n/=100;uncertain=True
        if not .3<=n<=15:return None,True
    else:
        if 10<=n<=150:n/=100
        elif not .1<=n<=3:return None,True
    return round(n,3),uncertain


def normalized_rep(txt):
    # « $ » est une confusion OCR fréquente pour « S » ($82 -> S82).
    raw=re.sub('[^A-Z0-9]','',txt.upper().replace('$','S').replace('O','0').replace('I','1').replace('L','1'))
    m=re.fullmatch(r'S(E)?(\d{1,2})',raw)
    if not m:return None
    return ('SE' if m.group(1) else 'S')+str(int(m.group(2)))


def extract_scanned_tables(gray,exe):
    if exe is None:return []
    results=[]
    for grid in grid_candidates(gray):
        rows,cols=grid['rows'],grid['cols']
        # Repère, A, B, Ht are normally first four columns in a structural nomenclature.
        for y0,y1 in pairwise(rows):
            cell_text=[]
            for c in range(4):
                if c+1>=len(cols):break
                x0,x1=cols[c],cols[c+1]
                crop=gray[y0+4:y1-4,x0+4:x1-4]
                cell_text.append(cell_ocr(crop,exe,8 if c==0 else (10 if c==3 else 7)))
            if len(cell_text)!=4:continue
            rep=normalized_rep(cell_text[0])
            parsed=[normalized_number(raw,k) for raw,k in zip(cell_text[1:],('a','b','h'),strict=True)]
            nums=[n for n,u in parsed]
            valid=rep and all(v is not None for v in nums)
            if rep or any(cell_text):
                results.append({'repere':rep,'dims':tuple(nums) if valid else None,'cellules':cell_text,'y':(y0,y1),
                                'statut':'OCR_CANDIDAT_A_VERIFIER' if valid else 'LECTURE_PARTIELLE',
                                'incertitudes':sum(u for n,u in parsed)})
    return results
