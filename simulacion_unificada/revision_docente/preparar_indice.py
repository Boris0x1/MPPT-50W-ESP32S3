"""Index simulation evidence in place, without duplicating large data files."""
from pathlib import Path
import hashlib, json

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
PROJECT = STUDY.parent

def main():
    status = json.loads((HERE / 'estado.json').read_text(encoding='utf-8'))
    verification = json.loads((HERE / 'verificacion.json').read_text(encoding='utf-8'))
    assert status['estado'] == 'terminado' and verification['correcta']
    excluded = {'INDICE_ENTREGA.json', 'fuentes_antes_revision.zip',
                'preparar_manuscrito.py', 'articulo_meng2025.pdf'}
    items = []
    for file in sorted(STUDY.rglob('*')):
        if not file.is_file() or file.name in excluded:
            continue
        if any(p in {'.cache', '.build', '__pycache__', 'slprj'} for p in file.parts):
            continue
        if file.suffix in {'.slxc', '.mexw64', '.autosave', '.pyc'}:
            continue
        items.append({'ruta': file.relative_to(PROJECT).as_posix(),
                      'bytes': file.stat().st_size,
                      'sha256': hashlib.sha256(file.read_bytes()).hexdigest()})
    payload = {'alcance': 'Material de simulacion disponible localmente para entrega; no constituye publicacion en un repositorio.',
               'archivo_principal': 'main.pdf', 'respuesta': 'Respuesta_observaciones.pdf',
               'banco_original_corridas': 74,
               'revision_corridas_nuevas': len(list((HERE / 'datos').glob('*.mat'))),
               'reproducir': 'simulacion_unificada/revision_docente/REPRODUCIR_REVISION.md',
               'documentacion_flujos': 'simulacion_unificada/revision_docente/FLUJOS_CONTROL.md',
               'dependencias': {'simulacion': 'MATLAB/Simulink R2024b Update 10 y Specialized Power Systems',
                                'tablas_revision': 'Python 3, biblioteca estandar',
                                'figuras_historicas': 'NumPy, SciPy y Matplotlib'},
               'nota_fuente_bibliografica': 'El PDF de Meng se conserva como fuente de consulta local, pero no se incluye en este indice de entrega de artefactos propios.',
               'archivos': items}
    (HERE / 'INDICE_ENTREGA.json').write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding='utf-8')
    print(f'Indexed {len(items)} simulation files in place. No duplicate data package created.')

if __name__ == '__main__':
    main()
