function ejecutar_mejora(stage)
% Real switched-plant trials of an explicitly identified own extension.
if nargin<1,stage='pilotos';end
folder=fileparts(mfilename('fullpath'));root=fileparts(folder);cd(root);
addpath(root,folder,fullfile(root,'fuentes'));
plan=jsondecode(fileread(fullfile(folder,'protocolo_diseno.json')));
assert(strcmp(sha(fullfile(root,'MPPT_50W_Unificado.slx')),plan.modelo_base_sha256));
assert(strcmp(sha(fullfile(root,'mppt_unificado_50w.m')),plan.control_base_sha256));
source=fullfile(folder,'mppt_extendido_50w.m');code=fileread(source);codeHash=sha(source);
outRoot=fullfile(folder,'datos');if ~isfolder(outRoot),mkdir(outRoot);end
cache=fullfile(folder,'.cache');if ~isfolder(cache),mkdir(cache);end
Simulink.fileGenControl('set','CacheFolder',cache,'CodeGenFolder',cache,'createDir',true);
set_param(0,'GlobalUseClassicAccelMode','off');
model='MPPT_50W_Extendido';modelFile=fullfile(folder,[model '.slx']);
if ~isfile(modelFile),copyfile(fullfile(root,'MPPT_50W_Unificado.slx'),modelFile);end
load_system(modelFile);closer=onCleanup(@() close_system(model,0));
branch=[model '/Hibrido_VI_Supervisor'];mw=get_param(model,'ModelWorkspace');panel=getVariable(mw,'Panel50W');
assert(abs(panel.Pm-50.005)<1e-8 && panel.Ncell==33 && abs(panel.Vm-18.25)<1e-8 && abs(panel.Im-2.74)<1e-8);
assert(getVariable(mw,'TsMPPT')==.002);
rt=sfroot;chart=rt.find('-isa','Stateflow.EMChart','Path',[branch '/MPPT']);chart.Script=code;
preparar_configuracion_variable(model,branch,mw);
assignin(mw,'TsPower',2e-6);assignin(mw,'AverageN',500);
set_param(model,'SimulationMode','accelerator','SimCompilerOptimization','off');
set_param([model '/powergui'],'EnableUseOfTLC','on');
jobs=struct([]);controls={'Meng_ext','Combinacion_ext'};
if strcmp(stage,'pilotos')
    for k=1:numel(plan.pilotos)
        q=plan.pilotos(k);jobs=append(jobs,job(q.perfil,q.control,q.ganancia,'Completo',1,1,1));
    end
elseif strcmp(stage,'ajuste')
    for a=1:2
        for gain=reshape(plan.ganancias,1,[])
            for c=1:numel(plan.ajuste)
                jobs=append(jobs,job(plan.ajuste{c},controls{a},gain,'Completo',1,1,1));
            end
        end
    end
else
    frozen=jsondecode(fileread(fullfile(folder,'seleccion_congelada.json')));
    assert(strcmp(frozen.codigo_sha256,codeHash),'El codigo cambio despues del cierre.');
    if strcmp(stage,'evaluacion')
        for a=1:2
            for c=1:numel(plan.evaluacion)
                jobs=append(jobs,job(plan.evaluacion{c},controls{a},frozen.seleccion.(controls{a}),'Completo',1,1,1));
            end
        end
    elseif strcmp(stage,'ablacion_meng')
        cases={'U2_rampa','X1_escalones_y_carga'};
        for c=1:2
            jobs=append(jobs,job(cases{c},'Meng_ext',frozen.seleccion.Meng_ext,'Sin_memoria',0,1,1));
            jobs=append(jobs,job(cases{c},'Meng_ext',frozen.seleccion.Meng_ext,'Paso_fijo',1,0,1));
        end
    elseif strcmp(stage,'ablacion')
        cases={'U2_rampa','X1_escalones_y_carga','X3_lobulo_remoto','X5_lobulos_secundarios'};
        labels={'Sin_memoria','Paso_fijo','Sin_sondeo','Sin_memoria_adaptacion'};bits=[0 1 1;1 0 1;1 1 0;0 0 1];
        for c=1:2
            for b=1:4
                jobs=append(jobs,job(cases{c},'Combinacion_ext',frozen.seleccion.Combinacion_ext,labels{b},bits(b,1),bits(b,2),bits(b,3)));
            end
        end
        for c=3:4
            jobs=append(jobs,job(cases{c},'Combinacion_ext',frozen.seleccion.Combinacion_ext,'Sin_sondeo',1,1,0));
        end
        for c=1:2
            for b=1:2
                jobs=append(jobs,job(cases{c},'Meng_ext',frozen.seleccion.Meng_ext,labels{b},bits(b,1),bits(b,2),1));
            end
        end
    else
        error('Etapa desconocida.');
    end
