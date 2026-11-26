"""Independent numerical and cross-document audit; original observations are read only.

Student critical values use an incomplete-beta continued fraction here, separately
from the adaptive-Simpson implementation used by the campaign analysis.
No simulation or new statistical design is introduced.
"""
from pathlib import Path
from collections import defaultdict
import csv
import hashlib
import importlib.util
import json
import math
import statistics as st
import sys

H = Path(__file__).resolve().parent
R = H.parents[1]
C = R/'validacion_experimental/campana_175_revision'
D = C/'datos'
sys.path.insert(0,str(C))


def read(p):
    with p.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def beta_cf(a, b, x):
    tiny = 1e-300
    qab, qap, qam = a+b, a+1, a-1
    c, d = 1., 1.-qab*x/qap
    if abs(d) < tiny:
        d = tiny
    d = 1/d
    h = d
    for m in range(1, 501):
        m2 = 2*m
        aa = m*(b-m)*x/((qam+m2)*(a+m2))
        d = 1+aa*d
        c = 1+aa/c
        if abs(d) < tiny:
            d = tiny
        if abs(c) < tiny:
            c = tiny
        d = 1/d
        h *= d*c
        aa = -(a+m)*(qab+m)*x/((a+m2)*(qap+m2))
        d = 1+aa*d
        c = 1+aa/c
        if abs(d) < tiny:
            d = tiny
        if abs(c) < tiny:
            c = tiny
        d = 1/d
        delta = d*c
        h *= delta
        if abs(delta-1) < 3e-14:
            return h
    raise AssertionError('Incomplete beta did not converge')


def beta_reg(a, b, x):
    if x <= 0:
        return 0.
    if x >= 1:
        return 1.
    v = math.exp(math.lgamma(a+b)-math.lgamma(a)-math.lgamma(b)+a*math.log(x)+b*math.log1p(-x))
    if x < (a+1)/(a+b+2):
        return v*beta_cf(a, b, x)/a
    return 1-v*beta_cf(b, a, 1-x)/b


def t_tail(t, df):
    return .5*beta_reg(df/2, .5, df/(df+t*t))


def t_critical(df):
    lo, hi = 0., 128.
    for _ in range(70):
        m = (lo+hi)/2
        if t_tail(m, df) > .025:
            lo = m
        else:
            hi = m
    return (lo+hi)/2


def trap(t, v):
    return math.fsum((b-a)*(x+y)/2 for a, b, x, y in zip(t, t[1:], v, v[1:]))


