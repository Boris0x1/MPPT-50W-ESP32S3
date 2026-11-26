"""Reference-only sensitivity for Major Observation 6.

Uses recorded measurements and previously verified Observation 5 outputs.
No new measurement, simulation, uncertainty budget, or campaign statistics.
Run from any directory with Python 3. Standard library only.
"""
from collections import defaultdict
from itertools import combinations
from pathlib import Path
from zipfile import ZipFile
import xml.etree.ElementTree as ET
import csv
import hashlib
import json
import math

H = Path(__file__).resolve().parent
R = H.parents[1]
import sys
sys.path.insert(0,str(R/'reproducibilidad'))
from rutas_documentos import relativo as ruta_relativa_documento
D = R / 'validacion_experimental/campana_175_revision/datos'
FIVE = R / 'validacion_experimental/observacion_5'
PROFILES = ['E1', 'U2', 'X1', 'X3', 'X5']
FINAL = 'Combinación+ final'
PO = 'P&O ajustado (h=0.004)'
NO_PROBE = 'Combinación+ sin sondeo'
PAIRS = [(FINAL, PO), (FINAL, 'Sondeo previo'),
         (FINAL, NO_PROBE), ('Meng V/I+', 'Meng V/I original')]
FIELDS = {
    PO: ('P_PO_004_W', 'ID_PO_CSV1'),
    'Meng V/I+': ('P_MengVI_Plus_W', 'ID_MengPlus_CSV1'),
    FINAL: ('P_Comb_Plus_W', 'ID_Comb_CSV1'),
    NO_PROBE: ('P_Comb_Plus_SinSondeo_W', 'ID_SinSondeo_CSV1'),
}
SHORT = {PO: r'P\&O', 'Meng V/I+': 'Meng V/I+', FINAL: 'Combinación+',
         NO_PROBE: 'Sin sondeo'}
B_REF = 0.003  # adopted expanded relative reference, k=2, not total uncertainty
B_SIM = 0.00027  # published numerical cross-check scale; not an uncertainty bound


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))


def write(name, rows):
    with (H / name).open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def fmt(value, digits=3):
    return f'{value:.{digits}f}'.replace('.', ',')


def interval(value, relative=B_REF):
    return sorted([value / (1 + relative), value / (1 - relative)])


def bounds_text(value):
    lo, hi = interval(value)
    return f'{fmt(value)} [{fmt(lo)}; {fmt(hi)}]'


def weights(times):
    return [(times[1] - times[0]) / 2,
            *[(times[j + 1] - times[j - 1]) / 2 for j in range(1, len(times) - 1)],
            (times[-1] - times[-2]) / 2]


def dot(a, b):
    return math.fsum(x * y for x, y in zip(a, b))


def protect_existing():
    """Snapshot before edits, then verify protected scientific sources."""
    target = H / 'integridad_previa.json'
    if not target.exists():
        files = [*D.glob('*.csv'), *FIVE.iterdir(), *list((R / 'secciones').glob('*.tex')),
                 R / ruta_relativa_documento('Suplemento_Campana_175.pdf'), R / ruta_relativa_documento('Suplemento_Presupuesto_Conservador.pdf'),
                 R / ruta_relativa_documento('Suplemento_Campana_175.tex'), R / ruta_relativa_documento('Suplemento_Presupuesto_Conservador.tex'),
                 R / ruta_relativa_documento('Suplemento_R9.pdf')]
        protected = {p.relative_to(R).as_posix(): sha(p) for p in files
                     if p.is_file() and p.name != 'localizadores_respuesta_5.tex'}
        baseline = {p: sha(R / ruta_relativa_documento(p)) for p in ['main.tex', 'Suplemento_Incertidumbre.tex',
                                           'Respuestas_observaciones.tex', 'compilar.ps1']}
        target.write_text(json.dumps({'protected': protected, 'baseline_sources': baseline},
                                    ensure_ascii=False, indent=2), encoding='utf-8')
    report = json.loads(target.read_text(encoding='utf-8'))
    for name, digest in report['protected'].items():
        assert sha(R / ruta_relativa_documento(name)) == digest, ('Protected file changed', name)
    return report


