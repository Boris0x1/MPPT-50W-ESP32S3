function ejecutar_sensibilidad_final
% Paired step-size check: preserve 1 ms averaging and 2 ms acquisition.
folder=fileparts(mfilename('fullpath'));root=fileparts(folder);cd(root);addpath(folder,root,fullfile(root,'fuentes'));
closed=jsondecode(fileread(fullfile(folder,'cierre_definitivo.json')));
source=fullfile(folder,'mppt_combinacion_mejorada_50w.m');code=fileread(source);codeHash=sha(source);
assert(strcmp(codeHash,closed.codigo_sha256.Combinacion_ext));
cache=fullfile(folder,'.cache_sensibilidad');Simulink.fileGenControl('set','CacheFolder',cache,'CodeGenFolder',cache,'createDir',true);
set_param(0,'GlobalUseClassicAccelMode','off');
model='MPPT_50W_Combinacion_Mejorada';load_system(fullfile(folder,[model '.slx']));closer=onCleanup(@()close_system(model,0));
branch=[model '/Hibrido_VI_Supervisor'];mw=get_param(model,'ModelWorkspace');panel=getVariable(mw,'Panel50W');
rt=sfroot;chart=rt.find('-isa','Stateflow.EMChart','Path',[branch '/MPPT']);chart.Script=code;
preparar_configuracion_variable(model,branch,mw);assignin(mw,'TsPower',1e-6);assignin(mw,'AverageN',1000);
assert(getVariable(mw,'TsMPPT')==.002);
set_param(model,'SimulationMode','accelerator','SimCompilerOptimization','off');set_param([model '/powergui'],'EnableUseOfTLC','on');
p=cargar_perfil('X5_lobulos_secundarios',panel);asignar_perfil(mw,p);
set_param([branch '/PV_y_Boost/Ventana_raw'],'Time',num2str(p.duration-.2));set_param(model,'StopTime',num2str(p.duration));
dataRoot=fullfile(folder,'datos_sensibilidad');if ~isfolder(dataRoot),mkdir(dataRoot);end
names={'PO','Combinacion_ext'};modes=[0 8];gains=[.004 closed.ganancias.Combinacion_ext];rows=struct([]);
for a=1:2
    cfg=[0 0 gains(a) 0 .4 0 .7 .02 10 1 modes(a) double(a==2) double(a==2) .040 panel.Vm/panel.Im];
    filename=['X5__' names{a} '__1us__' codeHash(1:8) '.mat'];dest=fullfile(dataRoot,filename);
    writeJson(fullfile(folder,'estado_sensibilidad.json'),struct('estado','simulando','indice',a,'total',2,'control',names{a}));
    if isfile(dest)
        q=load(dest,'data');d=q.data;assert(isequal(d.config,cfg)&&strcmp(d.codigo_sha256,codeHash));row=d.metricas;row.sha256=sha(dest);
    else
        fijar_configuracion(mw,cfg);timer=tic;o=sim(model);elapsed=toc(timer);
        [t,y]=unpack(o.mppt_log);[tr,yr]=unpack(o.raw_Hibrido_VI_Supervisor);[td,diag]=unpack(o.diagnostico_vi_nuevo);
        reference=interp1(p.t,p.reference,t,'previous');E=trapz(t,y(:,1));Er=trapz(t,reference);
        w=tr>=p.duration-.18&tr<=p.duration-.01;error=yr(w,1)-interp1(t,reference,tr(w)+1e-12,'previous','extrap');
        row=struct('perfil','X5_lobulos_secundarios','control',names{a},'ganancia',gains(a),'paso_electrico_s',1e-6,...
            'eta_E',100*E/Er,'energia_J',E,'referencia_J',Er,'rizado_W',max(error)-min(error),'archivo',['datos_sensibilidad/' filename],'sha256','');
        data=struct('t',t,'y',y,'reference',reference,'t_raw',tr,'P_raw',yr(:,1),'diagnostico',diag,'t_diagnostico',td,...
            'duration',p.duration,'events',p.events,'G',p.G,'R',p.R,'panel',panel,'config',cfg,'controller_code',code,...
            'codigo_sha256',codeHash,'paso_electrico_s',1e-6,'promedio_s',.001,'TsMPPT',.002,'elapsed_s',elapsed,'metricas',row);
        save(dest,'data','-v7');row.sha256=sha(dest);
    end
    if isempty(rows),rows=row;else,rows(end+1)=row;end
    writeJson(fullfile(folder,'sensibilidad_final.json'),rows);
    fprintf('SENSIBILIDAD %d/2 %s X5 paso 1 us eta=%.8f\n',a,names{a},row.eta_E);
end
base=jsondecode(fileread(fullfile(root,'revision_docente','resultados.json')));
base=base(strcmp({base.perfil},'X5_lobulos_secundarios')&strcmp({base.variante},'PO')&abs([base.paso]-.004)<1e-12);
combined=jsondecode(fileread(fullfile(folder,'retorno_completo.json')));combined=combined(strcmp({combined.perfil},'X5_lobulos_secundarios'));
for a=1:2
    q=load(fullfile(folder,rows(a).archivo),'data');d=q.data;assert(strcmp(sha(fullfile(folder,rows(a).archivo)),rows(a).sha256));
    E=sum(diff(d.t).*(d.y(1:end-1,1)+d.y(2:end,1))/2);Er=sum(diff(d.t).*(d.reference(1:end-1)+d.reference(2:end))/2);
    assert(abs(100*E/Er-rows(a).eta_E)<1e-8);
    assert(isequal(d.G,p.G)&&isequal(d.R,p.R)&&all(isfinite(d.y(:,[1:4 8:9])),'all')&&all(isnan(d.y(d.t>=.002,5:7)),'all'));
end
report=struct('correcta',true,'delta_C_menos_PO_2us_pp',combined.eta_E-base.eta_E,...
    'delta_C_menos_PO_1us_pp',rows(2).eta_E-rows(1).eta_E,'PO_cambio_1us_menos_2us_pp',rows(1).eta_E-base.eta_E,...
    'C_cambio_1us_menos_2us_pp',rows(2).eta_E-combined.eta_E,'alcance','Sensibilidad emparejada en X5; no demuestra convergencia general.');
writeJson(fullfile(folder,'verificacion_sensibilidad.json'),report);
writeJson(fullfile(folder,'estado_sensibilidad.json'),struct('estado','terminado','indice',2,'total',2,'control',''));
fprintf('SENSIBILIDAD_FINAL_COMPLETA delta 1us=%.8f pp\n',report.delta_C_menos_PO_1us_pp);
end
function [t,y]=unpack(s)
t=s.Time;y=squeeze(s.Data);if size(y,1)~=numel(t),y=y.';end
end
function v=sha(file)
f=fopen(file,'rb');assert(f~=-1);c=onCleanup(@()fclose(f));bytes=fread(f,Inf,'*uint8');md=java.security.MessageDigest.getInstance('SHA-256');md.update(bytes);v=lower(reshape(dec2hex(typecast(md.digest(),'uint8'),2).',1,[]));
end
function writeJson(file,v)
f=fopen(file,'w','n','UTF-8');assert(f~=-1);c=onCleanup(@()fclose(f));fprintf(f,'%s',jsonencode(v,'PrettyPrint',true));
end
