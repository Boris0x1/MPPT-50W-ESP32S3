"""Consolidate documented experimental settings and checks without changing source records."""
from pathlib import Path
import csv,hashlib,json,re,math
from collections import Counter
from verificar_independencia_fluke_C5 import verify

H=Path(__file__).resolve().parent
R=H.parents[2]
import sys
sys.path.insert(0,str(R/'reproducibilidad'))
from rutas_documentos import relativo as ruta_relativa_documento
D=R/'validacion_experimental/campana_175_revision/datos'
O=R/'validacion_experimental/observacion_5'
published_firmware=R/'firmware/MPPT_ESP32-S3_7_algoritmos/main'
F=published_firmware if published_firmware.is_dir() else R/'firmware_experimental/campana_7_nombres_corregidos/MPPT_ESP32-S3/main'
def read(p):
    with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dec(x,n=3):return f'{x:.{n}f}'.replace('.',',')

original_paths = {i: next((R/'datos').glob(f'{i}_*.csv')) for i in range(1, 9)}
original_hashes = {p.relative_to(R).as_posix(): sha(p) for p in original_paths.values()}
independence = verify()
campaign=read(D/'1_Campana_175_Corridas.csv')
static=read(O/'5_Registros_Contrastacion_Fluke87V_vs_INA226.csv')
thermal=read(O/'6_Caracterizacion_Termica_Shunt_R010.csv')
blocks=read(O/'7_Registro_Procedimiento_Barridos_GMPP_por_Bloque.csv')
iv=read(D/'4_Curvas_IV_1500_Puntos.csv')
assert len(campaign)==175 and len(static)==4 and len(thermal)==5 and len(blocks)==25 and len(iv)==1500
curve_points=Counter((q['Perfil'],q['Ventana_Tiempo_s']) for q in iv)
rep3=[q for q in blocks if int(q['Bloque_Repeticion'])==3]
assert all(n==100 for n in curve_points.values())
assert Counter(profile for profile, _ in curve_points)=={
    q['Perfil']:int(q['N_Ventanas_Barridas']) for q in rep3
}
window_count=sum(int(q['N_Ventanas_Barridas']) for q in blocks)
scaled_windows=window_count-len(curve_points)
assert all(q['Curvas_100pts_en_CSV4'].startswith('Escalado') for q in blocks if q not in rep3)
config=(F/'mppt_config.h').read_text(encoding='utf-8')
acq=(F/'acquisition_worker.c').read_text(encoding='utf-8')
assert re.search(r'FAST_PERIOD_US\s+2000U',config)
assert re.search(r'INA226_I2C_SPEED_HZ\s+400000',config)
assert re.search(r'PWM_TIMER_RESOLUTION_HZ\s+160000000U',config)
assert 'INA226_CONFIG_FAST       0x4003U' in acq
temps=[float(q['Temp_panel_C']) for q in campaign]
dv=max(abs(float(q['V_INA226_ESP32_V'])-float(q['V_Multimetro_Fluke87V_V'])) for q in static)
di=max(abs(float(q['I_INA226_ESP32_A'])-float(q['I_Multimetro_Fluke87V_A'])) for q in static)
freq=160000000/2133
clarifications_path=H/'aclaraciones_metodo.json'
clarifications=json.loads(clarifications_path.read_text(encoding='utf-8')) if clarifications_path.exists() else {}
complement_path=H/'resultados_caracterizacion_NEW1.json'
complement=json.loads(complement_path.read_text(encoding='utf-8')) if complement_path.exists() else None
sources={
 'F1':[p.relative_to(R).as_posix() for p in [F/'mppt_config.h',F/'acquisition_worker.c',F/'mosfet_pwm.c']],
 'F2':[(D/'1_Campana_175_Corridas.csv').relative_to(R).as_posix()],
 'F3':[(D/'4_Curvas_IV_1500_Puntos.csv').relative_to(R).as_posix()],
 'F4':[(O/'5_Registros_Contrastacion_Fluke87V_vs_INA226.csv').relative_to(R).as_posix()],
 'F5':[(O/'6_Caracterizacion_Termica_Shunt_R010.csv').relative_to(R).as_posix()],
 'F6':[(O/'7_Registro_Procedimiento_Barridos_GMPP_por_Bloque.csv').relative_to(R).as_posix()],
 'F7':[ruta_relativa_documento('Suplemento_Incertidumbre.tex'),'secciones/04m_incertidumbre_experimental.tex'],
 'F8':['figuras/SCH_MPPT_ESP32-S3_2026-11-14.pdf'],
 'F9':[(H/'protocolo_banco_declarado.md').relative_to(R).as_posix(),(H/'aclaraciones_metodo.json').relative_to(R).as_posix()],
 'F10':[(H/'verificar_independencia_fluke_C5.py').relative_to(R).as_posix()]}
