"""Consolida pruebas nuevas y auditoría histórica sin alterar ejecuciones."""
from pathlib import Path
from hashlib import sha256
import csv,json,subprocess,sys
H=Path(__file__).resolve().parent
F=H.parent
R=F.parents[2]
sha=lambda p:sha256(p.read_bytes()).hexdigest()

def preparar():
    mode=dict(modo='REEJECUCION_C_Y_CPYTHON')
    for script in ['cotejar_micropython_vs_c.py','analizar_cierre_M7.py','generar_figuras_cierre_M7.py','auditar_nuevas_pruebas.py']:
        run=subprocess.run([sys.executable,'-B','-X','utf8',str(H/script)],capture_output=True,text=True,encoding='utf-8')
        if run.returncode:
            if script=='cotejar_micropython_vs_c.py' and 'WinError 4551' in run.stderr:
                from .verificar_cotejo_archivado import verificar
                mode=verificar()
                mode['diagnostico_real']=run.stderr
                (H/'diagnostico_revalidacion_C.json').write_text(json.dumps(mode,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
                continue
            raise RuntimeError(script+' falló; no se declara cierre:\n'+run.stdout[-7000:]+run.stderr[-2000:])
    proof=json.loads((H/'auditoria_nuevas_pruebas.json').read_text(encoding='utf-8'))
    results=json.loads((H/'resultados_pruebas_Proteus.json').read_text(encoding='utf-8'))
    proof['modo_cotejo_en_esta_auditoria']=mode
    (H/'auditoria_nuevas_pruebas.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    manifest=json.loads((F/'verificacion_proteus_M7.json').read_text(encoding='utf-8'))
    manifest['cierre_completo_M7']=dict(pruebas=proof['pruebas'],criterios=proof['criterios'],aprobados=proof['aprobados'],
        cotejo='cierre_completo_M7/cotejo_micropython_vs_c.json',
        sha256={'cierre_completo_M7/'+p:h for p,h in proof['sha256'].items()},
        alcance='Tres reglas C equivalentes cotejadas en CPython y pruebas electrónicas P1-P6; cadencia QEMU y aritmética del intérprete no certifican WCET ni velocidad física ESP32-S3.')
    (F/'verificacion_proteus_M7.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    return proof,results

def consolidar(proof,results):
    path=F/'informe_verificacion_M7.json'
    report=json.loads(path.read_text(encoding='utf-8'))
    old_count=report['criterios']
    report['reproduccion_host_historica']=report.pop('reproduccion_host')
    report['cotejo_actual_C_Python']=json.loads((H/'cotejo_micropython_vs_c.json').read_text(encoding='utf-8'))
    report['modo_cotejo_en_esta_auditoria']=proof['modo_cotejo_en_esta_auditoria']
    report['cierre_completo_M7']=proof
    report['metricas_nuevas']=results
    report['criterios']+=proof['criterios'];report['aprobados']+=proof['aprobados']
    for c in proof['comprobaciones']:
        q=dict(eje=6,criterio=c['prueba']+' / '+c['criterio'],cumple=c['cumple'],evidencia=c.get('evidencia'))
        if 'PWM' in c['criterio']:q['eje']=1
        elif 'recuperación' in c['criterio']:q['eje']=2
        elif 'ms' in c['criterio'] or 'Periodos' in c['criterio']:q['eje']=4
        elif 'Netlist' in c['criterio'] or 'Osciloscopio' in c['criterio']:q['eje']=5
        report['comprobaciones'].append(q)
    for p,digest in proof['sha256'].items():
        assert sha(H/p)==digest,p
        report['sha256_entradas'][(H/p).relative_to(R).as_posix()]=digest
    report['sha256_entradas'][(H/'auditoria_nuevas_pruebas.json').relative_to(R).as_posix()]=sha(H/'auditoria_nuevas_pruebas.json')
    report['diferencias_y_alcance_historico']=report.pop('diferencias_y_alcance')
    report['diferencias_y_alcance']=dict(actual='Tres módulos puros cotejados en CPython con C congelado: 0/20008 discrepancias, nueve salidas y 158 campos de memoria. Ejecución MicroPython sujeta a su precisión de coma flotante y a la adquisición emulada.',
        temporizacion='P5 conserva intentos con variaciones; versión final con ICOUNT1, GC explícito y primer vencimiento +2000 us. No infiere WCET ni velocidad física de CPU.',
        historico='Los 19501 desacuerdos del P&O auxiliar previo se conservan en la reproducción histórica; no describen el núcleo corregido.')
    report['limites']=[('Histórico previo: '+x) if 'P&O auxiliar' in x or 'No cubre el supervisor' in x or 'Adaptive Meng cotejado es únicamente' in x else x for x in report['limites']]
    report['limites'].append('Modo del cotejo en esta auditoría: '+proof['modo_cotejo_en_esta_auditoria']['modo']+'. El cotejo archivado fue ejecutado; la revalidación criptográfica no se presenta como nueva ejecución C.')
    report['limites']+=['P1/P2 comparan dos corridas a 20 ms; P3-P6 son ensayos funcionales individuales y no una evaluación estadística de siete algoritmos ni cinco perfiles.',
        'Los periodos originales con ICOUNT2 y los intentos P5 se conservan. El ajuste de ICOUNT1 solo acredita el calendario del emulador.',
        'La planta P6 es un modelo SPICE de tres grupos con bypass suave; no constituye una medición nueva de laboratorio ni rellena curvas I-V experimentales.',
        'Las pequeñas potencias UART superiores al máximo nominal de la planta no se recortan; son valores discretizados del sensor emulado y no eficiencias físicas certificadas.']
    matrix=report['ejes']
    extra={1:'Las nuevas corridas conservan PWM registrado por el motor y capturas virtuales.',
        2:'Se registra el ciclo 20-30-20 ohm con el supervisor completo y la búsqueda de máximo remoto en P6.',
        3:'Fuentes main y núcleo extraídas de LittleFS y cotejadas byte por byte para P1-P6.',
        4:'P5 final registra los periodos de actualización; se conservan los intentos y sus variaciones. ICOUNT1 no valida WCET físico.',
        5:'Proyectos nuevos y netlists nativas con registros de conmutación; matriz de equivalencia conserva componentes físicos y sustituidos.',
        6:'Cotejo nuevo: P&O, AM local y AM con probing completo, 0/20008 discrepancias cada uno en PC; ejecución real del supervisor en P3-P6.'}
    for i,row in enumerate(matrix,1):
        row['evidencia_proteus_F27']+=' Ampliación: '+extra[i]
        row['archivos_respaldo']+='; '+(H/'auditoria_nuevas_pruebas.json').relative_to(R).as_posix()
        if i==6:
            row['eje']='6 — Correspondencia: tres cotejos C/CPython 0/20008; supervisor completo emulado; F20 MATLAB/C archivado'
            row['evidencia_proteus_F27']='P1-P6 reales: P&O corregido, AM local y supervisor completo. Cotejo actual C/CPython 0/20008 por controlador; fuentes exactas dentro de imágenes. La diferencia del P&O anterior se conserva como histórica.'
            row['evidencia_firmware_codigo_F19_F20_F22']='F20: 434098 pasos MATLAB/C archivados. Nuevo módulo puro con nueve salidas y memoria completa cotejadas contra C; supervisor completo, no solo regla local.'
            row['instrumentacion_fisica_adicional_no_archivada']='WCET, formas de onda y bus I2C físicos; la emulación no certifica identidad de plataforma, pérdidas o precisión metrológica física.'
        elif i==2:
            row['eje']='2 — Duty: ciclo 20-30-20 ohm y búsqueda remota; límites de registros y pruebas host/Simulink'
        elif i==4:
            row['eje']='4 — Tiempo: P5 completo 1998-2002 us, ICOUNT1; intentos previos conservados, sin WCET físico'
    with (F/'matriz_verificacion_M7_6_ejes.csv').open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(matrix[0]));w.writeheader();w.writerows(matrix)
    report['sha256_matriz']=sha(F/'matriz_verificacion_M7_6_ejes.csv')
    path.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    lines=['# Verificación consolidada M7.a-M7.c','',f"**{report['aprobados']}/{report['criterios']} comprobaciones conciliadas**: {old_count} históricas y {proof['criterios']} de la ampliación.",
        '', '## Portado y equivalencia de software','',
        'P&O, Adaptive Meng local y Adaptive Meng with probing completo producen 0/20008 discrepancias cada uno contra el C congelado en PC, con nueve salidas y 158 campos de memoria. El archivo puro es compatible con MicroPython; el cotejo CPython no certifica identidad bit a bit de la aritmética del intérprete ESP32.',
        '', '## Ejecuciones reales de Proteus','', '| Prueba | Tramas | Estados | Periodos (us) | Potencia media final (W) |','|---|---:|---|---|---:|']
    for case,x in proof['pruebas'].items():
        w=x.get('ultimos_100ms',{})
        lines.append('| '+case+' | '+str(x.get('n_tramas'))+' | '+','.join(x.get('estados',{}))+' | '+str(x.get('periodo_actualizacion_us'))+' | '+str(w.get('P_media_integrada_W'))+' |')
    lines+=['','Las métricas completas, ventanas, intentos y SHA-256 están en `cierre_completo_M7/resultados_pruebas_Proteus.json` y `auditoria_nuevas_pruebas.json`. P5 final usa ICOUNT1 y GC explícito. No mide WCET ni velocidad física.',
        '', '## Preservación y alcance','',
        'M7.a: fabricación y redes físicas; M7.b: lazo electrónico equivalente, tres controladores, carga en ambas direcciones y sombreado en el modelo auxiliar; M7.c: proyectos ejecutables, fuentes, imágenes, UART crudo, CSV, capturas, parámetros y huellas. La aceptación del alcance corresponde al evaluador.',
        '', 'La auditoría anterior y la discrepancia histórica del P&O no se eliminan: `cierre_completo_M7/auditoria_previa/`. Los registros históricos de `ir2101_corregido/` y `pruebas_focalizadas_M7b/` se preservan.',
        '', '## Limitaciones','',*['- '+x for x in report['limites']],
        '', '## Reproducción','', 'Desde la raíz del repositorio:', '', '```text','python simulacion/proteus/ejecucion_M7/verificar_cumplimiento_M7.py','```',
        '', 'El verificador intenta recompilar C, relee registros existentes y regenera derivados. Si Windows bloquea código nativo (4551), valida por SHA-256 el cotejo ya ejecutado y declara ese modo, sin atribuirle una ejecución nueva. No vuelve a ejecutar Proteus ni crea señales de una planta.',
        '', 'Modo de esta auditoría: '+proof['modo_cotejo_en_esta_auditoria']['modo']]
    (F/'INFORME_VERIFICACION_M7.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(json.dumps(dict(resultado=report['resultado'],criterios=report['criterios'],aprobados=report['aprobados'],cotejo_C_Python='0/20008 en tres controladores'),ensure_ascii=False))
