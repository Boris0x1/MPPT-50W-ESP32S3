function ejecutar_revision
% Fixed-step sensitivity using the restored, unchanged 50 W Simulink plant.
revisionRoot = fileparts(mfilename('fullpath'));
studyRoot = fileparts(revisionRoot);
cd(studyRoot);
addpath(studyRoot, fullfile(studyRoot, 'fuentes'));
planFile = fullfile(revisionRoot, 'protocolo.json');
plan = jsondecode(fileread(planFile));
original = jsondecode(fileread(fullfile(revisionRoot, 'comparadores_originales.json')));
assert(strcmp(fileHash(fullfile(studyRoot, 'MPPT_50W_Unificado.slx')), plan.modelo_sha256));
assert(strcmp(fileHash(fullfile(studyRoot, 'mppt_unificado_50w.m')), plan.controlador_sha256));
test_algoritmo_meng;
test_sondeo_conservado;
cacheRoot = fullfile(revisionRoot, '.cache');
if ~isfolder(cacheRoot), mkdir(cacheRoot); end
dataRoot = fullfile(revisionRoot, 'datos');
if ~isfolder(dataRoot), mkdir(dataRoot); end
Simulink.fileGenControl('set', 'CacheFolder', cacheRoot, 'CodeGenFolder', cacheRoot, 'createDir', true);
set_param(0, 'GlobalUseClassicAccelMode', 'off');
model = 'MPPT_50W_Unificado';
load_system(fullfile(studyRoot, [model '.slx']));
closeModel = onCleanup(@() close_system(model, 0));
branch = [model '/Hibrido_VI_Supervisor'];
mw = get_param(model, 'ModelWorkspace');
panel = getVariable(mw, 'Panel50W');
assert(panel.Ncell == 33 && abs(panel.Pm - 50.005) < 1e-8);
assert(abs(panel.Vm - 18.25) < 1e-8 && abs(panel.Im - 2.74) < 1e-8);
assert(getVariable(mw, 'TsMPPT') == .002);
rt = sfroot;
ctl = rt.find('-isa', 'Stateflow.EMChart', 'Path', [branch '/MPPT']);
code = strrep(fileread(fullfile(studyRoot, 'mppt_unificado_50w.m')), char(13), '');
ctl.Script = code;
preparar_configuracion_variable(model, branch, mw);
assignin(mw, 'TsPower', plan.paso_electrico_s);
assignin(mw, 'AverageN', round(.001 / plan.paso_electrico_s));
set_param(model, 'SimulationMode', 'accelerator', 'SimCompilerOptimization', 'off');
set_param([model '/powergui'], 'EnableUseOfTLC', 'on');
rows = struct([]);
writeStatus('verificando', 0, '', '', .002);
% Independent regression of the runner against a restored original trace.
check = runCase('E1_escalones_articulo', 'PO', .002, 'regresion');
ref = original(strcmp({original.perfil}, check.perfil) & strcmp({original.variante}, 'PO'));
assert(abs(check.eta_E - ref.eta_E) < 1e-8, 'The runner differs from the restored baseline.');
assert(abs(check.rizado_W - ref.rizado_W) < 1e-6, 'Final raw window differs.');
writeJson(fullfile(revisionRoot, 'regresion.json'), struct('correcta', true, ...
    'delta_eta_pp', check.eta_E - ref.eta_E, 'delta_rango_W', check.rizado_W - ref.rizado_W));

for a = 1:numel(plan.controles)
    algorithm = plan.controles{a};
    for h = reshape(plan.pasos, 1, [])
        for c = 1:numel(plan.perfiles_ajuste)
            profile = plan.perfiles_ajuste{c};
            row = getCase(profile, algorithm, h, 'ajuste');
            rows = append(rows, row);
            writeJson(fullfile(revisionRoot, 'barrido.json'), rows);
        end
    end
end

