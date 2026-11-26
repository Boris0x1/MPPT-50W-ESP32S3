function ejecutar_retorno(stage)
if nargin<1,stage='piloto';end
folder=fileparts(mfilename('fullpath'));root=fileparts(folder);cd(root);addpath(root,folder,fullfile(root,'fuentes'));
plan=jsondecode(fileread(fullfile(folder,'protocolo_diseno.json')));chosen=jsondecode(fileread(fullfile(folder,'seleccion_congelada.json')));
gain=chosen.seleccion.Combinacion_ext;
source=fullfile(folder,'mppt_combinacion_mejorada_50w.m');code=fileread(source);codeHash=sha(source);
assert(strcmp(sha(fullfile(root,'MPPT_50W_Unificado.slx')),plan.modelo_base_sha256));
cache=fullfile(folder,'.cache_retorno');Simulink.fileGenControl('set','CacheFolder',cache,'CodeGenFolder',cache,'createDir',true);
set_param(0,'GlobalUseClassicAccelMode','off');
model='MPPT_50W_Combinacion_Mejorada';modelFile=fullfile(folder,[model '.slx']);
if ~isfile(modelFile),copyfile(fullfile(root,'MPPT_50W_Unificado.slx'),modelFile);end
load_system(modelFile);closer=onCleanup(@()close_system(model,0));branch=[model '/Hibrido_VI_Supervisor'];
mw=get_param(model,'ModelWorkspace');panel=getVariable(mw,'Panel50W');assert(abs(panel.Pm-50.005)<1e-8 && panel.Ncell==33);
rt=sfroot;chart=rt.find('-isa','Stateflow.EMChart','Path',[branch '/MPPT']);chart.Script=code;
preparar_configuracion_variable(model,branch,mw);assignin(mw,'TsPower',2e-6);assignin(mw,'AverageN',500);
set_param(model,'SimulationMode','accelerator','SimCompilerOptimization','off');set_param([model '/powergui'],'EnableUseOfTLC','on');
dataRoot=fullfile(folder,'datos_retorno');if ~isfolder(dataRoot),mkdir(dataRoot);end
jobs=struct([]);
if strcmp(stage,'piloto')
    jobs=job('X5_lobulos_secundarios','Completo',1,1,1,0);
elseif strcmp(stage,'piloto_par')
    jobs=job('X3_lobulo_remoto','Completo',1,1,1,0);
    jobs=append(jobs,job('X5_lobulos_secundarios','Completo',1,1,1,0));
elseif strcmp(stage,'completo')
    cases={'E1_escalones_articulo','E2_rampa20_articulo','E3_rampa50_articulo','U2_rampa','PSC_fuerte','PSC_moderado','PSC_dinamico','X1_escalones_y_carga','X3_lobulo_remoto','X5_lobulos_secundarios'};
    for c=1:numel(cases),jobs=append(jobs,job(cases{c},'Completo',1,1,1,0));end
elseif strcmp(stage,'ablacion')
    cases={'U2_rampa','X1_escalones_y_carga'};labels={'Sin_memoria','Paso_fijo','Sin_sondeo','Sin_memoria_adaptacion'};bits=[0 1 1;1 0 1;1 1 0;0 0 1];
    for c=1:2
        for a=1:4,jobs=append(jobs,job(cases{c},labels{a},bits(a,1),bits(a,2),bits(a,3),0));end
    end
    for profile={'X3_lobulo_remoto','X5_lobulos_secundarios'},jobs=append(jobs,job(profile{1},'Sin_sondeo',1,1,0,0));end
    jobs=append(jobs,job('X5_lobulos_secundarios','Retorno_original_regresion',1,1,1,1));
else
    error('Etapa desconocida.');
