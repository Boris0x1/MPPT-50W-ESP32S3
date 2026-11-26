"""Fixed-grid, orthogonal MPPT charts. Continuation circles replace long wires.

The semantic nodes and edges come from preparar_diagramas.py. Geometry is
specified here so regenerating a chart cannot change its control sequence.
"""
import math
import xml.etree.ElementTree as ET
from reportlab.pdfbase import pdfmetrics

NS = 'http://www.w3.org/2000/svg'
INK = 'http://www.inkscape.org/namespaces/inkscape'
SOD = 'http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd'
BLUE = '#345562'
TEAL = '#17616B'


def element(parent, tag, **attrs):
    return ET.SubElement(parent, '{'+NS+'}'+tag,
                         {k.replace('_', '-'): str(v) for k, v in attrs.items()})


def text(parent, x, y, value, size=22, fill=BLUE, weight='normal', anchor='start'):
    node = element(parent, 'text', x=x, y=y, font_family='Arial', font_size=size,
                   fill=fill, font_weight=weight, text_anchor=anchor)
    node.text = value
    return node


def layer(root, name):
    return ET.SubElement(root, '{'+NS+'}g', {'{'+INK+'}groupmode': 'layer',
        '{'+INK+'}label': name, 'id': name.lower().replace(' ', '-')})


def width(value, size, bold=False):
    return pdfmetrics.stringWidth(value, 'DiagramArialBold' if bold else 'DiagramArial', size)


def wrap(value, max_width, size):
    lines = []
    for original in value.splitlines():
        line = ''
        for word in original.split():
            candidate = (line+' '+word).strip()
            if line and width(candidate, size) > max_width:
                lines.append(line)
                line = word
            else:
                line = candidate
        lines.append(line)
    return lines