% Select once from the declared three profiles and persist before evaluation.
selected = struct;
scores = struct([]);
for a = 1:numel(plan.controles)
    algorithm = plan.controles{a};
    means = zeros(size(plan.pasos));
    for k = 1:numel(plan.pasos)
        h = plan.pasos(k);
        mask = strcmp({rows.variante}, algorithm) & abs([rows.paso] - h) < 1e-12;
        assert(nnz(mask) == 3);
        means(k) = mean([rows(mask).eta_E]);
        scores = append(scores, struct('control', algorithm, 'paso', h, 'media_eta_E', means(k)));
    end
    winner = find(means >= max(means) - 1e-9, 1);
    selected.(algorithm) = plan.pasos(winner);
end
selectionFile = fullfile(revisionRoot, 'seleccion_congelada.json');
selection = struct('seleccion', selected, 'puntuaciones', scores, ...
    'protocolo_sha256', fileHash(planFile), 'fecha_utc', char(datetime('now', 'TimeZone', 'UTC')));
if isfile(selectionFile)
    previous = jsondecode(fileread(selectionFile));
    assert(isequaln(previous.seleccion, selected));
    assert(strcmp(previous.protocolo_sha256, selection.protocolo_sha256));
else
    writeJson(selectionFile, selection);
end
selectionHash = fileHash(selectionFile);
for a = 1:numel(plan.controles)
    algorithm = plan.controles{a};
    for c = 1:numel(plan.perfiles_evaluacion)
        assert(strcmp(fileHash(selectionFile), selectionHash));
        row = getCase(plan.perfiles_evaluacion{c}, algorithm, selected.(algorithm), 'evaluacion');
        rows = append(rows, row);
        writeJson(fullfile(revisionRoot, 'resultados.json'), rows);
    end
