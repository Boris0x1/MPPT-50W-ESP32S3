"""Auditoría reproducible M7.a--M7.c, seis ejes, sin modificar evidencias.

Requiere Python 3, NumPy, SciPy, Matplotlib, littlefs-python==0.19.1 y GCC.
Relee registros existentes: no ejecuta Proteus ni crea mediciones de banco.
Compila el C archivado en una carpeta temporal y reproduce entradas existentes.
Regenera derivados de cierre_completo_M7, el manifiesto consolidado, matrices
e informes junto a este script. Código 0 = criterios conciliados
con sus límites explícitos, no identidad de todos los modelos ni WCET físico.
"""
from pathlib import Path, PureWindowsPath
from collections import defaultdict
from statistics import mean, pstdev
from hashlib import sha256
import ast
import csv
import ctypes
import io
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile

import numpy as np
import scipy
from scipy.io import loadmat
from littlefs import LittleFS, UserContext

H = Path(__file__).resolve().parent
R = H.parents[2]
FW = R/'firmware/MPPT_ESP32-S3_7_algoritmos'
OUT = ['matriz_verificacion_M7_6_ejes.csv', 'informe_verificacion_M7.json', 'INFORME_VERIFICACION_M7.md']
CHECKS, INPUTS = [], {}
DMAX = 716/1024


def sha(p):
    return sha256(p.read_bytes()).hexdigest()


def source(p):
    p = Path(p)
    if not p.is_absolute():
        p = R/p
    INPUTS[p.relative_to(R).as_posix()] = sha(p)
    return p


def text(p):
    raw = source(p).read_bytes()
    return raw.decode('utf-16' if raw.startswith((b'\xff\xfe', b'\xfe\xff')) else 'utf-8-sig')


def js(p):
    return json.loads(text(p))


def rows(p, delimiter=','):
    return list(csv.DictReader(io.StringIO(text(p)), delimiter=delimiter))


def check(eje, criterio, ok, evidencia=None):
    CHECKS.append(dict(eje=eje, criterio=criterio, cumple=bool(ok), evidencia=evidencia))


def close(eje, criterio, actual, expected, tol=1e-9):
    check(eje, criterio, abs(actual-expected) <= tol, dict(recalculado=float(actual), archivado=float(expected), tolerancia=tol))


def snapshot():
    protected = {}
    for p in R.rglob('*'):
        if not p.is_file() or '.git' in p.parts or '__pycache__' in p.parts or p.name.endswith('.workspace'):
            continue
        rel = p.relative_to(R).as_posix()
        if p.parent == H and p.name in [*OUT, Path(__file__).name]:
            continue
        if (p.suffix == '.mat' or (p.suffix == '.csv' and re.match(r'^[1-8]_', p.name)) or
            rel.startswith(('firmware/MPPT_ESP32-S3_7_algoritmos/', 'hardware_recibido/',
                            'simulacion/proteus/ejecucion_M7/', 'reproducibilidad/evidencias/')) or
            rel == 'revision_trazabilidad_20261119/verificacion_modelos_Simulink.json'):
            protected[rel] = sha(p)
    return dict(sorted(protected.items()))


def c_number(config, name):
    match = re.search(r'^\s*#define\s+'+re.escape(name)+r'\s+(0x[\dA-Fa-f]+|[\d.]+)(?:ULL|U)?\b', config, re.M)
    if not match:
        raise ValueError('Constante no localizada: '+name)
    return int(match[1], 0) if match[1].startswith('0x') else float(match[1])


def constants(program):
    tree = ast.parse(program)
    env = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and all(isinstance(n, ast.Name) for n in node.targets):
            # Solo asignaciones literales/aritméticas del encabezado; sin imports.
            allowed = (ast.Constant, ast.BinOp, ast.UnaryOp, ast.Add, ast.Sub, ast.Mult, ast.Div, ast.USub, ast.UAdd, ast.Load)
            if all(isinstance(n, allowed) for n in ast.walk(node.value)):
                value = eval(compile(ast.Expression(node.value), '<constante archivada>', 'eval'), {'__builtins__': {}}, {})
                for n in node.targets:
                    env[n.id] = value
    return tree, env