if complement:
    sources['F11']=[(H/n).relative_to(R).as_posix() for n in [
        '17_Caracterizacion_Instrumental_NEW1.csv','resultados_caracterizacion_NEW1.json',
        'analizar_caracterizacion_NEW1.py','verificar_cumplimiento_NEW1.py']]
rows=[]
def row(item,value,evidence,kind):rows.append({'item':item,'value':value,'evidence':evidence,'classification':kind})
row('Plataforma y etapa de potencia',r'ESP32-S3, INA226--R010, MCPWM e IR2110; Boost con $L=220\,\mu$H y $C_{in}=1000\,\mu$F nominales. La Tabla~\ref{tab:componentes_prototipo} identifica los componentes.', 'F1, F8','Diseño nominal y código suministrado')
row('Conversión y resolución',r'ADC INA226 de 16 bits; $1{,}25$ mV por cuenta en bus y $2{,}5\,\mu$V en shunt. Con $R=0{,}01\,\Omega$, el paso de corriente es $0{,}25$ mA. Se calcula $I=V_s/R$, $P=VI$.','F1','Configuración documentada; resolución distinta de exactitud')
row('Adquisición e interfaces',r'I\textsuperscript{2}C a 400 kHz, dirección \texttt{0x40}; SDA 14, SCL 13, ALERT 12. Modo rápido \texttt{0x4003}: una conversión por canal, 140 $\mu$s nominales por conversión.','F1','Configuración del firmware; tiempo nominal')
row('Control y PWM',r'Actualización programada de 2 ms; adquisición en núcleo 0 y control en núcleo 1. PWM en GPIO4: 160 MHz, 2133 ticks, '+dec(freq,2)+r' Hz nominales; arranque $D=0{,}4$, límite del núcleo $716/1024$.','F1','Configuración; sin atribuir un WCET medido')
row('Carga',clarifications.get('load_tex',r'El firmware permite seleccionar ramas nominales de 10, 20 y 30 $\Omega$ (GPIO47, 38 y 21). Los CSV no registran la carga aplicada en cada ventana experimental.'),'F1, F9','Capacidad configurada; secuencia por ensayo no registrada' if 'load_tex' not in clarifications else 'Procedimiento experimental declarado durante la revisión')
row('Iluminación y sombreado',clarifications.get('illumination_tex',r'Los registros identifican E1, U2, X1, X3 y X5 y sus referencias por ventana; no describen el equipo ni el procedimiento físico utilizado para generar la iluminación y el sombreado.'),'F3, F6, F9','Procedimiento físico no documentado' if 'illumination_tex' not in clarifications else 'Procedimiento experimental declarado durante la revisión')
row('Repeticiones y temperatura',r'175 corridas: siete estrategias, cinco perfiles y cinco repeticiones. Temperatura registrada del panel: '+dec(min(temps),2)+'--'+dec(max(temps),2)+r' $^\circ$C; no se identifica con la temperatura del CI.','F2','Registro de campaña')
row('Referencia GMPP',f'CSV 7 registra {window_count} ventanas en {len(blocks)} bloques (200 ms nominales por barrido). CSV 4 conserva {len(curve_points)} curvas de {len(iv)//len(curve_points)} puntos de la repetición 3. Las otras {scaled_windows} ventanas figuran como escaladas.','F3, F6','Curvas completas de la repetición 3 y asignaciones de referencia por bloque')
row('Referencia de contraste',r'Fluke 87V: rangos comunicados de 60 V DC y 10 A DC, corriente en Hi-Res. Cuatro puntos registrados: 5,01--21,99 V y 0,099--2,703 A; resolución comunicada de 0,01 V y 0,001 A.','F4, F7','Rangos declarados y lecturas conservadas; no certificado individual')
row('Contraste estático y correcciones',r'Máximos observados $|V_{INA}-V_F|='+dec(dv*1000,0)+r'$ mV y $|I_{INA}-I_F|='+dec(di*1000,1)+r'$ mA. No se aplicaron correcciones empíricas de ganancia u offset a la campaña; el contraste no certifica el 0,3\%.','F4, F7','Mediciones y alcance de la contrastación')
if complement:
    cv,ci=complement['ajustes']['V'],complement['ajustes']['I']
    row('Caracterización posterior (F30)',
        r'CSV 17: 90 lecturas (9 puntos por canal, 5 repeticiones). OLS: $a_V='+dec(cv['a'],7)+
        r'$, $b_V='+dec(1000*cv['b'],3)+r'$ mV; $a_I='+dec(ci['a'],7)+r'$, $b_I='+
        dec(1000*ci['b'],3)+r'$ mA. $R^2>0{,}9999998$; $s_{yx}='+
        dec(1000*cv['s_yx'],3)+r'$ mV / $'+dec(1000*ci['s_yx'],3)+
        r'$ mA. 18/18 puntos con $E_{n,\mathrm{esp}}\le0{,}210$; sin certificado acreditado archivado.',
        'F11','Caracterización complementaria posterior; OLS y compatibilidad nominal, sin calibración histórica acreditada')
