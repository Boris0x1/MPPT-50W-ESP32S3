"""Extract event timing and comparisons for the manuscript from final data only."""
import json
import sys
from pathlib import Path
root = Path(__file__).resolve().parent
sys.path.insert(0, str(root / '.deps'))
import numpy as np
from scipy.io import loadmat

records = json.loads((root / 'metricas.json').read_text(encoding='utf-8'))
qs = {(q['perfil'], q['variante']): q for q in records if q['etapa'] == 'final'}
cases = ['E1_escalones_articulo', 'E2_rampa20_articulo', 'E3_rampa50_articulo', 'U2_rampa',
         'PSC_fuerte', 'PSC_moderado', 'PSC_dinamico', 'X1_escalones_y_carga',
         'X3_lobulo_remoto', 'X5_lobulos_secundarios']
variants = ['PO', 'INC', 'Meng_fijo', 'Meng_VI', 'Sondeo_base', 'Integrado']
assert all((c, v) in qs for c in cases for v in variants), 'Complete el banco antes de resumir.'
result = {'ejecuciones_finales_resumidas':len(qs), 'banco_completo':len(qs)==74,
          'mejores_por_perfil': [], 'contrastes': [], 'eventos_supervisor': [],
          'interacciones_memoria_adaptacion_pp': [], 'efecto_sondeo': []}
for c in cases:
    best = max(variants, key=lambda v: qs[c, v]['eta_E'])
    result['mejores_por_perfil'].append({'perfil': c, 'variante': best, 'eta_E': qs[c, best]['eta_E']})
    for a, b in [('Meng_VI', 'PO'), ('Integrado', 'Meng_VI'), ('Sondeo_base', 'PO'), ('Integrado', 'Sondeo_base')]:
        qa, qb = qs[c, a], qs[c, b]
        result['contrastes'].append({'perfil': c, 'a': a, 'b': b,
            'delta_eta_pp': qa['eta_E'] - qb['eta_E'], 'delta_energia_J': qa['energia_J'] - qb['energia_J'],
            'reduccion_rango_error_pct': 100*(1 - qa['rizado_W']/qb['rizado_W'])})
for c in ['U2_rampa', 'X1_escalones_y_carga', 'X3_lobulo_remoto', 'X5_lobulos_secundarios']:
    if all((c,v) in qs for v in ['Integrado','Sin_dos_pasos','Sin_adaptativo','Sondeo_base']):
        interaction = (qs[c,'Integrado']['eta_E'] - qs[c,'Sin_dos_pasos']['eta_E']
                       - qs[c,'Sin_adaptativo']['eta_E'] + qs[c,'Sondeo_base']['eta_E'])
        result['interacciones_memoria_adaptacion_pp'].append({'perfil':c, 'contraste_factorial_pp':interaction})
    if (c,'Sin_sondeo') in qs:
        result['efecto_sondeo'].append({'perfil':c,
            'delta_eta_pp_con_menos_sin':qs[c,'Integrado']['eta_E']-qs[c,'Sin_sondeo']['eta_E'],
            'delta_energia_J_con_menos_sin':qs[c,'Integrado']['energia_J']-qs[c,'Sin_sondeo']['energia_J']})
    for v in ['Sondeo_base', 'Integrado', 'Sin_dos_pasos', 'Sin_adaptativo', 'Sin_sondeo']:
        if (c,v) not in qs: continue
        d = loadmat(root / 'datos' / f'final__{c}__{v}.mat', simplify_cells=True)['data']
        td, dg = np.asarray(d['t_diagnostico']), np.asarray(d['diagnostico'])
        start = np.flatnonzero(np.diff(np.r_[False, dg[:, 1] > 0].astype(int)) == 1)
        holds = np.flatnonzero(np.diff(np.r_[False, dg[:, 0] == 3].astype(int)) == 1)
        events = []
        for e in np.asarray(d['events']).ravel():
            if e >= d['duration']: continue
            k = np.searchsorted(d['t'], e + 1e-9)
            events.append({'t': float(e), 'G': d['G'][k].tolist(), 'R': float(d['R'][k]),
                           'GMPP_W': float(d['reference'][k])})
        result['eventos_supervisor'].append({'perfil': c, 'variante': v,
            'exploraciones': [{'t': float(td[k]), 'tipo': int(dg[k, 4])} for k in start],
            'entradas_retencion_s': td[holds].tolist(), 'eventos_planta': events,
            'recuperaciones': qs[c, v]['recuperaciones'],
            'eta_final': qs[c, v]['eta_final'], 'rango_error_W': qs[c, v]['rizado_W']})
(root / 'resumen_resultados_finales.json').write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding='utf-8')
print(json.dumps(result['mejores_por_perfil'], indent=2, ensure_ascii=False))