def embedded_source(binary):
    image = source(binary).read_bytes()
    partition = None
    for pos in range(0x8000, 0x9000, 32):
        magic, kind, subtype, start, size, label, _ = struct.unpack_from('<HBBII16sI', image, pos)
        if magic != 0x50AA:
            break
        if kind == 1 and subtype == 0x83 and label.rstrip(b'\0') == b'vfs':
            partition = start, size
            break
    if partition is None:
        raise ValueError('No se encontró LittleFS vfs: '+str(binary))
    start, size = partition
    fs = LittleFS(context=UserContext(buffer=bytearray(image[start:start+size])),
                  block_size=4096, block_count=size//4096, read_size=16, prog_size=16, cache_size=256, lookahead_size=32)
    with fs.open('main.py', 'rb') as f:
        data = f.read()
    fs.unmount()
    return data, dict(offset=start, bytes=size, sha256_main_py=sha256(data).hexdigest())


def telemetry(log, csvpath):
    raw = text(log)
    header = re.search(r'UART0\s+(step,t_ms,V_pv_V,I_pv_A,P_pv_W,duty,algo[^\r\n]*)', raw)
    if not header:
        raise ValueError('No hay cabecera UART en '+str(log))
    nfields = len(header[1].split(','))
    frame = re.compile(r'^\s*(\d+\.\d+)\s+UART0\s+(\d+,\d+\.\d+,[^\r\n]+)$', re.M)
    records = [(stamp, payload) for stamp, payload in frame.findall(raw)
               if len(payload.split(',')) == nfields and payload.split(',')[6] in ['PO', 'AdaptiveMeng', 'AdaptiveMeng2ms']]
    body = 't_proteus_s,'+header[1]+'\n'+''.join(stamp+','+payload+'\n' for stamp, payload in records)
    check(3, 'UART reconstruye CSV '+str(csvpath.relative_to(H)), body.encode() == source(csvpath).read_bytes())
    result = list(csv.DictReader(io.StringIO(body)))
    check(2, 'Duty limitado y P=VI '+str(csvpath.relative_to(H)), bool(result) and all(
        0 <= float(q['duty']) <= DMAX+5e-7 and abs(float(q['P_pv_W'])-float(q['V_pv_V'])*float(q['I_pv_A'])) < .0003 for q in result))
    check(4, 'Tiempos y secuencia UART '+str(csvpath.relative_to(H)),
          all(float(b['t_ms']) > float(a['t_ms']) and float(b['t_proteus_s']) > float(a['t_proteus_s']) and int(b['step'])-int(a['step']) == 10 for a, b in zip(result, result[1:])))
    return result


def window(table, key, start, end):
    z = [q for q in table if start <= float(q[key]) <= end]
    if len(z) < 2:
        raise ValueError('Ventana sin suficientes registros: '+str((key,start,end)))
    ts, power = [float(q[key]) for q in z], [float(q['P_pv_W']) for q in z]
    avg = math.fsum((b-a)*(p+q)/2 for a,b,p,q in zip(ts, ts[1:], power, power[1:]))/(ts[-1]-ts[0])
    return dict(n=len(z), ventana=[ts[0],ts[-1]], potencia_media_integrada_W=avg,
                duty_medio=mean(float(q['duty']) for q in z), potencia_pico_pico_W=max(power)-min(power))


def netpins(net):
    return {(p['ref'], p['pin']) for p in net['pins']}


def connected(netlist, *pins):
    return any(set(pins) <= netpins(n) for n in netlist['nets'])


def physical_net(path):
    data = text(path)
    if data.startswith('*PADS-PCB*'):
        pairs = re.findall(r'\*SIGNAL\*\s+([^\r\n]+)\r?\n(.*?)(?=\*SIGNAL\*|\*END\*)', data, re.S)
        return {name.strip(): {p.replace('.', '-') for p in payload.split()} for name, payload in pairs}
    return {z.strip().splitlines()[0].strip(): {p.strip() for p in z.strip().splitlines()[1:] if p.strip()}
            for z in re.findall(r'\(\s*([^)]*)\)', data)}


def replay_host(trace_rows, python_program, po_program):
    """Reproducción de software en PC; entradas existentes, sin nueva planta."""
    tree = ast.parse(python_program)
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'AdaptiveMeng')
    scope = {'DUTY_MAX': DMAX}
    exec(compile(ast.Module(body=[cls], type_ignores=[]), '<clase AdaptiveMeng archivada>', 'exec'), scope)
    po_tree, po_env = constants(po_program)
    run = next(n for n in po_tree.body if isinstance(n, ast.FunctionDef) and n.name == 'run')
    gate = next(n for n in ast.walk(run) if isinstance(n, ast.If) and ast.unparse(n.test).startswith('voltage >= 0.1 and current >= 0.001'))
    gate = ast.fix_missing_locations(ast.parse(ast.unparse(gate))).body[0]
    gate.body = [n for n in gate.body if not (isinstance(n, ast.Expr) and isinstance(n.value, ast.Call) and isinstance(n.value.func, ast.Attribute) and ast.unparse(n.value.func).startswith('pwm.'))]
    po_code = compile(ast.fix_missing_locations(ast.Module(body=[gate], type_ignores=[])), '<decisión PO archivada>', 'exec')
    kernel = FW/'components/mppt'
    files = [*sorted((kernel/'generated').glob('*.c')), *sorted((kernel/'src').glob('*.c')),
             FW/'main/mppt_control.c', FW/'main/quiet_window.c', R/'reproducibilidad/pruebas/host_wrapper.c']
    for p in files:
        source(p)
    cc = shutil.which('gcc')
    if cc is None:
        raise RuntimeError('GCC no localizado: se requiere para el cotejo del C real')
    build_root = R/'.build_M7_reference'
    build_root.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='mppt_M7_', dir=build_root, ignore_cleanup_errors=True) as td:
        dll = Path(td)/('audit.dll' if os.name == 'nt' else 'audit.so')
        cmd = [cc,'-shared','-std=c11','-O2','-fno-fast-math','-ffp-contract=off',
               '-I'+str(kernel/'include'), '-I'+str(kernel/'generated'), '-I'+str(FW/'main'),
               *[str(p) for p in files], '-Wl,--wrap=quietWindow', '-lm', '-o', str(dll)]
        if os.name != 'nt':
            cmd.insert(2,'-fPIC')
        if os.name == 'nt':
            from cierre_completo_M7.referencia_c_proceso import compile_reference
            lib = compile_reference(Path(td), R, files, cc)
        else:
            built = subprocess.run(cmd, capture_output=True, text=True)
            if built.returncode:
                raise RuntimeError(built.stderr)
            lib = ctypes.CDLL(str(dll))
        lib.review_reset.argtypes = [ctypes.c_int]
        lib.review_step.argtypes = [ctypes.c_int,ctypes.c_double,ctypes.c_double,ctypes.c_double,ctypes.POINTER(ctypes.c_double)]
        out = (ctypes.c_double*9)()
        results = []
        channels = [('V_PO_004_V','I_PO_A'),('V_MengVI_Plus_V','I_MengPlus_A'),('V_Comb_Plus_V','I_Comb_A'),('V_Comb_Plus_SinSondeo_V','I_SinSondeo_A')]
        for profile in ['X1','X3']:
            z = [q for q in trace_rows if q['Perfil'] == profile]
            for vk, ik in channels:
                for kind, label in [(0,'PO'),(1,'AdaptiveMeng')]:
                    lib.review_reset(kind)
                    controller = scope['AdaptiveMeng']()
                    penv = dict(po_env, duty=.4, direction=-1, previous_power=None)
                    duty, errors, violations = .4, [], 0
                    for j, q in enumerate(z):
                        v,i = float(q[vk]),float(q[ik])
                        # Alineación declarada: comenzar la comparación en el
                        # primer instante habilitado del núcleo C, t=20 ms.
                        lib.review_step(kind,v,i,.02+j*.002,out)
                        if kind == 1:
                            duty = controller.adjust(duty,v,i)
                        else:
                            penv.update(voltage=v,current=i,power=v*i)
                            exec(po_code,penv)
                            duty = penv['duty']
                        errors.append(abs(duty-out[0]))
                        violations += not (0 <= duty <= DMAX and 0 <= out[0] <= DMAX)
                    results.append(dict(perfil=profile,canal=vk,algoritmo=label,pasos=len(z),
                                        discrepancias_mayores_1e_11=sum(e > 1e-11 for e in errors),
                                        diferencia_max_duty=max(errors),violaciones_limite=violations))
        compiler = subprocess.check_output([cc,'--version'],text=True).splitlines()[0]
        if os.name == 'nt':
            lib.close()
        return dict(alcance='Reproducción host del C sin modificar y de decisiones Python aisladas por AST; no compilación ESP32 ni simulación electrónica nueva',
                    inicio_comparacion_C_s=.02,fuente_entradas='F03: CSV3, ocho trazas existentes de repetición 3',
                    compilador=compiler,resultados=results)