class Chart:
    def __init__(self, diagram, flags):
        self.diagram, self.flags = diagram, flags
        self.spec = {n['id']: n for n in diagram['nodes']}
        self.boxes, self.used, self.destinations = {}, set(), {}
        self.segments, self.fonts = [], []
        self.root = ET.Element('{'+NS+'}svg', {'width': '297mm', 'height': '420mm',
            'viewBox': '0 0 1600 2263', 'version': '1.1', 'id': diagram['stem']})
        element(self.root, 'title').text = diagram['title']
        element(self.root, 'desc').text = ('Editable fixed-grid flowchart. Matching continuation '
            'labels resume the same flow. '+diagram['source'])
        ET.SubElement(self.root, '{'+SOD+'}namedview', {'pagecolor': '#ffffff',
            '{'+INK+'}document-units': 'mm'})
        bg = layer(self.root, 'Page background')
        element(bg, 'rect', x=0, y=0, width=1600, height=2263, fill='#FFFFFF')
        header = layer(self.root, 'Title and scope')
        element(header, 'line', x1=60, y1=48, x2=1540, y2=48, stroke=TEAL, stroke_width=5)
        text(header, 60, 103, diagram['title'], 39, weight='bold')
        text(header, 60, 145, diagram['subtitle'], 20)
        self.wires = layer(self.root, 'Orthogonal connectors')
        self.nodes = layer(self.root, 'Controller blocks')
        self.labels = layer(self.root, 'Branch labels and continuations')
        self.notes = layer(self.root, 'Parameters and source mapping')

    def node(self, key, x, y, w=620, h=90):
        self.boxes[key] = (x, y, w, h)

    def port(self, key, side):
        x, y, w, h = self.boxes[key]
        return {'n': (x,y-h/2), 's': (x,y+h/2), 'w': (x-w/2,y), 'e': (x+w/2,y)}[side]

    def label(self, value, xy, max_width=250, size=18):
        if not value:
            return
        lines = wrap(value, max_width, size)
        x, y = xy
        box_width = max(width(v, size) for v in lines)+16
        box_height = len(lines)*(size+3)+6
        element(self.labels, 'rect', x=x-box_width/2, y=y-box_height/2,
                width=box_width, height=box_height, rx=4, fill='#FFFFFF')
        for i, line in enumerate(lines):
            text(self.labels, x, y+(i-(len(lines)-1)/2)*(size+3)+size*.33,
                 line, size, anchor='middle')

    def line(self, points, parent=None, arrow=True):
        points = [p for i,p in enumerate(points) if i==0 or p!=points[i-1]]
        for a,b in zip(points, points[1:]):
            assert a[0]==b[0] or a[1]==b[1], (self.diagram['stem'],a,b)
            self.segments.append((a,b))
        element(parent or self.wires, 'polyline', points=' '.join(f'{x},{y}' for x,y in points),
                fill='none', stroke=BLUE, stroke_width=2)
        if arrow:
            a,b = points[-2:]
            dx,dy = b[0]-a[0],b[1]-a[1]
            norm = math.hypot(dx,dy)
            ux,uy = dx/norm,dy/norm
            arrow_length=min(9,norm*.7)
            back = (b[0]-arrow_length*ux,b[1]-arrow_length*uy)
            triangle = [b,(back[0]+4*uy,back[1]-4*ux),(back[0]-4*uy,back[1]+4*ux)]
            element(parent or self.wires, 'polygon', points=' '.join(f'{x},{y}' for x,y in triangle), fill=BLUE)

    def edge_group(self, a, b):
        key = (a,b)
        assert key not in self.used, key
        self.used.add(key)
        return element(self.wires, 'g', id=f'edge-{a}-{b}', data_source=a, data_target=b)

    def edge(self, a, b, pa='s', pb='n', via=None, label=None):
        group = self.edge_group(a,b)
        start,end = self.port(a,pa),self.port(b,pb)
        if via is None:
            if start[0]==end[0] or start[1]==end[1]:
                via=[]
            elif pa in ['n','s'] and pb in ['n','s']:
                middle=(start[1]+end[1])/2
                via=[(start[0],middle),(end[0],middle)]
            else:
                via=[(end[0],start[1])]
        self.line([start]+via+[end],group)
        value = next(e['text'] for e in self.diagram['edges'] if e['source']==a and e['target']==b)
        if value and label:
            self.label(value,label)

    def circle(self, label, centre):
        x,y=centre
        group=element(self.labels,'g')
        element(group,'ellipse',cx=x,cy=y,rx=23,ry=23,fill='#FFFFFF',stroke=TEAL,stroke_width=2)
        text(group,x,y+6,label,18,fill=TEAL,weight='bold',anchor='middle')

    def jump(self, a, b, name, source, destination, pa='s', pb='n',
             via=None, target_via=None, label=None):
        group=self.edge_group(a,b)
        start=self.port(a,pa)
        # The source marker follows the direction of the outgoing node port.
        dx,dy={'s':(0,-23),'n':(0,23),'e':(-23,0),'w':(23,0)}[pa]
        end=(source[0]+dx,source[1]+dy)
        if via is None:
            via=[] if start[0]==end[0] or start[1]==end[1] else [(start[0],end[1])]
        self.line([start]+via+[end],group)
        self.circle(name,source)
        target_key=(name,b,destination,pb)
        if target_key not in self.destinations:
            self.destinations[target_key]=True
            self.circle(name,destination)
            end=self.port(b,pb)
            dx,dy={'n':(0,23),'s':(0,-23),'w':(23,0),'e':(-23,0)}[pb]
            start=(destination[0]+dx,destination[1]+dy)
            if target_via is None:
                target_via=[] if start[0]==end[0] or start[1]==end[1] else [(end[0],start[1])]
            self.line([start]+target_via+[end])
        value=next(e['text'] for e in self.diagram['edges'] if e['source']==a and e['target']==b)
        if value and label:self.label(value,label)

    def blocks(self):
        assert set(self.boxes)==set(self.spec),(self.diagram['stem'],set(self.spec)-set(self.boxes))
        assert self.used=={(e['source'],e['target']) for e in self.diagram['edges']},self.diagram['stem']
        keys=list(self.boxes)
        for i,a in enumerate(keys):
            x,y,w,h=self.boxes[a]
            assert 45<=x-w/2 and x+w/2<=1555 and 170<=y-h/2 and y+h/2<1980,(a,self.boxes[a])
            for b in keys[i+1:]:
                xx,yy,ww,hh=self.boxes[b]
                assert abs(x-xx)>=(w+ww)/2+10 or abs(y-yy)>=(h+hh)/2+10,(a,b)
        # A connector may touch a node port, but cannot pass through a block.
        for a,b in self.segments:
            for key,(x,y,w,h) in self.boxes.items():
                left,right=x-w/2+2,x+w/2-2
                top,bottom=y-h/2+2,y+h/2-2
                vertical=(a[0]==b[0] and left<a[0]<right and
                          max(min(a[1],b[1]),top)<min(max(a[1],b[1]),bottom))
                horizontal=(a[1]==b[1] and top<a[1]<bottom and
                            max(min(a[0],b[0]),left)<min(max(a[0],b[0]),right))
                assert not (vertical or horizontal),(self.diagram['stem'],key,a,b)
        for key,(x,y,w,h) in self.boxes.items():
            node=self.spec[key];kind=node['kind']
            group=element(self.nodes,'g',id=key,**{'class':'node'})
            group.set('{'+INK+'}label',key)
            if kind=='decision':
                points=[(x,y-h/2),(x+w/2,y),(x,y+h/2),(x-w/2,y)]
                element(group,'polygon',points=' '.join(f'{a},{b}' for a,b in points),
                        fill='#FFF5D8',stroke=BLUE,stroke_width=2)
            elif kind=='terminal':
                element(group,'ellipse',cx=x,cy=y,rx=w/2,ry=h/2,
                        fill='#E2F0F2',stroke=BLUE,stroke_width=2)
            else:
                element(group,'rect',x=x-w/2,y=y-h/2,width=w,height=h,rx=13,
                        fill='#EFF5F7' if kind!='state' else '#E8F1F2',stroke=BLUE,stroke_width=2)
                if kind=='call':
                    for xx in [x-w/2+10,x+w/2-10]:
                        element(group,'line',x1=xx,y1=y-h/2+8,x2=xx,y2=y+h/2-8,stroke=BLUE,stroke_width=1.5)
            fits=False
            for size in [23,22,21,20,19,18]:
                for ratio in ([.70,.60,.50,.40] if kind=='decision' else [.92]):
                    lines=wrap(node['text'],w*ratio-18,size)
                    leading=size*1.22
                    if leading*len(lines)>h-18:continue
                    fits=True
                    for i,line in enumerate(lines):
                        yy=(i-(len(lines)-1)/2)*leading
                        available=w-30
                        if kind=='decision':available=w*(1-(abs(yy)+size*.52)/(h/2))-22
                        if width(line,size)>available:fits=False
                    if fits:break
                if fits:break
            if not fits:raise ValueError(('Text does not fit',self.diagram['stem'],key))
            self.fonts.append(size)
            for i,line in enumerate(lines):
                text(group,x,y+(i-(len(lines)-1)/2)*leading+size*.33,line,size,anchor='middle')

    def note(self, note, x, y, w, size=18):
        text(self.notes,x,y,note['title'],size,fill=TEAL,weight='bold')
        yy=y+29
        for item in note['lines']:
            for line in wrap(item,w,size):
                text(self.notes,x,yy,line,size);yy+=size+5
        return yy

    def footer(self, notes_y=1960, notes_width=700, size=18):
        for i,note in enumerate(self.diagram['notes']):
            end=self.note(note,60+i*780,notes_y,notes_width,size)
            assert end<2115,(self.diagram['stem'],'notes overflow',end)
        text(self.notes,60,2135,'Matching letter / state circles continue the same flow.',17,fill=TEAL)
        element(self.notes,'line',x1=60,y1=2152,x2=1540,y2=2152,stroke='#C7D3D8',stroke_width=1.5)
        text(self.notes,60,2181,'SOURCE  '+self.diagram['source'],17)
        text(self.notes,60,2212,'Functions  '+', '.join(self.diagram['functions']),17)
        text(self.notes,60,2243,'Measured inputs: Vpv [V], Ipv [A]. Local clock and fixed configuration are available.',17)


