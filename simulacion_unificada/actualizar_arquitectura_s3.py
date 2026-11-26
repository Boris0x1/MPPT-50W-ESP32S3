"""Regenerate the architecture figure after the authors' ESP32-S3 correction.
No simulation or measurement data are changed.
"""
from pathlib import Path
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor
import pypdfium2 as pdf

root = Path(__file__).resolve().parent
out = root / 'figuras' / 'arquitectura_unificada.pdf'
c = canvas.Canvas(str(out), pagesize=(520, 250))
c.setTitle('Numerical architecture and ESP32-S3 hardware interface')

def text(x, y, lines, size=9):
    c.setFillColor(HexColor('#253746'))
    c.setFont('Helvetica', size)
    for i, line in enumerate(lines):
        c.drawCentredString(x, y-i*12, line)

def box(x, y, w, lines, fill='#EAF1F6'):
    c.setStrokeColor(HexColor('#40566B'))
    c.setFillColor(HexColor(fill))
    c.roundRect(x, y, w, 48, 5, fill=1, stroke=1)
    text(x+w/2, y+29, lines)

def arrow(x, y, x2, y2):
    c.setStrokeColor(HexColor('#34495E'))
    c.setLineWidth(.8)
    c.line(x, y, x2, y2)
    import math
    a = math.atan2(y2-y, x2-x)
    for delta in [-.45, .45]:
        c.line(x2, y2, x2-5*math.cos(a+delta), y2-5*math.sin(a+delta))

box(10, 180, 130, ['50 W PV panel', '3 bypass-protected groups'])
box(195, 180, 130, ['Switched Boost model', 'L = 2.2 mH; C = 2 mF'])
box(380, 180, 130, ['Resistive load', 'Common R(t) profile'])
arrow(140,204,195,204); text(167,212,['Vpv, Ipv'],8)
arrow(325,204,380,204); text(352,212,['Output power'],8)
box(10, 85, 130, ['INA226 acquisition model', 'V/I pair every 2 ms'])
box(180, 80, 160, ['Selected MPPT controller', 'P&O / INC / Meng / probing'], '#E8F3EF')
box(380, 85, 130, ['75 kHz PWM', 'Numerical model'])
arrow(75,180,75,133); arrow(140,109,180,109); text(160,118,['V, I'],8)
arrow(340,109,380,109); text(360,118,['D'],8)
c.line(445,133,445,153); c.line(445,153,260,153); arrow(260,153,260,180)
text(260,65,['External GMPP: energy and recovery evaluation only; no controller input.'],8)
box(80, 4, 360, ['Experimental platform: ESP32-S3 - MCPWM - IR2110',
                     'Model duty resolution: 10 bits; hardware configuration is separate.'], '#FFF3E5')
c.showPage(); c.save()
d=pdf.PdfDocument(str(out))
d[0].render(scale=3).to_pil().save(str(out.with_suffix('.png')))
print(out)
