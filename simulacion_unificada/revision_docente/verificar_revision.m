function verificar_revision
% Independently integrate all original and added power traces.
folder = fileparts(mfilename('fullpath'));
root = fileparts(folder);
plan = jsondecode(fileread(fullfile(folder, 'protocolo.json')));
rows = jsondecode(fileread(fullfile(folder, 'resultados.json')));
oldRows = jsondecode(fileread(fullfile(root, 'metricas.json')));
oldRows = oldRows(strcmp({oldRows.etapa}, 'final'));
assert(numel(oldRows) == 74 && numel(rows) == 38);
maxDifference = 0;
for k = 1:numel(oldRows)
    row = oldRows(k);
    file = fullfile(root, 'datos', row.archivo);
    checkHash(file, row.sha256);
    loaded = load(file, 'data');
    d = loaded.data;
    maxDifference = max(maxDifference, checkEnergy(d.t, d.y(:, 1), d.reference, row));
end
for k = 1:numel(rows)
    row = rows(k);
    file = fullfile(folder, row.archivo);
    checkHash(file, row.sha256);
    loaded = load(file, 'data');
    d = loaded.data;
    assert(d.config(3) == row.paso);
    assert(d.panel.Ncell == 33 && abs(d.panel.Pm - 50.005) < 1e-8);
    assert(d.paso_electrico_s == 2e-6);
    maxDifference = max(maxDifference, checkEnergy(d.t, d.y(:, 1), d.reference, row));
end
selected = jsondecode(fileread(fullfile(folder, 'seleccion_congelada.json')));
scores = selected.puntuaciones;
for a = 1:numel(plan.controles)
    algorithm = plan.controles{a};
    for h = reshape(plan.pasos, 1, [])
        mask = strcmp({rows.fase}, 'ajuste') & strcmp({rows.variante}, algorithm) & abs([rows.paso] - h) < 1e-12;
        assert(nnz(mask) == 3);
        score = scores(strcmp({scores.control}, algorithm) & abs([scores.paso] - h) < 1e-12);
        assert(abs(mean([rows(mask).eta_E]) - score.media_eta_E) < 1e-10);
    end
    holdout = rows(strcmp({rows.fase}, 'evaluacion') & strcmp({rows.variante}, algorithm));
    assert(numel(holdout) == 7);
    assert(all([holdout.paso] == selected.seleccion.(algorithm)));
end
verify = struct('correcta', true, 'trazas_originales', 74, 'celdas_adicionales', 38, ...
    'max_delta_eta_pp', maxDifference, 'pasos_evaluacion_congelados', true, ...
    'mismo_panel_y_paso_electrico', true, 'ecuacion_energia_verificada', true);
file = fopen(fullfile(folder, 'verificacion.json'), 'w');
fprintf(file, '%s', jsonencode(verify, 'PrettyPrint', true));
fclose(file);
fprintf('VERIFICACION_COMPLETA: 74 trazas originales y 38 celdas; delta maxima %.3g pp\n', maxDifference);
end

function delta = checkEnergy(t, p, ref, row)
assert(all(diff(t) > 0) && all(isfinite(p)) && all(isfinite(ref)));
dt = diff(t);
energy = sum(dt .* (p(1:end-1) + p(2:end)) / 2);
reference = sum(dt .* (ref(1:end-1) + ref(2:end)) / 2);
eta = 100 * energy / reference;
delta = abs(eta - row.eta_E);
assert(delta < 1e-8 && abs(energy - row.energia_J) < 1e-8);
assert(abs(reference - row.referencia_J) < 1e-8);
end

function checkHash(file, expected)
fid = fopen(file, 'rb');
assert(fid ~= -1);
bytes = fread(fid, Inf, '*uint8');
fclose(fid);
digest = java.security.MessageDigest.getInstance('SHA-256');
digest.update(bytes);
actual = lower(reshape(dec2hex(typecast(digest.digest(), 'uint8'), 2).', 1, []));
assert(strcmp(actual, expected), 'Changed input: %s', file);
end
