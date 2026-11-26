function auditar_mayor2
% Independent read-only audit of archived MPPT selection and comparison data.
here = fileparts(mfilename('fullpath'));
study = fileparts(here);
addpath(study, fullfile(study, 'fuentes'));
classic = fullfile(study, 'revision_docente');
ext = fullfile(study, 'mejora_control');
plan = readJson(fullfile(classic, 'protocolo.json'));
chosen = readJson(fullfile(classic, 'seleccion_congelada.json'));
gainPlan = readJson(fullfile(ext, 'protocolo_diseno.json'));
gainChosen = readJson(fullfile(ext, 'seleccion_congelada.json'));
closed = readJson(fullfile(ext, 'cierre_definitivo.json'));
assert(isequal(plan.pasos(:), [.001;.002;.004;.008]));
assert(isequal(plan.perfiles_ajuste, gainPlan.ajuste));
assert(isequal(gainPlan.ganancias(:), [.008;.016;.024;.032]));
assert(strcmp(sha(fullfile(classic, 'protocolo.json')), chosen.protocolo_sha256));
assert(strcmp(sha(fullfile(ext, 'protocolo_diseno.json')), gainChosen.protocolo_sha256));
assert(strcmp(sha(fullfile(study, 'MPPT_50W_Unificado.slx')), plan.modelo_sha256));
assert(strcmp(sha(fullfile(study, 'mppt_unificado_50w.m')), plan.controlador_sha256));
assert(strcmp(sha(fullfile(ext, 'mppt_extendido_50w.m')), gainChosen.codigo_sha256));
assert(strcmp(sha(fullfile(ext, 'mppt_combinacion_mejorada_50w.m')), closed.codigo_sha256.Combinacion_ext));

old = readJson(fullfile(study, 'metricas.json'));
old = old(strcmp({old.etapa}, 'final'));
steps = readJson(fullfile(classic, 'resultados.json'));
train = readJson(fullfile(ext, 'ajuste.json'));
test = readJson(fullfile(ext, 'evaluacion.json'));
finalC = readJson(fullfile(ext, 'retorno_completo.json'));
reserved = readJson(fullfile(ext, 'reservado_final.json'));
assert(numel(old)==74 && numel(steps)==38 && numel(train)==24);
assert(numel(test)==14 && numel(finalC)==10 && numel(reserved)==4);
groups = {old,steps,train,test,finalC,reserved};
folders = {fullfile(study,'datos'),classic,ext,ext,ext,ext};
labels = {'originales','pasos','ganancias','evaluacion_previa','combinacion_final','R9'};
seen = containers.Map;
profileEvidence = containers.Map;
evidence = struct([]);
largest = 0;
for g = 1:numel(groups)
    rows = groups{g};
    for k = 1:numel(rows)
        q = rows(k); file = fullfile(folders{g}, q.archivo);
        file = char(java.io.File(file).getCanonicalPath());
        assert(strcmp(sha(file),q.sha256), 'Hash diferente: %s',file);
        if isKey(seen,file), continue; end
        loaded = load(file,'data'); d = loaded.data;
        assert(all(diff(d.t)>0) && d.t(1)==0);
        assert(abs(d.t(end)-d.duration)<1e-9);
        assert(all(isfinite(d.y(:,1))) && all(isfinite(d.reference)));
        dt = diff(d.t);
        E = sum(dt.*(d.y(1:end-1,1)+d.y(2:end,1))/2);
        Er = sum(dt.*(d.reference(1:end-1)+d.reference(2:end))/2);
        eta = 100*E/Er;
        delta = abs(eta-q.eta_E); largest = max(largest,delta);
        assert(delta<1e-8 && abs(E-q.energia_J)<1e-8 && abs(Er-q.referencia_J)<1e-8);
        assert(all(abs(diff(d.t)-.0001)<1e-12));
        assert(d.config(5)==.4 && d.config(6)==0 && d.config(7)==.7);
        assert(d.config(8)==.02 && d.config(9)==10);
        assert(abs(d.panel.Pm-50.005)<1e-9 && d.panel.Ncell==33);
        assert(abs(d.panel.Vm-18.25)<1e-9 && abs(d.panel.Im-2.74)<1e-9);
        if g>1, assert(d.paso_electrico_s==2e-6); end
        if g==2, assert(abs(d.config(3)-q.paso)<1e-12); end
        if g>=3, assert(abs(d.config(3)-q.ganancia)<1e-12); end
        if g<=2
            source = fullfile(study,'mppt_unificado_50w.m');
        elseif g==5 || (g==6 && strcmp(q.control,'Combinacion_ext'))
            source = fullfile(ext,'mppt_combinacion_mejorada_50w.m');
        elseif g==6 && any(strcmp(q.control,{'PO','INC'}))
            % R9 uses the extended source for all modes except final C+.
            source = fullfile(ext,'mppt_extendido_50w.m');
        else
            source = fullfile(ext,'mppt_extendido_50w.m');
        end
        assert(strcmp(strrep(d.controller_code,char(13),''),strrep(fileread(source),char(13),'')));
        if ~strcmp(q.perfil,'R9')
            p = cargar_perfil(q.perfil,d.panel);
            expectedRef = interp1(p.t,p.reference,d.t,'previous');
            assert(max(abs(d.reference-expectedRef))<1e-9);
            if isfield(d,'G')
                expectedG=p.G;
                if size(d.G,1)==numel(d.t),expectedG=interp1(p.t,p.G,d.t,'previous');end
                assert(isequal(double(d.G),double(expectedG)),'Irradiancia diferente: %s',file);
            end
            if isfield(d,'R')
                expectedR=p.R;
                if size(d.R,1)==numel(d.t),expectedR=interp1(p.t,p.R,d.t,'previous');end
                assert(isequal(double(d.R),double(expectedR)),'Carga diferente: %s',file);
            end
            if isKey(profileEvidence,q.perfil)
                prev = profileEvidence(q.perfil);
                assert(isequal(d.t,prev.t) && max(abs(d.reference-prev.reference))<1e-9);
                assert(isequal(d.panel,prev.panel));
            else
                profileEvidence(q.perfil)=struct('t',d.t,'reference',d.reference,'panel',d.panel);
            end
        end
        if g>=3
            assert(all(isnan(d.y(d.t>=.002,5:7)),'all'));
            assert(all(abs(diff(d.t_diagnostico)-.002)<1e-12));
        end
        item = struct('grupo',labels{g},'archivo',file,'sha256',q.sha256, ...
            'perfil',q.perfil,'eta_recalculada',eta,'delta_eta_pp',delta, ...
            'energia_J',E,'referencia_J',Er,'config',d.config, ...
            'codigo_archivado_igual_fuente',true,'matlab',d.matlab);
        evidence = append(evidence,item); seen(file)=true;
    end
    fprintf('AUDITADO %s: %d celdas; acumulado %d MAT unicos\n',labels{g},numel(rows),numel(evidence));