def main():
    manifest = json.loads((H/'integridad_revision_integral.json').read_text(encoding='utf-8'))
    original = json.loads((H/'verificacion.json').read_text(encoding='utf-8'))
    for name, digest in original['source_hashes'].items():
        assert sha(D/name) == digest
    all_six = {p: sha(p) for p in list(D.glob('*.csv'))+[H/'5_Registros_Contrastacion_Fluke87V_vs_INA226.csv',H/'6_Calculo_Propagacion_Incertidumbre_GUM_X1_X3.csv']}
    assert len(all_six) == 6
    from verificar_fuentes import verificar_copias_distribuidas
    verificar_copias_distribuidas(R,list(all_six))
    runs = read(D/'1_Campana_175_Corridas.csv')
    given = read(D/'2_Tabla_Estadistica.csv')
    tr = read(D/'3_Trazas_X1_X3_5002_Muestras.csv')
    iv = read(D/'4_Curvas_IV_1500_Puntos.csv')
    assert [len(x) for x in (runs, given, tr, iv)] == [175, 35, 5002, 1500]
    assert len({q['ensayo_id'] for q in runs}) == 175
    groups = defaultdict(list)
    max_individual_ratio_rounding = 0.
    for q in runs:
        assert float(q['E_GMPP_barrido_IV_J']) > 0 and float(q['E_PV_capturada_J']) >= 0
        A, B, eta = float(q['E_PV_capturada_J']), float(q['E_GMPP_barrido_IV_J']), float(q['eta_E_pct'])
        ratio = 100*A/B
        # Both energies and eta were exported to six decimals. Propagate
        # those numeric rounding intervals, not only the rounding of eta.
        lo = 100*(A-5e-7)/(B+5e-7)-5e-7
        hi = 100*(A+5e-7)/(B-5e-7)+5e-7
        assert lo <= eta <= hi
        max_individual_ratio_rounding = max(max_individual_ratio_rounding, abs(ratio-eta))
        groups[q['perfil'], q['algoritmo']].append(q)
    assert len(groups) == 35
    assert len({k[0] for k in groups}) == 5 and len({k[1] for k in groups}) == 7
    for df, expected in [(1, 12.706204736432095), (4, 2.7764451051977987), (8, 2.306004135204166)]:
        assert abs(t_critical(df)-expected) < 2e-9
    for x in (0., 1., 3., 20.):
        assert abs(t_tail(x, 1)-(.5-math.atan(x)/math.pi)) < 3e-14
    crit = t_critical(4)
    plot = json.loads((C/'datos_figuras.json').read_text(encoding='utf-8'))
    derived = read(H/'tabla_A_35_grupos.csv')
    max_stats, max_plot, max_u = 0., 0., 0.
    computed = {}
    for (profile, alg), cells in groups.items():
        assert sorted(int(q['repeticion_independiente']) for q in cells) == [1, 2, 3, 4, 5]
        a = [float(q['E_PV_capturada_J']) for q in cells]
        b = [float(q['E_GMPP_barrido_IV_J']) for q in cells]
        v = [100*x/y for x, y in zip(a, b)]
        mean, sd = st.mean(v), st.stdev(v)
        ci = crit*sd/math.sqrt(5)
        g = next(q for q in given if (q['Perfil'], q['Algoritmo']) == (profile, alg))
        pp = next(q for q in plot['stats'] if (q['profile'], q['algorithm']) == (profile, alg))
        dd = next(q for q in derived if (q['profile'], q['algorithm']) == (profile, alg))
        assert int(g['N_repeticiones']) == 5 and pp['n'] == 5
        errs = [abs(float(g[k])-x) for k, x in [('eta_E_Media_pct', mean), ('eta_E_SD_pct', sd), ('eta_E_IC95_pp', ci), ('E_PV_Media_J', st.mean(a)), ('E_PV_SD_J', st.stdev(a))]]
        assert max(errs) < 3e-6
        max_stats = max(max_stats, *errs)
        perr = max(abs(pp[k]-x) for k, x in [('mean_eta', mean), ('sd_eta', sd), ('ci95_halfwidth', ci), ('mean_energy', st.mean(a)), ('sd_energy', st.stdev(a))])
        assert perr < 2e-11
        max_plot = max(max_plot, perr)
        assert abs(float(dd['mean_eta_pct'])-mean) < 2e-11 and abs(float(dd['CI95_half_pp'])-ci) < 2e-11
        assert set(pp['ids'].split(';')) == {q['ensayo_id'] for q in cells}
        max_u = max(max_u, abs(float(g['u_instrumental_k2_pp'])-.003*math.sqrt(2)*float(g['eta_E_Media_pct'])))
        computed[profile, alg] = dict(mean=mean, sd=sd, ci=ci, values=v)
    assert max_u < 5.01e-7
    contrasts = read(H/'contrastes_y_correlacion.csv')
    pairs = {'Meng+ / original': ('Meng V/I+', 'Meng V/I original'),
             'Final / P\\&O': ('Combinación+ final', 'P&O ajustado (h=0.004)'),
             'Final / sondeo previo': ('Combinación+ final', 'Sondeo previo'),
             'Final / sin sondeo': ('Combinación+ final', 'Combinación+ sin sondeo')}
    max_welch, p_checks = 0., []
    spec = importlib.util.spec_from_file_location('original_welch', C/'comparar_ablacion_campana.py')
    legacy = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(legacy)
    for q in contrasts:
        profile = q['profile']
        first, second = pairs[q['comparison']]
        x, y = computed[profile, first], computed[profile, second]
        a, b = x['sd']**2/5, y['sd']**2/5
        se = math.sqrt(a+b)
        df = (a+b)**2/(a*a/4+b*b/4)
        delta = x['mean']-y['mean']
        half = t_critical(df)*se
        err = max(abs(delta-float(q['delta_pp'])), abs(delta-half-float(q['CI95_low_pp'])), abs(delta+half-float(q['CI95_high_pp'])))
        max_welch = max(max_welch, err)
        assert err < 2e-9
        p_new = 2*t_tail(abs(delta/se), df)
        p_old = legacy.welch(x['values'], y['values'])['p_two_sided']
        p_checks.append(dict(profile=profile, contrast=q['comparison'], beta_tail_p=p_new, legacy_p=p_old, absolute_difference=abs(p_new-p_old)))
    # Every plotted point is an original sample. No reconstruction or interpolation.
    trace_fields = [('P_PO_004_W', 'V_PO_004_V', 'I_PO_A', 'ID_PO_CSV1'),
                    ('P_MengVI_Plus_W', 'V_MengVI_Plus_V', 'I_MengPlus_A', 'ID_MengPlus_CSV1'),
                    ('P_Comb_Plus_W', 'V_Comb_Plus_V', 'I_Comb_A', 'ID_Comb_CSV1'),
                    ('P_Comb_Plus_SinSondeo_W', 'V_Comb_Plus_SinSondeo_V', 'I_SinSondeo_A', 'ID_SinSondeo_CSV1')]
    idmap = {q['ensayo_id']: q for q in runs}
    max_vi, max_trace_energy = 0., 0.
    for z in plot['traces']:
        rows = [q for q in tr if q['Perfil'] == z['profile']]
        times = [float(q['t_rel_s']) for q in rows]
        assert z['t'] == times
        assert all(abs(b-a-.002) < 1e-12 for a, b in zip(times, times[1:]))
        assert z['reference'] == [float(q['GMPP_barrido_IV_W']) for q in rows]
        for i, (pk, vk, ik, idk) in enumerate(trace_fields):
            raw_p = [float(q[pk]) for q in rows]
            for field, key in [('P', pk), ('V', vk), ('I', ik)]:
                assert [v[i] for v in z[field]] == [float(q[key]) for q in rows]
            rid = set(q[idk] for q in rows)
            assert len(rid) == 1
            entry = idmap[next(iter(rid))]
            ea, eb = trap(times, raw_p), trap(times, z['reference'])
            max_trace_energy = max(max_trace_energy, abs(ea-float(entry['E_PV_capturada_J'])), abs(eb-float(entry['E_GMPP_barrido_IV_J'])))
            assert max_trace_energy < 2e-6
            max_vi = max(max_vi, max(abs(float(q[pk])-float(q[vk])*float(q[ik])) for q in rows))
    curves = defaultdict(list)
    for q in iv:
        curves[q['Perfil'], q['Ventana_Tiempo_s']].append(q)
    assert len(curves) == 15 and all(len(v) == 100 for v in curves.values())
    max_iv_formula, max_iv_vi = 0., 0.
    for z in plot['curves']:
        rows = curves[z['profile'], z['window']]
        for key, column in [('V', 'V_barrido_V'), ('I', 'I_barrido_A'), ('P', 'P_calculada_W')]:
            assert z[key] == [float(q[column]) for q in rows]
        k = max(range(100), key=lambda j: z['P'][j])
        assert z['gmpp_index'] == k+1  # MATLAB uses 1-based indices.
        for q in rows:
            v, i, p = [float(q[k]) for k in ('V_barrido_V', 'I_barrido_A', 'P_calculada_W')]
            max_iv_vi = max(max_iv_vi, abs(p-v*i))
            pred = math.sqrt((.003*p)**2+(.00125*i)**2+(.00025*v)**2)
            max_iv_formula = max(max_iv_formula, abs(pred-float(q['Incertidumbre_Combinada_W'])))
    assert max_iv_vi < 2e-6 and max_iv_formula < 5.01e-7
    assert max(abs(float(q['u_GMPP_W'])-.003*float(q['GMPP_barrido_IV_W'])) for q in tr) < 1e-12
    prop = json.loads((H/'propagacion_gum_verificacion.json').read_text(encoding='utf-8'))
    assert prop['matched_rows'] == 8 and prop['temperature']['used_as_sensor_or_shunt_temperature'] is False
    assert prop['verified_parameters']['bus_offset_max_V'] == .0075
    assert max(prop['max_six_decimal_residuals'].values()) < 5.1e-7
    qrows = read(H/'propagacion_gum_trazas_recalculada.csv')
    for q in qrows:
        cV, cI = float(q['c_Voff_pp_per_V']), float(q['c_Ioff_pp_per_A'])
        expected = 2*math.hypot(cV*.0075/math.sqrt(3), cI*.001/math.sqrt(3))
        assert abs(expected-float(q['U2_common_offsets_diag_pp'])) < 1e-12
        assert float(q['U2_partial_shared_any_correlation_upper_pp']) >= float(q['U2_partial_shared_independent_blocks_pp'])
    # Core dimensions and covariance/cancellation identities, independently evaluated.
    A, B, da, db, u = 80., 90., 12., 14., .01
    jac = 100*da/B-100*A*db/B**2
    matrix = (100/B)**2*(da*u)**2+(100*A/B**2)**2*(db*u)**2-20000*A/B**3*(da*db*u*u)
    assert math.isclose(matrix, (jac*u)**2, rel_tol=1e-9)
    assert abs(100*(1.01*A)/(1.01*B)-100*A/B) < 1e-12
    for p, digest in all_six.items():
        assert sha(p) == digest
    result = dict(date='2026-11-15', result='Verified calculations and figure source values; physical uncertainty remains conditional',
                  count_runs=175, count_groups=35, repetitions_per_group=5,
                  trace_rows=5002, measured_IV_points=1500, IV_curves=15,
                  independent_t_df4=crit, max_source_statistics_rounding_difference=max_stats,
                  max_individual_efficiency_rounding_residual_pp=max_individual_ratio_rounding,
                  max_plot_statistics_difference=max_plot, max_Welch_CI_difference=max_welch,
                  max_reported_reference_expansion_formula_residual_pp=max_u,
                  max_trace_power_identity_residual_W=max_vi,
                  max_trace_energy_rounding_residual_J=max_trace_energy,
                  max_IV_power_identity_residual_W=max_iv_vi,
                  max_IV_uncertainty_formula_residual_W=max_iv_formula,
                  maximum_legacy_p_absolute_difference=max(q['absolute_difference'] for q in p_checks),
                  legacy_p_values_within_0_1=all(0 <= q['legacy_p'] <= 1 for q in p_checks),
                  p_value_crosscheck=p_checks, source_hashes={p.relative_to(R).as_posix():v for p,v in all_six.items()},
                  checks=['All 175 efficiency ratios and 35 Student intervals', 'Independent incomplete-beta Student/Welch calculation',
                          'All plotted means and CI bars versus five original runs', 'All plotted temporal/IV points versus original rows',
                          'Trace/run IDs and integrated energies', 'Three preserved uncertainty formulas',
                          'Nominal-specification offsets and covariance identities', 'No change to six original CSV files'],
                  scope='SD, CI95, adopted expanded reference component and physical Type B subsets remain distinct',
                  no_new_simulations=True, no_new_experiments=True,
                  limitations=['Physical independence is declared, not established by identifiers',
                               'Welch contrasts exploratory without multiplicity correction',
                               'Type B scenarios do not certify total hardware uncertainty',
                               'Two profiles have traces; uncertainty from one trace is not assigned to five repetitions'])
    (H/'auditoria_integral_resultados.json').write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    text = ('AUDITORÍA DE ESTADÍSTICA E INCERTIDUMBRE EXPERIMENTAL\n15 de noviembre de 2026\n\n'
            'Se verificaron 175 cocientes de energía, 35 grupos de cinco repeticiones,\n'
            'sus medias, SD e IC95, y los 20 contrastes exploratorios de Welch.\n'
            'Una implementación independiente de la beta incompleta comprueba los\n'
            'cuantiles de Student y los intervalos del análisis anterior.\n\n'
            f'Desacuerdo máximo con la tabla recibida: {max_stats:.9g} (redondeo).\n'
            f'Desacuerdo máximo en los IC de Welch: {max_welch:.9g} pp.\n'
            f'Diferencia máxima de datos estadísticos de las figuras: {max_plot:.9g}.\n\n'
            'Se contrastaron las 5002 muestras y los 1500 puntos I-V con cada curva\n'
            'y referencia representada. Se comprobaron IDs, integrales, máximos y\n'
            'las tres fórmulas numéricas de incertidumbre. Los seis CSV no cambiaron.\n\n'
            'El presupuesto nominal usa el máximo de offset de bus correcto (7,5 mV).\n'
            'Se conservan separados SD, IC95 y referencia expandida adoptada.\n'
            'Los escenarios de covarianza son explícitos. Las contribuciones parciales\n'
            'no se presentan como incertidumbre física total ni se garantiza que\n'
            'todos los sesgos se cancelen por utilizar la misma instrumentación.\n\n'
            'ALCANCE: los cálculos y su correspondencia con los archivos quedan\n'
            'verificados. La cobertura física mantiene las condiciones y limitaciones\n'
            'ya declaradas; esta auditoría no aporta calibraciones ni nuevos ensayos.\n')
    (H/'AUDITORIA_ESTADISTICA_INCERTIDUMBRE_20261115.txt').write_text(text, encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k not in ('p_value_crosscheck', 'source_hashes', 'checks', 'limitations')}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