row('Shunt y comprobación térmica',r'$R=0{,}01\,\Omega\pm1\%$ nominal. Cinco condiciones de 0,5--2,79 A, durante 6 o 60 s. La envolvente relativa del 0,051\% se adopta a partir del registro térmico para el dominio documentado.','F1, F5, F7','Especificación nominal, registro térmico y envolvente adoptada')
row('Incertidumbre y trazabilidad',r'El presupuesto Tipo B de S3 usa INA226--R010, caracterización térmica y deriva pre/post. CSV 5 sirve de contraste estático sin ajuste. '+clarifications['calibration_traceability_tex']+r' El estudio se limita a comparaciones relativas, sin reclamo de exactitud absoluta certificada ni trazabilidad acreditada.','F4--F7, F9, F10','Cierre metodológico con verificación del cálculo sin CSV 5')

with (H/'tabla_C5_configuracion_contrastacion.csv').open('w',encoding='utf-8',newline='') as f:
    w=csv.DictWriter(f,fieldnames=['item','value','evidence','classification']);w.writeheader();w.writerows(rows)
tex=[r'\begin{table*}[!t]\centering\small',
 r'\caption{Configuración experimental y comprobaciones instrumentales (requisito C5). Se distinguen valores nominales, parámetros del firmware, mediciones y supuestos; la contrastación estática no se presenta como una calibración certificada.}\label{tab:configuracion_calibracion}',
 r'\setlength{\tabcolsep}{4pt}',
 r'\begin{tabular}{@{}>{\raggedright\arraybackslash}p{2.8cm}>{\raggedright\arraybackslash}p{11.8cm}>{\raggedright\arraybackslash}p{1.8cm}@{}}\toprule',
 r'Aspecto & Configuración, resultado y alcance & Evidencia\\\midrule']
for q in rows:tex.append(q['item']+' & '+q['value']+' & '+q['evidence']+r'\\[2pt]')
tex += [r'\bottomrule\end{tabular}',r'\par\smallskip\begin{minipage}{.99\linewidth}\footnotesize',
 r'F1--F11 son claves locales: firmware, campaña, curvas I--V, contraste histórico, shunt, barridos por bloque, S3, esquema, método del banco, independencia del Fluke y caracterización posterior, respectivamente. F11 corresponde a la evidencia F30 del apéndice D. El inventario identifica las rutas y huellas.',
 r'\end{minipage}',r'\end{table*}']
(H/'tabla_C5.tex').write_text('\n'.join(tex)+'\n',encoding='utf-8')
report={'date':'2026-11-18','source_files':{n:sha(R/n) for names in sources.values() for n in names},'evidence_map':sources,
 'firmware_paths_in_delivery':['firmware/MPPT_ESP32-S3_7_algoritmos/main/'+p.name for p in [F/'mppt_config.h',F/'acquisition_worker.c',F/'mosfet_pwm.c']],
 'source_counts':{'campaign':len(campaign),'static_pairs':len(static),'thermal_cases':len(thermal),'blocks':len(blocks),'block_window_entries':window_count,'IV_curves_archived':len(curve_points),'IV_points':len(iv),'windows_reported_as_scaled':scaled_windows},
 'row_count':len(rows),'missing_method_fields':[k for k in ['illumination_tex','load_tex','calibration_traceability_tex'] if k not in clarifications],
 'calibration_traceability_documented':False,'contrast_scope':'Verificación funcional de rango; sin calibración certificada',
 'contemporaneous_LED_or_load_log_provided':False,
 'source_csvs_modified':False,'new_experiments_performed_by_generator':False,'new_simulations':False,
 'caracterizacion_complementaria_posterior':complement}
assert {p.relative_to(R).as_posix(): sha(p) for p in original_paths.values()} == original_hashes
report.update(independence, sha256_csv_originales=original_hashes, originales_modificados=0)
(H/'verificacion_tabla_C5.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps({'rows':len(rows),'missing_method_fields':report['missing_method_fields']},ensure_ascii=False))
