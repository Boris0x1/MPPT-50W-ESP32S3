"""Cross-check the supplied experimental log without editing any input CSV.

Run from the project root: python validacion_experimental/bitacora_ejecucion/verificar_bitacora.py
Only the derived CSV/JSON/TXT files in this directory are written.
"""
from pathlib import Path
from collections import Counter,defaultdict
from datetime import datetime
from decimal import Decimal
import csv,hashlib,json,re

H=Path(__file__).resolve().parent;R=H.parents[1]
SOURCE=R/'datos/8_Bitacora_Ejecucion_Firmware_175_Corridas-v2.csv'
D=R/'validacion_experimental/campana_175_revision'
def sha(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):
    with Path(p).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def write(name,rows):
    with (H/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
inputs=[SOURCE,D/'datos/1_Campana_175_Corridas.csv',D/'datos/3_Trazas_X1_X3_5002_Muestras.csv',D/'datos/4_Curvas_IV_1500_Puntos.csv',R/'validacion_experimental/observacion_5/7_Registro_Procedimiento_Barridos_GMPP_por_Bloque.csv']
before={str(p.relative_to(R)):sha(p) for p in inputs}
log=read(SOURCE);campaign=read(inputs[1]);traces=read(inputs[2]);curves=read(inputs[3]);sweeps=read(inputs[4])
checks=[]
def check(name,condition,detail):
    checks.append({'comprobacion':name,'resultado':'VERIFICADO' if condition else 'DISCREPANCIA','detalle':detail})
    if not condition:raise AssertionError((name,detail))
check('175 corridas únicas',len(log)==len(campaign)==len({q['ensayo_id'] for q in log})==175,'Un registro de bitácora por identificador de campaña.')
byid={q['ensayo_id']:q for q in campaign}
check('Mismos identificadores',set(byid)=={q['ensayo_id'] for q in log},'La unión no pierde ni añade corridas.')
fields=[('perfil','perfil'),('bloque_repeticion','repeticion_independiente'),('algoritmo_csv1','algoritmo'),('Temp_panel_C','Temp_panel_C'),('E_GMPP_barrido_IV_J','E_GMPP_barrido_IV_J'),('E_PV_capturada_J','E_PV_capturada_J'),('eta_E_pct','eta_E_pct'),('exploraciones_iniciadas','exploraciones_iniciadas'),('estado_final_controlador','estado_final_controlador'),('tau_95_s_csv1','tau_95_s')]
for q in log:
    a=byid[q['ensayo_id']]
    check(q['ensayo_id']+' / campaña',all(q[k]==a[v] for k,v in fields),'Coincidencia literal de 11 campos con CSV1.')
groups=Counter((q['perfil'],q['algoritmo_manuscrito']) for q in log)
check('35 grupos con cinco repeticiones',len(groups)==35 and set(groups.values())=={5},'Siete algoritmos por cinco perfiles.')

blocks=defaultdict(list)
for q in log:blocks[q['bloque_id']].append(q)
sweepmap={(q['Perfil'],q['Bloque_Repeticion']):q for q in sweeps}
check('25 bloques',len(blocks)==len(sweepmap)==25,'Cada bloque contiene siete algoritmos distintos.')
block_rows=[]
for bid,rows in sorted(blocks.items()):
    first=rows[0];key=(first['perfil'],first['bloque_repeticion']);s=sweepmap[key]
    check(bid+' / composición',len(rows)==len({q['algoritmo_manuscrito'] for q in rows})==7 and {int(q['orden_aleatorizado_en_bloque']) for q in rows}==set(range(1,8)),'Se conserva el orden documentado; su distribución no prueba por sí sola el generador aleatorio.')
    check(bid+' / energía GMPP',all(Decimal(q['E_GMPP_barrido_IV_J'])==Decimal(s['E_GMPP_Asignada_Bloque_J']) for q in rows),'Referencia compartida por los siete ensayos, conforme al registro 7.')
    pairs=[('Temp_Barrido_Pre_C','Temp_Barrido_Pre_C'),('Temp_Barrido_Post_C','Temp_Barrido_Post_C'),('Deriva_Pre_Post_Bloque_pct','Deriva_Pre_Post_Barrido_pct')]
    check(bid+' / barridos',all(Decimal(q[a])==Decimal(s[b]) for q in rows for a,b in pairs),'Temperaturas pre/post y deriva coinciden con el registro 7.')
    check(bid+' / rango térmico',min(Decimal(q['Temp_panel_C']) for q in rows)==Decimal(s['Temp_Corridas_Min_C']) and max(Decimal(q['Temp_panel_C']) for q in rows)==Decimal(s['Temp_Corridas_Max_C']),'Extremos de temperatura de las siete corridas.')
    ordered=sorted(rows,key=lambda q:int(q['orden_aleatorizado_en_bloque']))
    for q in ordered:
        start=datetime.fromisoformat(q['fecha_hora_inicio_utc5']);end=datetime.fromisoformat(q['fecha_hora_fin_utc5'])
        pre=datetime.fromisoformat(q['fecha_hora_barrido_pre_utc5']);post=datetime.fromisoformat(q['fecha_hora_barrido_post_utc5'])
        check(q['ensayo_id']+' / tiempos',pre<=start<end<=post and (end-start).total_seconds()==float(q['duracion_perfil_s']),'Hora UTC−05:00; duración coincidente con el perfil.')
        check(q['ensayo_id']+' / muestras esperadas',int(q['n_actualizaciones_2ms_esperadas'])==round(float(q['duracion_perfil_s'])/.002)+1,'Conteo programado con ambos extremos; no se interpreta como contador medido ni WCET.')
    check(bid+' / secuencia',all(datetime.fromisoformat(a['fecha_hora_fin_utc5'])<=datetime.fromisoformat(b['fecha_hora_inicio_utc5']) for a,b in zip(ordered,ordered[1:])),'Sin solapamientos de corridas dentro del bloque.')
    block_rows.append({'bloque_id':bid,'perfil':key[0],'repeticion':key[1],'corridas':7,'E_GMPP_J':s['E_GMPP_Asignada_Bloque_J'],'temperatura_y_deriva':'Coinciden con registro 7','hora_primera_corrida':ordered[0]['fecha_hora_inicio_utc5'],'hora_ultima_corrida':ordered[-1]['fecha_hora_fin_utc5']})

# The authors explicitly clarified that 1–7 are catalogue ordinals. These are
# not rewritten in the source. Serial IDs are parsed from the actual header.
serial_header=R/'firmware/MPPT_ESP32-S3_7_algoritmos/main/mppt_control.h'
enum_header=R/'firmware/MPPT_ESP32-S3_7_algoritmos/components/mppt/include/mppt.h'
serial={k:int(v) for k,v in re.findall(r'\b(MODE_\w+)\s*=\s*(\d+)',serial_header.read_text(encoding='utf-8'))}
internal={k:int(v) for k,v in re.findall(r'\b(MPPT_\w+)\s*=\s*(\d+)',enum_header.read_text(encoding='utf-8'))}
params={q['name']:q for q in json.loads((R/'reproducibilidad/configuracion/PARAMETROS_CONTROLADORES.json').read_text(encoding='utf-8'))}
names=[('P&O','PO','po_mppt'),('INC','INC','inc_mppt'),('Meng V/I','MENG_VI','meng_vi_mppt'),('Adaptive Meng','ADAPTIVE_MENG','adaptive_meng_mppt'),('P&O with probing','PO_WITH_PROBING','po_with_probing_mppt'),('Adaptive Meng with probing','ADAPTIVE_MENG_WITH_PROBING','adaptive_meng_with_probing_mppt'),('Adaptive Meng without periodic probing','ADAPTIVE_MENG_WITHOUT_PERIODIC_PROBING','adaptive_meng_without_probing_mppt')]
mapping=[]
for catalogue,(name,token,function) in enumerate(names,1):
    rows=[q for q in log if q['algoritmo_manuscrito']==name];cfg=params[name]['config']
    check(name+' / catálogo',len(rows)==25 and {int(q['modo_firmware_id']) for q in rows}=={catalogue},'Enumeración de bitácora aclarada por los autores; no corresponde al protocolo serie.')
    serial_id=serial['MODE_'+token];kind=internal['MPPT_'+token]
    check(name+' / despacho',serial_id-2==kind,'main/mppt_control.c transforma mode−MODE_PO al índice interno.')
    path='firmware/MPPT_ESP32-S3_7_algoritmos/components/mppt/src/'+function+'.c'
    check(name+' / fuente',all(q['archivo_fuente_c']==path for q in rows) and (R/path).is_file(),'Archivo C existente y asociado por nombre de estrategia.')
    check(name+' / MATLAB',all(q['nucleo_matlab_equivalente'].split(' (',1)[0]==('simulacion/nucleos_simulink/'+Path(params[name]['source']).name) for q in rows),'Núcleo MATLAB conservado y coincidente con el manifiesto de parámetros.')
    check(name+' / memoria-adaptación',all(int(q['M_memoria_cfg12'])==cfg[11] and int(q['A_adaptacion_cfg13'])==cfg[12] for q in rows),'cfg(12) y cfg(13) del manifiesto de configuración.')
    if name in ['P&O','INC']:needle='h=0.004'
    elif name=='Meng V/I':needle='k_VI=0.002'
    elif name=='Adaptive Meng':needle='kappa=0.032'
    elif name=='P&O with probing':needle='h=0.002'
    else:needle='kappa=0.024'
    check(name+' / ganancia-paso',all(needle in q['parametro_ajuste'] for q in rows),'Parámetro seleccionado conservado.')
    if 'probing' in name:
        check(name+' / sondeo',all(float(q['cfg10_periodo_sondeo_s'])==cfg[9] and int(q['S_sondeo_periodico'])==int(cfg[9]>0) for q in rows),'La desactivación afecta al sondeo periódico.')
    mapping.append({'algoritmo':name,'id_catalogo_csv8':catalogue,'id_serie_firmware':serial_id,'indice_interno_mppt_kind':kind,'archivo_c':path,'sha256_c':sha(R/path),'fuente_id_serie':str(serial_header.relative_to(R))})
final=params['Adaptive Meng with probing']['config'];ablated=params['Adaptive Meng without periodic probing']['config']
check('Ablación / configuración',[(i+1) for i,(a,b) in enumerate(zip(final,ablated)) if a!=b]==[10],'La única diferencia de configuración entre ambas variantes es cfg(10)=1/0.')
for name in ['Adaptive Meng with probing','Adaptive Meng without periodic probing']:
    rows=[q for q in log if q['algoritmo_manuscrito']==name]
    check(name+' / auditoría-retorno',all(q['F_retorno_acelerado']=='1' and q['cfg1_desactivar_retorno_acel']=='0' and q['cfg9_auditoria_y_recup']=='1' and float(q['periodo_auditoria_completa_s'])==6 for q in rows),'Los campos de habilitación no se interpretan como todo el vector cfg: la auditoría y recuperación permanecen activas.')
for rel in ['CMakeLists.txt','main/mppt_config.h','sdkconfig','dependencies.lock']:
    p=R/'firmware/MPPT_ESP32-S3_7_algoritmos'/rel
    check('Construcción / '+rel,p.is_file(),'Archivo de construcción o configuración conservado; no se ejecuta una nueva compilación ESP-IDF.')
check('Construcción / referencias del registro',all(q['config_build_archivos']=='firmware/MPPT_ESP32-S3_7_algoritmos/{CMakeLists.txt; main/mppt_config.h; sdkconfig; dependencies.lock}' for q in log),'Las 175 filas remiten al mismo conjunto de cuatro archivos existente.')
header=(R/'firmware/MPPT_ESP32-S3_7_algoritmos/main/mppt_config.h').read_text(encoding='utf-8')
check('Hardware / configuración',all(s in header for s in ['0x40','400000','0.01','160000000U','75000U','2000U']) and all(float(q['periodo_mppt_programado_ms'])==2 for q in log),'I2C, shunt, reloj MCPWM y periodo MPPT programados coinciden con la configuración conservada.')
check('PWM / frecuencia nominal',abs(160000000/2133-75011.72)<.01 and all('2133 ticks' in q['pwm_y_driver'] and '75011.72Hz' in q['pwm_y_driver'] for q in log),'Frecuencia calculada de los ticks configurados; no se presenta como medición de osciloscopio.')
git=json.loads((H/'referencia_git_verificada.json').read_text(encoding='utf-8'))
check('Git / referencia común',git['consulta_realizada'] and {q['commit_git_firmware'] for q in log}=={git['commit']},'Commit contrastado por API GitHub y por identidad de contenido de 85 archivos.')
for q in git['archivos_firmware']:check('Git / '+q['archivo'],sha(R/q['archivo'])==q['sha256'],'SHA-256 local y Git blob contrastados con el commit archivado.')
commit_time=datetime.fromisoformat(git['commit_fecha'].replace('Z','+00:00'))
check('Git / cronología',all(datetime.fromisoformat(q['fecha_hora_fin_utc5'])<commit_time for q in log),'El commit del 17/11/2026 es el depósito posterior de fuentes; no es una marca de grabación durante ensayos del 12–13/11.')

trace_map=read(D/'correspondencia_trazas.csv');tau_map={q['ensayo_id']:q for q in read(D/'metricas_recuperacion_rectificadas.csv')}
with_trace=[q for q in log if q['traza_2ms_disponible'].startswith('SI_')]
check('Trazas / ocho IDs',len(with_trace)==8 and {q['ensayo_id'] for q in with_trace}=={q['run_id'] for q in trace_map},'Solo ocho ensayos de repetición 3, en X1 y X3; los otros 167 conservan únicamente el resumen.')
for q in with_trace:
    samples=[s for s in traces if s['Perfil']==q['perfil']]
    col=q['columna_potencia_csv3']
    check(q['ensayo_id']+' / columna de traza',col in samples[0] and len(samples)==int(q['n_actualizaciones_2ms_esperadas']),'Columna y tamaño de serie existentes; no se reconstruyen señales ausentes.')
    id_column={'P_PO_004_W':'ID_PO_CSV1','P_MengVI_Plus_W':'ID_MengPlus_CSV1','P_Comb_Plus_W':'ID_Comb_CSV1','P_Comb_Plus_SinSondeo_W':'ID_SinSondeo_CSV1'}[col]
    check(q['ensayo_id']+' / identificador en CSV3',{s[id_column] for s in samples}=={q['ensayo_id']},'La columna de potencia elegida pertenece al mismo identificador de corrida en todas las muestras.')
    check(q['ensayo_id']+' / tau95',q['tau_95_s_verificado']==tau_map[q['ensayo_id']]['tau_95_rectificada_s'],'Coincidencia con la rectificación archivada; no se extrapola a ensayos sin traza.')
check('Curvas I–V',len(curves)==1500 and len({(q['Perfil'],q['Ventana_Tiempo_s']) for q in curves})==15,'Se conservan las 15 curvas de 100 puntos de la repetición 3.')
check('F20 / equivalencia archivada',json.loads((R/'reproducibilidad/evidencias/prueba_paquete_firmware.json').read_text(encoding='utf-8'))['rows']==434098,'La referencia de la bitácora es una prueba de lógica archivada, no una nueva medición física.')
check('Entradas originales intactas',before=={str(p.relative_to(R)):sha(p) for p in inputs},'La verificación solo escribe resultados derivados.')
write('comprobaciones_bitacora.csv',checks);write('bloques_verificados.csv',block_rows);write('correspondencia_ids_firmware.csv',mapping)
report={'archivo':str(SOURCE.relative_to(R)),'sha256':sha(SOURCE),'filas':175,'grupos':35,'bloques':25,'corridas_por_bloque':7,
 'comprobaciones':len(checks),'discrepancias':0,'todas_las_entradas_intactas':True,'archivos_fuente':before,
 'catalogo_y_protocolo_distintos':'Aclaración expresa de los autores recibida el 20/11/2026; CSV sin editar.',
 'firmware_git_archivos':len(git['archivos_firmware']),'commit':git['commit'],'commit_fecha':git['commit_fecha'],
 'trazas_completas':8,'corridas_sin_traza_completa':167,'nuevas_mediciones':0,'nuevas_simulaciones':0,'nueva_compilacion_ESP_IDF':False,
 'procedencia':'Los autores suministran la bitácora como exportación de registros conservados durante las mediciones. Se verifica su coherencia y vinculación con los archivos disponibles.',
 'supervision_temporal':'El texto Activa_sin_detencion_PWM se conserva como descripción de la ejecución declarada. El código main.c sí detiene PWM ante un fallo temporal. La bitácora no aporta WCET medido ni una prueba de ausencia de fallos de plazo.',
 'alcance':'La bitácora vincula ensayos, bloques, fuentes y configuraciones; no añade trazas de las 167 corridas restantes, WCET medido, binarios grabados ni lecturas automáticas de su huella.'}
(H/'verificacion_bitacora.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps({k:v for k,v in report.items() if k!='archivos_fuente'},ensure_ascii=False,indent=2))

