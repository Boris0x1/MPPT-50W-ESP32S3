function sensibilidad_combinacion_final
% Post-closure sensitivity, without retuning published controllers or R9.
here=fileparts(mfilename('fullpath')); study=fileparts(here);
ext=fullfile(study,'mejora_control'); addpath(study,fullfile(study,'fuentes'));
planFile=fullfile(here,'protocolo_comprobacion.json'); plan=readJson(planFile);
audit=readJson(fullfile(here,'auditoria_original.json')); assert(audit.verificacion_correcta);
modelFile=fullfile(ext,'MPPT_50W_Combinacion_Mejorada.slx');
source=fullfile(ext,'mppt_combinacion_mejorada_50w.m'); code=fileread(source);
assert(strcmp(sha(modelFile),plan.modelo_sha256) && strcmp(sha(source),plan.codigo_sha256));
original=readJson(fullfile(ext,'retorno_completo.json'));
cache=fullfile(here,'.cache'); dataRoot=fullfile(here,'datos');
if ~isfolder(dataRoot),mkdir(dataRoot);end
Simulink.fileGenControl('set','CacheFolder',cache,'CodeGenFolder',cache,'createDir',true);
set_param(0,'GlobalUseClassicAccelMode','off');
model='MPPT_50W_Combinacion_Mejorada'; load_system(modelFile);
closer=onCleanup(@()close_system(model,0));
mw=get_param(model,'ModelWorkspace'); branch=[model '/Hibrido_VI_Supervisor'];
panel=getVariable(mw,'Panel50W');
assert(panel.Ncell==33 && abs(panel.Pm-50.005)<1e-9);
assert(getVariable(mw,'TsMPPT')==.002);
assert(getVariable(mw,'TsPower')==2e-6 && getVariable(mw,'AverageN')==500);
assert(strcmp(get_param([branch '/Configuracion'],'BlockType'),'FromWorkspace'));
assert(strcmp(get_param(model,'LoadInitialState'),'off'));
rt=sfroot; chart=rt.find('-isa','Stateflow.EMChart','Path',[branch '/MPPT']);
assert(strcmp(strrep(chart.Script,char(13),''),strrep(code,char(13),'')));
set_param(model,'SimulationMode','accelerator','SimCompilerOptimization','off');
set_param([model '/powergui'],'EnableUseOfTLC','on');

% A genuine rerun first establishes identity of the historical runner.
q=original(strcmp({original.perfil},'U2_rampa'));
reg=runOne('U2_rampa',.024,'regresion');
assert(abs(reg.eta_E-q.eta_E)<1e-8 && abs(reg.energia_J-q.energia_J)<1e-8);
assert(abs(reg.referencia_J-q.referencia_J)<1e-8);
writeJson(fullfile(here,'regresion_combinacion_final.json'),struct('correcta',true, ...
    'delta_eta_pp',reg.eta_E-q.eta_E,'corrida',reg,'original',q.archivo));

rows=struct([]);
for j=1:numel(plan.ganancias)
    gain=plan.ganancias(j);
    for k=1:numel(plan.perfiles)
        profile=plan.perfiles{k};
        status=struct('estado','simulando','ganancia',gain,'perfil',profile,'celdas_completas',numel(rows));
        writeJson(fullfile(here,'estado.json'),status);
        if abs(gain-.024)<1e-12
            old=original(strcmp({original.perfil},profile));assert(numel(old)==1);
            file=fullfile(ext,old.archivo);assert(strcmp(sha(file),old.sha256));
            s=load(file,'data');d=s.data;
            validate(d,profile,gain);
            row=makeRow(d,file,'reutilizado');
            assert(abs(row.eta_E-old.eta_E)<1e-8);
        else
            row=runOne(profile,gain,'barrido');
        end
        rows=append(rows,row);
        writeJson(fullfile(here,'sensibilidad_combinacion_final.json'),rows);
        fprintf('SENSIBILIDAD_FINAL %d/12 %s kappa=%.3f eta=%.9f %s\n', ...
            numel(rows),profile,gain,row.eta_E,row.origen);
    end
end
scores=struct([]);means=zeros(4,1);
for j=1:4
    q=rows(abs([rows.ganancia]-plan.ganancias(j))<1e-12);assert(numel(q)==3);
    means(j)=mean([q.eta_E]);
    scores=append(scores,struct('ganancia',plan.ganancias(j),'media_eta_E',means(j),'celdas',3));
end
winner=find(means>=max(means)-1e-9,1);
report=struct('correcta',true,'codigo_sha256',plan.codigo_sha256,'modelo_sha256',plan.modelo_sha256, ...
    'protocolo_sha256',sha(planFile),'matlab',version,'puntuaciones',scores, ...
    'mejor_candidato_descriptivo',plan.ganancias(winner),'ganancia_publicada_conservada',.024, ...
    'celdas',12,'celdas_nuevas',9,'celdas_historicas_reutilizadas',3, ...
    'regresiones_adicionales',1,'regresion_correcta',true,'R9_sin_reajuste',true, ...
    'alcance','Comprobacion descriptiva posterior al cierre. No sustituye resultados publicados ni demuestra equivalencia historica de desarrollo.');
