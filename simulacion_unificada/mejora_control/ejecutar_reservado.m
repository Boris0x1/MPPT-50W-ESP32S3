function ejecutar_reservado
% One profile generated once after parameter selection, with an 8 s horizon.
folder=fileparts(mfilename('fullpath'));root=fileparts(folder);cd(root);
addpath(folder,root,fullfile(root,'fuentes'));
profileFile=fullfile(folder,'perfil_reservado.json');scene=jsondecode(fileread(profileFile));
selectionFile=fullfile(folder,'seleccion_congelada.json');frozen=jsondecode(fileread(selectionFile));
assert(strcmp(scene.seleccion_sha256,sha(selectionFile)));
codeFile=fullfile(folder,'mppt_extendido_50w.m');code=fileread(codeFile);codeHash=sha(codeFile);
assert(strcmp(codeHash,frozen.codigo_sha256) && strcmp(codeHash,scene.codigo_sha256));
cache=fullfile(folder,'.cache');
Simulink.fileGenControl('set','CacheFolder',cache,'CodeGenFolder',cache,'createDir',true);
set_param(0,'GlobalUseClassicAccelMode','off');
model='MPPT_50W_Extendido';load_system(fullfile(folder,[model '.slx']));closer=onCleanup(@() close_system(model,0));
branch=[model '/Hibrido_VI_Supervisor'];mw=get_param(model,'ModelWorkspace');panel=getVariable(mw,'Panel50W');
assert(panel.Ncell==33 && abs(panel.Pm-50.005)<1e-8);
rt=sfroot;chart=rt.find('-isa','Stateflow.EMChart','Path',[branch '/MPPT']);chart.Script=code;
preparar_configuracion_variable(model,branch,mw);assignin(mw,'TsPower',2e-6);assignin(mw,'AverageN',500);
set_param(model,'SimulationMode','accelerator','SimCompilerOptimization','off');
set_param([model '/powergui'],'EnableUseOfTLC','on');
p.t=(0:.001:scene.duracion_s)';p.G=interp1(scene.G(:,1),scene.G(:,2:4),p.t,'previous');
p.R=interp1(scene.R(:,1),scene.R(:,2),p.t,'previous');p.duration=scene.duracion_s;p.events=scene.eventos_s;
[patterns,~,ix]=unique(p.G,'rows');peaks=zeros(size(patterns,1),1);
for j=1:numel(peaks),peaks(j)=referencia_psc(patterns(j,:),panel);end
p.reference=peaks(ix);
controls={'PO','INC','Meng_ext','Combinacion_ext'};modes=[0 1 7 8];rows=struct([]);
for a=1:4
    name=controls{a};gain=.004;
    if a>2,gain=frozen.seleccion.(name);end
    cfg=[0 0 gain 0 .4 0 .7 .02 10 1 modes(a) double(a>2) double(a>2) .040 panel.Vm/panel.Im];
    filename=['H8__' name '__' codeHash(1:8) '.mat'];dest=fullfile(folder,'datos',filename);
    writeJson(fullfile(folder,'estado_reservado.json'),struct('estado','simulando','indice',a,'total',4,'control',name));
    if isfile(dest)
        loaded=load(dest,'data');d=loaded.data;
        assert(strcmp(d.perfil_sha256,sha(profileFile)) && isequal(d.config,cfg));
        row=d.metricas;row.sha256=sha(dest);
    else
        fijar_configuracion(mw,cfg);asignar_perfil(mw,p);
        set_param([branch '/PV_y_Boost/Ventana_raw'],'Time',num2str(p.duration-.2));set_param(model,'StopTime',num2str(p.duration));
        timer=tic;o=sim(model);elapsed=toc(timer);
        [t,y]=unpack(o.mppt_log);[tr,yr]=unpack(o.raw_Hibrido_VI_Supervisor);[td,diag]=unpack(o.diagnostico_vi_nuevo);
        assert(all(isfinite(y(:,[1:4 8:9])),'all') && all(isnan(y(t>=.002,5:7)),'all'));
        reference=interp1(p.t,p.reference,t,'previous');E=trapz(t,y(:,1));Er=trapz(t,reference);
        win=tr>=p.duration-.18 & tr<=p.duration-.01;error=yr(win,1)-interp1(t,reference,tr(win)+1e-12,'previous','extrap');
        starts=find(diff([false;diag(:,2)>0])==1);valid=td(starts)<p.duration-1e-9;
        full=sum(valid & diag(starts,5)==1);last=t>=p.duration-.18 & t<=p.duration-.01;
        row=struct('perfil','H8','control',name,'ganancia',gain,'variante','Completo','etapa','reservado', ...
            'eta_E',100*E/Er,'energia_J',E,'referencia_J',Er,'eta_final',100*mean(y(last,1))/mean(reference(last)), ...
            'rizado_W',max(error)-min(error),'exploraciones',sum(valid),'auditorias_completas',full, ...
            'archivo',['datos/' filename],'sha256','');
        data=struct('t',t,'y',y,'reference',reference,'t_raw',tr,'P_raw',yr(:,1),'diagnostico',diag,'t_diagnostico',td, ...
            'duration',p.duration,'events',p.events,'G',p.G,'R',p.R,'panel',panel,'config',cfg,'controller_code',code, ...
            'codigo_sha256',codeHash,'perfil_sha256',sha(profileFile),'perfil','H8','variante',name,'etapa','reservado', ...
            'paso_electrico_s',2e-6,'elapsed_s',elapsed,'matlab',version,'metricas',row);
        save(dest,'data','-v7');row.sha256=sha(dest);
    end
    if isempty(rows),rows=row;else,rows(end+1)=row;end
    writeJson(fullfile(folder,'reservado.json'),rows);
    fprintf('RESERVADO %d/4 %s eta=%.8f rango=%.8g W N=%d auditorias=%d\n',a,name,row.eta_E,row.rizado_W,row.exploraciones,row.auditorias_completas);
end
writeJson(fullfile(folder,'estado_reservado.json'),struct('estado','terminado','indice',4,'total',4,'control',''));
fprintf('RESERVADO_COMPLETO\n');
end

function [t,y]=unpack(s)
t=s.Time;y=squeeze(s.Data);if size(y,1)~=numel(t),y=y.';end
end

function value=sha(file)
f=fopen(file,'rb');assert(f~=-1);c=onCleanup(@() fclose(f));bytes=fread(f,Inf,'*uint8');md=java.security.MessageDigest.getInstance('SHA-256');md.update(bytes);
value=lower(reshape(dec2hex(typecast(md.digest(),'uint8'),2).',1,[]));
end

function writeJson(file,value)
f=fopen(file,'w','n','UTF-8');assert(f~=-1);c=onCleanup(@() fclose(f));fprintf(f,'%s',jsonencode(value,'PrettyPrint',true));
end
