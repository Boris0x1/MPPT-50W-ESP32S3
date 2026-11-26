"""First-order GUM propagation from recorded traces and measured IV maxima.

This reconstruction is not the external exploratory script. No statistical
campaign rerun, new measurements, thermal inference, or original CSV edits.
All numerical expansions below cover an identified PARTIAL source set.
"""
from pathlib import Path
from collections import defaultdict
import csv
import hashlib
import json
import math

H = Path(__file__).resolve().parent
R = H.parents[1]
D = R / 'validacion_experimental/campana_175_revision/datos'
SIX = '6_Calculo_Propagacion_Incertidumbre_GUM_X1_X3.csv'
FIELDS = {
    'P&O ajustado (h=0.004)': ('P_PO_004_W', 'V_PO_004_V', 'I_PO_A', 'ID_PO_CSV1'),
    'Meng V/I+': ('P_MengVI_Plus_W', 'V_MengVI_Plus_V', 'I_MengPlus_A', 'ID_MengPlus_CSV1'),
    'Combinación+ final': ('P_Comb_Plus_W', 'V_Comb_Plus_V', 'I_Comb_A', 'ID_Comb_CSV1'),
    'Combinación+ sin sondeo': ('P_Comb_Plus_SinSondeo_W', 'V_Comb_Plus_SinSondeo_V', 'I_SinSondeo_A', 'ID_SinSondeo_CSV1'),
}
SHORT = ['P\\&O', 'Meng V/I+', 'Combinación+', 'Sin sondeo']
UV = .0075 / math.sqrt(3)  # published maximum BUS offset, not 2.5 mV
UI = 10e-6 / .01 / math.sqrt(3)
QV = .00125 / math.sqrt(12)
QI = 2.5e-6 / .01 / math.sqrt(12)


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def read(p):
    with p.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def write(name, rows):
    with (H / name).open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def dot(a, b):
    return math.fsum(x * y for x, y in zip(a, b))


def weights(t):
    assert all(b > a for a, b in zip(t, t[1:]))
    return [(t[1]-t[0])/2, *[(t[i+1]-t[i-1])/2 for i in range(1, len(t)-1)], (t[-1]-t[-2])/2]


def add(v, key, value):
    v[key] = v.get(key, 0.) + value


def quant_scales(v):
    # Coefficients already multiply the marginal standard uncertainty.
    # Independent-entry scenario versus upper bound for any PSD correlation.
    return math.sqrt(math.fsum(x*x for x in v.values())), math.fsum(abs(x) for x in v.values())


def partial_scales(c, q):
    ov, oi = c[0] * UV, c[1] * UI
    uq0, uqup = quant_scales(q)
    u0 = math.sqrt(ov*ov + oi*oi + uq0*uq0)
    upper = abs(ov) + abs(oi) + uqup
    return dict(U2_common_offsets_diag_pp=2*math.hypot(ov, oi),
                U2_quant_independent_pp=2*uq0,
                U2_quant_correlation_upper_pp=2*uqup,
                U2_partial_shared_independent_blocks_pp=2*u0,
                U2_partial_shared_any_correlation_upper_pp=2*upper)


def marginal_bound(eta, ia, va, ib, vb, A, B, delta_t):
    """First-order upper standard scale for known gain/offset/R/ADC sources.

    No common-source cancellation credited. Not a complete physical budget:
    shunt thermal effects, connections, sweep and clock are not bounded here.
    Published CI thermal derivatives use delta_t=100 only as a rated-domain
    envelope. It is not estimated from the panel temperature.
    """
    ug = (.001 + 50e-6*delta_t) / math.sqrt(3)
    uv = (.0075 + 40e-6*delta_t) / math.sqrt(3)
    ui = (10e-6 + .1e-6*delta_t) / .01 / math.sqrt(3)
    ur = .01/math.sqrt(3)
    # Gain and resistance factors act coherently throughout each integral.
    rel = 2*(2*ug+ur)
    rest = uv*(ia/A+ib/B)+ui*(va/A+vb/B)
    quant = QV*(ia/A+ib/B)+QI*(va/A+vb/B)
    return 2*eta*(rel+rest+quant)


def fmt(x):
    return f'{x:.4f}'.replace('.', ',')