end

stepScores = struct([]); gainScores = struct([]);
for a = 1:2
    alg = plan.controles{a}; means = zeros(4,1);
    for j = 1:4
        h=plan.pasos(j);
        mask=strcmp({steps.fase},'ajuste') & strcmp({steps.variante},alg) & abs([steps.paso]-h)<1e-12;
        q=steps(mask); assert(numel(q)==3 && isequal(sort({q.perfil}),sort(plan.perfiles_ajuste(:).')));
        means(j)=mean([q.eta_E]);
        score=chosen.puntuaciones(strcmp({chosen.puntuaciones.control},alg) & abs([chosen.puntuaciones.paso]-h)<1e-12);
        assert(abs(means(j)-score.media_eta_E)<1e-10);
        stepScores=append(stepScores,struct('control',alg,'paso',h,'media_eta_E',means(j),'celdas',3));
    end
    winner=find(means>=max(means)-1e-9,1);
    assert(plan.pasos(winner)==chosen.seleccion.(alg));
    rest=steps(strcmp({steps.fase},'evaluacion') & strcmp({steps.variante},alg));
    assert(numel(rest)==7 && all([rest.paso]==chosen.seleccion.(alg)));
    algs={'Meng_ext','Combinacion_ext'}; alg=algs{a}; means=zeros(4,1);
    for j=1:4
        gain=gainPlan.ganancias(j);
        q=train(strcmp({train.control},alg) & abs([train.ganancia]-gain)<1e-12);
        assert(numel(q)==3 && isequal(sort({q.perfil}),sort(plan.perfiles_ajuste(:).')));
        means(j)=mean([q.eta_E]);
        score=gainChosen.puntuaciones(strcmp({gainChosen.puntuaciones.control},alg) & abs([gainChosen.puntuaciones.ganancia]-gain)<1e-12);
        assert(abs(means(j)-score.media_eta_E)<1e-10);
        gainScores=append(gainScores,struct('control',alg,'ganancia',gain,'media_eta_E',means(j),'celdas',3));
    end
    winner=find(means>=max(means)-1e-9,1);
    assert(gainPlan.ganancias(winner)==gainChosen.seleccion.(alg));
end

% Reconstruct every cell of Table 9 from its verified source record.
names={'E1_escalones_articulo','E2_rampa20_articulo','E3_rampa50_articulo','U2_rampa','PSC_fuerte','PSC_moderado','PSC_dinamico','X1_escalones_y_carga','X3_lobulo_remoto','X5_lobulos_secundarios'};
matrix=zeros(10,9);
for k=1:10
    p=names{k};
    oldControl={'PO','INC','Meng_VI','Sondeo_base','Integrado'}; cols=[1 3 5 7 8];
    for j=1:5
        q=old(strcmp({old.perfil},p)&strcmp({old.variante},oldControl{j})); assert(numel(q)==1);
        matrix(k,cols(j))=q.eta_E;
    end
    algs={'PO','INC'};
    for j=1:2
        q=steps(strcmp({steps.perfil},p)&strcmp({steps.variante},algs{j})&abs([steps.paso]-.004)<1e-12);assert(numel(q)==1);
        matrix(k,2*j)=q.eta_E;
    end
    allExt=[train;test];
    q=allExt(strcmp({allExt.perfil},p)&strcmp({allExt.control},'Meng_ext')&abs([allExt.ganancia]-.032)<1e-12);assert(numel(q)==1);
    matrix(k,6)=q.eta_E;
    q=finalC(strcmp({finalC.perfil},p));assert(numel(q)==1 && q.ganancia==.024);
    matrix(k,9)=q.eta_E;
end
assert(matrix(7,3)>matrix(7,6) && matrix(7,3)>matrix(7,9),'PSC-D adverso debe conservarse.');
T=array2table(matrix,'VariableNames',{'PO_002','PO_004','INC_002','INC_004','Meng_VI','Meng_mas','Sondeo','Combinacion_base','Combinacion_mas'},'RowNames',names);
writetable(T,fullfile(here,'tabla9_recalculada.csv'),'WriteRowNames',true);
writetable(struct2table(stepScores),fullfile(here,'tabla8_recalculada.csv'));
report=struct('verificacion_correcta',true,'matlab',version,'trazas_unicas',numel(evidence), ...
    'max_delta_eta_pp',largest,'seleccion_pasos',chosen.seleccion,'puntuaciones_pasos',stepScores, ...
    'puntuaciones_ganancias_version_previa',gainScores,'tabla9',matrix,'medias_tabla9',mean(matrix,1), ...
    'codigo_del_barrido_ganancias',gainChosen.codigo_sha256, ...
    'codigo_combinacion_final',closed.codigo_sha256.Combinacion_ext, ...
    'barrido_combinacion_anterior_al_cambio_codigo',~strcmp(gainChosen.codigo_sha256,closed.codigo_sha256.Combinacion_ext), ...
    'presupuesto_formal_por_control',12,'equivalencia_desarrollo_completo_demostrada',false, ...
    'alcance','La igualdad de 12 celdas de seleccion no demuestra igualdad del esfuerzo historico. No se ajusta con R9.', ...
    'estado_observacion','Parcialmente corregida: falta equivalencia verificable del presupuesto completo de desarrollo.', ...
    'evidencias',evidence);
writeJson(fullfile(here,'auditoria_original.json'),report);
fprintf('AUDITORIA_ORIGINAL_COMPLETA %d MAT; delta maxima %.3g pp\n',numel(evidence),largest);
end

function q=readJson(p),q=jsondecode(fileread(p));end
function rows=append(rows,q)
if isempty(rows),rows=q;else,rows(end+1)=q;end
end
function writeJson(p,q)
f=fopen(p,'w','n','UTF-8');assert(f~=-1);c=onCleanup(@()fclose(f));fprintf(f,'%s',jsonencode(q,'PrettyPrint',true));
end
function h=sha(p)
f=fopen(p,'rb');assert(f~=-1);c=onCleanup(@()fclose(f));b=fread(f,Inf,'*uint8');
md=java.security.MessageDigest.getInstance('SHA-256');md.update(b);
h=lower(reshape(dec2hex(typecast(md.digest(),'uint8'),2).',1,[]));
end