def common(c, number):
    for key,y,w,h in [('start',200,700,60),('init',300,700,100),('read',430,740,90),('valid',580,500,130)]:
        c.node(key,800,y,w,h)
    c.node('keep',1300,580,300,80)
    for a,b in [('start','init'),('init','read'),('read','valid')]:c.edge(a,b)
    c.edge('valid','keep','e','w',label=(1120,555))
    hist_y={1:1620,2:1730,3:1440}[number]
    hist_x=1180 if number==3 else 800
    hist_w=660 if number==3 else 760
    destination=(1560,hist_y) if number==3 else (1250,hist_y)
    c.jump('keep','history','H',(1300,690),destination,pb='e')
    c.jump('out','read','A',({1:800,2:800,3:1180}[number],{1:1840,2:1920,3:1730}[number]),(360,430),pb='w',label=None)


def chart1(c):
    for k,x,y,w,h in [('first',800,760,460,130),('seed',300,760,300,80),
        ('dp',800,940,460,130),('zero',1300,940,300,80),('sign',800,1120,540,140),
        ('down',520,1300,380,85),('up',1080,1300,380,85),('apply',800,1460,720,90),
        ('history',800,1620,760,100),('out',800,1770,720,60)]:c.node(k,x,y,w,h)
    common(c,1)
    c.edge('valid','first',label=(835,690))
    c.edge('first','seed','w','e',label=(510,733))
    c.edge('first','dp',label=(832,850))
    c.edge('dp','zero','e','w',label=(1120,915))
    c.edge('dp','sign',label=(834,1030))
    c.edge('sign','down','w','n',via=[(520,1120)],label=(485,1165))
    c.edge('sign','up','e','n',via=[(1080,1120)],label=(1115,1165))
    for k in ['down','up']:c.edge(k,'apply',via=[(c.boxes[k][0],1390),(800,1390)])
    for k,src in [('seed',(300,870)),('zero',(1300,1050))]:c.jump(k,'apply','U',src,(390,1460),pb='w')
    c.edge('apply','history');c.edge('history','out')
    c.footer(1930)