def main():
    original = json.loads((H/'verificacion.json').read_text(encoding='utf-8'))['source_hashes']
    for name, digest in original.items():
        assert sha(D/name) == digest
    six = H/SIX
    source = Path('C:/Users/dbori/Downloads')/SIX
    digest6 = sha(six)
    assert sha(source) == digest6
    provided = read(six)
    assert len(provided) == 8
    runs = read(D/'1_Campana_175_Corridas.csv')
    run_map = {q['ensayo_id']: q for q in runs}
    traces = read(D/'3_Trazas_X1_X3_5002_Muestras.csv')
    curves = defaultdict(list)
    for q in read(D/'4_Curvas_IV_1500_Puntos.csv'):
        curves[q['Perfil'], q['Ventana_Tiempo_s']].append(q)
    peaks = {k: max(v, key=lambda q: float(q['P_calculada_W'])) for k, v in curves.items()}
    rows, deltas, internal = [], [], {}
    residuals = defaultdict(float)
    mappings = []
    for profile in ('X1', 'X3'):
        z = [q for q in traces if q['Perfil'] == profile]
        t = [float(q['t_rel_s']) for q in z]
        w = weights(t)
        g = [float(q['GMPP_barrido_IV_W']) for q in z]
        B = dot(w, g)
        available = [(k, v) for k, v in peaks.items() if k[0] == profile]
        selected = [min(available, key=lambda kv: abs(float(kv[1]['P_calculada_W'])-ref)) for ref in g]
        assert max(abs(float(q['P_calculada_W'])-ref) for (_, q), ref in zip(selected, g)) < 2e-6
        ig = [float(q['I_barrido_A']) for _, q in selected]
        vg = [float(q['V_barrido_V']) for _, q in selected]
        ib, vb, i2b = dot(w, ig), dot(w, vg), dot(w, [x*x for x in ig])
        ref_quant = {}
        for wi, (key, _), ii, vv in zip(w, selected, ig, vg):
            add(ref_quant, ('Vref', *key), wi*ii*QV)
            add(ref_quant, ('Iref', *key), wi*vv*QI)
        for algorithm, (pk, vk, ik, idk) in FIELDS.items():
            ids = set(q[idk] for q in z)
            assert len(ids) == 1
            run_id = ids.pop()
            assert run_map[run_id]['perfil'] == profile and run_map[run_id]['algoritmo'] == algorithm
            p, v, i = [[float(q[k]) for q in z] for k in (pk, vk, ik)]
            A = dot(w, p)
            assert abs(A-float(run_map[run_id]['E_PV_capturada_J'])) < 2e-6
            assert abs(B-float(run_map[run_id]['E_GMPP_barrido_IV_J'])) < 2e-6
            ia, va, i2a = dot(w, i), dot(w, v), dot(w, [x*x for x in i])
            eta = 100*A/B
            c = [100*ia/B-100*A*ib/B**2,
                 100*va/B-100*A*vb/B**2,
                 -100*i2a/B+100*A*i2b/B**2]
            qv = {}
            for j, (wj, ii, vv) in enumerate(zip(w, i, v)):
                qv[('Vcapture', run_id, j)] = 100*wj*ii/B*QV
                qv[('Icapture', run_id, j)] = 100*wj*vv/B*QI
            for key, value in ref_quant.items():
                add(qv, key, -100*A/B**2*value)
            # Independent check of analytical shared offset Jacobians.
            for k, da, db, eps in [(0, ia, ib, 1e-5), (1, va, vb, 1e-6)]:
                finite = (100*(A+eps*da)/(B+eps*db)-100*(A-eps*da)/(B-eps*db))/(2*eps)
                assert abs(finite-c[k]) < 1e-7
            # Matrix propagation includes Cov(A,B), not independent A/B errors.
            for k, da, db, std in [(0, ia, ib, UV), (1, va, vb, UI)]:
                expanded = (100/B*da*std)**2+(100*A/B**2*db*std)**2-2*(100/B)*(100*A/B**2)*da*db*std**2
                assert math.isclose(max(expanded, 0), (c[k]*std)**2, rel_tol=1e-8, abs_tol=1e-16)
            # A common stable multiplicative factor cancels exactly.
            assert abs(100*(1.001*A)/(1.001*B)-eta) < 1e-12
            item = dict(profile=profile, algorithm=algorithm, run_id=run_id,
                        n_trace_samples=len(z), E_PV_J=A, E_GMPP_J=B, eta_E_pct=eta,
                        int_I_dt_As=ia, int_V_dt_Vs=va, int_I2_dt_A2s=i2a,
                        int_Igmpp_dt_As=ib, int_Vgmpp_dt_Vs=vb,
                        c_Voff_pp_per_V=c[0], c_Ioff_pp_per_A=c[1],
                        c_Rpar_pp_per_Ohm_diagnostic_only=c[2],
                        u_bus_offset_max_V=UV, u_shunt_offset_A=UI,
                        **partial_scales(c, qv),
                        U2_known_sources_no_common_bound_25C_pp=marginal_bound(eta, ia, va, ib, vb, A, B, 0),
                        U2_known_sources_no_common_bound_INA_rated_pp=marginal_bound(eta, ia, va, ib, vb, A, B, 100))
            rows.append(item)
            internal[profile, algorithm] = dict(row=item, c=c, q=qv)
            old = next(q for q in provided if q['Perfil'] == profile and q['Algoritmo'] == algorithm)
            column_map = {'E_PV_J': A, 'E_GMPP_J': B, 'eta_E_pct': eta,
                          'int_I_dt_As': ia, 'int_V_dt_Vs': va, 'int_I2_dt_A2s': i2a,
                          'int_Igmpp_dt_As': ib, 'int_Vgmpp_dt_Vs': vb,
                          'c_Voff_pp_per_V': c[0], 'c_Ioff_pp_per_A': c[1], 'c_Rpar_pp_per_Ohm': c[2]}
            for col, value in column_map.items():
                res = abs(float(old[col])-value)
                residuals[col] = max(residuals[col], res)
                assert res <= 5.1e-7, (profile, algorithm, col, res)
            mappings.append(dict(profile=profile, algorithm=algorithm, run_id=run_id, samples=len(z)))
        final = internal[profile, 'Combinación+ final']
        po = internal[profile, 'P&O ajustado (h=0.004)']
        c_delta = [a-b for a, b in zip(final['c'], po['c'])]
        q_delta = {key: final['q'].get(key, 0.)-po['q'].get(key, 0.) for key in final['q'].keys() | po['q'].keys()}
        scales = partial_scales(c_delta, q_delta)
        # Covariance between the two efficiencies has to include common
        # offset AND reference-ADC entries, with separate capture ADC entries.
        cov = final['c'][0]*po['c'][0]*UV**2+final['c'][1]*po['c'][1]*UI**2
        cov += math.fsum(final['q'].get(k, 0.)*po['q'].get(k, 0.) for k in q_delta)
        uf = final['row']['U2_partial_shared_independent_blocks_pp']/2
        up = po['row']['U2_partial_shared_independent_blocks_pp']/2
        assert math.isclose(uf**2+up**2-2*cov, (scales['U2_partial_shared_independent_blocks_pp']/2)**2, rel_tol=1e-10)
        deltas.append(dict(profile=profile, contrast='Combinación+ final minus P&O adjusted',
                           delta_eta_trace_pp=final['row']['eta_E_pct']-po['row']['eta_E_pct'],
                           c_delta_Voff_pp_per_V=c_delta[0], c_delta_Ioff_pp_per_A=c_delta[1],
                           cov_eta_final_PO_partial_diag_pp2=cov,
                           **scales,
                           U2_known_sources_no_common_bound_25C_pp=final['row']['U2_known_sources_no_common_bound_25C_pp']+po['row']['U2_known_sources_no_common_bound_25C_pp'],
                           U2_known_sources_no_common_bound_INA_rated_pp=final['row']['U2_known_sources_no_common_bound_INA_rated_pp']+po['row']['U2_known_sources_no_common_bound_INA_rated_pp']))
    write('propagacion_gum_trazas_recalculada.csv', rows)
    write('propagacion_gum_diferencias.csv', deltas)
    lines = [r'\small\begin{longtable}{llrrrr}',
             r'\caption{Propagación parcial de fuentes documentadas en ocho trazas: $U_0=2u$ bajo parámetros comunes estables, bloques independientes y cuantización independiente por entrada; $U_c$ es la cota $2\sum|c_j|u_j$ del mismo subconjunto, sin fijar correlaciones. No son incertidumbres totales ni IC95.}\label{tab:s3_gum_trazas}\\',
             r'\toprule Perfil & Control & $\eta$ (\%) & $U_{off}$ (pp) & $U_0$ (pp) & $U_c$ (pp)\\\midrule\endfirsthead',
             r'\toprule Perfil & Control & $\eta$ (\%) & $U_{off}$ (pp) & $U_0$ (pp) & $U_c$ (pp)\\\midrule\endhead']
    for q in rows:
        lines.append(f"{q['profile']} & {SHORT[list(FIELDS).index(q['algorithm'])]} & {fmt(q['eta_E_pct'])} & {fmt(q['U2_common_offsets_diag_pp'])} & {fmt(q['U2_partial_shared_independent_blocks_pp'])} & {fmt(q['U2_partial_shared_any_correlation_upper_pp'])}"+r'\\')
    (H/'tabla_gum_trazas.tex').write_text('\n'.join(lines+[r'\bottomrule\end{longtable}\normalsize'])+'\n', encoding='utf-8')
    lines = [r'\small\begin{longtable}{lrrrrr}',
             r'\caption{Combinación+ menos P\&O en las dos trazas originales; todas las escalas $U$ están en pp. Las dos primeras corresponden al subconjunto compartido de la tabla anterior. $U_{nc,25}$ y $U_{nc,r}$ son cotas $2u$ de las fuentes cuantificadas sin acreditar cancelación, a 25\,$^\circ$C y con derivas del CI para $|T_{INA}-25|\le100\,{}^\circ$C. Ninguna incluye fuentes no cuantificadas ni certifica cobertura del 95\%.}\label{tab:s3_gum_delta}\\',
             r'\toprule Perfil & $\Delta\eta$ (pp) & $U_0$ & $U_c$ & $U_{nc,25}$ & $U_{nc,r}$\\\midrule']
    for q in deltas:
        lines.append(f"{q['profile']} & {fmt(q['delta_eta_trace_pp'])} & {fmt(q['U2_partial_shared_independent_blocks_pp'])} & {fmt(q['U2_partial_shared_any_correlation_upper_pp'])} & {fmt(q['U2_known_sources_no_common_bound_25C_pp'])} & {fmt(q['U2_known_sources_no_common_bound_INA_rated_pp'])}"+r'\\')
    (H/'tabla_gum_diferencias.tex').write_text('\n'.join(lines+[r'\bottomrule\end{longtable}\normalsize'])+'\n', encoding='utf-8')
    temp = [float(q['Temp_panel_C']) for q in runs]
    report = dict(status='Propagation of documented partial source sets completed; total physical budget remains partial',
                  input_6_name=SIX, input_6_sha256=digest6, input_6_source=str(source),
                  original_source_hashes=original, new_measurements=False, simulations_run=0,
                  statistics_repeated=False, source_CSVs_changed=False, matched_rows=8,
                  max_six_decimal_residuals=dict(residuals), run_mapping=mappings,
                  temperature=dict(field='Temp_panel_C', minimum_C=min(temp), maximum_C=max(temp),
                                   used_as_sensor_or_shunt_temperature=False),
                  verified_parameters=dict(bus_gain_max=.001, shunt_gain_max=.001,
                                           bus_offset_max_V=.0075, shunt_offset_max_V=10e-6,
                                           bus_LSB_V=.00125, shunt_LSB_V=2.5e-6,
                                           nominal_shunt_Ohm=.01, nominal_shunt_relative_tolerance=.01,
                                           INA_gain_max_drift_per_C=50e-6,
                                           INA_bus_offset_max_drift_V_per_C=40e-6,
                                           INA_shunt_offset_max_drift_V_per_C=.1e-6),
                  supplied_exploratory_scales=dict(
                      reported_u_Voff_V=[float(q['u_Voff_INA226_V']) for q in provided],
                      reported_u_Ioff_A=[float(q['u_Ioff_INA226_A']) for q in provided],
                      interpretation='Original exploratory scales preserved, not reused as maximum-specification shared offsets',
                      bus_2_5mV_plus_quant_RSS_compatible_V=math.hypot(.0025/math.sqrt(3), QV),
                      corrected_bus_7_5mV_plus_quant_RSS_V=math.hypot(UV, QV),
                      current_offset_plus_quant_RSS_A=math.hypot(UI, QI)),
                  exclusions=['Adopted relative standard reference 0.0015 is NOT in physical propagation',
                              'No assumed shunt TCR of 100 ppm/C', 'No hypothetical parasitic-resistance variance',
                              'Panel temperature does not establish INA226/shunt +/-5 C',
                              'Reported exploratory 0.114/0.117 pp not validated or reused'],
                  scope=['First-order propagation at recorded discrete IV maxima; all figures and campaign means unchanged',
                         'Shared-parameter scenarios explicitly assume stable common gains, shunt and offsets',
                         'Independent-entry ADC quantization is a scenario, accompanied by arbitrary-correlation bounds',
                         'No-common bounds allow arbitrary correlations and keep nominal shunt tolerance, not thermal TCR',
                         'Rated-INA envelope is a conditional sensor domain, not measured component temperature',
                         'Unquantified sources remain excluded from numerical sums, not asserted to be zero'],
                  residual_sources=['Effective shunt thermal change', 'Actual sensor thermal/supply/common-mode conditions outside the nominal subset',
                                    'Connection-dependent voltage drops', 'Sweep temporal mismatch and continuous-maximum discretization',
                                    'Clock and acquisition synchronization', 'Additional current-register quantization if applicable'],
                  checks=['Analytical offset Jacobians versus central differences',
                          'A/B covariance expansion versus shared-parameter Jacobian',
                          'Difference covariance expansion versus joint source vector',
                          'Exact common multiplicative-factor cancellation',
                          '8 supplied rows reproduced within six-decimal rounding'],
                  trace_results=rows, difference_results=deltas)
    for name, old in original.items():
        assert sha(D/name) == old
    assert sha(six) == digest6 and sha(source) == digest6
    (H/'propagacion_gum_verificacion.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(dict(matched_rows=8, max_residual=max(residuals.values()), temperatures=report['temperature'],
                          difference_results=deltas, status=report['status']), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
