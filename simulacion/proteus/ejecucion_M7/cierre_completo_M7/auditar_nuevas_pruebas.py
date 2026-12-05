"""Comprueba portado y artefactos nuevos sin escribir ni alterar los originales.

No sustituye la ejecución de Proteus. Su salida no puede convertir un intento
fallido o no ejecutado en una validación eléctrica aprobada.
"""
from pathlib import Path
from hashlib import sha256
from struct import unpack_from
import csv,json,re
from littlefs import LittleFS,UserContext
from analizar_cierre_M7 import process
H=Path(__file__).resolve().parent
sha=lambda p:sha256(p.read_bytes()).hexdigest()

def embedded(binary):
    b=binary.read_bytes()
    for i in range(0x8000,0x9000,32):
        magic,kind,subtype,offset,size,label,_=unpack_from('<HBBII16sI',b,i)
        assert magic==0x50aa
        if kind==1 and subtype==0x83 and label.rstrip(b'\0')==b'vfs':break
    fs=LittleFS(context=UserContext(buffer=bytearray(b[offset:offset+size])),block_size=4096,
       block_count=size//4096,read_size=16,prog_size=16,cache_size=256,lookahead_size=32)
    out={}
    for filename in ['main.py','mppt_nucleo_c_equivalente.py']:
        with fs.open(filename,'rb') as f:out[filename]=f.read()
    fs.unmount();return out

def main():
    checks=[]
    def check(case,title,condition,value=None):
        checks.append(dict(prueba=case,criterio=title,cumple=bool(condition),evidencia=value))
    frozen=json.loads((H/'manifest_ejecuciones.json').read_text(encoding='utf-8'))['sha256']
    altered=[p for p,digest in frozen.items() if not (H/p).is_file() or sha(H/p)!=digest]
    check('Integridad','Artefactos originales de seis ejecuciones intactos',not altered,dict(archivos=len(frozen),alterados=altered))
    root=H.parents[3]
    baseline=json.loads((H/'integridad_originales_antes.json').read_text(encoding='utf-8'))
    authorized={'README.md','verificar_cumplimiento_M7.py','verificacion_proteus_M7.json','informe_verificacion_M7.json','INFORME_VERIFICACION_M7.md','matriz_verificacion_M7_6_ejes.csv'}
    altered=[];archived=[]
    prefix='simulacion/proteus/ejecucion_M7/'
    for p,digest in baseline.items():
        if p.startswith(prefix) and p[len(prefix):] in authorized:
            copy=H/'auditoria_previa'/Path(p).name
            if not copy.is_file() or sha(copy)!=digest:altered.append(p+' (copia histórica)')
            archived.append(p)
        elif not (root/p).is_file() or sha(root/p)!=digest:altered.append(p)
    check('Integridad','Datos científicos y ejecuciones previas preservados',not altered,dict(archivos=len(baseline),alterados=altered,derivados_actualizados_con_copia_historica=archived))
    prior=json.loads((H/'firmware_micropython/version_1/cotejo_micropython_vs_c.json').read_text(encoding='utf-8'))
    check('C/Python','Versión inicial conserva tres cotejos sin discrepancias',len(prior['controladores'])==3 and all(c['entradas']==20008 and c['discrepancias']==0 for c in prior['controladores']))
    cotejo=json.loads((H/'cotejo_micropython_vs_c.json').read_text(encoding='utf-8'))
    for c in cotejo['controladores']:
        check('C/Python',c['controlador']+' 0/20008',c['entradas']==20008 and c['discrepancias']==0,c)
    preparation=json.loads((H/'preparacion_pruebas.json').read_text(encoding='utf-8'))
    cases={}
    for top in sorted(H.glob('P[1-6]_*')):
        if not top.is_dir():continue
        case=top.name[:2]
        p=top/'temporizacion_final' if case=='P5' else top
        result=process(p);result['carpeta_evidencia']=p.relative_to(H).as_posix();cases[case]=result
        row=next(x for x in preparation if x['prueba']==top.name).copy()
        if case=='P5':
            row['proyecto']='Boost_P5_Final.pdsprj'
            row['sha256_binario']=json.loads((p/'preparacion.json').read_text(encoding='utf-8'))['sha256_binario']
        data=embedded(p/'ESP32_mppt_po_promediado.merged.bin')
        for filename,contents in data.items():
            check(case,'Fuente exacta en LittleFS: '+filename,contents==(p/filename).read_bytes(),sha256(contents).hexdigest())
        versions=[H/'firmware_micropython/mppt_nucleo_c_equivalente.py',H/'firmware_micropython/version_1/mppt_nucleo_c_equivalente.py']
        check(case,'Núcleo con versión cotejada con C',any((p/'mppt_nucleo_c_equivalente.py').read_bytes()==v.read_bytes() for v in versions),sha(p/'mppt_nucleo_c_equivalente.py'))
        check(case,'Imagen preparada sin cambios posteriores',sha(p/'ESP32_mppt_po_promediado.merged.bin')==row['sha256_binario'])
        check(case,'Proyecto editable conservado',(p/row['proyecto']).is_file())
        check(case,'Ejecución real con UART',result.get('n_tramas',0)>1,result)
        if result.get('n_tramas',0)<=1:continue
        log=next(p.glob('esp32model_ESP*.log')).read_text(encoding='utf-8')
        check(case,'Ruta de imagen cargada identifica esta prueba',p.name in log and 'ESP32_mppt_po_promediado.merged.bin' in log)
        check(case,'Sin excepción de MicroPython','Traceback (most recent call last)' not in log)
        motor=next(p.glob('etree-esp32_ESP*.log')).read_text(encoding='utf-8')
        check(case,'PWM real del motor 74906 Hz','74906 Hz' in motor)
        check(case,'Osciloscopio virtual archivado',any(p.glob('osciloscopio*.png')))
        check(case,'Netlist compilada por Proteus',(p/'netlist_MCP.json').is_file())
        if case in ['P3','P4','P5']:
            check(case,'Supervisor completo activo',{'0','4','3'}<=set(result['estados']),result['estados'])
            dt=result['periodo_actualizacion_us']
            if case=='P5':
                check(case,'Consigna nominal 2 ms en reloj emulado',1900<=dt[0]<=2100 and 1900<=dt[1]<=2100,dt)
            elif case=='P3':
                check(case,'Limitación temporal de versión interpretada documentada',result['compute_max_us']>2000,dict(periodos=dt,compute_max_us=result['compute_max_us'],nota='P5 evalúa por separado la optimización de índices y emisor nativo. P3 no certifica cumplimiento de plazo.'))
            else:
                check(case,'Periodos de prueba funcional registrados, sin certificar plazo',0<dt[0]<=dt[1],dt)
        if case=='P4':
            for label in ['antes_20ohm','carga_30ohm','retorno_20ohm']:
                w=result['ciclo_carga'][label]
                check(case,'Ventana de recuperación '+label,w.get('disponible') and w.get('P_media_integrada_W',0)>48,w)
        if case=='P6':
            check(case,'Exploración y confirmación efectivamente observadas',{'1','2','3'}<=set(result['estados']) and result['eventos_sondeo_max']>0,result['estados'])
            check(case,'Mayor potencia capturada tras exploración',result['ultimos_100ms'].get('P_media_integrada_W',0)>14.5,result['ultimos_100ms'])
    out=dict(resultado='CONCILIADO' if all(x['cumple'] for x in checks) else 'INCOMPLETO O DISCREPANCIAS',
             criterios=len(checks),aprobados=sum(x['cumple'] for x in checks),comprobaciones=checks,pruebas=cases,
             limite_equivalencia='Cotejo numérico C/CPython del módulo puro en PC; no identidad bit a bit de la aritmética MicroPython del ESP32 ni WCET físico.',
             sha256={p.relative_to(H).as_posix():sha(p) for p in sorted(H.rglob('*')) if p.is_file() and
                p.name not in ['auditoria_nuevas_pruebas.json'] and not p.name.endswith(('.workspace','.pyc')) and 'auditoria_previa' not in p.parts})
    (H/'auditoria_nuevas_pruebas.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(resultado=out['resultado'],criterios=len(checks),aprobados=out['aprobados'],fallos=[x for x in checks if not x['cumple']]),ensure_ascii=False,indent=2))
    return 0 if all(x['cumple'] for x in checks) else 1
if __name__=='__main__':raise SystemExit(main())
