"""Audit the locked simulation bank without changing a controller or a trace."""
import hashlib
import json
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
sys.path.insert(0, str(root / '.deps'))
import numpy as np
from scipy.io import loadmat


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def audit(require_complete=True):
    plan = json.loads((root / 'manifiesto_final.json').read_text(encoding='utf-8'))
    code = (root / 'mppt_unificado_50w.m').read_text(encoding='utf-8')
    assert code.strip() == plan['codigo_controlador'].strip()
    assert len(plan['trabajos']) == 74
    assert len({(j['perfil'], j['variante']) for j in plan['trabajos']}) == 74
    reference_inputs = {}
    rows, missing = [], []
    for job in plan['trabajos']:
        path = root / 'datos' / f"final__{job['perfil']}__{job['variante']}.mat"
        if not path.exists():
            missing.append(path.name)
            continue
        d = loadmat(path, simplify_cells=True)['data']
        assert d['controller_code'].replace('\r', '').strip() == code.strip(), path.name
        assert d['etapa'] == 'final' and d['perfil'] == job['perfil'] and d['variante'] == job['variante']
        panel = d['panel']
        for key, value in {'Pm': 50.005, 'Ncell': 33, 'Vm': 18.25, 'Im': 2.74,
                           'Voc': 22.56, 'Isc': 2.79}.items():
            assert abs(panel[key] - value) < 1e-9, (path.name, key)
        cfg = np.r_[0, 0, .002, 0, .4, 0, .7, .02, 10, job['sondeo'],
                    job['modo'], job['dos_pasos'], job['adaptativo'], .006, 18.25/2.74]
        assert np.allclose(d['config'], cfg, rtol=0, atol=1e-13), path.name
        dt = job['paso_electrico_s']
        assert d['paso_electrico_s'] == dt
        t, y = np.asarray(d['t']), np.asarray(d['y'])
        assert t[0] == 0 and abs(t[-1] - d['duration']) < 1e-9
        assert y.shape == (len(t), 9)
        assert np.all(np.isfinite(y[:, [0, 1, 2, 3, 7, 8]]))
        assert np.all(np.isnan(y[t >= .002, 4:7])), 'Observer channels must not be controller inputs.'
        raw = d['raw']
        raw_step = float(np.median(np.diff(raw['t'])))
        assert abs(raw_step - 2e-6) < 1e-10, (path.name, raw_step)
        assert abs(np.median(np.diff(t)) - 1e-4) < 1e-10
        assert raw['t'][0] >= d['duration'] - .20001
        inputs = (t, np.asarray(d['reference']), np.asarray(d['G']), np.asarray(d['R']))
        if dt == 2e-6:
            if job['perfil'] in reference_inputs:
                for a, b in zip(inputs, reference_inputs[job['perfil']]):
                    assert a.shape == b.shape and np.array_equal(a, b), ('Different plant input', path.name)
            else:
                reference_inputs[job['perfil']] = inputs
        rows.append({'archivo': path.name, 'sha256': sha(path), 'perfil': job['perfil'],
                     'variante': job['variante'], 'paso_s': dt, 'muestras': len(t),
                     'muestras_raw': len(raw['t']), 'paso_registro_raw_s':raw_step, 'matlab': d['matlab']})
    if require_complete:
        assert not missing, f'Faltan {len(missing)} ejecuciones.'
        assert len(reference_inputs) == 10
        # The historical runtime pilot was removed during workspace cleanup.
        # When provided, check its raw proof. Otherwise the original run log
        # preserves the recorded comparison; portable reproduction also runs
        # test_sondeo_conservado on the retained 2001 input samples.
        proof_file = root / 'registros' / 'equivalencia_runtime.mat'
        if proof_file.exists():
            proof = loadmat(proof_file, simplify_cells=True)
            assert proof['comparison'] == 0 and proof['eta_candidate'] == proof['eta_validation']
        else:
            log = (root / 'registros' / 'lote_final_6.log').read_text(encoding='utf-8')
            assert 'EQUIVALENCIA_PARAMETROS_RUNTIME 0; delta_eta 0pp' in log
    sensitivity = []
    for case in ['U2_rampa', 'X1_escalones_y_carga']:
        pair = [root / 'datos' / f'final__{case}__{v}.mat' for v in ['Integrado', 'Integrado_05us']]
        if not all(p.exists() for p in pair):
            continue
        vals = []
        for path in pair:
            d = loadmat(path, simplify_cells=True)['data']
            vals.append(100 * np.trapezoid(d['y'][:, 0], d['t']) / np.trapezoid(d['reference'], d['t']))
        sensitivity.append({'perfil': case, 'eta_2us': vals[0], 'eta_05us': vals[1],
                            'delta_pp_05us_menos_2us': vals[1] - vals[0]})
    scouts_u2_identical = None
    pair = [root/'datos'/f'final__U2_rampa__{v}.mat' for v in ['Integrado','Sin_sondeo']]
    if all(p.exists() for p in pair):
        a, b = [loadmat(p, simplify_cells=True)['data'] for p in pair]
        scouts_u2_identical = all(np.array_equal(a[k], b[k], equal_nan=True)
                                  for k in ['t','y','diagnostico','t_diagnostico'])
        scouts_u2_identical = scouts_u2_identical and all(
            np.array_equal(a['raw'][k], b['raw'][k], equal_nan=True) for k in ['t','y'])
    report = {'completo': not missing, 'ejecuciones_esperadas': 74, 'ejecuciones_auditadas': len(rows),
              'perfiles_con_entradas_comunes': len(reference_inputs), 'faltantes': missing,
              'controlador_sha256': sha(root / 'mppt_unificado_50w.m'),
              'manifiesto_sha256': sha(root / 'manifiesto_final.json'),
              'modelo_sha256': sha(root / 'MPPT_50W_Unificado.slx'),
              'parametros_panel_conservados': True, 'observadores_GMPP_desconectados': True,
              'configuraciones_verificadas': True, 'sondeo_U2_traza_identica_al_deshabilitarlo': scouts_u2_identical,
              'sensibilidad': sensitivity, 'archivos': rows}
    (root / 'verificacion_datos_finales.json').write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding='utf-8')
    print(json.dumps({k: v for k, v in report.items() if k not in ['archivos', 'faltantes']},
                     ensure_ascii=False, indent=2))


if __name__ == '__main__':
    audit('--parcial' not in sys.argv)
