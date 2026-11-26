from pathlib import Path
import pypdfium2 as pdfium
from PIL import Image,ImageDraw,ImageFont
H=Path(__file__).resolve().parent;R=H.parents[1];B=R/'.build_campaign';V=B/'visual_ultima';V.mkdir(exist_ok=True)
font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',18)
for stem in ['main','Respuestas_observaciones','Suplemento_Campana_175','Informe_Verificacion_Campana_175']:
 doc=pdfium.PdfDocument(B/(stem+'.pdf'));thumbs=[]
 for n in range(len(doc)):
  page=doc[n];im=page.render(scale=1.5).to_pil().convert('RGB');im.save(V/f'{stem}_{n+1:02d}.png')
  sheet=Image.new('RGB',(im.width,im.height+30),'#e3e7eb');sheet.paste(im,(0,30));ImageDraw.Draw(sheet).text((10,4),f'{stem} | page {n+1}',font=font,fill='black');thumbs.append(sheet)
 for j in range(0,len(thumbs),4):
  batch=thumbs[j:j+4];w=max(x.width for x in batch);h=max(x.height for x in batch);mont=Image.new('RGB',(2*w+12,2*h+12),'#cbd1d8')
  for k,x in enumerate(batch):mont.paste(x,((k%2)*(w+12),(k//2)*(h+12)))
  mont.save(V/f'{stem}_contact_{j//4+1}.png')
 print(stem,len(doc),'pages rendered',flush=True)
 doc.close()
