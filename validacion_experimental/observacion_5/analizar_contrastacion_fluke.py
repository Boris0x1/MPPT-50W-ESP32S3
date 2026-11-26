"""Static comparison only. No campaign corrections or fitted calibration applied.
Fluke limits: 80 Series V manual rev.3 (2025), pp.39,42,44.
"""
from pathlib import Path
import csv,json,math,hashlib
H=Path(__file__).resolve().parent
NAME='5_Registros_Contrastacion_Fluke87V_vs_INA226.csv'
SOURCE=Path('C:/Users/dbori/Downloads')/NAME
EXPECTED_SHA='755b6b39accb3480e060933d2a302422904db769797946c916ab4294319bc1de'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def fmt(v,n=3):return f'{v:.{n}f}'.replace('.',',')
def main():
    p=H/NAME
    assert sha(p)==EXPECTED_SHA
    if SOURCE.exists():assert sha(p)==sha(SOURCE)
    with p.open(encoding='utf-8-sig',newline='') as f:raw=list(csv.DictReader(f))
    assert len(raw)==4
    rows=[]
    for q in raw:
        V=float(q['V_Multimetro_Fluke87V_V']);I=float(q['I_Multimetro_Fluke87V_A'])
        x=float(q['V_INA226_ESP32_V']);y=float(q['I_INA226_ESP32_A'])
        dv,di=x-V,y-I
        assert abs(dv-float(q['Error_Absoluto_V']))<1e-12
        assert abs(di-float(q['Error_Absoluto_I_A']))<1e-12
        assert abs(100*dv/V-float(q['Error_Relativo_V_pct']))<=.000501
        assert abs(100*di/I-float(q['Error_Relativo_I_pct']))<=.000501
        pf,pi=V*I,x*y
        # 60 V: 0.05% + 1 normal count (0.01 V).
        # 10 A HiRes: 0.2% + (2*10) counts of 0.001 A.
        # Increased count multiplier preserves the 0.02 A absolute term.
        bv=.0005*V+.01
        bi=.002*I+20*.001
        uv,ui=bv/math.sqrt(3),bi/math.sqrt(3)
        p_lo,p_hi=(V-bv)*(I-bi),(V+bv)*(I+bi)
        assert p_lo>0
        uP0=math.hypot(I*uv,V*ui)
        uPupper=I*uv+V*ui
        # Nominal INA226+1% effective shunt model, separately from the 0.3% reference.
        ina_v_lo,ina_v_hi=max(0,x-.008125)/1.001,(x+.008125)/.999
        ina_bi=(10e-6+1.25e-6+abs(V-12)*10**(-126/20))/.01
        ina_i_lo,ina_i_hi=max(0,y-ina_bi)/(1.001*1.01),(y+ina_bi)/(.999*.99)
        joint_v=max(ina_v_lo,V-bv)<=min(ina_v_hi,V+bv)
        joint_i=max(ina_i_lo,I-bi)<=min(ina_i_hi,I+bi)
        rows.append(dict(point=q['Punto_Prueba'],V_F_V=V,I_F_A=I,V_INA_V=x,I_INA_A=y,
            difference_V=dv,difference_I_A=di,difference_V_pct=100*dv/V,difference_I_pct=100*di/I,
            P_F_calculated_W=pf,P_INA_calculated_W=pi,difference_P_pct=100*(pi/pf-1),
            Fluke_voltage_error_limit_V=bv,Fluke_current_error_limit_A=bi,
            standard_reference_uV_if_rectangular_V=uv,standard_reference_uI_if_rectangular_A=ui,
            expanded_reference_power_if_rectangular_rho0_relative_pct=200*uP0/pf,
            expanded_reference_power_if_rectangular_rho1_relative_pct=200*uPupper/pf,
            Fluke_power_interval_low_W=p_lo,Fluke_power_interval_high_W=p_hi,
            INA_error_relative_to_reference_interval_low_pct=100*(pi/p_hi-1),
            INA_error_relative_to_reference_interval_high_pct=100*(pi/p_lo-1),
            nominal_INA_and_Fluke_voltage_intervals_overlap=joint_v,
            nominal_INA_and_Fluke_current_intervals_overlap=joint_i,
            scope='Static point comparison. Fluke limits conditional on stated ranges and specification applicability; not observed calibration uncertainty.'))
    with (H/'contrastacion_fluke_recalculada.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    lines=[r'\begin{table}[htbp]\centering\small',
      r'\caption{Contrastación estática recibida: diferencias INA226 menos Fluke. La potencia se calcula de los pares de cada fila; no es una medición adicional. Una fila por punto no estima repetibilidad del contraste.}\label{tab:s3_fluke_lecturas}',
      r'\begin{tabular}{rrrrrrr}\toprule $V_F$ (V) & $I_F$ (A) & $V_{INA}$ (V) & $I_{INA}$ (A) & $dV$ (mV) & $dI$ (mA) & $dP/P_F$ (\%)\\\midrule']
    for q in rows:lines.append(' & '.join([fmt(q['V_F_V'],2),fmt(q['I_F_A'],3),fmt(q['V_INA_V'],3),fmt(q['I_INA_A'],4),fmt(q['difference_V']*1000,1),fmt(q['difference_I_A']*1000,1),fmt(q['difference_P_pct'])])+r'\\')
    lines+=[r'\bottomrule\end{tabular}\end{table}']
    (H/'tabla_fluke_lecturas.tex').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    lines=[r'\begin{table}[htbp]\centering\small',
      r'\caption{Evaluación de la referencia bajo los rangos declarados. $B_V,B_I$ son límites de exactitud con porcentaje y dígitos, no expansiones $k=2$. Las dos columnas centrales calculan escalas de potencia de referencia con entradas rectangulares como escenarios, separadas de las diferencias. El intervalo final usa productos de límites, no un IC95.}\label{tab:s3_fluke_limites}',
      r'\begin{tabular}{rrrrrr}\toprule $V_F$ (V) & $B_V$ (mV) & $B_I$ (mA) & $2u_{P,F,0}/P_F$ (\%) & $2u_{P,F,1}/P_F$ (\%) & Intervalo de error en P (\%)\\\midrule']
    for q in rows:
        vals=[fmt(q['V_F_V'],2),fmt(q['Fluke_voltage_error_limit_V']*1000),fmt(q['Fluke_current_error_limit_A']*1000),fmt(q['expanded_reference_power_if_rectangular_rho0_relative_pct']),fmt(q['expanded_reference_power_if_rectangular_rho1_relative_pct']),f"[{fmt(q['INA_error_relative_to_reference_interval_low_pct'])}; {fmt(q['INA_error_relative_to_reference_interval_high_pct'])}]"]
        lines.append(' & '.join(vals)+r'\\')
    lines+=[r'\bottomrule\end{tabular}\end{table}']
    (H/'tabla_fluke_limites.tex').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    report=dict(file=NAME,source=str(SOURCE),source_original_checked=SOURCE.exists(),sha256=sha(p),rows=4,
        declared_current_mode='10 A range, HiRes 0.001 A; 20-digit correction applied',
        declared_voltage_analysis='60 V range; effective digit term 0.01 V',
        manufacturer_source='https://media.fluke.com/72b063d9-22bd-44a7-a91b-b2c100f399c5_original%20file.pdf',
        reference_conditions='18-28 C, RH<=90%, one year after calibration per manual; applicability not established by the CSV',
        largest_abs_voltage_difference_V=max(abs(q['difference_V']) for q in rows),
        largest_abs_current_difference_A=max(abs(q['difference_I_A']) for q in rows),
        largest_abs_power_difference_pct=max(abs(q['difference_P_pct']) for q in rows),
        all_observed_voltage_differences_within_point3_percent=all(abs(q['difference_V_pct'])<=.3 for q in rows),
        all_observed_power_differences_within_point3_percent=all(abs(q['difference_P_pct'])<=.3 for q in rows),
        conditional_nominal_joint_intervals_overlap_at_all_points=all(q['nominal_INA_and_Fluke_voltage_intervals_overlap'] and q['nominal_INA_and_Fluke_current_intervals_overlap'] for q in rows),
        result='Static comparison added; does not demonstrate uniform 0.3% coverage or unchanged manufacturer-level accuracy of the board',
        calibration_corrections_applied=False,prior_campaign_statistics_recomputed=False,original_csv_modified=False)
    (H/'contrastacion_fluke_verificacion.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    assert sha(p)==EXPECTED_SHA
    print(json.dumps(report,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
