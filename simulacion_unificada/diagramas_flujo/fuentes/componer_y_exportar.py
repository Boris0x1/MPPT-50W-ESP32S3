"""Compose editable Inkscape SVGs and export the same vector primitives to PDF.

The small converter accepts the SVG subset produced by the fixed-grid composer. Text remains text and no page or graph is rasterized in the PDF.
"""
from pathlib import Path
import hashlib
import json
import re
import xml.etree.ElementTree as ET
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor
from pypdf import PdfReader, PdfWriter

H=Path(__file__).resolve().parent
OUT=H.parent
NS='http://www.w3.org/2000/svg'
INK='http://www.inkscape.org/namespaces/inkscape'
SOD='http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd'
ET.register_namespace('',NS)
ET.register_namespace('inkscape',INK)
ET.register_namespace('sodipodi',SOD)
W,HIGH=1600,2263
PAPER_W=297/25.4*72
PAPER_H=420/25.4*72


def compose(diagram,flags):
    from disposicion_ordenada import compose as fixed_compose
    return fixed_compose(diagram,flags,OUT)


def color(value):
    if not value or value in ['none','transparent']:return None
    return HexColor(value) if value.startswith('#') else {'black':HexColor('#000000'),'white':HexColor('#FFFFFF')}.get(value,HexColor('#203D49'))


def path_from_svg(c,data):
    # Graphviz uses absolute M/L/C and closed paths. Refuse unsupported commands.
    commands=re.findall(r'([A-Za-z])([^A-Za-z]*)',data)
    p=c.beginPath()
    for command,args in commands:
        values=[float(x) for x in re.findall(r'-?\d*\.?\d+(?:[eE][-+]?\d+)?',args)]
        if command=='M':
            p.moveTo(values[0],values[1])
            for j in range(2,len(values),2):p.lineTo(values[j],values[j+1])
        elif command=='L':
            for j in range(0,len(values),2):p.lineTo(values[j],values[j+1])
        elif command=='C':
            for j in range(0,len(values),6):p.curveTo(*values[j:j+6])
        elif command in ['z','Z']:p.close()
        else:raise ValueError('Unsupported SVG path command '+command)
    return p


def draw(c,node,inherited=None):
    attrs=dict(inherited or {});attrs.update(node.attrib)
    for pair in attrs.get('style','').split(';'):
        if ':' in pair:
            k,v=pair.split(':',1);attrs[k.strip()]=v.strip()
    tag=node.tag.split('}')[-1]
    if tag in ['title','desc','defs','namedview']:return
    c.saveState()
    for kind,contents in re.findall(r'(translate|scale|rotate|matrix)\(([^)]+)\)',node.attrib.get('transform','')):
        v=[float(x) for x in re.split(r'[ ,]+',contents.strip())]
        if kind=='translate':c.translate(v[0],v[1] if len(v)>1 else 0)
        elif kind=='scale':c.scale(v[0],v[1] if len(v)>1 else v[0])
        elif kind=='rotate':c.rotate(v[0])
        elif kind=='matrix':c.transform(*v)
    fill=color(attrs.get('fill','#000000'));stroke=color(attrs.get('stroke'))
    if fill:c.setFillColor(fill)
    if stroke:c.setStrokeColor(stroke)
    c.setLineWidth(float(attrs.get('stroke-width',1)))
    fill_on=int(fill is not None);stroke_on=int(stroke is not None)
    if tag in ['svg','g','a']:
        inheritable={k:v for k,v in attrs.items() if k in ['fill','stroke','stroke-width','font-family','font-size','font-weight','font-style','text-anchor']}
        for child in node:draw(c,child,inheritable)
    elif tag=='path':c.drawPath(path_from_svg(c,attrs['d']),stroke=stroke_on,fill=fill_on)
    elif tag=='polygon' or tag=='polyline':
        points=[float(x) for x in re.findall(r'-?\d*\.?\d+',attrs['points'])]
        p=c.beginPath();p.moveTo(points[0],points[1])
        for j in range(2,len(points),2):p.lineTo(points[j],points[j+1])
        if tag=='polygon':p.close()
        c.drawPath(p,stroke=stroke_on,fill=fill_on)
    elif tag=='ellipse':
        cx,cy,rx,ry=[float(attrs[k]) for k in ['cx','cy','rx','ry']]
        c.ellipse(cx-rx,cy-ry,cx+rx,cy+ry,stroke=stroke_on,fill=fill_on)
    elif tag=='rect':
        values=[float(attrs[k]) for k in ['x','y','width','height']]
        if float(attrs.get('rx',0)):
            c.roundRect(*values,float(attrs['rx']),stroke=stroke_on,fill=fill_on)
        else:
            c.rect(*values,stroke=stroke_on,fill=fill_on)
    elif tag=='line':c.line(*[float(attrs[k]) for k in ['x1','y1','x2','y2']])
    elif tag=='text':
        value=''.join(node.itertext())
        c.translate(float(attrs.get('x',0)),float(attrs.get('y',0)));c.scale(1,-1)
        face='DiagramArialBold' if attrs.get('font-weight') in ['bold','700'] else 'DiagramArial'
        c.setFont(face,float(attrs.get('font-size',17)))
        anchor=attrs.get('text-anchor','start')
        if anchor=='middle':c.drawCentredString(0,0,value)
        elif anchor=='end':c.drawRightString(0,0,value)
        else:c.drawString(0,0,value)
    else:raise ValueError('Unsupported SVG element '+tag)
    c.restoreState()


def main():
    config=json.loads((H/'diagramas.json').read_text(encoding='utf-8'))
    pdfmetrics.registerFont(TTFont('DiagramArial','C:/Windows/Fonts/arial.ttf'))
    pdfmetrics.registerFont(TTFont('DiagramArialBold','C:/Windows/Fonts/arialbd.ttf'))
    reports=[];merged=PdfWriter()
    for diagram in config['diagrams']:
        svg,report=compose(diagram,config['ablations'])
        pdf=svg.with_suffix('.pdf')
        c=canvas.Canvas(str(pdf),pagesize=(PAPER_W,PAPER_H))
        c.setTitle(diagram['title']);c.setAuthor('MPPT research project')
        c.translate(0,PAPER_H);c.scale(PAPER_W/W,-PAPER_H/HIGH)
        draw(c,ET.parse(svg).getroot())
        c.showPage();c.save()
        reader=PdfReader(pdf)
        assert len(reader.pages)==1 and not reader.pages[0].images
        extracted=reader.pages[0].extract_text()
        normalized=' '.join(extracted.split())
        for node in diagram['nodes']:
            assert ' '.join(node['text'].split()) in normalized,(diagram['stem'],node['id'])
        merged.append(reader)
        report.update(svg_sha256=hashlib.sha256(svg.read_bytes()).hexdigest(),
                      pdf_sha256=hashlib.sha256(pdf.read_bytes()).hexdigest(),
                      text_nodes_verified=len(diagram['nodes']),raster_images=0)
        reports.append(report)
    merged.write(OUT/'Diagramas_MPPT.pdf')
    for name,digest in config['protected_sources'].items():
        p=PROJECT/name
        assert hashlib.sha256(p.read_bytes()).hexdigest()==digest,name
    (OUT/'Verificacion_diagramas.json').write_text(json.dumps(dict(diagrams=reports,
        protected_sources_unchanged=True,language='English',format='Editable SVG and vector PDF',
        layout_method='Fixed grid, orthogonal paths and matching continuation circles'),indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    print(json.dumps(reports,indent=2))


PROJECT=OUT.parents[1]
if __name__=='__main__':main()