def main():
    protected = protect_existing()
    inputs = [*D.glob('*.csv'), FIVE / '7_Registro_Procedimiento_Barridos_GMPP_por_Bloque.csv',
              FIVE / 'tabla_A_35_grupos.csv', FIVE / 'referencias_y_sensibilidad_5_perfiles.csv',
              R / 'simulacion_unificada/metricas.csv']
    hashes = {p.relative_to(R).as_posix(): sha(p) for p in inputs}
    runs = read(D / '1_Campana_175_Corridas.csv')
    run_map = {q['ensayo_id']: q for q in runs}
    traces = read(D / '3_Trazas_X1_X3_5002_Muestras.csv')
    curves = defaultdict(list)
    for q in read(D / '4_Curvas_IV_1500_Puntos.csv'):
        curves[q['Perfil'], q['Ventana_Tiempo_s']].append(q)
    stats = {(q['profile'], q['algorithm']): q for q in read(FIVE / 'tabla_A_35_grupos.csv')}
    grid = {q['profile']: q for q in read(FIVE / 'referencias_y_sensibilidad_5_perfiles.csv')}
    blocks = read(FIVE / '7_Registro_Procedimiento_Barridos_GMPP_por_Bloque.csv')
    assert len(curves) == 15 and all(len(z) == 100 for z in curves.values())
    assert len(stats) == 35 and len(blocks) == 25

    references, peaks = [], {}
    for (profile, window), z in sorted(curves.items(), key=lambda x: (PROFILES.index(x[0][0]), x[0][1])):
        peak = max(z, key=lambda q: float(q['P_calculada_W']))
        power = float(peak['P_calculada_W'])
        voltage = [float(q['V_barrido_V']) for q in z]
        assert all(b > a for a, b in zip(voltage, voltage[1:]))
        peaks[profile, window] = power
        residual = max(abs(float(q['P_calculada_W']) -
                           float(q['V_barrido_V']) * float(q['I_barrido_A'])) for q in z)
        assert residual < 1.4e-6
        applicable = [q for q in traces if q['Perfil'] == profile and
                      abs(float(q['GMPP_barrido_IV_W']) - power) < 1e-9]
        reported = sorted(set(float(q['u_GMPP_W']) for q in applicable))
        assert not reported or (len(reported) == 1 and abs(reported[0] - B_REF * power) < 1e-12)
        references.append(dict(profile=profile, window_s=window, n_points=100,
                               GMPP_measured_max_W=power,
                               IV_uncertainty_recorded_at_peak_W=float(peak['Incertidumbre_Combinada_W']),
                               IV_total_coverage='not assigned; relative component only has revised k=2',
                               adopted_U_reference_k2_W=B_REF * power,
                               adopted_u_reference_W=B_REF * power / 2,
                               trace_u_GMPP_field_W=reported[0] if reported else '',
                               trace_reference_match=bool(applicable),
                               max_power_identity_residual_W=residual,
                               complete_curve_repetition=3))

    ref_integrals = {}
    for profile in PROFILES:
        z = [q for q in traces if q['Perfil'] == profile]
        if z:
            times = [float(q['t_rel_s']) for q in z]
            for q in z:
                time = float(q['t_rel_s'])
                valid = []
                for (p, window), power in peaks.items():
                    start, end = map(float, window.split(' - '))
                    if p == profile and start <= time and (time < end or time == times[-1] == end):
                        valid.append(power)
                assert len(valid) == 1 and abs(valid[0] - float(q['GMPP_barrido_IV_W'])) < 1e-9
            reference = dot(weights(times), [float(q['GMPP_barrido_IV_W']) for q in z])
        else:
            reference = math.fsum((float(window.split(' - ')[1]) - float(window.split(' - ')[0])) * power
                                  for (p, window), power in peaks.items() if p == profile)
        base = next(q for q in blocks if q['Perfil'] == profile and q['Bloque_Repeticion'] == '3')
        assert abs(reference - float(base['E_GMPP_Asignada_Bloque_J'])) < 2e-9
        ref_integrals[profile] = reference
    for q in blocks:
        matching = [z for z in runs if z['perfil'] == q['Perfil'] and
                    z['repeticion_independiente'] == q['Bloque_Repeticion']]
        assert len(matching) == 7
        assert all(abs(float(z['E_GMPP_barrido_IV_J']) - float(q['E_GMPP_Asignada_Bloque_J'])) < 1e-9 for z in matching)

    energy = []
    for (profile, algorithm), q in stats.items():
        eta = float(q['mean_eta_pct'])
        lo, hi = interval(eta)
        grid_b = float(grid[profile]['quadratic_relative_reference_shift_pct']) / 100
        corrected = eta / (1 + grid_b)
        step = 1e-6
        finite_difference = (eta / (1 + step) - eta / (1 - step)) / (2 * step)
        assert abs(finite_difference + eta) < 2e-8
        energy.append(dict(profile=profile, algorithm=algorithm, mean_eta_E_pct=eta,
                           lower_ref_plus_U_pct=lo, upper_ref_minus_U_pct=hi,
                           maximum_reference_only_shift_pp=max(hi - eta, eta - lo),
                           derivative_to_relative_reference_pp=-eta,
                           grid_quadratic_reference_shift_pct=100 * grid_b,
                           eta_if_quadratic_reference_pct=corrected,
                           quadratic_reference_bias_pp=corrected - eta,
                           interval_type='deterministic sensitivity at adopted expanded reference; not a CI'))
    energy_map = {(q['profile'], q['algorithm']): q for q in energy}
    contrasts = []
    for profile in PROFILES:
        for a, b in PAIRS:
            eta_a = energy_map[profile, a]['mean_eta_E_pct']
            eta_b = energy_map[profile, b]['mean_eta_E_pct']
            delta = eta_a - eta_b
            lo, hi = interval(delta)
            contrasts.append(dict(profile=profile, algorithm_A=a, algorithm_B=b,
                                  observed_difference_pp=delta, common_reference_min_pp=lo,
                                  common_reference_max_pp=hi,
                                  separate_reference_min_pp=eta_a / (1 + B_REF) - eta_b / (1 - B_REF),
                                  separate_reference_max_pp=eta_a / (1 - B_REF) - eta_b / (1 + B_REF),
                                  covariance_case='common reference is documented; separate bounds are sensitivity only'))

    instantaneous, differences = [], []
    for profile in ['X1', 'X3']:
        z = [q for q in traces if q['Perfil'] == profile]
        t = [float(q['t_rel_s']) for q in z]
        gmpp = [float(q['GMPP_barrido_IV_W']) for q in z]
        final_mask = [i for i, time in enumerate(t) if t[-1] - .18 - 1e-12 <= time <= t[-1] - .01 + 1e-12]
        values, final_values = {}, {}
        for algorithm, (pk, idk) in FIELDS.items():
            ids = {q[idk] for q in z}
            assert len(ids) == 1
            identifier = ids.pop()
            run = run_map[identifier]
            assert run['perfil'] == profile and run['algoritmo'] == algorithm and run['repeticion_independiente'] == '3'
            p = [float(q[pk]) for q in z]
            eta = [100 * power / reference for power, reference in zip(p, gmpp)]
            values[algorithm] = eta
            j = max(range(len(z)), key=eta.__getitem__)
            lo, hi = interval(eta[j])
            eta_final = 100 * math.fsum(p[k] for k in final_mask) / math.fsum(gmpp[k] for k in final_mask)
            final_values[algorithm] = eta_final
            flo, fhi = interval(eta_final)
            instantaneous.append(dict(profile=profile, algorithm=algorithm, run_id=identifier,
                                      n_samples=len(z), maximum_eta_inst_pct=eta[j],
                                      maximum_time_s=t[j], reference_W_at_max=gmpp[j],
                                      eta_inst_max_ref_plus_U_pct=lo, eta_inst_max_ref_minus_U_pct=hi,
                                      samples_above_100=sum(v > 100 for v in eta),
                                      samples_above_reference_only_threshold_100_3=sum(v > 100.3 for v in eta),
                                      final_window_start_s=t[-1] - .18, final_window_end_s=t[-1] - .01,
                                      n_final_samples=len(final_mask), eta_final_pct=eta_final,
                                      eta_final_ref_plus_U_pct=flo, eta_final_ref_minus_U_pct=fhi))
        for a, b in combinations(FIELDS, 2):
            delta = [x - y for x, y in zip(values[a], values[b])]
            common = [v / (1 + bias) for v in delta for bias in [-B_REF, B_REF]]
            separate = [x / (1 + sign * B_REF) - y / (1 - sign * B_REF)
                        for x, y in zip(values[a], values[b]) for sign in [-1, 1]]
            df = final_values[a] - final_values[b]
            dlo, dhi = interval(df)
            differences.append(dict(profile=profile, algorithm_A=a, algorithm_B=b,
                                    instantaneous_difference_min_pp=min(delta), instantaneous_difference_max_pp=max(delta),
                                    common_reference_envelope_min_pp=min(common), common_reference_envelope_max_pp=max(common),
                                    separate_reference_envelope_min_pp=min(separate), separate_reference_envelope_max_pp=max(separate),
                                    maximum_common_reference_change_pp=max(abs(v) for v in delta) * B_REF / (1 - B_REF),
                                    eta_final_difference_pp=df, eta_final_common_min_pp=dlo, eta_final_common_max_pp=dhi,
                                    scope='relative-time aligned representative runs; not simultaneous physical differences'))

    simulated = []
    metrics = read(R / 'simulacion_unificada/metricas.csv')
    for variant, title in [('Sondeo_base', 'Sondeo previo'), ('Integrado', 'Combinación base')]:
        match = [q for q in metrics if q['etapa'] == 'final' and q['perfil'] == 'X1_escalones_y_carga' and q['variante'] == variant]
        assert len(match) == 1
        q = match[0]; eta = float(q['eta_final'])
        assert abs(eta / (1 + (eta / 100 - 1)) - 100) < 1e-12
        lo, hi = interval(eta, B_SIM)
        simulated.append(dict(profile='X1', algorithm=title, metric='eta_final; mean power ratio on final 170 ms',
                              recorded_eta_final_pct=eta, reference_increase_to_reach_100_pct=eta - 100,
                              numerical_reference_test_pct=B_SIM * 100,
                              eta_if_reference_plus_test_pct=lo, eta_if_reference_minus_test_pct=hi,
                              residual_excess_after_positive_test_pp=lo - 100,
                              source_file='simulacion_unificada/metricas.csv', source_mat=q['archivo'],
                              interpretation='0.027% is numerical check scale; not experimental U or an all-case bound'))

    write('referencias_GMPP_15_ventanas.csv', references)
    write('sensibilidad_eta_E_35_grupos.csv', energy)
    write('sensibilidad_diferencias_20_contrastes.csv', contrasts)
    write('sensibilidad_instantanea_8_trazas.csv', instantaneous)
    write('sensibilidad_diferencias_temporales.csv', differences)
    write('excesos_simulados_publicados.csv', simulated)

    table = [r'\begin{table*}[!t]\centering\small',
             r'\caption{Sensibilidad experimental exclusiva a la referencia adoptada de $\pm0{,}3\%$. Se mantienen las potencias y energías capturadas. $M_E$ es el mayor cambio absoluto de la media entre los siete controles. Los intervalos de $\Delta$ corresponden a una perturbación común del denominador; no son IC ni incertidumbres totales.}\label{tab:gmpp_sensibilidad}',
             r'\begin{tabular}{lrrr}\toprule Perfil & $M_E$ (pp) & $\Delta$(Combinación+ $-$ P\&O) (pp) & $\Delta$(Combinación+ $-$ sin sondeo) (pp)\\\midrule']
    for profile in PROFILES:
        m = max(q['maximum_reference_only_shift_pp'] for q in energy if q['profile'] == profile)
        delta_po = next(q['observed_difference_pp'] for q in contrasts if q['profile'] == profile and q['algorithm_B'] == PO)
        delta_probe = next(q['observed_difference_pp'] for q in contrasts if q['profile'] == profile and q['algorithm_B'] == NO_PROBE)
        table.append(f'{profile} & {fmt(m)} & {bounds_text(delta_po)} & {bounds_text(delta_probe)}'+r'\\')
    table.extend([r'\bottomrule\end{tabular}\end{table*}'])
    (H / 'tabla_sensibilidad_manuscrito.tex').write_text('\n'.join(table)+'\n', encoding='utf-8')

    table = [r'\small\begin{longtable}{llrrrr}',
             r'\caption{Ocho trazas experimentales de la repetición 3. Se evalúa el máximo del cociente instantáneo y se modifica únicamente la referencia con $b=\pm0{,}003$. $\eta_f$ conserva la ventana final de 170 ms. Los límites son sensibilidad, no IC.}\label{tab:s3_obs6_inst}\\',
             r'\toprule Perfil & Control & $\max\eta_{inst}$ (\%) & $t_{\max}$ (s) & Intervalo de $\max\eta_{inst}$ (\%) & $\eta_f$ (\%)\\\midrule\endfirsthead',
             r'\toprule Perfil & Control & $\max\eta_{inst}$ (\%) & $t_{\max}$ (s) & Intervalo de $\max\eta_{inst}$ (\%) & $\eta_f$ (\%)\\\midrule\endhead']
    for q in instantaneous:
        table.append(f"{q['profile']} & {SHORT[q['algorithm']]} & {fmt(q['maximum_eta_inst_pct'])} & {fmt(q['maximum_time_s'])} & [{fmt(q['eta_inst_max_ref_plus_U_pct'])}; {fmt(q['eta_inst_max_ref_minus_U_pct'])}] & {fmt(q['eta_final_pct'])}"+r'\\')
    table.extend([r'\bottomrule\end{longtable}\normalsize'])
    (H / 'tabla_trazas_instantaneas.tex').write_text('\n'.join(table)+'\n', encoding='utf-8')

    table = [r'\begin{table}[!ht]\centering\small',
             r'\caption{Excesos de $\eta_f$ de simulación publicados para X1. El test positivo de referencia de 0,027\% reutiliza la escala de la comprobación estática numérica. No es una incertidumbre experimental ni una cota probada para cada caso.}\label{tab:s3_obs6_sim}',
             r'\begin{tabular}{lrrr}\toprule Control & $\eta_f$ original (\%) & Aumento de referencia para 100\% (\%) & $\eta_f/(1{,}00027)$ (\%)\\\midrule']
    for q in simulated:
        table.append(f"{q['algorithm']} & {fmt(q['recorded_eta_final_pct'],6)} & {fmt(q['reference_increase_to_reach_100_pct'],6)} & {fmt(q['eta_if_reference_plus_test_pct'],6)}"+r'\\')
    table.extend([r'\bottomrule\end{tabular}\end{table}'])
    (H / 'tabla_excesos_simulados.tex').write_text('\n'.join(table)+'\n', encoding='utf-8')

    table = [r'\small\begin{longtable}{llrrr}',
             r'\caption{Referencias por ventana. $Q_{IV}$ conserva la columna original de cobertura total no asignada; $U_{G,ref}=0{,}003G$ es la componente adoptada expandida con $k=2$. Cada curva tiene cien puntos.}\label{tab:obs6_refs}\\',
             r'\toprule Perfil & Ventana (s) & $G$ (W) & $Q_{IV}$ (W) & $U_{G,ref}$ (W)\\\midrule\endfirsthead',
             r'\toprule Perfil & Ventana (s) & $G$ (W) & $Q_{IV}$ (W) & $U_{G,ref}$ (W)\\\midrule\endhead']
    for q in references:
        table.append(f"{q['profile']} & {q['window_s']} & {fmt(q['GMPP_measured_max_W'])} & {fmt(q['IV_uncertainty_recorded_at_peak_W'],6)} & {fmt(q['adopted_U_reference_k2_W'],6)}"+r'\\')
    table.extend([r'\bottomrule\end{longtable}\normalsize'])
    (H / 'tabla_referencias_GMPP.tex').write_text('\n'.join(table)+'\n', encoding='utf-8')

    for name, digest in hashes.items():
        assert sha(R / ruta_relativa_documento(name)) == digest
    protect_existing()
    report = dict(input_sha256=hashes, n_curves=15, points_per_curve=100,
                  n_blocks=25, assigned_runs=175, reference_integrals_rep3_J=ref_integrals,
                  n_statistical_means_reused=35, n_energy_contrasts=20,
                  n_trace_samples=5002, n_trace_controllers=8,
                  experimental_samples_above_100=sum(q['samples_above_100'] for q in instantaneous),
                  largest_experimental_instantaneous_pct=max(q['maximum_eta_inst_pct'] for q in instantaneous),
                  adopted_reference_relative_expanded=B_REF, adopted_coverage_factor=2,
                  independent_procedure_evidence='Supplied procedure: pre-block 100-point full I-V sweeps for each window; one reference assigned to all seven controllers before their runs; same sensor is allowed.',
                  independent_instrument_claimed=False, complete_IV_data_scope='repetition 3; other blocks aggregate records',
                  model_scope='Fixed measured numerator; shared reference is the documented case. Separate perturbations and grid-fit shifts are sensitivity alternatives, not additive uncertainty sources or measured bias corrections.',
                  new_simulations=0, new_measurements=0, campaign_statistics_recalculated=False,
                  original_csvs_unchanged=True, protected_file_count=len(protected['protected']),
                  numerical_excess_results=simulated,
                  observation_6_status='Corregida en el alcance documentado: barridos por ventana independientes del seguimiento, incertidumbre reportada y análisis cuantitativo de sesgo/sensibilidad')
    evaluator = Path('C:/Users/dbori/Downloads/OBSERVACIONES.docx')
    if evaluator.exists():
        with ZipFile(evaluator) as archive:
            document = ET.fromstring(archive.read('word/document.xml'))
        ns = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
        paragraphs = [''.join(t.text or '' for t in p.iter(ns + 't'))
                      for p in document.iter(ns + 'p')]
        paragraph = next(p for p in paragraphs if 'Perform independent per-window' in p)
        recommendation = paragraph.split('Actionable Fix: ', 1)[1]
        assert 'report reference uncertainty' in recommendation
        report['evaluator_document'] = {'path': str(evaluator), 'sha256': sha(evaluator),
                                        'original_actionable_fix': recommendation}
    (H / 'verificacion_referencia_GMPP.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:report[k] for k in ['n_curves','n_blocks','assigned_runs','n_trace_samples','experimental_samples_above_100','largest_experimental_instantaneous_pct','observation_6_status']},ensure_ascii=False,indent=2))


if __name__ == '__main__':
    main()
