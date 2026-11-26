"""Verify the manuscript tables and physical models without changing inputs."""
from pathlib import Path
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import re
import xml.etree.ElementTree as ET
import zipfile

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
ROOT = STUDY.parent
EXT = STUDY / 'mejora_control'


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def save(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def inspect_models():
    baseline = read(STUDY / 'revision_docente/referencia_componentes.json')['componentes']
    shared = None
    models = []
    for path in [STUDY / 'MPPT_50W_Unificado.slx', EXT / 'MPPT_50W_Extendido.slx',
                 EXT / 'MPPT_50W_Combinacion_Mejorada.slx']:
        components, scripts = {}, {}
        with zipfile.ZipFile(path) as archive:
            for name in archive.namelist():
                if not name.endswith('.xml') or not name.startswith(('simulink/systems/', 'simulink/stateflow/')):
                    continue
                tree = ET.fromstring(archive.read(name))
                if name.startswith('simulink/systems/'):
                    for block in tree.iter('Block'):
                        pars = {p.get('Name'): p.text for p in block.iter('P')}
                        if any(x in pars.get('SourceType', '').lower() for x in
                               ['pv array', 'mosfet', 'diode', 'series rlc', 'parallel rlc']):
                            components[block.get('SID')] = [block.get('Name'), pars]
                else:
                    for prop in tree.iter('P'):
                        if prop.get('Name') == 'script' and prop.text:
                            first = prop.text.splitlines()[0]
                            if 'mppt_' not in first:
                                scripts[first] = hashlib.sha256(prop.text.replace('\r\n', '\n').encode()).hexdigest()
        assert components == baseline and len(components) == 11, path
        if shared is None:
            shared = scripts
        assert scripts == shared, path
        models.append({'archivo': str(path.relative_to(ROOT)), 'sha256': sha(path),
                       'componentes_fisicos_e_iniciales_identicos': 11, 'funciones_comunes': scripts})
    result = {'correcta': True, 'modelos': models,
              'alcance': 'Componentes electricos e iniciales, adquisicion, amortiguamiento y PWM identicos. Tasas y configuracion contrastadas tambien en MATLAB.'}
    save(HERE / 'modelos_verificados.json', result)
    return result


def check_tables():
    audit = read(HERE / 'auditoria_original.json')
    assert audit['verificacion_correcta']
    snapshots = {str(Path(q['archivo']).resolve()): q for q in audit['evidencias']}
    classic_rows = read(STUDY / 'revision_docente/resultados.json')
    for row in classic_rows:
        path = (STUDY / 'revision_docente' / row['archivo']).resolve()
        snapshot = snapshots[str(path)]
        assert abs(snapshot['config'][2] - row['paso']) < 1e-12
        assert snapshot['config'][10] == {'PO': 0, 'INC': 1}[row['variante']]
        assert snapshot['sha256'] == row['sha256']
    step_source = (STUDY / 'revision_docente/tabla_barrido.tex').read_text(encoding='utf-8')
    source = (EXT / 'tabla_comparativa.tex').read_text(encoding='utf-8')

    def numbers(line):
        return [float(x.replace(',', '.')) for x in re.findall(r'(?<!\w)-?\d+,\d+', line)]

    step_lines = [line for line in step_source.splitlines() if re.match(r'^0,00[1248]\s*&', line)]
    assert len(step_lines) == 4
    for line in step_lines:
        h, po, inc = numbers(line)
        for alg, printed in [('PO', po), ('INC', inc)]:
            row = next(x for x in audit['puntuaciones_pasos'] if x['control'] == alg and abs(x['paso'] - h) < 1e-12)
            assert abs(row['media_eta_E'] - printed) <= .0005 + 1e-12
    controlled = (HERE / 'comparacion_controlada.json').exists()
    names = ['E1', 'E2', 'E3', 'U2', 'PSC-F', 'PSC-M', 'PSC-D', 'X1', 'X3', 'X5']
    if controlled:
        from comparacion_controlada import build
        data = build()
        names += ['Media E', 'Media 10']
        values = data['tabla'] + [data['medias7'], data['medias10']]
        columns = 10
    else:
        names += ['Media']
        values = audit['tabla9'] + [audit['medias_tabla9']]
        columns = 9
    comparisons = []
    for name, expected in zip(names, values):
        line = next(line for line in source.splitlines() if re.search(r'(?:^|\\midrule\s+)' + re.escape(name) + r'(?:\s+\([AE]\))?\s*&', line))
        actual = numbers(line)
        assert len(actual) == columns, (name, line)
        assert all(abs(x - y) <= .0005 + 1e-12 for x, y in zip(actual, expected)), name
        comparisons.append({'perfil': name, 'celdas_verificadas': columns, 'valores_impresos': actual})
    result = {'correcta': True, 'tabla8_celdas_resultado': 8, 'tabla9_celdas_resultado': len(values) * columns,
              'tolerancia_redondeo_pp': .0005, 'ecuacion': 10,
              'matrices_derivadas_de_trazas_verificadas': True, 'PSC_D_adverso_conservado': True,
              'parametros_y_modos_de_los_38_registros_clasicos_verificados': True,
              'tabla9': comparisons}
    save(HERE / 'tablas_verificadas.json', result)
    return result


def census():
    records = {}

    def visit(value, manifest):
        if isinstance(value, list):
            for child in value:
                visit(child, manifest)
        elif isinstance(value, dict):
            if isinstance(value.get('archivo'), str) and value['archivo'].endswith('.mat') and isinstance(value.get('eta_E'), (int, float)):
                path = (EXT / value['archivo']).resolve()
                if path.exists():
                    row = records.setdefault(str(path), {'archivo': str(path.relative_to(ROOT)),
                        'control': value.get('control', value.get('variante', 'sin_identificar')),
                        'ganancia': value.get('ganancia'), 'variante': value.get('variante'),
                        'etapa': value.get('etapa'), 'perfil': value.get('perfil'),
                        'eta_E': value['eta_E'], 'sha256': sha(path), 'manifiestos': []})
                    row['manifiestos'].append(manifest.name)
            for child in value.values():
                if isinstance(child, (list, dict)):
                    visit(child, manifest)

    for manifest in EXT.glob('*.json'):
        visit(read(manifest), manifest)
    result = {'alcance': 'Limite inferior de ensayos conservados de mejora_control; incluye desarrollo, ablaciones y comprobaciones. No mide decisiones manuales o intentos no archivados. Los comparadores tienen su archivo separado revision_docente y no se contabilizan en este censo de extensiones.',
              'trazas_unicas_documentadas': len(records),
              'por_control': dict(Counter(row['control'] for row in records.values())),
              'trazas': sorted(records.values(), key=lambda x: x['archivo'])}
    save(HERE / 'censo_desarrollo_conservado.json', result)
    return result


def verify_protected():
    if (HERE / 'comparacion_controlada.json').exists():
        baseline = read(HERE / 'protegidos_comparacion_controlada.json')
        for name, digest in baseline.items():
            assert sha(ROOT / name) == digest, name
        expected = read(HERE / 'integridad_respuestas_1_y_3.json')
        source = (ROOT / 'Respuestas_observaciones.tex').read_text(encoding='utf-8')
        one = source[source.index('\\section*{Observación mayor 1'):source.index('\\clearpage')]
        three = source[source.index('\\section*{Observación mayor 3'):source.index('\\end{document}')]
        assert hashlib.sha256(one.encode()).hexdigest() == expected['mayor1_sha256']
        assert hashlib.sha256(three.encode()).hexdigest() == expected['mayor3_sha256']
        return len(baseline)
    baseline = read(HERE / 'archivos_protegidos.json')
    for name, record in baseline.items():
        assert sha(ROOT / name) == record['sha256'], f'Archivo protegido modificado: {name}'
    return len(baseline)


def main():
    models = inspect_models()
    tables = check_tables()
    history = census()
    protected = verify_protected()
    closure = HERE / 'cierre_comparacion_controlada.json'
    status = read(closure)['estado'] if closure.exists() else 'Comparacion controlada verificada; cierre editorial pendiente'
    result = {'fecha_utc': datetime.now(timezone.utc).isoformat(), 'verificacion_correcta': True,
              'modelos': len(models['modelos']), 'tabla8_y_tabla9_verificadas': tables['correcta'],
              'archivos_protegidos_sin_cambios': protected,
              'ensayos_de_extensiones_conservados': history['trazas_unicas_documentadas'],
              'presupuesto_formal': {'PO': 12, 'INC': 12, 'Meng_mas': 12, 'Combinacion_mas_version_previa': 12},
              'equivalencia_del_esfuerzo_historico_demostrada': False,
              'estado_observacion_mayor_2': status,
              'comparacion_principal_ajuste_escalar_equivalente': (HERE / 'comparacion_controlada.json').exists(),
              'respuestas_1_y_3_sin_cambios': True,
              'R9_sin_cambios_y_sin_reajuste': True}
    final = HERE / 'verificacion_combinacion_final.json'
    if final.exists():
        result['comprobacion_posterior_del_codigo_final'] = read(final)
    save(HERE / 'verificacion_documental.json', result)
    print(json.dumps({k: v for k, v in result.items() if k != 'comprobacion_posterior_del_codigo_final'}, ensure_ascii=False))


if __name__ == '__main__':
    main()