def chart2(c):
    for k,x,y,w,h in [('first',800,740,460,130),('seed',300,740,300,80),
        ('oldi',800,880,650,85),('dv',800,1020,480,130),('conductance',470,1170,480,90),
        ('current',1130,1170,480,90),('compare',800,1320,500,130),
        ('down',340,1480,320,75),('zero',800,1480,320,75),('up',1260,1480,320,75),
        ('apply',800,1610,720,80),('history',800,1730,760,90),('out',800,1840,720,60)]:c.node(k,x,y,w,h)
    common(c,2)
    c.edge('valid','first',label=(835,675));c.edge('first','seed','w','e',label=(510,715))
    c.edge('first','oldi',label=(835,820));c.edge('oldi','dv')
    c.edge('dv','conductance','w','n',via=[(470,1020)],label=(440,1060))
    c.edge('dv','current','e','n',via=[(1130,1020)],label=(1160,1060))
    for k in ['conductance','current']:c.edge(k,'compare',via=[(c.boxes[k][0],1235),(800,1235)])
    c.edge('compare','down','w','n',via=[(340,1320)],label=(405,1360))
    c.edge('compare','up','e','n',via=[(1260,1320)],label=(1190,1360))
    c.edge('compare','zero',label=(880,1415))
    for k in ['down','zero','up']:c.edge(k,'apply',via=[(c.boxes[k][0],1550),(800,1550)])
    c.jump('seed','apply','U',(300,850),(350,1610),pb='w')
    c.edge('apply','history');c.edge('history','out');c.footer(1980)


