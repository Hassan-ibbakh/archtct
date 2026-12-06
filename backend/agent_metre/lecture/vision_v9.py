"""Diagnostic visuel local : indices de qualité et de structure, non reconnaissance BET certifiée."""
import cv2
import numpy as np

def inspect_page(rgb, located=None, rectangles=None):
    if rgb is None or len(rgb.shape)!=3 or rgb.shape[2]!=3:
        raise ValueError("Image RGB requise")
    h,w=rgb.shape[:2]
    if h<80 or w<80: raise ValueError("Image trop petite")
    gray=cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY)
    clarity=float(cv2.Laplacian(gray,cv2.CV_64F).var())
    ink=float(np.mean(gray<200))*100
    contrast=float(np.percentile(gray,95)-np.percentile(gray,5))
    edges=cv2.Canny(gray,70,170)
    edge_density=float(np.mean(edges>0)*100)
    lines=cv2.HoughLinesP(edges,1,np.pi/180,threshold=max(30,min(w,h)//18),minLineLength=max(25,min(w,h)//12),maxLineGap=12)
    horizontal=vertical=0
    if lines is not None:
        # OpenCV 4.10+ peut renvoyer (N,4) au lieu de (N,1,4) : format normalisé.
        for line in np.asarray(lines).reshape(-1, 4):
            x1,y1,x2,y2=map(int,line)
            if abs(y2-y1)<=max(2,abs(x2-x1)*0.07): horizontal+=1
            elif abs(x2-x1)<=max(2,abs(y2-y1)*0.07): vertical+=1
    warnings=[]
    if clarity<35: warnings.append("Netteté faible : caractères et cotes possiblement illisibles")
    if contrast<60: warnings.append("Contraste faible : OCR et traits à contrôler")
    if ink<0.4: warnings.append("Peu de traits sombres : document très clair ou presque vide")
    if ink>55: warnings.append("Zone sombre importante : scan ou fond à examiner")
    if len(located or [])==0: warnings.append("Aucun mot OCR positionné : lancer Lire la page avant rapprochement")
    count=len(rectangles or [])
    if count==0: warnings.append("Aucun contour candidat détecté sur cette page")
    return {'largeur_px':int(w),'hauteur_px':int(h),'netteté_laplacien':round(clarity,2),
        'contraste_5_95':round(contrast,2),'encre_pct':round(ink,2),'bords_pct':round(edge_density,2),
        'lignes_horizontales':horizontal,'lignes_verticales':vertical,
        'mots_ocr_positionnés':len(located or []),'contours_candidats':count,
        'avertissements':warnings,'conclusion':'DIAGNOSTIC SEULEMENT — aucune quantité structurelle déduite'}

def format_report(report, source, page):
    output=["AI MÉTRÉ MAROC — V9 DIAGNOSTIC VISUEL LOCAL",f"Fichier : {source}",f"Page : {page}","", "INDICATEURS"]
    for k,v in report.items():
        if k not in ('avertissements','conclusion'): output.append(f"{k}: {v}")
    output.extend(["", "POINTS À VÉRIFIER"])
    output.extend("- "+v for v in report['avertissements'])
    if not report['avertissements']: output.append("- Aucun indicateur de qualité critique détecté ; vérification BET indispensable")
    output.extend(["",report['conclusion']])
    return "\n".join(output)
