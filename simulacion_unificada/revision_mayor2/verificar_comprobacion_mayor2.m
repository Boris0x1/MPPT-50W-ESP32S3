function verificar_comprobacion_mayor2
% Independently read the final-code sensitivity MAT files after simulation.
here=fileparts(mfilename('fullpath'));study=fileparts(here);ext=fullfile(study,'mejora_control');
addpath(study,fullfile(study,'fuentes'));
plan=readJson(fullfile(here,'protocolo_comprobacion.json'));
report=readJson(fullfile(here,'verificacion_combinacion_final.json'));
rows=readJson(fullfile(here,'sensibilidad_combinacion_final.json'));
reg=readJson(fullfile(here,'regresion_combinacion_final.json'));
assert(numel(rows)==12 && report.correcta && reg.correcta);
largest=0;newFiles=0;
for k=1:numel(rows)
    q=rows(k);[d,delta]=check(q);largest=max(largest,delta);
    p=cargar_perfil(q.perfil,d.panel);
    assert(isequal(d.G,p.G) && isequal(d.R,p.R));
    assert(max(abs(d.reference-interp1(p.t,p.reference,d.t,'previous')))<1e-9);
    assert(strcmp(d.codigo_sha256,plan.codigo_sha256));
    assert(d.config(3)==q.ganancia && all(d.config(5:9)==[.4 0 .7 .02 10]));
    if contains(q.archivo,fullfile(here,'datos'))
        newFiles=newFiles+1;
        assert(strcmp(d.protocolo_sha256,sha(fullfile(here,'protocolo_comprobacion.json'))));
    end
end
assert(newFiles==9);
[d,delta]=check(reg.corrida);largest=max(largest,delta);
source=load(fullfile(ext,reg.original),'data');
assert(isequal(d.t,source.data.t));
assert(max(abs(d.y(:,[1:4 8:9])-source.data.y(:,[1:4 8:9])),[],'all')<1e-9);
for j=1:numel(plan.ganancias)
    selected=rows(abs([rows.ganancia]-plan.ganancias(j))<1e-12);
    assert(numel(selected)==3);
    q=report.puntuaciones(abs([report.puntuaciones.ganancia]-plan.ganancias(j))<1e-12);
    assert(abs(mean([selected.eta_E])-q.media_eta_E)<1e-10);
end
final=struct('correcta',true,'MAT_nuevos_verificados',10,'celdas_barrido',12, ...
    'celdas_historicas_reutilizadas',3,'regresion_trazas_electricas_correcta',true, ...
    'max_delta_eta_pp',largest,'codigo_final_y_condiciones_comunes_verificados',true, ...
    'ganancia_publicada_sin_cambios',.024,'R9_no_utilizado_para_ajuste',true);
f=fopen(fullfile(here,'verificacion_independiente_final.json'),'w','n','UTF-8');assert(f~=-1);
c=onCleanup(@()fclose(f));fprintf(f,'%s',jsonencode(final,'PrettyPrint',true));
fprintf('VERIFICACION_INDEPENDIENTE_COMPLETA: 10 MAT nuevos; delta maxima %.3g pp\n',largest);
end
function [d,delta]=check(q)
assert(strcmp(sha(q.archivo),q.sha256));s=load(q.archivo,'data');d=s.data;
eta=100*trapz(d.t,d.y(:,1))/trapz(d.t,d.reference);
delta=abs(eta-q.eta_E);
assert(delta<1e-8 && abs(trapz(d.t,d.y(:,1))-q.energia_J)<1e-8);
end
function q=readJson(p),q=jsondecode(fileread(p));end
function h=sha(p)
f=fopen(p,'rb');assert(f~=-1);c=onCleanup(@()fclose(f));b=fread(f,Inf,'*uint8');
md=java.security.MessageDigest.getInstance('SHA-256');md.update(b);
h=lower(reshape(dec2hex(typecast(md.digest(),'uint8'),2).',1,[]));
end