end
rows=struct([]);
for k=1:numel(jobs)
    q=jobs(k);
    mode=7;if strcmp(q.control,'Combinacion_ext'),mode=8;end
    cfg=[0 0 q.ganancia 0 .4 0 .7 .02 10 q.sondeo mode q.memoria q.adaptativo .040 panel.Vm/panel.Im];
    filename=sprintf('%s__%s__g%05d__%s__%s.mat',q.perfil,q.control,round(q.ganancia*1e6),q.variante,codeHash(1:8));
    dest=fullfile(outRoot,filename);
    writeStatus('simulando',k,numel(jobs),q);
    if isfile(dest)
        loaded=load(dest,'data');d=loaded.data;
        assert(strcmp(d.codigo_sha256,codeHash) && isequal(d.config,cfg));
        row=d.metricas;row.etapa=stage;row.sha256=sha(dest);
        fprintf('REUTILIZADO %d/%d %s %s g=%.4f eta=%.8f\n',k,numel(jobs),q.perfil,q.control,q.ganancia,row.eta_E);
    else
        p=cargar_perfil(q.perfil,panel);fijar_configuracion(mw,cfg);asignar_perfil(mw,p);
        set_param([branch '/PV_y_Boost/Ventana_raw'],'Time',num2str(p.duration-.2));
        set_param(model,'StopTime',num2str(p.duration));
        timer=tic;o=sim(model);elapsed=toc(timer);
        [t,y]=unpack(o.mppt_log);[tr,yr]=unpack(o.raw_Hibrido_VI_Supervisor);[td,diag]=unpack(o.diagnostico_vi_nuevo);
        assert(all(isfinite(y(:,[1:4 8:9])),'all') && all(isnan(y(t>=.002,5:7)),'all'));
        reference=interp1(p.t,p.reference,t,'previous');
        E=trapz(t,y(:,1));Er=trapz(t,reference);window=tr>=p.duration-.18 & tr<=p.duration-.01;
        error=yr(window,1)-interp1(t,reference,tr(window)+1e-12,'previous','extrap');
        last=t>=p.duration-.18 & t<=p.duration-.01;
        starts=find(diff([false;diag(:,2)>0])==1);nScans=sum(td(starts)<p.duration-1e-9);
        row=struct('perfil',q.perfil,'control',q.control,'ganancia',q.ganancia,'variante',q.variante,'etapa',stage, ...
            'eta_E',100*E/Er,'energia_J',E,'referencia_J',Er,'eta_final',100*mean(y(last,1))/mean(reference(last)), ...
            'rizado_W',max(error)-min(error),'exploraciones',nScans,'archivo',['datos/' filename],'sha256','');
        data=struct('t',t,'y',y,'reference',reference,'t_raw',tr,'P_raw',yr(:,1), ...
            'diagnostico',diag,'t_diagnostico',td,'duration',p.duration,'events',p.events,'G',p.G,'R',p.R, ...
            'panel',panel,'config',cfg,'controller_code',code,'codigo_sha256',codeHash, ...
            'modelo_base_sha256',plan.modelo_base_sha256,'perfil',q.perfil,'variante',q.control,'etapa',stage, ...
            'paso_electrico_s',2e-6,'elapsed_s',elapsed,'matlab',version,'metricas',row);
        save(dest,'data','-v7');row.sha256=sha(dest);
        fprintf('LISTO %d/%d %s %s %s g=%.4f eta=%.8f rango=%.6g W N=%d elapsed=%.1fs\n', ...
            k,numel(jobs),q.perfil,q.control,q.variante,q.ganancia,row.eta_E,row.rizado_W,nScans,elapsed);
    end
    rows=append(rows,row);writeJson(fullfile(folder,[stage '.json']),rows);