def chart3(c):
    for k,x,y,w,h in [('first',430,830,360,120),('seed',120,830,150,80),
        ('dp',430,1000,360,130),('prior',430,1170,440,130),('zero',120,1170,140,80),
        ('sign',430,1340,520,140),('down',230,1510,300,75),('up',630,1510,300,75),
        ('adaptive',1180,830,480,140),('fixed',980,1020,300,80),('vi',1370,1020,370,110),
        ('apply',1180,1220,660,90),('history',1180,1440,660,100),('out',1180,1610,620,65)]:c.node(k,x,y,w,h)
    common(c,3)
    c.edge('valid','first',via=[(800,710),(430,710)],label=(835,685))
    c.edge('first','seed','w','e',label=(230,800));c.edge('first','dp',label=(465,920))
    c.edge('dp','zero','w','n',via=[(120,1000)],label=(170,975))
    c.edge('dp','prior',label=(465,1085));c.edge('prior','zero','w','e',label=(225,1140))
    c.edge('prior','sign',label=(465,1250))
    c.edge('sign','down','w','n',via=[(140,1340),(140,1440),(230,1440)],label=(175,1400))
    c.edge('sign','up','e','n',via=[(730,1340),(730,1440),(630,1440)],label=(765,1400))
    for k,src in [('seed',(120,930)),('zero',(120,1280)),('down',(230,1660)),('up',(630,1660))]:
        c.jump(k,'adaptive','U',src,(875,830),pb='w')
    c.edge('adaptive','fixed','w','n',via=[(880,830),(880,950),(980,950)],label=(915,930))
    c.edge('adaptive','vi','e','n',via=[(1460,830),(1460,940),(1370,940)],label=(1490,915))
    for k in ['fixed','vi']:c.edge(k,'apply',via=[(c.boxes[k][0],1130),(1180,1130)])
    c.edge('apply','history');c.edge('history','out');c.footer(1920)


