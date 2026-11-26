"""New, conditional deterministic envelopes; no statistical campaign rerun.
Manufacturer limits are not labelled 95% intervals. Source CSVs are read only.
"""
from pathlib import Path
from collections import defaultdict
import csv,json,math,hashlib
H=Path(__file__).resolve().parent; R=H.parents[1]
D=R/'validacion_experimental/campana_175_revision/datos'
TIMES={'E1':1.,'U2':3.,'X1':4.,'X3':6.,'X5':6.}
ALGS=['P&O ajustado (h=0.004)','INC ajustado (h=0.004)','Meng V/I original','Meng V/I+','Sondeo previo','Combinación+ final','Combinación+ sin sondeo']
SHORT=['P\\&O','INC','Meng original','Meng V/I+','Sondeo previo','Combinación+','Sin sondeo']
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):
    with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def write(name,rows):
    with (H/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def fmt(v):return f'{v:.3f}'.replace('.',',')
def bounds(E,T,g,C,r=.01):
    assert E>=0 and 0<=r<1 and 0<=g<1
    return max(0,E-C*T)/((1+g)**2*(1+r)),(E+C*T)/((1-g)**2*(1-r))
def main():
    meta=json.loads((H/'verificacion.json').read_text(encoding='utf-8'))
    for name,digest in meta['source_hashes'].items():assert sha(D/name)==digest
    runs=read(D/'1_Campana_175_Corridas.csv')
    given=read(H/'tabla_A_35_grupos.csv')
    rows=[];groups=defaultdict(list);parameters=[]
    for scenario,deltaT in [('nominal_25C',0),('INA_rated_temperature_envelope',100)]:
        g=.001+50e-6*deltaT
        bV=.0075+40e-6*deltaT+.00125/2
        common_mode_shunt_limit=24*10**(-126/20)
        bI=(10e-6+.1e-6*deltaT+2.5e-6/2+common_mode_shunt_limit)/.01
        # Published bus/shunt ranges under the stated native-conversion model.
        Vmax,Imax=36.,.08192/.01
        C=bV*Imax+bI*Vmax+bV*bI
        parameters.append(dict(scenario=scenario,delta_T_INA_C=deltaT,gain_limit_each_channel=g,
            bus_additive_limit_V=bV,current_additive_limit_A=bI,C_W=C,
            common_mode_limit_referred_to_shunt_V=common_mode_shunt_limit,
            V_read_domain_max_V=Vmax,I_read_domain_max_A=Imax,effective_shunt_relative_bound=.01))
        for q in runs:
            A=float(q['E_PV_capturada_J']);B=float(q['E_GMPP_barrido_IV_J']);T=TIMES[q['perfil']]
            alo,ahi=bounds(A,T,g,C);blo,bhi=bounds(B,T,g,C)
            assert blo>0
            lo,hi=100*alo/bhi,100*ahi/blo
            rows.append(dict(scenario=scenario,run=q['ensayo_id'],profile=q['perfil'],algorithm=q['algoritmo'],
                duration_assumed_s=T,eta_recorded_pct=float(q['eta_E_pct']),
                E_PV_low_J=alo,E_PV_high_J=ahi,E_GMPP_low_J=blo,E_GMPP_high_J=bhi,
                eta_conditional_low_pct=lo,eta_conditional_high_pct=hi,
                scope='Conditional electrical envelope, not 95% CI or validated total instrument uncertainty'))
            groups[scenario,q['perfil'],q['algoritmo']].append((lo,hi))
    write('envolventes_condicionales_175.csv',rows)
    summary=[]
    for (scenario,pr,alg),v in groups.items():
        old=next(q for q in given if q['profile']==pr and q['algorithm']==alg)
        summary.append(dict(scenario=scenario,profile=pr,algorithm=alg,
            mean_recorded_pct=float(old['mean_eta_pct']),
            mean_lower_conditional_pct=sum(x[0] for x in v)/len(v),
            mean_upper_conditional_pct=sum(x[1] for x in v)/len(v),n=len(v)))
    write('envolventes_condicionales_35_grupos.csv',summary)
    lines=[r'\small\begin{longtable}{llrrrrr}',
      r'\caption{Envolventes eléctricas condicionales de las medias. Los dos escenarios mantienen $|\delta R|/R\le1\%$ como hipótesis efectiva y usan el dominio de entrada publicado. No son IC95 ni incertidumbres totales acreditadas.}\label{tab:s4_grupos}\\',
      r'\toprule Perfil & Control & Media (\%) & $L_{25}$ & $H_{25}$ & $L_{rango}$ & $H_{rango}$\\\midrule\endfirsthead',
      r'\toprule Perfil & Control & Media (\%) & $L_{25}$ & $H_{25}$ & $L_{rango}$ & $H_{rango}$\\\midrule\endhead']
    for pr in TIMES:
        for alg in ALGS:
            v=[next(q for q in summary if (q['scenario'],q['profile'],q['algorithm'])==(sc,pr,alg)) for sc in ['nominal_25C','INA_rated_temperature_envelope']]
            lines.append(f"{pr} & {SHORT[ALGS.index(alg)]} & {fmt(v[0]['mean_recorded_pct'])} & {fmt(v[0]['mean_lower_conditional_pct'])} & {fmt(v[0]['mean_upper_conditional_pct'])} & {fmt(v[1]['mean_lower_conditional_pct'])} & {fmt(v[1]['mean_upper_conditional_pct'])}"+r'\\')
    (H/'tabla_envolventes.tex').write_text('\n'.join(lines+[r'\bottomrule\end{longtable}\normalsize'])+'\n',encoding='utf-8')
    # Inspect what the same domain and parameters imply at the recorded IV points.
    peaks=[];curves=defaultdict(list)
    for q in read(D/'4_Curvas_IV_1500_Puntos.csv'):curves[q['Perfil'],q['Ventana_Tiempo_s']].append(q)
    for key,v in curves.items():
        p=parameters[1];g=p['gain_limit_each_channel'];bv=p['bus_additive_limit_V'];bi=p['current_additive_limit_A']
        lows=[];highs=[]
        for q in v:
            V=float(q['V_barrido_V']);I=float(q['I_barrido_A'])
            assert 0<=V<=36 and 0<=I<=8.192
            lower=max(0,V-bv)*max(0,I-bi)/((1+g)**2*1.01)
            upper=(V+bv)*(I+bi)/((1-g)**2*.99)
            simple_low,simple_high=bounds(float(q['P_calculada_W']),1,g,p['C_W'])
            assert simple_low<=lower+2e-6 and upper<=simple_high+2e-6
            lows.append(lower);highs.append(upper)
        peaks.append(dict(profile=key[0],window=key[1],recorded_max_W=max(float(q['P_calculada_W']) for q in v),
            discrete_max_lower_conditional_W=max(lows),discrete_max_upper_conditional_W=max(highs),
            scope='Recorded discrete maximum only; grid and sweep mismatch excluded'))
    write('maximos_IV_envolventes.csv',peaks)
    proof=dict(status='Conditional numerical electrical budget completed; actual total closure not demonstrated',
        new_statistics=False,new_experiments=False,new_simulations=False,original_csvs_changed=False,
        parameters=parameters,rows=len(runs),groups=len(summary)//2,curves=len(peaks),
        assumptions=['Native shunt/R0 current conversion with R0=0.01 ohm',
            'Effective shunt within +/-1 percent during acquisition (nominal tolerance known, thermal extension unverified)',
            'Readings within published INA226 bus/shunt domain',
            'Nominal profile durations and reference run/window correspondence as recorded',
            'Supply fixed at specified 3.3 V; published CMRR 126 dB applied to the stated domain',
            'No unidentified calibration-scaling, wiring, clock or sweep-mismatch error'],
        not_bounded=['Effective shunt thermal drift beyond nominal tolerance',
            'Actual current scaling when different from native conversion',
            'Reference-window mismatch, timebase mismatch and continuous-versus-discrete maximum'],
        source_hashes=meta['source_hashes'])
    (H/'presupuesto_conservador.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(dict(parameters=parameters,groups=35,curves=15,status=proof['status']),ensure_ascii=False,indent=2))
if __name__=='__main__':main()