end
if strcmp(stage,'ajuste')
    selected=struct;scores=struct([]);
    for a=1:2
        means=zeros(size(plan.ganancias));
        for b=1:numel(plan.ganancias)
            mask=strcmp({rows.control},controls{a}) & abs([rows.ganancia]-plan.ganancias(b))<1e-12;
            assert(nnz(mask)==3);means(b)=mean([rows(mask).eta_E]);
            scores=append(scores,struct('control',controls{a},'ganancia',plan.ganancias(b),'media_eta_E',means(b)));
        end
        selected.(controls{a})=plan.ganancias(find(means>=max(means)-1e-9,1));
    end
    frozen=struct('codigo_sha256',codeHash,'protocolo_sha256',sha(fullfile(folder,'protocolo_diseno.json')), ...
        'seleccion',selected,'puntuaciones',scores,'fecha_utc',char(datetime('now','TimeZone','UTC')));
    frozenFile=fullfile(folder,'seleccion_congelada.json');
    if isfile(frozenFile)
        prior=jsondecode(fileread(frozenFile));assert(isequaln(prior.seleccion,selected) && strcmp(prior.codigo_sha256,codeHash));
    else
        writeJson(frozenFile,frozen);
    end
end
% The local-extension model opens on Meng+, avoiding confusion with final C+.
gain=.032;
if isfile(fullfile(folder,'seleccion_congelada.json'))
    f=jsondecode(fileread(fullfile(folder,'seleccion_congelada.json')));gain=f.seleccion.Meng_ext;
end
p=cargar_perfil('X1_escalones_y_carga',panel);asignar_perfil(mw,p);
fijar_configuracion(mw,[0 0 gain 0 .4 0 .7 .02 10 1 7 1 1 .040 panel.Vm/panel.Im]);
set_param(model,'StopTime','4');set_param([branch '/PV_y_Boost/Ventana_raw'],'Time','3.8');
mw.DataSource='Model File';save_system(model);
assert(strcmp(sha(fullfile(root,'MPPT_50W_Unificado.slx')),plan.modelo_base_sha256));
assert(strcmp(sha(fullfile(root,'mppt_unificado_50w.m')),plan.control_base_sha256));
writeStatus('terminado',numel(jobs),numel(jobs),job('','',0,'',0,0,0));
fprintf('ETAPA_COMPLETA %s %d casos\n',stage,numel(rows));

    function writeStatus(state,k,total,q)
        writeJson(fullfile(folder,'estado.json'),struct('estado',state,'etapa',stage,'indice',k,'total',total,'perfil',q.perfil,'control',q.control,'ganancia',q.ganancia));
    end
end

function q=job(profile,control,gain,label,memory,adaptive,probe)
q=struct('perfil',profile,'control',control,'ganancia',gain,'variante',label,'memoria',memory,'adaptativo',adaptive,'sondeo',probe);
end

function rows=append(rows,item)
if isempty(rows),rows=item;else,rows(end+1)=item;end
end

function [t,y]=unpack(s)
t=s.Time;y=squeeze(s.Data);if size(y,1)~=numel(t),y=y.';end
end

function value=sha(file)
f=fopen(file,'rb');assert(f~=-1);c=onCleanup(@() fclose(f));bytes=fread(f,Inf,'*uint8');
md=java.security.MessageDigest.getInstance('SHA-256');md.update(bytes);
value=lower(reshape(dec2hex(typecast(md.digest(),'uint8'),2).',1,[]));
end

function writeJson(file,value)
f=fopen(file,'w','n','UTF-8');assert(f~=-1);c=onCleanup(@() fclose(f));fprintf(f,'%s',jsonencode(value,'PrettyPrint',true));
end