def chart4(c):
    for k,x,y,w,h in [('start',800,200,700,60),('init',800,310,740,88),('read',800,440,740,90),
        ('valid',800,600,500,140),('keep',1300,600,320,70),('new',430,820,360,110),
        ('seed',230,970,320,110),('dv',630,970,300,120),('slope',380,1155,460,100),
        ('flat',750,1155,240,70),('fallback',430,1300,650,95),('changed',430,1440,400,110),
        ('contract',230,1570,320,70),('expand',630,1570,320,70),('step',430,1735,680,120),
        ('memory',1180,820,500,160),('paused',1180,1010,470,126),('product',1180,1200,470,126),
        ('pause',990,1370,320,80),('resume',1370,1370,280,70),('remember',1180,1520,620,75),
        ('apply',1180,1640,620,80),('hist',1180,1760,620,75),('out',1180,1870,620,60)]:c.node(k,x,y,w,h)
    for a,b in [('start','init'),('init','read'),('read','valid')]:c.edge(a,b)
    c.edge('valid','keep','e','w',label=(1120,575))
    c.edge('valid','new',via=[(800,710),(430,710)],label=(835,696))
    c.jump('keep','hist','H',(1300,680),(1540,1760),pb='e')
    c.edge('new','seed','w','n',via=[(230,820)],label=(205,860))
    c.edge('new','dv','e','n',via=[(630,820)],label=(660,860))
    c.edge('dv','slope','s','n',via=[(630,1060),(380,1060)],label=(595,1060))
    c.edge('dv','flat','e','n',via=[(820,970),(820,1085),(750,1085)],label=(790,1040))
    c.edge('slope','fallback',via=[(380,1235),(430,1235)])
    c.edge('flat','fallback',via=[(750,1235),(430,1235)])
    c.edge('fallback','changed')
    c.edge('changed','contract','w','n',via=[(230,1440)],label=(200,1480))
    c.edge('changed','expand','e','n',via=[(630,1440)],label=(660,1480))
    for k in ['contract','expand']:c.edge(k,'step',via=[(c.boxes[k][0],1640),(430,1640)])
    c.jump('seed','step','S',(230,1070),(45,1735),pb='w')
    c.jump('step','memory','B',(430,1830),(890,820),pb='w')
    c.edge('memory','paused',label=(1215,920))
    c.jump('memory','resume','P',(1510,820),(1560,1370),pa='e',pb='e',label=(1450,790))
    c.edge('paused','product',label=(1215,1105))
    c.jump('paused','resume','P',(1510,1010),(1560,1370),pa='e',pb='e',label=(1450,980))
    c.edge('product','pause','w','n',via=[(900,1200),(900,1300),(990,1300)],label=(930,1260))
    c.edge('product','resume','e','n',via=[(1520,1200),(1520,1310),(1370,1310)],label=(1490,1250))
    for k in ['pause','resume']:c.edge(k,'remember',via=[(c.boxes[k][0],1460),(1180,1460)])
    for a,b in [('remember','apply'),('apply','hist'),('hist','out')]:c.edge(a,b)
    c.jump('out','read','A',(1180,1945),(360,440),pb='w')
    text(c.notes,80,735,'DIRECTION AND STEP',18,weight='bold',fill=TEAL)
    text(c.notes,930,710,'MEMORY AND DUTY UPDATE',18,weight='bold',fill=TEAL)
    c.footer(1920,690)


def chart5(c):
    c.node('reset',800,220,940,80)
    for k,x,y in [('s0',430,430),('s4',1170,430),('s3',430,1010),('s5',1170,1010),
                  ('s1',430,1600),('s2',1170,1600)]:c.node(k,x,y,650,150)
    c.edge('reset','s0',via=[(800,300),(430,300)])
    dest={'s4':(1170,305),'s3':(430,875),'s5':(1170,875),'s1':(430,1465),'s2':(1170,1465)}
    def statejump(a,b,src,lab,via=None):
        c.jump(a,b,b.upper(),src,dest[b],via=via)
        value=next(e['text'] for e in c.diagram['edges'] if e['source']==a and e['target']==b)
        c.label(value,lab,max_width=205,size=18)
    statejump('s0','s4',(430,690),(430,590))
    statejump('s4','s3',(1170,690),(1170,590))
    for b,x in [('s5',200),('s4',430),('s1',660)]:
        statejump('s3',b,(x,1320),(x,1210),via=[(430,1120),(x,1120)])
    statejump('s5','s4',(1170,1320),(1170,1210))
    for b,x in [('s1',250),('s2',610)]:
        statejump('s1',b,(x,1910),(x,1810),via=[(430,1720),(x,1720)])
    for b,x in [('s2',940),('s3',1170),('s4',1400)]:
        statejump('s2',b,(x,1910),(x,1810),via=[(1170,1720),(x,1720)])
    c.footer(1960,700,17)


def wrapper(c, number):
    for k,x,y,w,h in [('start',430,250,650,65),('valid',430,400,500,140),
        ('filter',430,560,650,90),('local',430,730,400,130)]:c.node(k,x,y,w,h)
    c.edge('start','valid');c.edge('valid','filter',label=(465,490));c.edge('filter','local')
    target=(430,1120) if number==6 else (430,1240)
    c.jump('valid','keep','K',(755,400),target,pa='e',label=(700,370))
    c.jump('out','valid','A',(430,1910 if number==6 else 1820),(120,400),pb='w')