end
writeJson(fullfile(revisionRoot, 'resultados.json'), rows);
assert(strcmp(fileHash(fullfile(studyRoot, 'MPPT_50W_Unificado.slx')), plan.modelo_sha256));
assert(strcmp(fileHash(fullfile(studyRoot, 'mppt_unificado_50w.m')), plan.controlador_sha256));
writeStatus('terminado', numel(rows), '', '', 0);
fprintf('REVISION_COMPLETA %d celdas; PO h=%.6g; INC h=%.6g\n', numel(rows), selected.PO, selected.INC);

    function row = getCase(profile, algorithm, h, phase)
        if abs(h - .002) < 1e-12
            q = original(strcmp({original.perfil}, profile) & strcmp({original.variante}, algorithm));
            assert(numel(q) == 1);
            row = struct('perfil', profile, 'variante', algorithm, 'paso', h, 'fase', phase, ...
                'eta_E', q.eta_E, 'energia_J', q.energia_J, 'referencia_J', q.referencia_J, ...
                'rizado_W', q.rizado_W, 'eta_final', q.eta_final, 'archivo', ['../datos/' q.archivo], ...
                'sha256', q.sha256, 'reutilizado', true);
            assert(strcmp(fileHash(fullfile(studyRoot, 'datos', q.archivo)), q.sha256));
        else
            row = runCase(profile, algorithm, h, phase);
        end
    end

    function row = runCase(profile, algorithm, h, phase)
        name = sprintf('%s__%s__h%04d', profile, algorithm, round(h * 1e6));
        output = fullfile(dataRoot, [name '.mat']);
        if isfile(output)
            existing = load(output, 'data');
            assert(strcmp(existing.data.controller_code, code));
            assert(strcmp(existing.data.protocolo_sha256, fileHash(planFile)));
            assert(existing.data.config(3) == h && strcmp(existing.data.variante, algorithm));
            row = existing.data.metricas;
            row.fase = phase;
            row.sha256 = fileHash(output);
            fprintf('REUTILIZADO %s h=%.6g eta=%.9f\n', profile, h, row.eta_E);
            return
        end
        mode = double(strcmp(algorithm, 'INC'));
        cfg = [0 0 h 0 .4 0 .7 .02 10 1 mode 0 0 .006 panel.Vm / panel.Im];
        fijar_configuracion(mw, cfg);
        p = cargar_perfil(profile, panel);
        asignar_perfil(mw, p);
        set_param([branch '/PV_y_Boost/Ventana_raw'], 'Time', num2str(p.duration - .2));
        set_param(model, 'StopTime', num2str(p.duration));
        writeStatus('simulando', numel(rows), profile, algorithm, h);
        elapsedTimer = tic;
        o = sim(model);
        elapsed = toc(elapsedTimer);
        [t, y] = unpack(o.mppt_log);
        [tr, yr] = unpack(o.raw_Hibrido_VI_Supervisor);
        assert(all(isfinite(y(:, [1:4 8:9])), 'all'));
        assert(all(isnan(y(t >= .002, 5:7)), 'all'), 'Forbidden observers are connected.');
        reference = interp1(p.t, p.reference, t, 'previous');
        energy = trapz(t, y(:, 1));
        referenceEnergy = trapz(t, reference);
        win = tr >= p.duration - .18 & tr <= p.duration - .01;
        rawRef = interp1(t, reference, tr(win) + 1e-12, 'previous', 'extrap');
        error = yr(win, 1) - rawRef;
        final = t >= p.duration - .18 & t <= p.duration - .01;
        row = struct('perfil', profile, 'variante', algorithm, 'paso', h, 'fase', phase, ...
            'eta_E', 100 * energy / referenceEnergy, 'energia_J', energy, ...
            'referencia_J', referenceEnergy, 'rizado_W', max(error) - min(error), ...
            'eta_final', 100 * mean(y(final, 1)) / mean(reference(final)), ...
            'archivo', ['datos/' name '.mat'], 'sha256', '', 'reutilizado', false);
        % Compact raw evidence: the full averaged log and the raw power used
        % for the final-window metric. Other raw electrical channels are not
        % needed to reproduce these metrics and are not duplicated.
        data = struct('t', t, 'y', y, 'reference', reference, 't_raw', tr, 'P_raw', yr(:, 1), ...
            'events', p.events, 'duration', p.duration, 'elapsed_s', elapsed, ...
            'controller_code', code, 'config', cfg, 'panel', panel, ...
            'paso_electrico_s', plan.paso_electrico_s, 'perfil', profile, 'variante', algorithm, ...
            'fase', phase, 'matlab', version, 'protocolo_sha256', fileHash(planFile), ...
            'modelo_sha256', plan.modelo_sha256, 'metricas', row);
        save(output, 'data', '-v7');
        row.sha256 = fileHash(output);
        fprintf('LISTO %s %s h=%.6g eta=%.9f rango=%.9g W elapsed=%.1fs\n', ...
            profile, algorithm, h, row.eta_E, row.rizado_W, elapsed);
    end

    function writeStatus(state, index, profile, algorithm, h)
        writeJson(fullfile(revisionRoot, 'estado.json'), struct('estado', state, ...
            'indice', index, 'perfil', profile, 'control', algorithm, 'paso', h));
    end
end

function rows = append(rows, item)
if isempty(rows), rows = item; else, rows(end + 1) = item; end
end

function writeJson(file, value)
fid = fopen(file, 'w', 'n', 'UTF-8');
assert(fid ~= -1);
cleanup = onCleanup(@() fclose(fid));
fprintf(fid, '%s', jsonencode(value, 'PrettyPrint', true));
end

function result = fileHash(file)
digest = java.security.MessageDigest.getInstance('SHA-256');
fid = fopen(file, 'rb');
assert(fid ~= -1);
cleanup = onCleanup(@() fclose(fid));
bytes = fread(fid, Inf, '*uint8');
digest.update(bytes);
result = lower(reshape(dec2hex(typecast(digest.digest(), 'uint8'), 2).', 1, []));
end

function [t, y] = unpack(signal)
t = signal.Time;
y = squeeze(signal.Data);
if size(y, 1) ~= numel(t), y = y.'; end
end
