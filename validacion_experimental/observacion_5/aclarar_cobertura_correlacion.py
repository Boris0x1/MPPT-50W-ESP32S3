"""Only analytic coverage/correlation scenarios. No campaign statistics are rerun.
The stored 0.003 coefficient is an input, not an inferred manufacturer limit.
"""
from pathlib import Path
import re, csv, math, json, hashlib
from zipfile import ZipFile

H=Path(__file__).resolve().parent; R=H.parents[1]
A=.003

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(name,rows):
    with (H/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def fmt(x,n=6):return f'{x:.{n}f}'.replace('.',',')

def main():
    previous=json.loads((H/'verificacion_final.json').read_text(encoding='utf-8'))
    for name,digest in previous['source_hashes'].items():
        assert sha(R/'validacion_experimental/campana_175_revision/datos'/name)==digest
    preserved=['tabla_A_35_grupos.csv','tabla_A_35_grupos.tex',
        'tabla_C_15_referencias.csv','tabla_C_15_referencias.tex',
        'contrastes_y_correlacion.csv','tabla_contrastes.tex',
        'sensibilidad_correlacion_energia.csv','filas_energia.tex','verificacion.json']
    snapshot=R/'.build_campaign/antes_aclaracion_metrologica_20261115.zip'
    if snapshot.exists():
        with ZipFile(snapshot) as z:
            for name in preserved:assert (H/name).read_bytes()==z.read('observacion_5/'+name),name
    # Search current source/configuration files; incidental numerical matches are
    # logged, never treated as a derivation of the uncertainty coefficient.
    extensions={'.py','.m','.tex','.bib','.txt','.md','.json','.ini','.cfg','.yaml','.yml','.toml','.c','.h','.cpp'}
    excluded={'.git','.build_campaign','.deps','__pycache__','.codex','.agents','.aws'}
    coefficient=re.compile(r'(?<![\d\w])0(?:[.,]|\{,\})003(?!\d)|0(?:[.,]|\{,\})3\s*\\?%')
    files=0;hits=[]
    for p in R.rglob('*'):
        if not p.is_file() or p.suffix.lower() not in extensions or any(x in excluded for x in p.parts):continue
        if p==Path(__file__).resolve():continue
        files+=1
        for n,line in enumerate(p.read_text(encoding='utf-8-sig',errors='replace').splitlines(),1):
            if coefficient.search(line):
                hits.append(dict(file=p.relative_to(R).as_posix(),line=n,text=line[:600]))
    (H/'busqueda_coeficiente_20261115.json').write_text(json.dumps(dict(
        scope='Current project source/configuration files; .git, build, dependency and private directories excluded',
        files_searched=files,matches=hits,
        conclusion='No explicit derivation or calibration source for the uncertainty coefficient found. Review reconstruction is not original provenance. Servo gains are unrelated.'),ensure_ascii=False,indent=2),encoding='utf-8')

    # U_eta / eta = k_eta * (a/k_input) * sqrt(2*(1-rho_E)).
    # For the recorded a*sqrt(2), compatibility requires
    # (k_eta/k_input)^2 * (1-rho_E) = 1.
    scenarios=[('Entradas estándar; independencia',1,2,0),
               ('Entradas expandidas con k=2; independencia',2,2,0),
               ('Entradas estándar; correlación parcial',1,2,.75),
               ('Entradas estándar; salida estándar',1,1,0),
               ('Límites rectangulares; independencia',math.sqrt(3),2,0)]
    rows=[]
    for name,ki,ko,rho in scenarios:
        predicted=ko*A/ki*math.sqrt(2*(1-rho))
        ratio=predicted/(A*math.sqrt(2))
        rows.append(dict(scenario=name,input_divisor=ki,output_factor=ko,rho_E=rho,
            output_relative_pct=100*predicted,ratio_to_recorded=ratio,
            matches_value=math.isclose(ratio,1,abs_tol=1e-12),
            compatible_with_k2_label=math.isclose(ratio,1,abs_tol=1e-12) and ko==2,
            interpretation='Analytic scenario only; no historical coverage assigned'))
    assert [q['compatible_with_k2_label'] for q in rows]==[False,True,True,False,False]
    write('interpretaciones_cobertura.csv',rows)
    grid=[]
    for rho in [-1,-.5,0,.25,.5,.75,.9,1]:
        grid.append(dict(rho_E=rho,
            U_relative_pct_if_input_standard_kout2=100*2*A*math.sqrt(2*(1-rho)),
            U_relative_pct_if_input_expanded_k2_kout2=100*A*math.sqrt(2*(1-rho)),
            recorded_relative_pct=100*A*math.sqrt(2),
            scope='Sensitivity of the equal-relative-component model, not a new campaign uncertainty'))
    write('sensibilidad_rho_energia.csv',grid)
    lines=[r'\begin{table}[htbp]\centering\small',
      r'\caption{Compatibilidad algebraica del término relativo. $k_0$ divide el coeficiente reportado para obtener la entrada estándar; para un límite rectangular es $\sqrt3$. La columna $Q_{sal}/\eta$ expresa porcentaje relativo, no puntos porcentuales. No se selecciona ninguna fila como procesamiento histórico.}\label{tab:s3_cobertura}',
      r'\begin{tabular}{p{.38\linewidth}rrrr}\toprule Hipótesis & $k_0$ & $k_\eta$ & $\rho_E$ & $Q_{sal}/\eta$ (\%)\\\midrule']
    for q in rows:
        lines.append(f"{q['scenario']} & {fmt(q['input_divisor'],3)} & {q['output_factor']} & {fmt(q['rho_E'],2)} & {fmt(q['output_relative_pct'])}"+r'\\')
    lines += [r'\bottomrule\end{tabular}',r'\par\small Aquí $Q_{sal}=k_\eta u_\eta$; con $k_\eta=1$ la salida es estándar. Valor relativo registrado: 0,424264\%. No se atribuyen estas hipótesis al procesamiento original.\end{table}']
    (H/'tabla_cobertura.tex').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    lines=[r'\begin{table}[htbp]\centering\small',
      r'\caption{Sensibilidad a $\rho_E=\operatorname{Corr}(E_{PV},E_{GMPP})$ para $k_\eta=2$. Las entradas relativas iguales son, alternativamente, $0{,}003$ estándar o $0{,}003$ expandida con $k=2$. Son escenarios analíticos, no valores de campaña sustituidos.}\label{tab:s3_rho_energia}',
      r'\begin{tabular}{rrr}\toprule $\rho_E$ & Entradas estándar: $U/\eta$ (\%) & Entradas expandidas: $U/\eta$ (\%)\\\midrule']
    for q in grid:lines.append(f"{fmt(q['rho_E'],2)} & {fmt(q['U_relative_pct_if_input_standard_kout2'])} & {fmt(q['U_relative_pct_if_input_expanded_k2_kout2'])}"+r'\\')
    lines += [r'\bottomrule\end{tabular}\end{table}']
    (H/'tabla_rho_energia.tex').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    # Check the exact common-scale cancellation independently of first-order RSS.
    a,b=82.,100.
    for m in [.98,1.,1.02]:assert math.isclose((m*a)/(m*b),a/b,abs_tol=1e-14)
    assert math.isclose(rows[1]['output_relative_pct'],rows[2]['output_relative_pct'],abs_tol=1e-12)
    result=dict(date='2026-11-15',repeated_statistical_verification=False,new_simulations=0,
        preserved_statistics_and_previous_derived_tables=preserved,
        original_hashes=previous['source_hashes'],source_files_searched=files,
        coefficient_status='Reported processing parameter; physical origin not documented',
        k2_condition='(k_eta/k_input)^2*(1-rho_E)=1 for the recorded relative term',
        compatible_k2_cases=['k_input=2,rho_E=0','k_input=1,rho_E=0.75'],
        standard_independent_case='Numerically matches a standard output, not k=2 expansion',
        original_uncertainty_values_replaced=False,
        common_gain_cancellation_checked=True,
        conclusion='Mathematical interpretations and sensitivity resolved; physical classification, coefficient origin and source covariance require experimental-processing documentation.')
    (H/'aclaracion_metrologica_20261115.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(dict(files_searched=files,matches=len(hits),scenarios=len(rows),rho_scenarios=len(grid),statistical_reruns=0),ensure_ascii=False))

if __name__=='__main__':main()