def chart6(c):
    for k,x,y,w,h in [('shared',430,900,650,120),('keep',430,1220,650,100),
        ('hold',430,1460,650,110),('history',430,1690,650,90),('out',430,1830,650,65),
        ('window',1180,330,650,85),('first',1180,490,440,140),('seed',990,660,320,120),
        ('direction',1380,660,320,100),('memory',1180,850,460,140),('paused',1180,1020,460,140),
        ('prior',1180,1190,460,140),('resume',990,1360,320,100),('pause',1380,1360,320,100),
        ('step',1180,1530,660,110),('apply',1180,1680,660,90),('quiet',1180,1830,500,140)]:c.node(k,x,y,w,h)
    wrapper(c,6)
    c.edge('local','shared',label=(465,820))
    c.jump('local','window','B',(760,730),(1180,240),pa='e',label=(700,700))
    c.jump('shared','history','H',(430,1040),(815,1690),pb='e')
    c.edge('window','first');c.edge('first','seed','w','n',via=[(900,490),(900,580),(990,580)],label=(930,555))
    c.edge('first','direction','e','n',via=[(1460,490),(1460,580),(1380,580)],label=(1430,555))
    c.jump('seed','step','U',(990,765),(815,1530),pb='w')
    c.edge('direction','memory',via=[(1380,750),(1180,750)])
    c.edge('memory','paused',label=(1215,935))
    c.jump('memory','step','U',(1530,850),(815,1530),pa='e',pb='w',label=(1460,820))
    c.edge('paused','prior',label=(1215,1105))
    c.jump('paused','resume','P',(865,1020),(780,1360),pa='w',pb='w',label=(915,990))
    c.edge('prior','pause','e','n',via=[(1470,1190),(1470,1280),(1380,1280)],label=(1440,1250))
    c.jump('prior','step','U',(865,1190),(815,1530),pa='w',pb='w',label=(915,1160))
    for k in ['resume','pause']:c.edge(k,'step',via=[(c.boxes[k][0],1450),(1180,1450)])
    c.edge('step','apply');c.edge('apply','quiet')
    c.jump('quiet','hold','Q',(870,1830),(430,1350),pa='w',label=(920,1800))
    c.jump('quiet','history','H',(1540,1830),(815,1690),pa='e',pb='e',label=(1485,1800))
    c.edge('hold','history');c.edge('history','out');c.footer(1970,1450)


def chart7(c):
    for k,x,y,w,h in [('kernel',230,900,350,155),('return',650,900,300,120),
        ('shared',430,1130,620,130),('keep',430,1350,650,100),('hist',430,1600,650,90),
        ('out',430,1740,650,65),('approach',1180,350,500,146),('fast',1180,540,530,170),
        ('accelerated',990,700,320,80),('ordinary',1380,700,320,80),('move',1180,830,640,100),
        ('servo',1380,992,330,110),('done',1180,1130,500,146),('failed',1180,1320,530,170),
        ('restore',990,1510,320,110),('old',1380,1510,350,170),('hold',1050,1680,300,85),
        ('refine',1410,1680,280,85)]:c.node(k,x,y,w,h)
    wrapper(c,7)
    c.edge('local','kernel','w','n',via=[(230,730)],label=(200,780))
    c.edge('local','return','e','n',via=[(650,730)],label=(680,780))
    c.jump('kernel','hist','H',(230,1020),(815,1600),pb='e')
    c.edge('return','shared',via=[(650,1025),(430,1025)],label=(685,1000))
    c.jump('shared','hist','H',(790,1130),(815,1600),pa='e',pb='e')
    c.jump('return','approach','B',(850,900),(1180,220),pa='e',label=(800,870))
    c.edge('approach','fast',label=(1215,440))
    c.jump('approach','servo','V',(1510,350),(1380,907),pa='e',label=(1450,320))
    c.edge('fast','accelerated','w','n',via=[(850,540),(850,630),(990,630)],label=(885,610))
    c.edge('fast','ordinary','e','n',via=[(1510,540),(1510,630),(1380,630)],label=(1470,610))
    for k in ['accelerated','ordinary']:c.edge(k,'move',via=[(c.boxes[k][0],760),(1180,760)])
    c.edge('move','done')
    c.edge('servo','done','w','n',via=[(1180,992)])
    c.edge('done','failed',label=(1215,1220))
    c.jump('done','hist','H',(1540,1130),(815,1600),pa='e',pb='e',label=(1480,1100))
    c.edge('failed','restore','w','n',via=[(850,1320),(850,1430),(990,1430)],label=(885,1395))
    c.edge('failed','old','e','n',via=[(1510,1320),(1510,1415),(1380,1415)],label=(1475,1385))
    c.jump('restore','hist','H',(990,1600),(815,1600),pb='e')
    c.edge('old','hold','w','n',via=[(1190,1510),(1190,1610),(1050,1610)],label=(1155,1580))
    c.edge('old','refine','e','n',via=[(1580,1510),(1580,1605),(1410,1605)],label=(1545,1580))
    for k in ['hold','refine']:c.jump(k,'hist','H',(c.boxes[k][0],1800),(815,1600),pb='e')
    c.edge('hist','out');c.footer(1890,700,17)


