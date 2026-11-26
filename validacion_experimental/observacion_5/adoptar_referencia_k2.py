"""Analytic revised convention. Preserves original CSVs and previous statistics."""
from pathlib import Path
import csv,json,math,hashlib
H=Path(__file__).resolve().parent;R=H.parents[1]
def read(name):
    with (H/name).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def fmt(v):return f'{v:.6f}'.replace('.',',')

def main():
    baseline=json.loads((H/'verificacion.json').read_text(encoding='utf-8'))
    for name,digest in baseline['source_hashes'].items():
        assert sha(R/'validacion_experimental/campana_175_revision/datos'/name)==digest
    standard=.003/2
    expanded=2*math.hypot(standard,standard)
    assert math.isclose(expanded,.003*math.sqrt(2),rel_tol=1e-14)
    # Compare the new expression with the already verified 35-group table;
    # no mean, variance or confidence interval is calculated again.
    residual=max(abs(expanded*float(q['mean_eta_pct'])-float(q['U_reported_k2_pp']))
                 for q in read('tabla_A_35_grupos.csv'))
    assert residual<.51e-6
    lines=[r'\begin{center}\small\begin{tabular}{lrrr}\toprule Perfil & $E_{GMPP}$ (J) & $u_B$ ventanas independientes (J) & $u_B$ factor común (J)\\\midrule']
    rows=[]
    for q in read('sensibilidad_correlacion_energia.csv'):
        independent=float(q['if_QG_standard_window_independent_uE_J'])/2
        common=float(q['if_QG_standard_common_scale_uE_J'])/2
        rows.append(dict(profile=q['profile'],E_GMPP_J=float(q['E_GMPP_J']),
            u_EGMPP_window_independent_J=independent,u_EGMPP_common_factor_J=common,
            convention='Adopted Q_G expanded k=2; analytic correlation scenarios, not total physical uncertainty'))
        lines.append(f"{q['profile']} & {fmt(float(q['E_GMPP_J']))} & {fmt(independent)} & {fmt(common)}"+r'\\')
    lines.append(r'\bottomrule\end{tabular}\end{center}')
    (H/'filas_energia_referencia_k2.tex').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    with (H/'energia_referencia_k2.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    result=dict(date='2026-11-15',status='Explicit revised methodological hypothesis, not original processing provenance',
        adopted_expanded_relative_reference=.003,adopted_coverage_factor=2,
        standard_relative_reference=standard,nominal_rho_E=0,
        nominal_independence='Adopted scenario; no empirical independence claimed',
        relative_expanded_eta_coefficient=expanded,max_residual_vs_preverified_35_values_pp=residual,
        rho_E_sensitivity_range=[-1,1],relative_expanded_eta_range=[0,.006],
        covariance_within_each_integral='Common multiplicative factor for the adopted relative component',
        GMPP_column_revised_interpretation='Expanded reference component k=2',
        IV_column_revised_interpretation='Only relative 0.003*P branch defined as expanded reference; total coverage remains unspecified',
        eta_column_revised_interpretation='Expanded adopted reference component under rho_E=0, not total instrument uncertainty',
        INA226_shunt_budget='Separate physical specification-based budget; not certified or replaced by adopted reference',
        source_hashes=baseline['source_hashes'],original_values_changed=False,repeated_statistics=False)
    (H/'convencion_referencia_k2.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