end
rows=struct([]);
for k=1:numel(jobs)
    q=jobs(k);cfg=[q.sin_poda 0 gain 0 .4 0 .7 .02 10 q.sondeo 8 q.memoria q.adaptativo .040 panel.Vm/panel.Im];
    filename=[q.perfil '__' q.variante '__' codeHash(1:8) '.mat'];dest=fullfile(dataRoot,filename);
    writeJson(fullfile(folder,'estado_retorno.json'),struct('estado','simulando','etapa',stage,'indice',k,'total',numel(jobs),'perfil',q.perfil,'variante',q.variante));
    if isfile(dest)
        loaded=load(dest,'data');d=loaded.data;assert(strcmp(d.codigo_sha256,codeHash)&&isequal(d.config,cfg));
        row=d.metricas;row.etapa=['retorno_' stage];row.sha256=sha(dest);
    else
        p=cargar_perfil(q.perfil,panel);fijar_configuracion(mw,cfg);asignar_perfil(mw,p);
        set_param([branch '/PV_y_Boost/Ventana_raw'],'Time',num2str(p.duration-.2));set_param(model,'StopTime',num2str(p.duration));
        timer=tic;o=sim(model);elapsed=toc(timer);
        [t,y]=unpack(o.mppt_log);[tr,yr]=unpack(o.raw_Hibrido_VI_Supervisor);[td,diag]=unpack(o.diagnostico_vi_nuevo);
        assert(all(isfinite(y(:,[1:4 8:9])),'all')&&all(isnan(y(t>=.002,5:7)),'all'));
        reference=interp1(p.t,p.reference,t,'previous');E=trapz(t,y(:,1));Er=trapz(t,reference);
        w=tr>=p.duration-.18 & tr<=p.duration-.01;error=yr(w,1)-interp1(t,reference,tr(w)+1e-12,'previous','extrap');
        final=t>=p.duration-.18&t<=p.duration-.01;starts=find(diff([false;diag(:,2)>0])==1);n=sum(td(starts)<p.duration-1e-9);
        row=struct('perfil',q.perfil,'control','Combinacion_ext','ganancia',gain,'variante',q.variante,'etapa',['retorno_' stage], ...
            'eta_E',100*E/Er,'energia_J',E,'referencia_J',Er,'eta_final',100*mean(y(final,1))/mean(reference(final)), ...
            'rizado_W',max(error)-min(error),'exploraciones',n,'archivo',['datos_retorno/' filename],'sha256','');
        data=struct('t',t,'y',y,'reference',reference,'t_raw',tr,'P_raw',yr(:,1),'diagnostico',diag,'t_diagnostico',td, ...
            'G',p.G,'R',p.R,'events',p.events,'duration',p.duration,'panel',panel,'config',cfg,'controller_code',code, ...
            'codigo_sha256',codeHash,'modelo_base_sha256',plan.modelo_base_sha256,'paso_electrico_s',2e-6, ...
            'perfil',q.perfil,'variante','Combinacion_ext','etapa',['retorno_' stage],'elapsed_s',elapsed,'matlab',version,'metricas',row);
        save(dest,'data','-v7');row.sha256=sha(dest);
    end
    rows=append(rows,row);writeJson(fullfile(folder,['retorno_' stage '.json']),rows);
    fprintf('RETORNO %d/%d %s %s eta=%.8f rango=%.8g W N=%d\n',k,numel(jobs),q.perfil,q.variante,row.eta_E,row.rizado_W,row.exploraciones);
end
p=cargar_perfil('X1_escalones_y_carga',panel);asignar_perfil(mw,p);fijar_configuracion(mw,[0 0 gain 0 .4 0 .7 .02 10 1 8 1 1 .040 panel.Vm/panel.Im]);
set_param(model,'StopTime','4');set_param([branch '/PV_y_Boost/Ventana_raw'],'Time','3.8');mw.DataSource='Model File';save_system(model);
writeJson(fullfile(folder,'estado_retorno.json'),struct('estado','terminado','etapa',stage,'indice',numel(jobs),'total',numel(jobs),'perfil','','variante',''));
fprintf('ETAPA_RETORNO_COMPLETA %s\n',stage);
end
function q=job(profile,label,memory,adaptive,probe,disable)
q=struct('perfil',profile,'variante',label,'memoria',memory,'adaptativo',adaptive,'sondeo',probe,'sin_poda',disable);
end
function out=append(out,q)
if isempty(out),out=q;else,out(end+1)=q;end
end
function [t,y]=unpack(s)
t=s.Time;y=squeeze(s.Data);if size(y,1)~=numel(t),y=y.';end
end
function value=sha(file)
f=fopen(file,'rb');assert(f~=-1);c=onCleanup(@()fclose(f));bytes=fread(f,Inf,'*uint8');d=java.security.MessageDigest.getInstance('SHA-256');d.update(bytes);value=lower(reshape(dec2hex(typecast(d.digest(),'uint8'),2).',1,[]));
end
function writeJson(file,value)
f=fopen(file,'w','n','UTF-8');assert(f~=-1);c=onCleanup(@()fclose(f));fprintf(f,'%s',jsonencode(value,'PrettyPrint',true));
end