def chart8(c):
    for k,x,y,w,h in [('start',800,250,900,70),('family',800,400,500,146),
        ('base',340,610,480,110),('meng',800,610,350,90),('plus',1260,610,480,110),
        ('flags',800,800,750,100),('freeze',800,970,1000,90),('run',800,1130,850,100),
        ('out',800,1280,750,70)]:c.node(k,x,y,w,h)
    c.edge('start','family')
    c.edge('family','base','w','n',via=[(340,400)],label=(380,490))
    c.edge('family','meng',label=(855,520))
    c.edge('family','plus','e','n',via=[(1260,400)],label=(1300,490))
    for k in ['base','meng','plus']:c.edge(k,'flags',via=[(c.boxes[k][0],715),(800,715)])
    for a,b in [('flags','freeze'),('freeze','run'),('run','out')]:c.edge(a,b)
    y=1400
    text(c.notes,60,y,'EVALUATED CONFIGURATIONS',20,weight='bold',fill=TEAL)
    columns=[60,410,1030,1130,1230,1330,1410]
    y+=42
    element(c.notes,'rect',x=60,y=y-26,width=1480,height=39,fill='#E2F0F2')
    for xx,label in zip(columns,['Family','Variant','M','A','S','F','h if A=0']):text(c.notes,xx+8,y,label,19,weight='bold')
    for i,row in enumerate(c.flags):
        y+=32
        if i%2==0:element(c.notes,'rect',x=60,y=y-23,width=1480,height=32,fill='#F1F5F6')
        vals=[row['family'],row['variant'],row['M'],row['A'],row['S'],row['F'],f"{row['fixed_step_without_adaptation']:.3f}"]
        for xx,v in zip(columns,vals):text(c.notes,xx+8,y,str(v) if v!='' else '—',18)
    c.footer(1970,1450)


def compose(diagram, flags, out):
    c=Chart(diagram,flags)
    number=int(diagram['stem'][:2])
    globals()[f'chart{number}'](c)
    c.blocks()
    svg=out/(diagram['stem']+'.svg')
    ET.ElementTree(c.root).write(svg,encoding='utf-8',xml_declaration=True)
    return svg,dict(stem=diagram['stem'],layout='Fixed grid with orthogonal connectors',
        node_count=len(c.boxes),edge_count=len(c.used),
        nominal_node_font_pt=min(c.fonts)*(297/25.4*72)/1600,
        minimum_node_font_svg=min(c.fonts),orthogonal_segments=len(c.segments),
        continuation_destinations=len(c.destinations),node_overlaps=0,
        wire_node_intersections=0)