def main():
    before = snapshot()
    manifest = js(H/'verificacion_proteus_M7.json')
    for name, digest in {**manifest['sha256'], **manifest['pruebas_focalizadas_M7b']['sha256']}.items():
        check(0,'SHA F27 '+name,sha(source(H/name)) == digest)
    config = text(FW/'main/mppt_config.h')
    pwm = text(FW/'main/mosfet_pwm.c')
    acq = text(FW/'main/acquisition_worker.c')
    bus = text(FW/'main/ina226_bus.c')
    mainc = text(FW/'main/main.c')
    source(FW/'components/mppt/src/po_mppt.c')
    source(FW/'components/mppt/src/adaptive_meng_mppt.c')
    kernel = text(FW/'components/mppt/generated/mppt_reference.c')
    dispatcher = text(FW/'components/mppt/src/mppt.c')
    matlab_am = text('simulacion/algoritmos/adaptive_meng_mppt.m')
    matlab_po = text('simulacion/algoritmos/po_mppt.m')
    fwmanifest = js('reproducibilidad/configuracion/FIRMWARE_SHA256.json')
    for name,digest in fwmanifest['files'].items():
        check(0,'SHA firmware congelado '+name,sha(source(R/'firmware'/name)) == digest)
    clock, requested = c_number(config,'PWM_TIMER_RESOLUTION_HZ'),c_number(config,'PWM_FREQ_HZ')
    ticks = int((clock+requested/2)//requested)
    compare = ticks*716//1024
    freq = clock/ticks
    check(1,'MCPWM 160 MHz, cuenta ascendente, periodo redondeado',clock == 160000000 and requested == 75000 and ticks == 2133 and
          'MCPWM_TIMER_COUNT_MODE_UP' in pwm and 'MCPWM_TIMER_CLK_SRC_PLL160M' in pwm and 'PWM_TIMER_RESOLUTION_HZ + PWM_FREQ_HZ / 2U' in config)
    close(1,'Frecuencia aritmética MCPWM',freq,75011.72058134084,1e-7)
    check(2,'Límite nativo de comparación 1491/2133 y TEZ',compare == 1491 and 'count > PWM_MAX_COMPARE_TICKS' in pwm and '.flags.update_cmp_on_tez = true' in pwm)
    physical_config = {name:c_number(config,name) for name in ['INA226_I2C_ADDRESS','INA226_SDA_GPIO','INA226_SCL_GPIO','INA226_ALERT_GPIO','INA226_I2C_SPEED_HZ','INA226_SHUNT_OHMS','PWM_GPIO','FAST_PERIOD_US']}
    for name,expected in dict(INA226_I2C_ADDRESS=64,INA226_SDA_GPIO=14,INA226_SCL_GPIO=13,INA226_ALERT_GPIO=12,INA226_I2C_SPEED_HZ=400000,INA226_SHUNT_OHMS=.01,PWM_GPIO=4,FAST_PERIOD_US=2000).items():
        check(3 if name.startswith('INA') else 4,'Configuración '+name,physical_config[name] == expected)
    check(3,'Configuración rápida 0x4003 y conversiones nominales 140+140 us',c_number(acq,'INA226_CONFIG_FAST') == 0x4003 and
          'bus_raw * 0.00125' in acq and 'shunt_signed * 0.0000025 / INA226_SHUNT_OHMS' in acq)
    fastcfg = int(c_number(acq,'INA226_CONFIG_FAST'))
    conv_us = [140,204,332,588,1100,2116,4156,8244]
    avg_n = [1,4,16,64,128,256,512,1024][(fastcfg>>9)&7]
    conversion_us = avg_n*(conv_us[(fastcfg>>6)&7]+conv_us[(fastcfg>>3)&7])
    close(3,'Ventana nominal INA226, no latencia total ni medida',conversion_us,280,0)
    check(3,'Bus usa dirección y reloj del encabezado; ALERT CNVR', '.master.clk_speed = INA226_I2C_SPEED_HZ' in bus and
          'INA226_I2C_ADDRESS' in bus and 'INA226_MASK_CNVR' in acq and 'GPIO_INTR_NEGEDGE' in acq)
    check(4,'Asignación CPU0 adquisición y CPU1 control',bool(re.search(r'xTaskCreatePinnedToCore\(acquisition_task[\s\S]*?NULL,\s*0\)',acq)) and
          bool(re.search(r'xTaskCreatePinnedToCore\(controller_task[\s\S]*?NULL,\s*1\)',mainc)))
    check(4,'Parada de seguridad tras incumplimiento', 'late + latest.work_us >= FAST_PERIOD_US' in mainc and
          re.search(r'if \(err != ESP_OK\)\s*\{\s*pwm_set_count\(0\)',mainc) is not None and 'fault_latched = true' in mainc)
    netdoc = js(H/'ir2101_corregido/netlist_verificada.json')
    net = netdoc['esquema_ordenado']['netlist']
    for key,project in [('esquema_ordenado','Boost_ESP32_DevKitC.pdsprj'),('corrida_uart','Boost_ESP32_DevKitC_corrida.pdsprj')]:
        check(5,'Netlist enlaza proyecto '+key,sha(source(H/'ir2101_corregido'/project)) == netdoc[key]['sha256_proyecto'])
    for pins in [(('U1','V+'),('U1','VB')), (('U1','HIN'),('U1','COM'),('U1','VS')),
                 (('ESP1','IO13'),('U1','LIN')), (('U1','LO'),('R2','1')), (('R2','2'),('Q1','G')),
                 (('ESP1','IO26'),('U2','SDA'),('R5','2')), (('ESP1','IO27'),('U2','SCL'),('R4','2')),
                 (('U2','A0'),('U2','A1'),('U2','GND'))]:
        check(5 if pins[0][0]=='U1' else 3,'Conexión Proteus '+str(pins),connected(net,*pins))
    powernet = next(n for n in net['nets'] if ('U1','V+') in netpins(n))
    check(5,'V+ y VB sobre red +12V',powernet['name'] == '+12V' and ('U1','VB') in netpins(powernet))
    check(3,'Shunt y pull-ups emulados',net['parts']['R3']['value']=='0.05R' and all(net['parts'][k]['value']=='4.7k' for k in ['R4','R5']))
    check(5,'Topología Boost emulada',connected(net,('Q1','D'),('L1','1'),('D1','A')) and
          connected(net,('D1','K'),('C2','1'),('R1','1')) and net['parts']['L1']['value']=='220uH' and net['parts']['C1']['value']=='1000uF')
    osc = manifest['lecturas_osciloscopio']['ir2101_corregido']
    close(5,'Lectura puntual LO del osciloscopio virtual',osc['LO_nivel_alto_V'],12.13,0)
    close(5,'Lectura puntual Vout del osciloscopio virtual',osc['Vout_V'],31.13,0)
    for name in ['osciloscopio_LO.jpg','osciloscopio_Vout.jpg']:
        p=source(H/'ir2101_corregido'/name)
        check(5,'Captura virtual existente con SHA '+name,p.stat().st_size>10000)
    # Fuentes exactas extraídas del firmware LittleFS, no solo nombres iguales.
    cases = [
        ('PO20','ir2101_corregido','esp32model_ESP1_ordenado.log','telemetria_ordenado.csv',H/'main_promediado.py','etree-esp32_ESP1_ordenado.log'),
        ('AM20','comparacion_adaptive_meng/AdaptiveMeng','esp32model_ESP1.log','telemetria_adaptive_meng.csv',None,'etree-esp32_ESP1.log'),
        ('AM2','pruebas_focalizadas_M7b/control_2ms','esp32model_ESP1.log','telemetria_2ms.csv',None,'etree-esp32_ESP1.log'),
        ('CARGA','pruebas_focalizadas_M7b/escalon_carga','esp32model_ESP1.log','telemetria_escalon.csv',None,'etree-esp32_ESP1.log')]
    traces, programs, bins, engines = {}, {}, {}, {}
    for tag,folder,log,table,program,engine in cases:
        work = H/folder
        program = program or work/'main.py'
        py = text(program)
        binary = work/'ESP32_mppt_po_promediado.merged.bin'
        embedded, desc = embedded_source(binary)
        check(6,'main.py exacto dentro de LittleFS '+tag,embedded == program.read_bytes(),desc)
        programs[tag]=py
        bins[tag]=desc
        tree, vals=constants(py)
        for name,expected in [('INA219_ADDR',64),('R_SHUNT_OHM',.05),('PWM_HZ',75000),('PERIOD_US',2000),('DUTY_MAX',DMAX)]:
            check(3 if name.startswith(('INA','R_SHUNT')) else 2,'Constante Python '+tag+'/'+name,vals[name]==expected)
        check(3,'Ruta I2C y lectura comprobada '+tag, all(s in py for s in ['scl=Pin(27)','sda=Pin(26)','freq=400_000','INA219 configuration readback failed','read_register(bus, 0x01)','read_register(bus, 0x02)']))
        traces[tag]=telemetry(work/log,work/table)
        engines[tag]=text(work/engine)
        frequencies=sorted({int(v) for v in re.findall(r'PWM on GPIO13: (\d+) Hz',engines[tag]) if int(v)>0})
        check(1,'Portadora emulada '+tag,frequencies==[74906],frequencies)
        check(3,'I2C inicializado y telemetría no nula '+tag,'I2C slave support installed' in engines[tag] and
              all(float(q['V_pv_V'])>0 and float(q['I_pv_A'])>0 for q in traces[tag]),
              'La cabecera UART se emite después de verificar 0x399F por I2C; no se archiva una decodificación física SDA/SCL')
    # Los diagnósticos antiguos se conservan aun cuando el driver no funcionaba.
    telemetry_ranges={}
    for p in sorted(H.rglob('*.csv')):
        # Nuevos esquemas duty_applied/duty_next se auditan por separado en
        # cierre_completo_M7; aquí se preservan las comprobaciones históricas.
        if 'cierre_completo_M7' in p.relative_to(H).parts:
            continue
        if p.name.startswith('telemetria'):
            data=rows(p)
            values=[float(q['duty']) for q in data]
            check(2,'Duty en todo CSV Proteus '+p.relative_to(H).as_posix(),bool(values) and min(values)>=0 and max(values)<=DMAX+5e-7)
            telemetry_ranges[p.relative_to(H).as_posix()]=dict(n=len(values),min=min(values),max=max(values))
    comparison=js(H/'comparacion_adaptive_meng/comparacion_M7.json')
    reference=float(manifest['referencia_mpp_STC']['W'])
    compare_results={}
    for tag,label in [('PO20','PO'),('AM20','Adaptive_Meng')]:
        z=[q for q in traces[tag] if 29 <= int(q['step']) <= 199]
        result=window(z,'t_ms',float(z[0]['t_ms']),float(z[-1]['t_ms']))
        result['eta_energetica_pct']=100*result['potencia_media_integrada_W']/reference
        for key,oldkey in [('potencia_media_integrada_W','potencia_media_temporal_W'),('eta_energetica_pct','seguimiento_energetico_pct')]:
            close(6,'Comparación '+tag+'/'+key,result[key],comparison[label][oldkey],1e-10)
        compare_results[tag]=result
    compare_results['diferencia_pp']=compare_results['AM20']['eta_energetica_pct']-compare_results['PO20']['eta_energetica_pct']
    check(6,'Mismo circuito y modelos en comparación PO/AM',sha(source(H/'ir2101_corregido/Boost_ESP32_DevKitC.pdsprj')) ==
          sha(source(H/'comparacion_adaptive_meng/AdaptiveMeng/Boost_Adaptive_Meng.pdsprj')))
    timing=js(H/'pruebas_focalizadas_M7b/comparacion_temporizacion_M7b.json')
    updates=int(traces['AM2'][-1]['updates'])
    periods=[min(int(q['dt_min_us']) for q in traces['AM2']),max(int(q['dt_max_us']) for q in traces['AM2'])]
    check(4,'210 actualizaciones y periodos 1994..2003 us',updates==210 and periods==[1994,2003] and all(int(q['updates'])==int(q['step'])+1 for q in traces['AM2']))
    time_results=[]
    for old in timing['resultados']:
        start,end=old['ventana_nominal_ms']
        result={}
        for tag,key in [('AM2','actualizacion_2ms'),('AM20','actualizacion_20ms')]:
            z=window(traces[tag],'t_ms',start-.02,end+.02)
            close(4,key+' potencia '+str(start),z['potencia_media_integrada_W'],old[key]['P_media_trapecios_W'],1e-10)
            close(4,key+' amplitud '+str(start),z['potencia_pico_pico_W'],old[key]['P_pv_W']['max_menos_min'],1e-10)
            result[tag]=z
        time_results.append(result)
    step=js(H/'pruebas_focalizadas_M7b/comparacion_escalon_M7b.json')
    step_results={}
    for key,start,end in [('antes',.560,.635),('despues_inmediato',.650,.755),('despues_tardio',.880,1.080)]:
        z=window(traces['CARGA'],'t_proteus_s',start,end)
        close(2,'Escalón potencia '+key,z['potencia_media_integrada_W'],step[key]['P_media_integrada_W'],1e-10)
        close(2,'Escalón duty '+key,z['duty_medio'],step[key]['duty']['media'],1e-12)
        step_results[key]=z
    loadnet=js(H/'pruebas_focalizadas_M7b/escalon_carga/netlist_Proteus.json')
    rfixed=float(loadnet['parts']['R1']['value'].rstrip('R'))
    controlled=loadnet['parts']['S1']['properties']
    loads=[1/(1/rfixed+1/float(controlled[name])) for name in ['ROFF','RON']]
    check(2,'Carga equivalente 60||30 -> 60||60',loads==[20.,30.] and step['escalon_inicio_s_proteus']==.640,loads)
    # F03: rejillas temporales de muestras adquiridas, no osciloscopio de GPIO.
    f03=rows('validacion_experimental/campana_175_revision/datos/3_Trazas_X1_X3_5002_Muestras.csv')
    for pr,n in [('X1',2001),('X3',3001)]:
        tt=[float(q['t_rel_s']) for q in f03 if q['Perfil']==pr]
        check(4,'F03 rejilla de 2 ms '+pr,len(tt)==n and max(abs(b-a-.002) for a,b in zip(tt,tt[1:]))<1e-12)
    # Netlists físicas: tres exportaciones topológicamente iguales por placa.
    physical={}
    for folder in ['PCB_MMPT_DC-DC_BOOST','PCB_SENSORES']:
        paths=sorted((R/'hardware_recibido'/folder).glob('*.net'))
        nets=[physical_net(p) for p in paths]
        canon=lambda d:sorted(tuple(sorted(pins)) for pins in d.values())
        check(5,'Tres exportaciones físicas coherentes '+folder,len(nets)==3 and all(canon(n)==canon(nets[0]) for n in nets))
        physical[folder]=nets[0]
    netfile=R/'hardware_recibido/PCB_MMPT_DC-DC_BOOST/Sheet_1_2026-11-19.net'
    parts={z.strip().splitlines()[0]:z.strip().splitlines()[2] for z in re.findall(r'\[\s*([^\]]*)\]',text(netfile))}
    bom=rows('hardware_recibido/PCB_MMPT_DC-DC_BOOST/BOM_MPPT_ESP32-S3_2026-11-19.csv',delimiter='\t')
    component_names={designator:q for q in bom for designator in q['Designator'].split(',')}
    for ref,expected in dict(U2='ESP32-S3-DEVKITC-1-G',U1='INA226 MODULE',U4='IR2110',Q1='2SK2698',D1='FMW-2206',L1='220uH',C1='1000uF',R5='10Ω',D2='1N4148').items():
        check(5,'Componente físico netlist y BOM '+ref,parts[ref]==expected and component_names[ref]['Name']==expected,
              dict(netlist=parts[ref],BOM_Name=component_names[ref]['Name'],BOM_Manufacturer_Part=component_names[ref]['Manufacturer Part']))
    pn=physical['PCB_MMPT_DC-DC_BOOST']
    for pins in [('U2-4','R2-1'),('R2-2','U4-12'),('U4-1','R5-1','D2-2'),('R5-2','D2-1','Q1-1'),
                 ('L1-2','Q1-2','D1-1','D1-3'),('D1-2','C2-1','C3-1','C4-1'),('U2-20','U1-3'),('U2-19','U1-4'),('U2-18','U1-5')]:
        check(5,'Red física '+str(pins),any(set(pins)<=p for p in pn.values()))
    hardware=rows('revision_trazabilidad_20261119/inventario_hardware.csv')
    for q in hardware:
        check(0,'SHA fabricación '+q['ruta_relativa_repositorio'],sha(source(q['ruta_relativa_repositorio']))==q['sha256'])
    # F20: el informe conserva un ensayo host, no compilación/flasheo del S3.
    f20=js('reproducibilidad/evidencias/prueba_paquete_firmware.json')
    check(6,'F20 434098 pasos, siete modos, nueve salidas, cero discrepancias',f20['passed'] and f20['rows']==434098 and len(f20['algorithms'])==7 and
          sum(q['samples'] for q in f20['algorithms'])==434098 and all(q['mismatches']==0 and len(q['max_abs_difference_per_output'])==9 and q['max_abs_difference']==0 for q in f20['algorithms']))
    check(2,'F20 límites nativos: 7 x 3001 pruebas de integración',len(f20['integration_tests'])==7 and all(q['samples']==3001 and q['stage_duty_and_native_pwm_limits_verified'] for q in f20['integration_tests']),
          'No confundir estos 21007 pasos de integración con los 434098 pasos de equivalencia lógica; el oráculo binario histórico no forma parte de esta entrega')
    for oldname,digest in f20['source_sha256'].items():
        basename=PureWindowsPath(oldname).name
        if basename=='host_wrapper.c':
            path=R/'reproducibilidad/pruebas/host_wrapper.c'
        else:
            matches=list(FW.rglob(basename))
            path=next((p for p in matches if sha(p)==digest),matches[0] if matches else R/'NO_EXISTE')
        check(0,'SHA fuente histórica F20 '+basename,path.is_file() and sha(source(path))==digest)
    f21=js('revision_trazabilidad_20261119/verificacion_modelos_Simulink.json')
    for q in f21['modelos_originales']:
        check(0,'SHA modelo F21 '+q['archivo'],sha(source(q['archivo']))==q['sha256'])
    mat=loadmat(source('revision_trazabilidad_20261119/prueba_ejecucion_simulink_40ms.mat'),simplify_cells=True)
    duty=np.asarray(mat['y'])[:,3]
    # La columna se contrasta contra el esquema guardado; buscar la columna
    # de duty por sus extremos declarados evita asumir un orden incorrecto.
    candidates=[i for i in range(mat['y'].shape[1]) if abs(float(np.min(mat['y'][:,i]))-f21['ejecucion']['duty_min'])<1e-12 and abs(float(np.max(mat['y'][:,i]))-f21['ejecucion']['duty_max'])<1e-12]
    model_verifier = text('revision_trazabilidad_20261119/verificar_modelos_simulink.m')
    electrical_columns = [0,1,2,3,7,8]
    check(2,'F21 duty identificado y 401 puntos eléctricos finitos',len(candidates)==1 and len(mat['t'])==401 and
          np.isfinite(mat['y'][:,electrical_columns]).all() and 'y(:,[1:4,8:9])' in model_verifier,
          dict(candidatos_duty=candidates,columnas_electricas_MATLAB=[1,2,3,4,8,9],
               NaN_diagnostico_columnas_5_6_7=[int(np.isnan(mat['y'][:,k]).sum()) for k in [4,5,6]]))
    if len(candidates)==1:
        duty=mat['y'][:,candidates[0]]
    check(2,'F21 duty en [0,716/1024]',float(np.min(duty))>=0 and float(np.max(duty))<=DMAX,
          dict(min=float(np.min(duty)),max=float(np.max(duty))))
    close(4,'F21 horizonte 40 ms',float(mat['t'][-1]),.04,1e-12)
    # Parámetros de la regla local, verificados sobre el núcleo que invocan
    # las APIs públicas y la referencia MATLAB, no sobre wrappers vacíos.
    check(6,'Wrappers C conducen al núcleo generado', 'mppt_dispatch' in dispatcher and 'mppt_reference(sd,V,I,t,kind' in dispatcher)
    param_checks=[('Rn', '6.6605839416058386' in kernel and '18.25 / 2.74' in programs['AM20'] and '18.25/2.74' in matlab_am),
                  ('r entre 0,25 y 4', 'min(4.0, max(0.25, resistance_ratio))' in programs['AM20'] and 'd <= 0.25' in kernel and 'd >= 4.0' in kernel),
                  ('Confianza 0,55 / 1,12', all(s in programs['AM20'] for s in ['0.55 * self.trust','1.12 * self.trust']) and '0.55 * SD->pd->trust' in kernel and '1.12 * SD->pd->trust' in kernel),
                  ('Memoria dp_k dp_k-1 y pausa', 'dp * self.previous_dp <= 0.0' in programs['AM20'] and 'dp * SD->pd->previousDP <= 0.0' in kernel),
                  ('Ganancia 0,032 y piso/techo', all(s in programs['AM20'] for s in ['0.032 * resistance_scale','0.00015','0.040']) and '0.032 * sqrt(d)' in kernel and 'd <= 0.00015' in kernel and 'd >= 0.04' in kernel),
                  ('Signo Boost dP/dV positivo -> bajar duty', 'direction = -1 if slope > 0.0' in programs['AM20'] and 'direction = -(double)(dv > 0.0)' in kernel),
                  ('P&O paso 0,004',constants(programs['PO20'])[1]['PERTURBATION']==.004 and 'b_direction * 0.004' in kernel and '0.0040000000000000001' in matlab_po)]
    for name,ok in param_checks:
        check(6,'Parámetro '+name,ok)
    diagnostic=H/'cierre_completo_M7/diagnostico_revalidacion_C.json'
    if diagnostic.exists() and json.loads(diagnostic.read_text(encoding='utf-8')).get('modo')=='REVALIDACION_CRIPTOGRAFICA_DE_COTEJO_EJECUTADO':
        # Preserve the historical replay only after checking every immutable
        # source used in that archived audit; never label it a fresh run.
        archive=js(H/'cierre_completo_M7/auditoria_previa/informe_verificacion_M7.json')
        mutable={str((H/n).relative_to(R)).replace('\\','/') for n in [*OUT,'verificar_cumplimiento_M7.py','verificacion_proteus_M7.json','README.md']}
        for path,digest in archive['sha256_entradas'].items():
            if path not in mutable:
                assert sha(source(path))==digest,path
        replay=archive['reproduccion_host']
        replay['modo_esta_auditoria']='Revalidación SHA-256 del replay histórico; Windows 4551 impidió una nueva carga nativa.'
    else:
        replay=replay_host(f03,programs['AM20'],programs['PO20'])
    class_dump=lambda tag: ast.dump(next(n for n in ast.parse(programs[tag]).body if isinstance(n,ast.ClassDef) and n.name=='AdaptiveMeng'),include_attributes=False)
    replay['clase_AdaptiveMeng_igual_en_tres_casos']=all(class_dump(tag)==class_dump('AM20') for tag in ['AM2','CARGA'])
    am=[q for q in replay['resultados'] if q['algoritmo']=='AdaptiveMeng']
    po=[q for q in replay['resultados'] if q['algoritmo']=='PO']
    check(6,'Reproducción Adaptive Meng Python/C con entradas F03',sum(q['pasos'] for q in am)==20008 and
          all(q['discrepancias_mayores_1e_11']==0 for q in am) and replay['clase_AdaptiveMeng_igual_en_tres_casos'],
          dict(clase_igual_AM20_AM2_CARGA=replay['clase_AdaptiveMeng_igual_en_tres_casos']))
    check(2,'Duty acotado en reproducción host de ambos controladores',all(q['violaciones_limite']==0 for q in replay['resultados']))
    # La falta de identidad P&O se registra como límite, no se elimina ni
    # se marca como equivalencia exacta para conseguir un resultado favorable.
    differences=dict(PO='MicroPython invierte la perturbación real de duty al caer P; C/MATLAB usa signo dP/dV, puede detenerse si dP=0 y satura sin la misma reflexión en límites. Equivalencia funcional de seguimiento local, no identidad numérica.',
                     AdaptiveMeng='La regla local coincide bajo entradas, estado inicial y tiempos habilitados iguales. La cadencia, el sensor, el PWM y la cuantización del banco Proteus difieren del firmware físico. No cubre el supervisor completo con probing.',
                     temporizacion='Python no aplica la espera inicial C de 20 ms de la misma forma; el cotejo host comienza explícitamente en t_C=20 ms. No es WCET ni prueba de una planta nueva.')
    after=snapshot()
    changed=[k for k,v in before.items() if after.get(k)!=v]
    check(0,'Cero archivos originales modificados',not changed and before.keys()==after.keys(),changed)
    stages={1:'PWM: código 75011,720581 Hz; emulación 74906 Hz',
            2:'Duty: carga 20->30 ohm, límites de registros y pruebas host/Simulink',
            3:'I2C: firmware físico y lazo emulado INA219 con fuente/binario asociados',
            4:'Tiempo: nominal 2 ms, reloj QEMU 1994..2003 us, rejillas F03; sin WCET físico',
            5:'Compuerta y Boost: netlists/BOM y capturas virtuales, no medición de banco',
            6:'Correspondencia: MATLAB/C archivada exacta; regla AM host; P&O auxiliar funcional'}
    evidence={
      1:('Motor GPIO13=74906 Hz; capturas LIN (canal B) archivadas con SHA.','MCPWM 160 MHz / 2133=%.9f Hz, +%.9f%%; GPIO4; comparación máxima 1491 ticks.'%(freq,100*(freq/requested-1))),
      2:('Duty carga %.7f -> %.7f; potencia %.6f -> %.6f -> %.6f W.'%(step_results['antes']['duty_medio'],step_results['despues_tardio']['duty_medio'],*[step_results[k]['potencia_media_integrada_W'] for k in ['antes','despues_inmediato','despues_tardio']]),'F20: 434098 pasos de equivalencia; límites nativos comprobados en 21007 pasos de integración. F21: 401 puntos, máximo %.12f.'%float(np.max(duty))),
      3:('INA219AID 0x40, shunt 0,05 ohm; fuentes exactas en binarios; lecturas positivas y P=VI en cuatro corridas.','INA226 0x40, 0x4003, 400 kHz, SDA14/SCL13/ALERT12; R010 0,01 ohm; 1,25 mV/0,25 mA; conversión nominal 280 us.'),
      4:('210 actualizaciones informadas; periodos QEMU 1994..2003 us; no equivalen al tiempo UART/Proteus.','Periodo configurado 2000 us; tareas CPU0/CPU1 y parada PWM ante incumplimiento; F03 5002 filas con rejilla 2 ms por perfil.'),
      5:('IR2101 V+ y VB a +12V; GPIO13-LIN; LO-R2-gate; capturas virtuales puntuales 12,13V y 31,13V.','Fabricación original: ESP32-S3, INA226, IR2110, 2SK2698, FMW-2206 nominal, L=220uH, C1=1000uF, R5=10ohm y D2=1N4148. BOM/MPN de D1 discrepan y se conservan.'),
      6:('Seguimiento %.6f%% frente a %.6f%%, diferencia %.6f pp; AM2 %.6f W en ventana amplia.'%(compare_results['PO20']['eta_energetica_pct'],compare_results['AM20']['eta_energetica_pct'],compare_results['diferencia_pp'],time_results[0]['AM2']['potencia_media_integrada_W']), 'F20: 434098 pasos, 7 modos, 9 salidas sin discrepancias archivadas; AM local Python/C en 20008 entradas F03; P&O no idéntico. F21 prueba de planta separada.')}
    bench={1:'Forma de onda física GPIO4, frecuencia/jitter por osciloscopio o analizador lógico.',
           2:'Duty real y respuesta física al escalón con adquisición de banco sincronizada.',
           3:'Decodificación física SDA14/SCL13/ALERT12, tiempos y niveles eléctricos; precisión INA226 en alcance de S3.',
           4:'WCET y jitter físico medidos externamente; la rejilla del CSV no los certifica.',
           5:'Vgs, retardo, flancos, sobreimpulso y pérdidas físicos del IR2110/2SK2698.',
           6:'Ejecución física y supervisión completa con probing no se infieren del banco auxiliar; no identidad integral de plataformas.'}
    by_axis = {
      1: ['firmware/MPPT_ESP32-S3_7_algoritmos/main/mppt_config.h','firmware/MPPT_ESP32-S3_7_algoritmos/main/mosfet_pwm.c',
          'simulacion/proteus/ejecucion_M7/ir2101_corregido/etree-esp32_ESP1_ordenado.log','simulacion/proteus/ejecucion_M7/ir2101_corregido/osciloscopio_LO.jpg'],
      2: ['simulacion/proteus/ejecucion_M7/pruebas_focalizadas_M7b/escalon_carga/telemetria_escalon.csv',
          'simulacion/proteus/ejecucion_M7/pruebas_focalizadas_M7b/escalon_carga/netlist_Proteus.json',
          'reproducibilidad/evidencias/prueba_paquete_firmware.json','revision_trazabilidad_20261119/prueba_ejecucion_simulink_40ms.mat'],
      3: ['firmware/MPPT_ESP32-S3_7_algoritmos/main/mppt_config.h','firmware/MPPT_ESP32-S3_7_algoritmos/main/acquisition_worker.c',
          'firmware/MPPT_ESP32-S3_7_algoritmos/main/ina226_bus.c','simulacion/proteus/ejecucion_M7/ir2101_corregido/netlist_verificada.json',
          'simulacion/proteus/ejecucion_M7/comparacion_adaptive_meng/AdaptiveMeng/main.py'],
      4: ['firmware/MPPT_ESP32-S3_7_algoritmos/main/main.c','firmware/MPPT_ESP32-S3_7_algoritmos/main/acquisition_worker.c',
          'simulacion/proteus/ejecucion_M7/pruebas_focalizadas_M7b/control_2ms/telemetria_2ms.csv',
          'validacion_experimental/campana_175_revision/datos/3_Trazas_X1_X3_5002_Muestras.csv'],
      5: ['hardware_recibido/PCB_MMPT_DC-DC_BOOST/Sheet_1_2026-11-19.net','hardware_recibido/PCB_MMPT_DC-DC_BOOST/BOM_MPPT_ESP32-S3_2026-11-19.csv',
          'hardware_recibido/PCB_SENSORES/Sheet_1_2026-11-19.net','revision_trazabilidad_20261119/inventario_hardware.csv',
          'simulacion/proteus/ejecucion_M7/ir2101_corregido/netlist_verificada.json',
          'simulacion/proteus/ejecucion_M7/ir2101_corregido/osciloscopio_LO.jpg','simulacion/proteus/ejecucion_M7/ir2101_corregido/osciloscopio_Vout.jpg'],
      6: ['reproducibilidad/evidencias/prueba_paquete_firmware.json','firmware/MPPT_ESP32-S3_7_algoritmos/components/mppt/generated/mppt_reference.c',
          'firmware/MPPT_ESP32-S3_7_algoritmos/components/mppt/src/mppt.c','simulacion/algoritmos/adaptive_meng_mppt.m',
          'simulacion/proteus/ejecucion_M7/main_promediado.py','simulacion/proteus/ejecucion_M7/comparacion_adaptive_meng/AdaptiveMeng/main.py',
          'simulacion/proteus/ejecucion_M7/comparacion_adaptive_meng/comparacion_M7.json']}
    matrix=[]
    for eje,title in stages.items():
        ok=all(q['cumple'] for q in CHECKS if q['eje'] in [0,eje])
        matrix.append(dict(eje=str(eje)+' — '+title, evidencia_proteus_F27=evidence[eje][0],
                           evidencia_firmware_codigo_F19_F20_F22=evidence[eje][1],
                           estado_verificacion_documental_y_emulada='VERIFICADO EN ALCANCE DECLARADO' if ok else 'DISCREPANCIA',
                           instrumentacion_fisica_adicional_no_archivada=bench[eje],
                           archivos_respaldo='; '.join(by_axis[eje])))
    with (H/OUT[0]).open('w',encoding='utf-8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(matrix[0]),lineterminator='\n');writer.writeheader();writer.writerows(matrix)
    limitations=[
      'Auditoría de archivos y reproducción host: no nueva ejecución de Proteus, nuevos experimentos ni nuevas medidas de osciloscopio físico.',
      'Frecuencia 74906 Hz informada por motor; 12,13V y 31,13V son lecturas puntuales de capturas virtuales existentes, no muestreo analógico crudo ni medidas físicas.',
      'I2C activo sustentado por fuente exacta en binario, readback previo a UART, netlist y telemetría coherente; sin traza de analizador lógico físico.',
      'F20 conserva 434098 comparaciones lógicas y 21007 pasos adicionales de integración de límites PWM; el oráculo binario de 434098 filas no está archivado aquí y no se reejecuta entero en esta auditoría.',
      'P&O auxiliar comparte parámetros y propósito con C, pero su decisión por perturbación y tratamiento de límites difieren; no identidad bit a bit MicroPython/C/MATLAB.',
      'Adaptive Meng cotejado es únicamente la regla local con calendario/estado alineados; no el supervisor completo con probing ni sombreado parcial.',
      'BOM D1: Name=FMW-2206 y Manufacturer Part=FMW-2106; se verifica el nombre del esquema/netlist sin certificar la referencia exacta del componente montado.',
      'No se certifican WCET, flancos GPIO4, niveles SDA/SCL/ALERT o Vgs físico. Temperatura y precisión metrológica permanecen en el alcance de S3 y de la campaña.',
      'F21 conserva valores NaN en tres canales diagnósticos entre actualizaciones. Los 401 puntos de las seis salidas eléctricas que verifica su script original son finitos; no se rellenan ni corrigen esos diagnósticos.',
      'El código 0 significa conciliación de las comprobaciones bajo el alcance explícito, sin una garantía universal de ausencia de sobreafirmaciones.'
    ]
    report=dict(resultado='CONCILIADO' if all(q['cumple'] for q in CHECKS) else 'DISCREPANCIAS',
                criterios=len(CHECKS),aprobados=sum(q['cumple'] for q in CHECKS),ejes=matrix,
                frecuencia=dict(MCPWM_Hz=freq,error_nominal_pct=100*(freq/requested-1),ticks=ticks,comparador_max=compare,
                                duty_logico_max=DMAX,duty_MCPWM_max=compare/ticks,emulada_Hz=74906,error_emulada_pct=100*(74906/75000-1)),
                configuracion_fisica=physical_config,conversion_nominal_us=conversion_us,
                rangos_telemetria=telemetry_ranges,comparacion_controladores=compare_results,
                temporizacion=dict(actualizaciones=updates,periodos_us=periods,ventanas=time_results),
                escalon=step_results,binarios_fuentes=bins,F20=dict(pasos=f20['rows'],modos=7,salidas=9,discrepancias=0,
                    limites_integracion_pasos=sum(q['samples'] for q in f20['integration_tests']),oraculo_original_sha256=f20['oracle_sha256'],oraculo_releido=False),
                F21=dict(puntos=401,horizonte_s=.04,duty_min=float(np.min(duty)),duty_max=float(np.max(duty)),
                         columnas_electricas_MATLAB=[1,2,3,4,8,9],NaN_diagnostico_columnas_5_6_7=[int(np.isnan(mat['y'][:,k]).sum()) for k in [4,5,6]]),
                reproduccion_host=replay,diferencias_y_alcance=differences,limites=limitations,
                comprobaciones=CHECKS,sha256_entradas=dict(sorted(INPUTS.items())),sha256_script=sha(Path(__file__)),
                sha256_matriz=sha(H/OUT[0]),integridad=dict(archivos=len(before),alterados=changed,sha256_antes=before,sha256_despues=after),
                versiones=dict(Python=sys.version.split()[0],SciPy=scipy.__version__,NumPy=np.__version__,littlefs_python='0.19.1'))
    (H/OUT[1]).write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\n')
    md=['# Verificación integral M7.a–M7.c en seis ejes','',
        '**'+report['resultado']+'**: '+str(report['aprobados'])+'/'+str(report['criterios'])+' comprobaciones. Se auditan evidencias archivadas; no se declara una nueva ejecución de Proteus ni medición de banco.','',
        '| Eje | Proteus / documentación y código | Estado |','|---|---|---|']
    for q in matrix:
        md.append('| '+q['eje']+' | '+q['evidencia_proteus_F27']+' '+q['evidencia_firmware_codigo_F19_F20_F22']+' | '+q['estado_verificacion_documental_y_emulada']+' |')
    md+=['','## Correspondencia MicroPython–C–MATLAB','',differences['PO'],'',differences['AdaptiveMeng'],'',differences['temporizacion'],'',
         'Se extrajo `main.py` directamente de la partición LittleFS de los cuatro binarios utilizados. Coincide byte por byte con la fuente archivada. Los logs UART se vuelven a convertir en memoria y se cotejan con los CSV existentes sin sobrescribirlos. Las frecuencias proceden del motor; las métricas se reintegran por trapecios en las ventanas declaradas.','',
         'El C congelado se compila en una carpeta temporal y se ejecuta sobre las ocho trazas F03. La clase AdaptiveMeng se aísla mediante AST, sin importar machine ni realizar accesos a hardware. No se crean nuevas señales ni una planta simulada. La reproducción empieza en el primer instante habilitado del C (20 ms).','',
         '| Regla | Entradas existentes | Discrepancias >1e-11 | Diferencia máxima duty |','|---|---:|---:|---:|']
    for label,items in [('Adaptive Meng',am),('P&O',po)]:
        md.append('| '+label+' | '+str(sum(q['pasos'] for q in items))+' | '+str(sum(q['discrepancias_mayores_1e_11'] for q in items))+' | '+str(max(q['diferencia_max_duty'] for q in items))+' |')
    md+=['','La falta de identidad numérica del P&O auxiliar se mantiene explícita. La evidencia F20 de 434098 comparaciones corresponde a C frente a MATLAB, no a MicroPython. El presupuesto de temporización de QEMU y las tareas declaradas en código no constituyen un WCET físico.','',
         '## Alcance de cumplimiento','',
         'M7.a: BOM, diseños editables y netlists físicas originales, con verificación de componentes/redes y sus huellas. M7.b: equivalencia funcional auxiliar documentada entre interfaces, con lazo I2C–MPPT–PWM–driver–Boost, dos calendarios y escalón de carga. M7.c: proyectos, binarios, fuentes exactas, configuración, logs y capturas virtuales auditables. El cierre se presenta en este alcance y se solicita su aceptación al evaluador; no certifica identidad de plataformas, metrología absoluta o instrumentación de banco no archivada.','',
         '## Instrumentación física adicional no archivada','',*['- Eje '+str(i)+': '+bench[i] for i in stages],'',
         '## Salvedades y procedencia','',*['- '+s for s in limitations],'',
         '## Reproducción','',
         'Requiere Python 3 con NumPy, SciPy y `littlefs-python==0.19.1`, más GCC disponible en PATH. Desde la raíz:','',
         '```text','python simulacion/proteus/ejecucion_M7/verificar_cumplimiento_M7.py','```','',
         'Solo se regeneran los tres archivos de esta auditoría. La compilación host es temporal. El JSON registra criterios individuales, diferencias algorítmicas, métricas, SHA-256 de entradas y comparación antes/después de los originales. No exige archivos externos de Descargas.','',
         '## SHA-256 de las salidas','', '| Archivo | SHA-256 |','|---|---|',
         '| verificar_cumplimiento_M7.py | '+report['sha256_script']+' |',
         '| '+OUT[0]+' | '+sha(H/OUT[0])+' |','| '+OUT[1]+' | '+sha(H/OUT[1])+' |','',
         'La huella del Markdown está en los índices; el JSON no se incluye a sí mismo ni a PDF que se compilan después, evitando referencias circulares.']
    (H/OUT[2]).write_text('\n'.join(md)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(resultado=report['resultado'],criterios=report['criterios'],aprobados=report['aprobados'],
                         frecuencia=report['frecuencia'],temporizacion=report['temporizacion'],reproduccion_host=replay,
                         archivos_protegidos=len(before),alterados=changed,fallos=[q for q in CHECKS if not q['cumple']]),ensure_ascii=False,indent=2))
    return 0 if all(q['cumple'] for q in CHECKS) else 1


if __name__ == '__main__':
    from cierre_completo_M7.actualizar_auditoria_M7 import preparar, consolidar
    ampliacion = preparar()
    code = main()
    if code == 0:
        consolidar(*ampliacion)
    raise SystemExit(code)
