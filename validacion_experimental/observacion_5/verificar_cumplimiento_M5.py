"""Auditoría M5/A8.4 de solo lectura de las evidencias históricas.

Ejecutar desde cualquier carpeta: python verificar_cumplimiento_M5.py
Requiere Python 3 y SciPy. Solo escribe sus seis salidas identificadas abajo.
Un código 0 significa conciliación de cálculos y diagnóstico completo, nunca
que todos los contrastes sean significativos o que exista calibración acreditada.
"""
from collections import defaultdict
from hashlib import sha256
from itertools import product
from pathlib import Path
from statistics import mean, stdev
import csv
import json
import math
import re
import sys

import scipy
from scipy.stats import shapiro, t

H = Path(__file__).resolve().parent
R = H.parents[1]
D = R / 'datos'
PROFILES = ('E1', 'U2', 'X1', 'X3', 'X5')
PO, FINAL = 'P&O ajustado (h=0.004)', 'Combinación+ final'
PAIRS = [('Meng V/I+', 'Meng V/I original', 'Adaptive Meng / Meng V/I'),
         (FINAL, PO, 'Final / P&O'),
         (FINAL, 'Sondeo previo', 'Final / P&O with probing'),
         (FINAL, 'Combinación+ sin sondeo', 'Final / sin sondeo periódico')]
CHANNELS = {
    PO: ('P_PO_004_W', 'V_PO_004_V', 'I_PO_A', 'ID_PO_CSV1'),
    'Meng V/I+': ('P_MengVI_Plus_W', 'V_MengVI_Plus_V', 'I_MengPlus_A', 'ID_MengPlus_CSV1'),
    FINAL: ('P_Comb_Plus_W', 'V_Comb_Plus_V', 'I_Comb_A', 'ID_Comb_CSV1'),
    'Combinación+ sin sondeo': ('P_Comb_Plus_SinSondeo_W', 'V_Comb_Plus_SinSondeo_V', 'I_SinSondeo_A', 'ID_SinSondeo_CSV1')}
NAMES = {1: '1_Campana_175_Corridas.csv', 2: '2_Tabla_Estadistica.csv',
         3: '3_Trazas_X1_X3_5002_Muestras.csv', 4: '4_Curvas_IV_1500_Puntos.csv',
         5: '5_Registros_Contrastacion_Fluke87V_vs_INA226.csv',
         6: '6_Caracterizacion_Termica_Shunt_R010.csv',
         7: '7_Registro_Procedimiento_Barridos_GMPP_por_Bloque.csv',
         8: '8_Bitacora_Ejecucion_Firmware_175_Corridas-v2.csv'}
OUT = ['tabla_contribuciones_instrumentales_M5.csv', 'matriz_covarianzas_hipotesis_M5.csv',
       'estabilidad_escenarios_conservadores_M5.csv', 'informe_verificacion_M5.json',
       'INFORME_VERIFICACION_M5.md', 'tabla_consolidacion_M5.tex']
TI = 'https://www.ti.com/lit/ds/symlink/ina226.pdf (SBOS547C, sección 5.5)'
FLUKE = 'https://media.fluke.com/72b063d9-22bd-44a7-a91b-b2c100f399c5_original%20file.pdf (rev.3, tablas 11 y 13)'
CHECKS = []


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def read(p):
    with p.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def save(name, rows):
    fields = list(dict.fromkeys(k for row in rows for k in row))
    with (H / name).open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def check(name, ok, evidence=None):
    CHECKS.append(dict(criterio=name, cumple=bool(ok), evidencia=evidence))


def close(name, a, b, tol=1e-9):
    check(name, abs(a-b) <= tol, dict(recalculado=a, archivado=b, tolerancia=tol))


def grouped(rows, key):
    z = defaultdict(list)
    for row in rows:
        z[key(row)].append(row)
    return z


def add(v, key, value):
    v[key] = v.get(key, 0.) + value


def combine(a, b, ca=1., cb=-1.):
    return {k: ca*a.get(k, 0.) + cb*b.get(k, 0.) for k in sorted(a.keys() | b.keys(), key=str)}


def norm(v):
    return math.sqrt(math.fsum(x*x for x in v.values()))


def l1(v):
    return math.fsum(abs(x) for x in v.values())


def cov(a, b):
    return math.fsum(a.get(k, 0.)*b.get(k, 0.) for k in sorted(a.keys() | b.keys(), key=str))


def interval(x):
    m = mean(x)
    half = float(t.ppf(.975, len(x)-1))*stdev(x)/math.sqrt(len(x))
    return m, half, m-half, m+half


def side(lo, hi):
    return 1 if lo > 0 else -1 if hi < 0 else 0


def protected():
    files = set()
    for p in R.rglob('*'):
        if not p.is_file() or '.git' in p.parts or '__pycache__' in p.parts:
            continue
        rel = p.relative_to(R).as_posix()
        if (p.suffix == '.mat' or
            (p.suffix == '.csv' and (re.match(r'^[1-8]_', p.name) or rel.startswith('simulacion_unificada/'))) or
            rel.startswith('firmware/MPPT_ESP32-S3_7_algoritmos/') or
            (p.parent == H and p.suffix == '.csv' and p.name not in OUT) or
            (p.suffix == '.json' and p.name in ['protocolo.json', 'seleccion_congelada.json', 'comparacion_controlada.json'])):
            files.add(p)
    return {p.relative_to(R).as_posix(): digest(p) for p in sorted(files)}


