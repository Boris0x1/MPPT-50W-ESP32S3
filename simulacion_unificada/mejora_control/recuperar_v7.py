"""Recover only archived string transformations; never execute old shell commands."""
from pathlib import Path
import ast, json, hashlib

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
HISTORY = Path(r'C:\Users\dbori\.codex\sessions\2026\11\10\rollout-2026-11-10T07-50-04-01a1c582-2706-7613-a37a-b737a08fe2bd.jsonl')
EXPECTED = '37588b149b009362e52fede1445fd0aeb9ba8d69e0bd716847c1ad39e301d35b'
records = {i + 1: json.loads(line)['payload'] for i, line in enumerate(HISTORY.open(encoding='utf-8'))
           if i + 1 in {2759, 3571, 3674, 3708, 3876, 3914, 4227}}

def source(number):
    code = records[number]['input']
    if 'tools.apply_patch(' in code:
        patch = json.JSONDecoder().raw_decode(code.split('tools.apply_patch(', 1)[1])[0]
        block = next(b for b in patch.split('*** Add File:')[1:] if 'preparar_mejora_v3.py' in b.split('\n', 1)[0])
        return '\n'.join(line[1:] for line in block.splitlines()[1:] if line.startswith('+'))
    command = json.JSONDecoder().raw_decode(code.split('cmd:', 1)[1])[0]
    return command.split("@'\n", 1)[1].split("\n'@", 1)[0]

def apply_transformations(src, variable, current):
    env = {variable: current}
    started = False
    for node in ast.parse(src).body:
        if not started:
            if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == variable for t in node.targets):
                started = True
            continue
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
            if isinstance(node.value.func, ast.Attribute) and node.value.func.attr == 'write_text':
                break
        assert isinstance(node, (ast.Assign, ast.Assert)), ast.dump(node)
        # Only string constants, simple comparisons, and str.replace calls.
        for child in ast.walk(node):
            if isinstance(child, ast.Call):
                assert isinstance(child.func, ast.Attribute) and child.func.attr == 'replace'
                assert isinstance(child.func.value, ast.Name) and child.func.value.id in env
        if isinstance(node, ast.Assign):
            assert len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)
            env[node.targets[0].id] = eval(compile(ast.Expression(node.value), '<archived-string-transform>', 'eval'), {'__builtins__': {}}, env)
        else:
            assert eval(compile(ast.Expression(node.test), '<archived-assertion>', 'eval'), {'__builtins__': {}}, env)
    assert started
    return env[variable]

base = (ROOT / 'simulacion_unificada/mppt_unificado_50w.m').read_text(encoding='utf-8')
code = apply_transformations(source(2759), 'code', base)
code = code.replace('mppt_combinado_v3', 'mppt_combinado_v4')
code = apply_transformations(source(3571), 'code', code)
for number, old, new, oldmode, newmode in [(3674, 'v4', 'v5', 8, 9), (3708, 'v5', 'v6', 9, 10), (3876, 'v6', 'v7', 10, 11)]:
    code = code.replace('mppt_combinado_' + old, 'mppt_combinado_' + new)
    code = code.replace(f'cfg(11)=={oldmode}', f'cfg(11)=={newmode}')
    code = apply_transformations(source(number), 'c', code)
code = apply_transformations(source(3914), 'c', code)
actual = hashlib.sha256(code.encode('utf-8')).hexdigest()
assert actual == EXPECTED, (actual, EXPECTED)
(HERE / 'mppt_combinado_v7.m').write_text(code, encoding='utf-8')

def texts(value):
    if isinstance(value, dict):
        for k, v in value.items():
            if k not in {'encrypted_content', 'internal_chat_message_metadata_passthrough'}:
                yield from texts(v)
    elif isinstance(value, list):
        for v in value:
            yield from texts(v)
    elif isinstance(value, str):
        try:
            decoded = json.loads(value)
        except (ValueError, TypeError):
            yield value
        else:
            yield from texts(decoded)

expected_results = None
for text in texts(records[4227]):
    for pos, char in enumerate(text):
        if char != '{':
            continue
        try:
            obj, _ = json.JSONDecoder().raw_decode(text[pos:])
        except ValueError:
            continue
        if isinstance(obj, dict) and obj.get('codigo_sha256') == EXPECTED:
            expected_results = obj
            break
    if expected_results:
        break
if expected_results:
    (HERE / 'resultados_v7_historicos.json').write_text(json.dumps(expected_results, ensure_ascii=False, indent=2), encoding='utf-8')
record = {'codigo_sha256': actual, 'coincide_con_hash_archivado': True, 'fuente': 'Registro de edicion previo a la restauracion',
          'transformaciones_recuperadas': [2759, 3571, 3674, 3708, 3876, 3914],
          'registro_verificacion_hash': 4227, 'modo': 11, 'intervalo_sondeo_s': 1.5,
          'base_controlador_sha256': hashlib.sha256((ROOT / 'simulacion_unificada/mppt_unificado_50w.m').read_bytes()).hexdigest(),
          'alcance': 'Recuperacion exacta del codigo V7 previamente evaluado. Las comparaciones nuevas deben ejecutarse, no inferirse de las anteriores.'}
(HERE / 'procedencia_v7.json').write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps({'recovered_V7_SHA256': actual, 'matches_archive': True,
                  'historical_result_keys': list(expected_results) if expected_results else []}, indent=2))
