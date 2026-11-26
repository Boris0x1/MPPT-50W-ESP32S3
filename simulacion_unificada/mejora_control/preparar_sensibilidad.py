"""Report the paired numerical-step check without suppressing a reversal."""
from pathlib import Path
import hashlib, json
P = Path(__file__).resolve().parent
def read(f): return json.loads((P/f).read_text(encoding='utf-8'))
def fmt(x,n=6): return f'{x:.{n}f}'.replace('.',',')
proof=read('verificacion_sensibilidad.json')
assert proof['correcta']
fine={r['control']:r for r in read('sensibilidad_final.json')}
for r in fine.values():
    assert hashlib.sha256((P/r['archivo']).read_bytes()).hexdigest()==r['sha256']
c=next(q for q in read('retorno_completo.json') if q['perfil']=='X5_lobulos_secundarios')
base=json.loads((P.parent/'revision_docente/resultados.json').read_text(encoding='utf-8'))
b=next(q for q in base if q['perfil']=='X5_lobulos_secundarios' and q['variante']=='PO' and abs(q['paso']-.004)<1e-12)
lines = ('En X5 el margen nominal de Combinación+ frente a P\\&O seleccionado es pequeño: '
         +fmt(c['eta_E'])+'\\% frente a '+fmt(b['eta_E'])+'\\%, es decir, $+'
         +fmt(proof['delta_C_menos_PO_2us_pp'])+'$ puntos porcentuales. Al reducir el paso eléctrico de 2 a '
         +'1\\,µs, se obtiene '+fmt(fine['Combinacion_ext']['eta_E'])+'\\% para Combinación+ y '
         +fmt(fine['PO']['eta_E'])+'\\% para P\\&O; la diferencia es $'
         +fmt(proof['delta_C_menos_PO_1us_pp'])+'$ puntos porcentuales. ')
if proof['delta_C_menos_PO_1us_pp']>0:
    lines += 'El signo se conserva, pero la magnitud es sensible al paso: la eficiencia de la combinación cambia ' + fmt(proof['C_cambio_1us_menos_2us_pp']) + ' puntos porcentuales. Esta comprobación no establece convergencia general ni una cota de error numérico o incertidumbre experimental. '
else:
    lines += 'El signo no se conserva: la ventaja nominal de X5 no es robusta a esta reducción del paso y no se presenta como superioridad confirmada. '
lines += 'Se mantienen las ganancias, el promedio de 1 ms y la adquisición de 2 ms; no se reajusta el controlador después de esta comprobación.\n'
lines=lines.replace('1\\,µs',r'\SI{1}{\micro\second}')
(P/'sensibilidad_manuscrito.tex').write_text(lines,encoding='utf-8')
print(json.dumps(proof,ensure_ascii=False))