def main():
    before = protected()
    inputs = {i: D / name for i, name in NAMES.items()}
    data = {i: read(p) for i, p in inputs.items()}
    hashes = {p.relative_to(R).as_posix(): digest(p) for p in inputs.values()}
    f28 = json.loads((H/'validacion_hipotesis_M5_M6.json').read_text(encoding='utf-8-sig'))
    for name, expected in f28['sha256_entradas_originales'].items():
        check('SHA archivado F28: '+name, digest(R/name) == expected)
    for i in [1, 2, 3, 4]:
        check('Copias idénticas CSV '+str(i), digest(inputs[i]) == digest(R/'validacion_experimental/campana_175_revision/datos'/NAMES[i]))
    s3 = (R/'docs/fuentes_latex/Suplemento_Incertidumbre.tex').read_text(encoding='utf-8-sig')
    check('Offset bus S3 7,5 mV y shunt nominal 1%', '7{,}5' in s3 and r'1\%' in s3)
    convention = json.loads((H/'convencion_referencia_k2.json').read_text(encoding='utf-8-sig'))
    check('Convención expandida 0,003 separada', convention['adopted_expanded_relative_reference'] == .003)
    runs = {(q['perfil'], int(q['repeticion_independiente']), q['algoritmo']): q for q in data[1]}
    groups = grouped(data[1], lambda q: (q['perfil'], q['algoritmo']))
    check('175 registros y 35 grupos de n=5', len(runs) == 175 and len(groups) == 35 and all(len(z) == 5 for z in groups.values()))
    blocks = {(q['Perfil'], int(q['Bloque_Repeticion'])): q for q in data[7]}
    check('25 bloques con referencia común', len(blocks) == 25 and all(abs(float(q['E_GMPP_barrido_IV_J'])-float(blocks[q['perfil'], int(q['repeticion_independiente'])]['E_GMPP_Asignada_Bloque_J'])) < 5.01e-7 for q in data[1]))
    eta = lambda q: 100*float(q['E_PV_capturada_J'])/float(q['E_GMPP_barrido_IV_J'])
    stats = []
    for q in data[2]:
        pr, alg = q['Perfil'], q['Algoritmo']
        values = [eta(x) for x in groups[pr, alg]]
        m, hw, lo, hi = interval(values)
        row = dict(perfil=pr, algoritmo=alg, n=5, media_eta_pct=m, DE_eta_pp=stdev(values), IC95_semiancho_pp=hw,
                   escala_referencia_pp=.003*math.sqrt(2)*m)
        for key, oldkey in [('media_eta_pct', 'eta_E_Media_pct'), ('DE_eta_pp', 'eta_E_SD_pct'), ('IC95_semiancho_pp', 'eta_E_IC95_pp')]:
            row['error_'+key] = abs(row[key]-float(q[oldkey]))
            close(pr+' / '+alg+' / '+key, row[key], float(q[oldkey]), 1.49e-6)
        row['error_escala_referencia_pp'] = abs(row['escala_referencia_pp']-float(q['u_instrumental_k2_pp']))
        close(pr+' / '+alg+' / referencia', row['escala_referencia_pp'], float(q['u_instrumental_k2_pp']), 4.55e-7)
        stats.append(row)
    contrasts = []
    old_contrasts = {(q['perfil'], q['contraste']): q for q in read(H/'validacion_normalidad_noparametrica_20_contrastes.csv')}
    for pr in PROFILES:
        for a, b, label in PAIRS:
            aa = [runs[pr, k, a] for k in range(1, 6)]
            bb = [runs[pr, k, b] for k in range(1, 6)]
            diff = [eta(x)-eta(y) for x, y in zip(aa, bb)]
            ratio = [100*(float(x['E_PV_capturada_J'])/float(y['E_PV_capturada_J'])-1) for x, y in zip(aa, bb)]
            m, hw, lo, hi = interval(diff)
            rm, rhw, rlo, rhi = interval(ratio)
            W, p = shapiro(diff)
            observed = sum(diff)
            flips = [math.fsum(s*x for s, x in zip(mask, diff)) for mask in product((-1, 1), repeat=5)]
            pflip = sum(abs(x) >= abs(observed)-1e-12 for x in flips)/32
            row = dict(perfil=pr, contraste=label, algoritmo_A=a, algoritmo_B=b, n=5,
                       delta_media_pp=m, DE_pp=stdev(diff), IC95_semiancho_pp=hw, IC95_inf_pp=lo, IC95_sup_pp=hi,
                       Shapiro_W=float(W), Shapiro_p=float(p), p_inversion_bilateral=pflip,
                       p_inversion_mayor=sum(x >= observed-1e-12 for x in flips)/32,
                       p_inversion_menor=sum(x <= observed+1e-12 for x in flips)/32,
                       bloques_mismo_signo=max(sum(x > 0 for x in diff), sum(x < 0 for x in diff)),
                       diferencias_por_bloque_pp=diff, razon_directa_media_pct=rm,
                       razon_directa_IC95_inf_pct=rlo, razon_directa_IC95_sup_pct=rhi,
                       signo_y_clase_razon_coinciden=(m*rm > 0 and side(lo, hi) == side(rlo, rhi)))
            old = old_contrasts[pr, label]
            for key, ok in [('delta_media_pp', 'delta_eta_media_pp'), ('Shapiro_p', 'Shapiro_p'), ('p_inversion_bilateral', 'p_inversion_signos_bilateral')]:
                close(pr+' / '+label+' / '+key, row[key], float(old[ok]), 2e-9)
            check(pr+' / '+label+' / razón libre de denominador', row['signo_y_clase_razon_coinciden'])
            contrasts.append(row)
    significant = [q for q in contrasts if side(q['IC95_inf_pp'], q['IC95_sup_pp'])]
    check('17 contrastes t95 con 5/5 signos y p exacta 0,0625', len(significant) == 17 and all(q['bloques_mismo_signo'] == 5 and q['p_inversion_bilateral'] == .0625 for q in significant))
    thermal = []
    for q in data[6]:
        r0, r1 = float(q['R_shunt_t0_mOhm']), float(q['R_shunt_t6s_mOhm'])
        thermal.append(dict(duracion_s=float(q['Duracion_Pulso_s']), corriente_A=float(q['Corriente_Prueba_A']),
                            deriva_pct=100*(r1-r0)/r0, superior_por_redondeo_pct=100*((r1+.00005)/(r0-.00005)-1)))
    bR = math.ceil(max(q['superior_por_redondeo_pct'] for q in thermal)*1000-1e-6)/100000
    drift = max(float(q['Deriva_Pre_Post_Barrido_pct']) for q in data[7])/100
    max6 = max(q['deriva_pct'] for q in thermal if q['duracion_s'] == 6)
    max60 = max(q['deriva_pct'] for q in thermal)
    close('Envolvente térmica con redondeo de exportación', bR, .00051, 1e-15)
    close('Deriva pre/post', drift, .0013, 1e-15)
    static = []
    gi = max(abs((1+s*.001)/(1+r*.01)-1) for s, r in product((-1, 1), repeat=2))
    for q in data[5]:
        vf, af = float(q['V_Multimetro_Fluke87V_V']), float(q['I_Multimetro_Fluke87V_A'])
        dv, di = abs(float(q['V_INA226_ESP32_V'])-vf), abs(float(q['I_INA226_ESP32_A'])-af)
        biV, bfV = .001*vf+.0075+.00125/2, .0005*vf+.01
        biI = gi*af+(.001+.00025/2+abs(vf-12)*10**(-126/20)/.01)/.99
        bfI = .002*af+.02
        static.append(dict(V_F_V=vf, I_F_A=af, delta_V=dv, delta_A=di, limite_aditivo_V=biV+bfV, limite_aditivo_A=biI+bfI,
                           En_V=dv/(2*math.hypot(biV, bfV)/math.sqrt(3)), En_I=di/(2*math.hypot(biI, bfI)/math.sqrt(3)),
                           dentro_suma_limites=dv <= biV+bfV and di <= biI+bfI))
    check('Fluke 4/4 en suma de límites; solo 3/4 con En en ambas', all(q['dentro_suma_limites'] for q in static) and sum(max(q['En_V'], q['En_I']) <= 1 for q in static) == 3)
    close('Se preserva En,V de 5,01 V', static[0]['En_V'], 1.194, .0005)
    # Modelo vectorial completo: una coordenada por fuente aleatoria compartida.
    # El producto escalar conserva todas las covarianzas de las fuentes comunes.
    curves = grouped(data[4], lambda q: (q['Perfil'], q['Ventana_Tiempo_s']))
    peaks = {key: max(z, key=lambda q: float(q['P_calculada_W'])) for key, z in curves.items()}
    vectors, budgets, differences, simplified = {}, [], [], []
    for mode, dT in [('stable_CI', 0.), ('rated_CI_difference', 165.)]:
        for pr in ('X1', 'X3'):
            z = [q for q in data[3] if q['Perfil'] == pr]
            ts = [float(q['t_rel_s']) for q in z]
            weights = [(ts[1]-ts[0])/2, *[(ts[j+1]-ts[j-1])/2 for j in range(1, len(ts)-1)], (ts[-1]-ts[-2])/2]
            dot = lambda x: math.fsum(w*v for w, v in zip(weights, x))
            B = dot([float(q['GMPP_barrido_IV_W']) for q in z])
            ug, ur, uv, ui = [.001/math.sqrt(3), .01/math.sqrt(3), .0075/math.sqrt(3), .001/math.sqrt(3)]
            qv, qi, uR, uD = .00125/math.sqrt(12), .00025/math.sqrt(12), bR/math.sqrt(3), drift/math.sqrt(3)
            uGT, uVT, uIT, uCM = 50e-6*dT/math.sqrt(3), 40e-6*dT/math.sqrt(3), .1e-6*dT/.01/math.sqrt(3), 24*10**(-126/20)/.01/math.sqrt(3)
            bv, ib, vb = {}, 0., 0.
            for wi, row in zip(weights, z):
                key = min((k for k in peaks if k[0] == pr), key=lambda k: abs(float(peaks[k]['P_calculada_W'])-float(row['GMPP_barrido_IV_W'])))
                ii, vv = float(peaks[key]['I_barrido_A']), float(peaks[key]['V_barrido_V'])
                ib += wi*ii
                vb += wi*vv
                add(bv, ('qVref', *key), wi*ii*qv)
                add(bv, ('qIref', *key), wi*vv*qi)
            for key, value in [('gainV', B*ug), ('gainI', B*ug), ('Rstatic', -B*ur), ('offV', ib*uv), ('offI', vb*ui), ('Rtemp_ref', -B*uR), ('CMref', vb*uCM)]:
                bv[key, pr] = value
            for alg, (pk, vk, ik, idk) in CHANNELS.items():
                rid = z[0][idk]
                A, ia, va = dot([float(q[pk]) for q in z]), dot([float(q[ik]) for q in z]), dot([float(q[vk]) for q in z])
                e = 100*A/B
                av = {('gainV', pr): A*ug, ('gainI', pr): A*ug, ('Rstatic', pr): -A*ur,
                      ('offV', pr): ia*uv, ('offI', pr): va*ui, ('Rtemp_capture', rid): -A*uR,
                      ('CMcapture', rid): va*uCM, ('TgainV', rid): A*uGT, ('TgainI', rid): A*uGT,
                      ('ToffV', rid): ia*uVT, ('ToffI', rid): va*uIT}
                for j, (wi, q) in enumerate(zip(weights, z)):
                    av['qVcap', rid, j] = wi*float(q[ik])*qv
                    av['qIcap', rid, j] = wi*float(q[vk])*qi
                je = combine(av, bv, 100/B, -100*A/B**2)
                check('Cancelación Jacobiana '+mode+'/'+rid, all(abs(je[k, pr]) < 1e-12 for k in ['gainV', 'gainI', 'Rstatic']))
                je['condition_run', rid] = -e*uD
                variance = (100/B)**2*norm(av)**2+(100*A/B**2)**2*norm(bv)**2-20000*A/B**3*cov(av, bv)+(e*uD)**2
                close('Covarianza A,B '+mode+'/'+rid, variance, norm(je)**2, 1e-10)
                row = dict(profile=pr, algorithm=alg, CI_thermal_scenario=mode, E_PV_J=A, E_reference_J=B,
                           covariance_energies_J2=cov(av, bv), U_k2_diagonal_model_pp=2*norm(je), U_k2_arbitrary_correlation_bound_pp=2*l1(je))
                budgets.append(row)
                vectors[mode, pr, alg] = (je, e)
                if mode == 'stable_CI':
                    sa, sb = (ia/A, va/A), (ib/B, vb/B)
                    absolute = [.001, .001, .01, bR, .0075*sa[0], .001*sa[1], .00125/2*sa[0], .00025/2*sa[1]]
                    fixed = [off*abs(a-b) for off, a, b in zip((.0075, .001), sa, sb)]
                    differential = [off*max(a, b) for off, a, b in zip((.0025, .001), sa, sb)]
                    quant = [off*math.hypot(a, b) for off, a, b in zip((.00125/2, .00025/2), sa, sb)]
                    for rho in [-1., 0., .5, .8, .95, 1.]:
                        incomplete = math.sqrt(2*(1-rho))*math.hypot(.001, .001, .01)
                        res = 200*math.hypot(bR, drift, *fixed, *differential, *quant, incomplete)/math.sqrt(3)
                        simplified.append(dict(perfil=pr, algoritmo=alg, rho_E=rho, U_abs_pct=200*math.hypot(*absolute)/math.sqrt(3), U_res_pct=res))
            jf, ef = vectors[mode, pr, FINAL]
            jp, ep = vectors[mode, pr, PO]
            dj = combine(jf, jp)
            common = {k: v for k, v in dj.items() if k[0] != 'condition_run'}
            common['condition_common', pr] = -(ef-ep)*uD
            differences.append(dict(profile=pr, CI_thermal_scenario=mode, delta_trace_pp=ef-ep,
                                    U_k2_diagonal_noncommon_condition_pp=2*norm(dj), U_k2_arbitrary_correlation_noncommon_condition_pp=2*l1(dj),
                                    U_k2_diagonal_common_reference_pp=2*norm(common), U_k2_arbitrary_correlation_common_reference_pp=2*l1(common), covariance_eta_final_PO_pp2=cov(jf, jp)))
    for name, rows, keys in [('presupuesto_actualizado_8_trazas.csv', budgets, ['profile', 'algorithm', 'CI_thermal_scenario']),
                             ('presupuesto_actualizado_diferencias.csv', differences, ['profile', 'CI_thermal_scenario'])]:
        old = {tuple(q[k] for k in keys): q for q in read(H/name)}
        for q in rows:
            prev = old[tuple(q[k] for k in keys)]
            for key, value in q.items():
                if key not in keys:
                    close(name+' / '+str(tuple(q[k] for k in keys))+' / '+key, value, float(prev[key]), 1e-9)
    old_simple = [q for q in read(H/'descomposicion_cancelacion_vs_03pct_M5_M6.csv') if q['tipo'] == 'presupuesto_por_traza' and q['distribucion'] == 'rectangular']
    for row in simplified:
        if row['rho_E'] == -1:
            continue
        old = next(q for q in old_simple if q['perfil'] == row['perfil'] and q['algoritmo'] == row['algoritmo'] and float(q['rho_captura_referencia']) == row['rho_E'])
        for key, oldkey in [('U_abs_pct', 'U_abs_captura_k2_pct'), ('U_res_pct', 'U_res_diferencial_k2_pct')]:
            close('Descomposición F28 '+str((row['perfil'], row['algoritmo'], row['rho_E'], key)), row[key], float(old[oldkey]), 1e-9)
    complete = [q for q in simplified if q['rho_E'] == 1]
    absrange = [min(q['U_abs_pct'] for q in complete), max(q['U_abs_pct'] for q in complete)]
    resrange = [min(q['U_res_pct'] for q in complete), max(q['U_res_pct'] for q in complete)]
    # Inventario de contribuciones: límites máximos documentados; no certificados.
    contrib = []
    def source(id_, label, kind, bound, dist, divisor, standard, unit, sensitivity, cancellation, document, status='VERIFICADO en el alcance indicado'):
        contrib.append(dict(ID=id_, fuente_magnitud=label, tipo=kind, limite=bound, distribucion=dist, divisor=divisor,
                            incertidumbre_estandar_k1=standard, unidad=unit, coeficiente_sensibilidad=sensitivity,
                            cancelacion_AB=cancellation, documento_fuente=document, estado=status))
    source('B01', 'Ganancia bus INA226', 'B', .001, 'rectangular', math.sqrt(3), .001/math.sqrt(3), 'relativo', 'P; A; derivada cociente nula para ganancia común', 'Solo si estable y compartida', TI)
    source('B02', 'Ganancia shunt INA226', 'B', .001, 'rectangular', math.sqrt(3), .001/math.sqrt(3), 'relativo', 'P; A', 'Solo si estable y compartida', TI)
    source('B03', 'Offset bus máximo INA226', 'B', .0075, 'rectangular', math.sqrt(3), .0075/math.sqrt(3), 'V', 'I en P; integral I dt en A', 'Offset aditivo no cancela en general', TI)
    source('B04', 'Offset shunt máximo INA226 / R010', 'B', .001, 'rectangular', math.sqrt(3), .001/math.sqrt(3), 'A', 'V en P; integral V dt en A', 'Residuo diferencial', TI+'; R=0,01 ohm')
    source('B05', 'Cuantización bus 16 bits', 'B', .00125, 'uniforme de ancho 1 LSB', math.sqrt(12), .00125/math.sqrt(12), 'V', 'w_j I_j', 'Independiente entre conversiones: hipótesis', TI)
    source('B06', 'Cuantización shunt 16 bits / R010', 'B', .00025, 'uniforme de ancho 1 LSB', math.sqrt(12), .00025/math.sqrt(12), 'A', 'w_j V_j', 'Independiente entre conversiones: hipótesis', TI)
    source('B07', 'Tolerancia nominal R010 1%', 'B', .0001, 'rectangular', math.sqrt(3), .0001/math.sqrt(3), 'ohm', '-P/R; -A/R', 'Sí si fija; uR/R=0,577350%', 'Tabla 12, S3; tolerancia nominal, sin certificado de lote')
    source('B08', 'Deriva empírica R010', 'B sustentada en caracterización', bR*100, 'envolvente rectangular adoptada', math.sqrt(3), bR*100/math.sqrt(3), '% relativo', '-A/R relativo', 'No para cambios entre capturas', 'datos/'+NAMES[6], 'VERIFICADA envolvente 0,051%; transferencia a campaña condicional; temperatura shunt no archivada')
    source('B09', 'Deriva pre/post de bloque', 'B', drift*100, 'envolvente rectangular adoptada', math.sqrt(3), drift*100/math.sqrt(3), '% relativo', '-eta; por corrida o común como alternativas', 'No si condición diferente', 'datos/'+NAMES[7])
    source('B10', 'Sensibilidad térmica CI: ganancias', 'B', 50e-6, 'rectangular por diferencia térmica', math.sqrt(3), 50e-6/math.sqrt(3), 'relativo/K', 'A por deltaT_CI; 0 o 165 K', 'No para cambio CI no común', TI, 'VERIFICADO escenario especificado, no temperatura CI medida')
    source('B11', 'Sensibilidad térmica CI: offset bus', 'B', 40e-6, 'rectangular', math.sqrt(3), 40e-6/math.sqrt(3), 'V/K', 'integral I dt por deltaT_CI', 'No', TI)
    source('B12', 'Sensibilidad térmica CI: offset shunt', 'B', .1e-6/.01, 'rectangular', math.sqrt(3), .1e-6/.01/math.sqrt(3), 'A/K', 'integral V dt por deltaT_CI', 'No', TI)
    source('B13', 'CMRR mínimo 126 dB respecto a 12 V', 'B', 24*10**(-126/20)/.01, 'rectangular', math.sqrt(3), 24*10**(-126/20)/.01/math.sqrt(3), 'A', 'integral V dt; envolvente bus 0..36 V', 'No si común-modo cambia', TI)
    source('C01', 'Convención de referencia adoptada', 'convención separada', .30, 'expandida k=2', 2., .15, '% relativo', 'eta; Udelta depende de rho_E', 'Solo en razón directa EA/EB', 'convencion_referencia_k2.json', 'VERIFICADA convención; no sumar de nuevo ganancias físicas canceladas')
    source('F01', 'Fluke 87V: contraste auxiliar no correctivo', 'fuera del presupuesto', '4 pares; En_V bajo=%.9f'%static[0]['En_V'], 'escenario rectangular independiente', math.sqrt(3), '', '', 'No entra en GUM S3 ni corrige CSV1', 'No aplica', 'datos/'+NAMES[5]+'; '+FLUKE, '4/4 suma límites; 3/4 En en ambas; no calibración acreditada')
    source('A01', 'Repetibilidad de cinco bloques', 'A', '35 grupos n=5; 20 pares', 'Student df=4; exacta 32 signos', math.sqrt(5), 's/sqrt(5)', 'pp', 'Media o diferencia emparejada', 'Compartición de bloque se conserva', 'datos/'+NAMES[1]+'; datos/'+NAMES[2])
    source('H01', 'Cambio diferencial de offset de F28', 'hipótesis de sensibilidad', '2,5 mV y 1 mA', 'rectangular', math.sqrt(3), '0,0025/sqrt(3) V; 0,001/sqrt(3) A', 'V; A', 'mayor sensibilidad de A y B', 'No', 'validar_hipotesis_M5_M6.py; S3', 'HIPÓTESIS explícita sin medición dedicada; no sustituye offset máximo 7,5 mV')
    save(OUT[0], contrib)
    # Matriz única: fórmulas, hipótesis, cobertura real y sensibilidad a rho.
    matrix = []
    def matrixrow(id_, item, formula, hypothesis, evidence, result, limit):
        matrix.append(dict(ID=id_, covarianza_o_hipotesis=item, propagacion=formula, hipotesis=hypothesis,
                           evidencia=evidence, resultado=result, limitacion=limit, estado='CONCILIADO'))
    matrixrow('COV01', 'Cov(V,I) intramuestra', 'uP²=I²uV²+V²uI²+2VI Cov(V,I)', 'Fuentes distintas diagonales; ganancias/temperatura compartidas retienen covarianza mediante Jacobiano', TI+'; S3 ec.13', 'Sensibilidades I y V verificadas; no se fija Cov(V,I) empírica a cero', 'No hay medición dedicada de ruido cruzado; L1 cubre correlaciones PSD arbitrarias del conjunto modelado')
    matrixrow('COV02', 'Cov(Pj,Pk) temporal', 'uE²=sum_jk wj wk Cov(Pj,Pk)', 'Ganancias, offset y R fijos persisten rho=1; cuantización independiente por conversión', 'CSV3; S3 ec.14; 16 presupuestos', 'No se divide la parte sistemática por sqrt(N)', 'Independencia de cuantización es hipótesis; cota L1 no requiere esa correlación')
    matrixrow('COV03', 'Cov(A,B) energética', 'ueta²=(100/B)²uA²+(100A/B²)²uB²-20000A/B³Cov(A,B)', 'Ganancias bus/shunt y R fijas comunes se cancelan exactamente; derivas permanecen', 'CSV3/4/6/7; S3 ec.15', 'Uabs=[%.9f,%.9f]%%; Ures=[%.9f,%.9f]%%'%tuple(absrange+resrange), 'Ures F28 condicionado a estabilidad y cambio diferencial de offset; no exactitud absoluta')
    for rho in [-1., 0., .5, .8, .95, 1.]:
        rr = [q['U_res_pct'] for q in simplified if q['rho_E'] == rho]
        matrixrow('RHO'+str(rho), 'Cov(A,B): rho_E='+str(rho), '2 ug²(1-rho_E); Uconv/eta=0,003 sqrt(2(1-rho_E))', 'Barrido de sensibilidad, no correlación medida', 'CSV3/4/6/7; convencion_referencia_k2.json', 'Ures físico %.9f..%.9f %%; Uconv/eta %.9f'%(min(rr), max(rr), .003*math.sqrt(2*(1-rho))), 'El barrido físico y la convención son evaluaciones separadas, sin sumarlos')
    for q in differences:
        matrixrow('DELTA_'+q['profile']+'_'+q['CI_thermal_scenario'], 'Cov(eta_Final,eta_PO)', 'uDelta²=uf²+up²-2Cov(f,p); U_L1=2 sum|J_i ui|', 'Referencia compartida; desajuste condición por corrida como escenario principal', 'presupuesto_actualizado_diferencias.csv', 'diag=%.9f pp; L1=%.9f pp; Cov=%.12f pp²'%(q['U_k2_diagonal_noncommon_condition_pp'], q['U_k2_arbitrary_correlation_noncommon_condition_pp'], q['covariance_eta_final_PO_pp2']), 'Solo repetición 3 X1/X3; deltaT CI=165 K es sensibilidad extrema, no temperatura panel')
    matrixrow('DOMINIO', 'Transferencia a contrastes sin trazas', 'I_integral<=8,192 T; V_integral<=36 T; Udelta<=UetaA+UetaB', 'Operación positiva dentro de rango INA226; error persistente sin reducción por n', 'TI dominio 36 V / 81,92 mV / R010; duraciones CSV4', 'Envolventes de dominio, calculadas en los cinco bloques', 'Son cotas condicionales, no trazas reconstruidas ni covarianza observada; pueden borrar separación')
    save(OUT[1], matrix)
    # Estabilidad: 14 hallazgos. Presupuestos de traza donde existen;
    # para el resto, cotas de dominio explícitas sin inventar series temporales.
    durations = {pr: max(float(k[1].split(' - ')[1]) for k in curves if k[0] == pr) for pr in PROFILES}
    def domain_scale(pr, alg, dT):
        vals = []
        for rep in range(1, 6):
            q = runs[pr, rep, alg]
            B, e, T = float(q['E_GMPP_barrido_IV_J']), eta(q), durations[pr]
            # Triangle inequality on fixed shared offsets; cancellation only of
            # exactly common multiplicative gains. Reference and captured
            # energy both within sensor domain, quantization fully persistent.
            sv = 100*8.192*T/B+e*8.192*T/B
            si = 100*36*T/B+e*36*T/B
            terms = [e*bR/math.sqrt(3), e*bR/math.sqrt(3), e*drift/math.sqrt(3),
                     sv*.0075/math.sqrt(3), si*.001/math.sqrt(3),
                     sv*.00125/math.sqrt(12), si*.00025/math.sqrt(12),
                     si*24*10**(-126/20)/.01/math.sqrt(3),
                     e*50e-6*dT/math.sqrt(3), e*50e-6*dT/math.sqrt(3),
                     100*8.192*T/B*40e-6*dT/math.sqrt(3), 100*36*T/B*.1e-6/.01*dT/math.sqrt(3)]
            vals.append(2*math.fsum(abs(x) for x in terms))
        return max(vals)
    stability = []
    for q in contrasts:
        pr, a, b = q['perfil'], q['algoritmo_A'], q['algoritmo_B']
        if a != 'Meng V/I+' and pr not in ('X1', 'X3', 'X5'):
            continue
        traced = ('stable_CI', pr, a) in vectors and ('stable_CI', pr, b) in vectors
        if traced:
            stable_vec = combine(vectors['stable_CI', pr, a][0], vectors['stable_CI', pr, b][0])
            hot_vec = combine(vectors['rated_CI_difference', pr, a][0], vectors['rated_CI_difference', pr, b][0])
            diag, arb, hot = 2*norm(stable_vec), 2*l1(stable_vec), 2*l1(hot_vec)
            coverage = 'Presupuesto de ambas trazas en repetición 3; transferencia a media de cinco bloques condicionada a sensibilidad comparable'
        else:
            arb = domain_scale(pr, a, 0)+domain_scale(pr, b, 0)
            diag = arb  # upper bound valid also for any diagonal model
            hot = domain_scale(pr, a, 165)+domain_scale(pr, b, 165)
            coverage = 'Cota condicional de dominio 0..36 V y 0..8,192 A; no existe par de trazas completo, no estima covarianza observada'
        m, ci = q['delta_media_pp'], q['IC95_semiancho_pp']
        stress = abs(m)*.015/(1-.015)
        ref_antagonistic = .006*mean(eta(runs[pr, k, a])+eta(runs[pr, k, b]) for k in range(1, 6))
        # A common positive denominator scale cannot invert a sign or Student
        # class; its displacement is sensitivity, not extra independent noise.
        scales = [('i_CI_y_diagonal', ci+diag, diag), ('ii_sin_correlacion_residual', ci+arb, arb),
                  ('iii_rango_termico_CI', ci+hot, hot), ('iv_referencia_extrema', (ci+ref_antagonistic)/(1-.015), ref_antagonistic),
                  ('v_combinacion', ci+arb, arb)]
        for scenario, threshold, uB in scales:
            low, high = m-threshold, m+threshold
            if scenario == 'iv_referencia_extrema':
                low = min((q['IC95_inf_pp']-ref_antagonistic)/(1+s) for s in (-.015, .015))
                high = max((q['IC95_sup_pp']+ref_antagonistic)/(1+s) for s in (-.015, .015))
            row = dict(perfil=pr, contraste=q['contraste'], escenario=scenario, delta_media_pp=m,
                       IC95_semiancho_pp=ci, escala_TipoB_o_desplazamiento_pp=uB,
                       extremo_inf_pp=low, extremo_sup_pp=high,
                       razon_senal_escala=abs(m)/threshold if threshold else None,
                       signo_separado_de_cero=side(low, high),
                       dictamen='SEPARACION CONSERVADA' if side(low, high) else 'NO CONCLUYENTE EN ESTE ESCENARIO',
                       cobertura=coverage, bloques_superan_escala=sum(abs(x) > uB and x*m > 0 for x in q['diferencias_por_bloque_pp']),
                       umbral_RSS_pp=math.hypot(ci, arb) if scenario == 'v_combinacion' else '',
                       signo_separado_RSS=side(m-math.hypot(ci, arb), m+math.hypot(ci, arb)) if scenario == 'v_combinacion' else '',
                       rho_E_referencia=-1 if scenario == 'iv_referencia_extrema' else '',
                       escala_referencia_antagonista_rel=.006 if scenario == 'iv_referencia_extrema' else '',
                       desplazamiento_estres_comun_pp=stress if scenario == 'iv_referencia_extrema' else '',
                       estres_rel=.015 if scenario == 'iv_referencia_extrema' else '')
            stability.append(row)
        if pr in ('X1', 'X3') and b == PO:
            check(pr+' Final/PO 5/5 bloques superan cota L1', all(x > arb for x in q['diferencias_por_bloque_pp']), dict(cota=arb, minimo=min(q['diferencias_por_bloque_pp'])))
    check('14 hallazgos x 5 escenarios explícitos', len(stability) == 70)
    for pr in ('X1', 'X3'):
        check(pr+' Final/PO conserva separación en cinco escenarios', all(q['signo_separado_de_cero'] == 1 for q in stability if q['perfil'] == pr and q['contraste'] == 'Final / P&O'))
    save(OUT[2], stability)
    after = protected()
    modified = [k for k in before if before[k] != after.get(k)]
    check('Cero originales y resultados previos modificados', not modified and before.keys() == after.keys(), modified)
    check('100% de 35 medias, DE e IC conciliados', len(stats) == 35)
    for p in [inputs[1], inputs[2], inputs[7], H/'integrar_registros_cierre.py', H/'presupuesto_conservador.py', H/'auditoria_integral.py', H/'validar_hipotesis_M5_M6.py', H/'convencion_referencia_k2.json', H/'validacion_hipotesis_M5_M6.json', H/'presupuesto_actualizado_8_trazas.csv', H/'presupuesto_actualizado_diferencias.csv', H/'contrastes_pareados_5_bloques.csv']:
        hashes[p.relative_to(R).as_posix()] = digest(p)
    summary = dict(grupos=35, corridas=175, contrastes=20, contrastes_t95_separados=17,
                   error_max_estadisticas_pp=max(q[k] for q in stats for k in ['error_media_eta_pct', 'error_DE_eta_pp', 'error_IC95_semiancho_pp']),
                   error_max_escala_referencia_pp=max(q['error_escala_referencia_pp'] for q in stats),
                   p_Shapiro_min=min(q['Shapiro_p'] for q in contrasts), p_exacto_bilateral_min=min(q['p_inversion_bilateral'] for q in contrasts),
                   U_abs_k2_pct=absrange, U_res_k2_pct=resrange, margen_convencion=.30/max(resrange),
                   deriva_max_6s_pct=max6, deriva_max_60s_pct=max60, envolvente_termica_pct=100*bR, margen_termico_6s=100*bR/max6,
                   Fluke_dentro_suma_limites=4, Fluke_En_en_ambas=3, Fluke_En_V_5V=static[0]['En_V'],
                   contribuciones=len(contrib), filas_covarianzas=len(matrix), filas_estabilidad=len(stability),
                   escenarios={s: dict(total=sum(q['escenario'] == s for q in stability), separados=sum(q['escenario'] == s and bool(q['signo_separado_de_cero']) for q in stability)) for s, _, _ in scales},
                   modificaciones_originales=len(modified))
    limitations = [
        'Cinco bloques: resolución bilateral exacta 2/32=0,0625; Shapiro tiene baja potencia y no demuestra normalidad.',
        'En,V=1,194 a 5,01 V se conserva; 4/4 en suma de límites y 3/4 en En para ambas magnitudes. Fluke no correctivo ni acreditado.',
        'Ocho trazas de repetición 3 en X1/X3; los otros 167 registros son resumidos. No se reconstruyen corrientes o tensiones ausentes.',
        'Temperatura de panel no es temperatura del CI o del shunt. 165 K es escenario extremo del intervalo especificado, no variación medida.',
        'La transferencia de la envolvente térmica y la estabilidad de ganancias/offset son hipótesis; F28 no identifica empíricamente todas las covarianzas.',
        'Las cotas de dominio en pares sin trazas son condicionales al rango INA226, no nuevos presupuestos medidos. Los contrastes débiles pueden quedar no concluyentes.',
        'IC de bloques y escalas Tipo B se combinan como pruebas de sensibilidad, no como nuevos IC95 calibrados. No se aplica corrección por multiplicidad.',
        'Presupuesto físico y convención 0,30% son evaluaciones separadas; el estrés común positivo conserva signos algebraicamente, no valida sesgos distintos por corrida.'
    ]
    tex = [r'\begin{table}[H]\centering\small',
           r'\caption{Auditoría consolidada M5/A8.4. Escalas físicas de repetición 3, sin añadir nuevamente la convención de referencia.}\label{tab:s3_auditoria_M5}',
           r'\begin{tabular}{lrr}\toprule Evaluación & X1 & X3\\\midrule']
    for key, label in [('U_k2_diagonal_noncommon_condition_pp', r'$2u$ diagonal, CI estable (pp)'), ('U_k2_arbitrary_correlation_noncommon_condition_pp', r'Cota sin correlación residual (pp)')]:
        values = [next(q[key] for q in differences if q['profile'] == pr and q['CI_thermal_scenario'] == 'stable_CI') for pr in ('X1', 'X3')]
        tex.append(label+' & '+' & '.join(f'{x:.3f}'.replace('.', ',') for x in values)+r'\\')
    values = [next(q['U_k2_arbitrary_correlation_noncommon_condition_pp'] for q in differences if q['profile'] == pr and q['CI_thermal_scenario'] == 'rated_CI_difference') for pr in ('X1', 'X3')]
    tex.append(r'Cota CI con $\Delta T=165$ K (pp) & '+' & '.join(f'{x:.3f}'.replace('.', ',') for x in values)+r'\\')
    tex += [r'Final/P\&O: bloques sobre cota estable & 5/5 & 5/5\\', r'\bottomrule\end{tabular}\end{table}']
    (H/OUT[5]).write_text('\n'.join(tex)+'\n', encoding='utf-8', newline='\n')
    report = dict(alcance='M5 y A8.4: reejecución de evidencias existentes con salvedades explícitas; sin nuevos experimentos',
                  resultado='CONCILIADO' if all(q['cumple'] for q in CHECKS) else 'DISCREPANCIAS',
                  pruebas_totales=len(CHECKS), pruebas_aprobadas=sum(q['cumple'] for q in CHECKS),
                  resumen=summary, estadisticas_35_grupos=stats, contrastes_20=contrasts,
                  contraste_estatico=static, termica=thermal, presupuestos_16=budgets,
                  diferencias_traza=differences, sensibilidad_correlacion_fisica=simplified,
                  limites=limitations, comprobaciones=CHECKS, versiones=dict(Python=sys.version.split()[0], SciPy=scipy.__version__),
                  sha256_entradas=hashes, sha256_script=digest(Path(__file__)),
                  integridad=dict(archivos_protegidos=len(before), sha256_antes=before, sha256_despues=after, alterados=modified),
                  sha256_tablas={name: digest(H/name) for name in [*OUT[:3], OUT[5]]})
    (H/OUT[3]).write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8', newline='\n')
    md = ['# Verificación reproducible M5 / A8.4', '',
          'Resultado: **'+report['resultado']+'**. Se reejecutan los cálculos, sin cambiar registros históricos. Código 0 significa conciliación; no convierte una diferencia débil en evidencia concluyente.', '',
          f"- {report['pruebas_aprobadas']}/{report['pruebas_totales']} comprobaciones; 35 grupos, 175 corridas, 20 contrastes.",
          f"- Error máximo de estadísticas: {summary['error_max_estadisticas_pp']:.12g} pp; escala de referencia: {summary['error_max_escala_referencia_pp']:.12g} pp.",
          f"- Shapiro p mínimo {summary['p_Shapiro_min']:.9f}; 17 IC de Student excluyen cero y sus 5/5 diferencias tienen el mismo signo. Inversión bilateral exacta: p=0,0625.",
          f"- Uabs(k=2): {absrange[0]:.6f}–{absrange[1]:.6f}%; Ures condicional: {resrange[0]:.6f}–{resrange[1]:.6f}%. Convención separada 0,30%: margen {summary['margen_convencion']:.3f}.",
          f"- Envolvente R010: {100*bR:.3f}%; deriva 6 s {max6:.8f}%, 60 s {max60:.8f}%; margen 6 s {summary['margen_termico_6s']:.3f}.",
          f"- Fluke: 4/4 dentro de suma de límites, 3/4 con En≤1 en ambas magnitudes; En,V(5,01 V)={static[0]['En_V']:.9f}. Sin uso correctivo ni calibración acreditada.", '',
          '## Contribuciones y covarianzas', '',
          'La tabla individual incluye ganancias, offsets máximos (bus 7,5 mV), cuantización, tolerancia R010, deriva empírica, deriva de bloque, sensibilidad térmica del CI, CMRR, convención separada, contraste auxiliar y repetibilidad. La hipótesis diferencial de 2,5 mV de F28 se identifica como sensibilidad, nunca como máximo del fabricante.', '',
          'Las covarianzas se reconstruyen mediante un vector por fuente: fuentes comunes comparten coordenada; el producto escalar conserva Cov(A,B). Los coeficientes de ganancias y resistencia fija se cancelan en el cociente. Los sistemáticos no disminuyen como 1/sqrt(N). La norma L1 ofrece una cota para cualquier matriz de correlaciones semidefinida positiva del conjunto de fuentes modelado.', '',
          '## Estabilidad de las conclusiones', '',
          '| Escenario | Separación conservada / 14 |', '|---|---:|']
    for name, counts in summary['escenarios'].items():
        md.append(f"| {name} | {counts['separados']}/{counts['total']} |")
    md += ['', 'Final/P&O en X1 y X3 conserva separación en los cinco escenarios, incluidos el intervalo térmico extremo del CI y la suma aritmética IC+cota Tipo B. Para cada contraste se indican signo, razón señal/escala, bloques sobre cota, suma cuadrática y aditiva. La conclusión conjunta respeta los costes y las diferencias no concluyentes.', '',
           'Las escalas de trazas solo existen para pares con ambos canales en X1/X3, repetición 3. Su transferencia a la media de cinco bloques se declara condicional. Para los demás pares se evalúa una cota de dominio (0–36 V, 0–8,192 A, T observado), sin reconstruir señales ni afirmar covarianzas medidas. Estas cotas deliberadamente amplias pueden eliminar separación.', '',
           'En el escenario iv se toma primero la escala relativa extrema 0,006 de rho_E=-1 en cada eficiencia y una combinación adversa entre controladores (0,006[eta_A+eta_B]), sin reducirla por cinco bloques. Después se aplica el estrés común ±1,5% a ambos extremos. El estrés común solo conserva signos e IC por álgebra; la combinación adversa puede eliminar separación. Ninguna de estas escalas se suma al presupuesto físico como fuente independiente.', '',
           '## Limitaciones conservadas', '', *['- '+x for x in limitations], '',
           '## Reproducir y comprobar', '', 'Desde la raíz del repositorio:', '',
           '```text', 'python validacion_experimental/observacion_5/verificar_cumplimiento_M5.py', '```', '',
           'Requiere SciPy. Solo escribe las seis salidas de esta auditoría. El JSON registra cada criterio, todas las estadísticas y los SHA-256 antes/después de originales, MAT, firmware y tablas preexistentes. No exige archivos de Descargas ni rutas externas.', '',
           '## SHA-256', '', '| Archivo | SHA-256 |', '|---|---|',
           f"| verificar_cumplimiento_M5.py | {report['sha256_script']} |"]
    md += [f'| {name} | {digest(H/name)} |' for name in [*OUT[:3], OUT[5], OUT[3]]]
    md += ['', 'El informe Markdown no incluye su propia huella; se registra en los índices del repositorio. El JSON no se incluye a sí mismo ni a documentos que se recompilan después, para evitar referencias circulares.']
    (H/OUT[4]).write_text('\n'.join(md)+'\n', encoding='utf-8', newline='\n')
    print(json.dumps(dict(resultado=report['resultado'], pruebas=report['pruebas_totales'], aprobadas=report['pruebas_aprobadas'], resumen=summary,
                          fallos=[q for q in CHECKS if not q['cumple']]), ensure_ascii=False, indent=2))
    return 0 if all(q['cumple'] for q in CHECKS) else 1


if __name__ == '__main__':
    raise SystemExit(main())
