function ejecutar_reservado_final
folder=fileparts(mfilename('fullpath'));root=fileparts(folder);cd(root);addpath(folder,root,fullfile(root,'fuentes'));
profileFile=fullfile(folder,'perfil_reservado_R9.json');scene=jsondecode(fileread(profileFile));
closureFile=fullfile(folder,'cierre_definitivo.json');closed=jsondecode(fileread(closureFile));
assert(strcmp(scene.cierre_sha256,sha(closureFile)));
plan=jsondecode(fileread(fullfile(folder,'protocolo_diseno.json')));
assert(strcmp(sha(fullfile(root,'MPPT_50W_Unificado.slx')),plan.modelo_base_sha256));
cache=fullfile(folder,'.cache_reservado');Simulink.fileGenControl('set','CacheFolder',cache,'CodeGenFolder',cache,'createDir',true);
set_param(0,'GlobalUseClassicAccelMode','off');
model='MPPT_50W_Extendido';load_system(fullfile(folder,[model '.slx']));closer=onCleanup(@()close_system(model,0));
branch=[model '/Hibrido_VI_Supervisor'];mw=get_param(model,'ModelWorkspace');panel=getVariable(mw,'Panel50W');
preparar_configuracion_variable(model,branch,mw);assignin(mw,'TsPower',2e-6);assignin(mw,'AverageN',500);
set_param(model,'SimulationMode','accelerator','SimCompilerOptimization','off');set_param([model '/powergui'],'EnableUseOfTLC','on');
p.t=(0:.001:scene.duracion_s)';p.G=interp1(scene.G(:,1),scene.G(:,2:4),p.t,'previous');
p.R=interp1(scene.R(:,1),scene.R(:,2),p.t,'previous');p.duration=scene.duracion_s;p.events=scene.eventos_s;
[patterns,~,ix]=unique(p.G,'rows');peaks=zeros(size(patterns,1),1);
for j=1:numel(peaks),peaks(j)=referencia_psc(patterns(j,:),panel);end
p.reference=peaks(ix);
dataRoot=fullfile(folder,'datos_reservado');if ~isfolder(dataRoot),mkdir(dataRoot);end
controls={'PO','INC','Meng_ext','Combinacion_ext'};modes=[0 1 7 8];rows=struct([]);
for a=1:4
    name=controls{a};source=fullfile(folder,'mppt_extendido_50w.m');expected=closed.codigo_sha256.Meng_ext;
    if a==4,source=fullfile(folder,'mppt_combinacion_mejorada_50w.m');expected=closed.codigo_sha256.Combinacion_ext;end
    code=fileread(source);codeHash=sha(source);assert(strcmp(codeHash,expected));
    rt=sfroot;chart=rt.find('-isa','Stateflow.EMChart','Path',[branch '/MPPT']);chart.Script=code;
    gain=.004;if a>2,gain=closed.ganancias.(name);end
    cfg=[0 0 gain 0 .4 0 .7 .02 10 1 modes(a) double(a>2) double(a>2) .040 panel.Vm/panel.Im];
    filename=['R9__' name '__' codeHash(1:8) '.mat'];dest=fullfile(dataRoot,filename);
    writeJson(fullfile(folder,'estado_reservado_final.json'),struct('estado','simulando','indice',a,'total',4,'control',name));
    if isfile(dest)
        q=load(dest,'data');d=q.data;assert(strcmp(d.perfil_sha256,sha(profileFile))&&isequal(d.config,cfg));row=d.metricas;row.sha256=sha(dest);
    else
        fijar_configuracion(mw,cfg);asignar_perfil(mw,p);
        set_param([branch '/PV_y_Boost/Ventana_raw'],'Time',num2str(p.duration-.2));set_param(model,'StopTime',num2str(p.duration));
        timer=tic;o=sim(model);elapsed=toc(timer);
        [t,y]=unpack(o.mppt_log);[tr,yr]=unpack(o.raw_Hibrido_VI_Supervisor);[td,diag]=unpack(o.diagnostico_vi_nuevo);
        assert(all(isfinite(y(:,[1:4 8:9])),'all')&&all(isnan(y(t>=.002,5:7)),'all'));
        reference=interp1(p.t,p.reference,t,'previous');E=trapz(t,y(:,1));Er=trapz(t,reference);
        w=tr>=p.duration-.18&tr<=p.duration-.01;error=yr(w,1)-interp1(t,reference,tr(w)+1e-12,'previous','extrap');
        starts=find(diff([false;diag(:,2)>0])==1);valid=td(starts)<p.duration-1e-9;
        last=t>=p.duration-.18&t<=p.duration-.01;
        row=struct('perfil','R9','control',name,'ganancia',gain,'variante','Completo','etapa','reservado_final',...
            'eta_E',100*E/Er,'energia_J',E,'referencia_J',Er,'eta_final',100*mean(y(last,1))/mean(reference(last)),...
            'rizado_W',max(error)-min(error),'exploraciones',sum(valid),'auditorias_completas',sum(valid&diag(starts,5)==1),...
            'archivo',['datos_reservado/' filename],'sha256','');
        data=struct('t',t,'y',y,'reference',reference,'t_raw',tr,'P_raw',yr(:,1),'diagnostico',diag,'t_diagnostico',td,...
            'duration',p.duration,'events',p.events,'G',p.G,'R',p.R,'panel',panel,'config',cfg,'controller_code',code,...
            'codigo_sha256',codeHash,'modelo_base_sha256',plan.modelo_base_sha256,'perfil_sha256',sha(profileFile),...
            'perfil','R9','variante',name,'etapa','reservado_final','paso_electrico_s',2e-6,'elapsed_s',elapsed,'matlab',version,'metricas',row);
        save(dest,'data','-v7');row.sha256=sha(dest);
    end
    if isempty(rows),rows=row;else,rows(end+1)=row;end
    writeJson(fullfile(folder,'reservado_final.json'),rows);
    fprintf('R9 %d/4 %s eta=%.8f rango=%.8g W N=%d auditorias=%d\n',a,name,row.eta_E,row.rizado_W,row.exploraciones,row.auditorias_completas);
end
writeJson(fullfile(folder,'estado_reservado_final.json'),struct('estado','terminado','indice',4,'total',4,'control',''));
fprintf('RESERVADO_FINAL_COMPLETO\n');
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