writeJson(fullfile(here,'verificacion_combinacion_final.json'),report);
writetable(struct2table(rows),fullfile(here,'sensibilidad_combinacion_final.csv'));
assert(strcmp(sha(modelFile),plan.modelo_sha256) && strcmp(sha(source),plan.codigo_sha256));
writeJson(fullfile(here,'estado.json'),struct('estado','terminado','celdas_completas',12));
fprintf('COMPROBACION_FINAL_COMPLETA: 9 celdas nuevas, 3 reutilizadas y 1 regresion adicional.\n');

    function row=runOne(profile,gain,label)
        file=fullfile(dataRoot,sprintf('%s__g%05d__%s.mat',profile,round(gain*1e6),label));
        if isfile(file)
            s=load(file,'data');d=s.data;
            assert(strcmp(d.protocolo_sha256,sha(planFile)));
            validate(d,profile,gain);
            row=makeRow(d,file,'nuevo_archivado'); return
        end
        p=cargar_perfil(profile,panel);
        cfg=[0 0 gain 0 .4 0 .7 .02 10 1 8 1 1 .040 panel.Vm/panel.Im];
        fijar_configuracion(mw,cfg);asignar_perfil(mw,p);
        set_param([branch '/PV_y_Boost/Ventana_raw'],'Time',num2str(p.duration-.2));
        set_param(model,'StopTime',num2str(p.duration));
        timer=tic; o=sim(model); elapsed=toc(timer);
        [t,y]=unpack(o.mppt_log);[td,diag]=unpack(o.diagnostico_vi_nuevo);
        [tr,raw]=unpack(o.raw_Hibrido_VI_Supervisor);
        reference=interp1(p.t,p.reference,t,'previous');
        d=struct('t',t,'y',y,'reference',reference,'t_raw',tr,'P_raw',raw(:,1), ...
            't_diagnostico',td,'diagnostico',diag,'G',p.G,'R',p.R,'events',p.events, ...
            'duration',p.duration,'panel',panel,'config',cfg,'perfil',profile, ...
            'controller_code',code,'codigo_sha256',plan.codigo_sha256, ...
            'modelo_sha256',plan.modelo_sha256,'protocolo_sha256',sha(planFile), ...
            'paso_electrico_s',2e-6,'elapsed_s',elapsed,'matlab',version, ...
            'fecha_utc',char(datetime('now','TimeZone','UTC')),'etapa',['comprobacion_final_' label]);
        validate(d,profile,gain); data=d; %#ok<NASGU>
        save(file,'data','-v7');
        row=makeRow(d,file,'nuevo');
        fprintf('CORRIDA_REAL %s g=%.3f eta=%.9f elapsed=%.1fs\n',profile,gain,row.eta_E,elapsed);
    end

    function validate(d,profile,gain)
        assert(strcmp(d.controller_code,code) && strcmp(d.codigo_sha256,plan.codigo_sha256));
        assert(d.paso_electrico_s==2e-6 && isequal(d.panel,panel));
        expected=[0 0 gain 0 .4 0 .7 .02 10 1 8 1 1 .040 panel.Vm/panel.Im];
        assert(isequal(d.config,expected));
        p=cargar_perfil(profile,panel);
        assert(isequal(double(d.G),double(p.G)) && isequal(double(d.R),double(p.R)));
        assert(max(abs(d.reference-interp1(p.t,p.reference,d.t,'previous')))<1e-9);
        assert(d.t(1)==0 && abs(d.t(end)-p.duration)<1e-9 && all(diff(d.t)>0));
        assert(all(abs(diff(d.t)-.0001)<1e-12));
        assert(all(abs(diff(d.t_diagnostico)-.002)<1e-12));
        assert(all(isfinite(d.y(:,[1:4 8:9])),'all'));
        assert(all(isnan(d.y(d.t>=.002,5:7)),'all'));
    end
end

function q=makeRow(d,file,origin)
dt=diff(d.t);E=sum(dt.*(d.y(1:end-1,1)+d.y(2:end,1))/2);
Er=sum(dt.*(d.reference(1:end-1)+d.reference(2:end))/2);
q=struct('perfil',d.perfil,'ganancia',d.config(3),'eta_E',100*E/Er, ...
    'energia_J',E,'referencia_J',Er,'archivo',file,'sha256',sha(file), ...
    'origen',origin,'elapsed_s',d.elapsed_s);
end
function [t,y]=unpack(s)
t=s.Time;y=squeeze(s.Data);if size(y,1)~=numel(t),y=y.';end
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
