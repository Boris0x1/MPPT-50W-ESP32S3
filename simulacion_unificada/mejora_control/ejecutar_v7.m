function ejecutar_v7(limite)
% Direct, reproducible evaluation of the exact archived V7 on the same plant.
if nargin<1, limite=inf; end
folder=fileparts(mfilename('fullpath'));common=fileparts(folder);
cd(common);addpath(common,fullfile(common,'fuentes'));
planFile=fullfile(folder,'protocolo_v7.json');plan=jsondecode(fileread(planFile));
codeFile=fullfile(folder,'mppt_combinado_v7.m');
assert(strcmp(fileHash(codeFile),plan.codigo_sha256));
assert(strcmp(fileHash(fullfile(common,'MPPT_50W_Unificado.slx')),plan.modelo_base_sha256));
code=strrep(fileread(codeFile),char(13),'');
cache=fullfile(folder,'.cache');if ~isfolder(cache),mkdir(cache);end
destRoot=fullfile(folder,'datos_v7');if ~isfolder(destRoot),mkdir(destRoot);end
Simulink.fileGenControl('set','CacheFolder',cache,'CodeGenFolder',cache,'createDir',true);
set_param(0,'GlobalUseClassicAccelMode','off');
model='MPPT_50W_Combinado_V7';modelFile=fullfile(folder,[model '.slx']);
if ~isfile(modelFile),copyfile(fullfile(common,'MPPT_50W_Unificado.slx'),modelFile);end
load_system(modelFile);cleanup=onCleanup(@()close_system(model,0));
branch=[model '/Hibrido_VI_Supervisor'];mw=get_param(model,'ModelWorkspace');
panel=getVariable(mw,'Panel50W');
assert(panel.Ncell==33 && abs(panel.Pm-50.005)<1e-8 && abs(panel.Vm-18.25)<1e-8 && abs(panel.Im-2.74)<1e-8);
assert(abs(panel.Voc-22.56)<1e-8 && abs(panel.Isc-2.79)<1e-8);
assert(getVariable(mw,'TsMPPT')==.002);
rt=sfroot;ctl=rt.find('-isa','Stateflow.EMChart','Path',[branch '/MPPT']);ctl.Script=code;
preparar_configuracion_variable(model,branch,mw);
assignin(mw,'TsPower',plan.paso_electrico_s);assignin(mw,'AverageN',round(.001/plan.paso_electrico_s));
set_param(model,'SimulationMode','accelerator','SimCompilerOptimization','off');
set_param([model '/powergui'],'EnableUseOfTLC','on');
rows=struct([]);k=0;
try
 % The local P&O branch is unchanged; verify it on the current tuned baseline.
 regression=struct('perfil','E1_escalones_articulo','variante','Regresion_PO','memoria',0,'adaptativo',0,'sondeo',1);
 q=runCase(regression,true);
 old=jsondecode(fileread(fullfile(common,'revision_docente','resultados.json')));
 ref=old(strcmp({old.perfil},regression.perfil) & strcmp({old.variante},'PO'));
 assert(numel(ref)==1 && abs(q.eta_E-ref.eta_E)<1e-8);
 writeJson(fullfile(folder,'regresion_v7.json'),struct('correcta',true,'delta_eta_pp',q.eta_E-ref.eta_E));
 for k=1:min(limite,numel(plan.trabajos))
  row=runCase(plan.trabajos(k),false);
  if isempty(rows),rows=row;else,rows(end+1)=row;end
  writeJson(fullfile(folder,'resultados_v7.json'),rows);
 end
 p=cargar_perfil('X1_escalones_y_carga',panel);asignar_perfil(mw,p);
 cfg=[0 0 .002 0 .4 0 .7 .02 10 plan.intervalo_sondeo_s plan.modo 1 1 plan.paso_max panel.Vm/panel.Im];
 fijar_configuracion(mw,cfg);set_param(model,'StopTime',num2str(p.duration));
 set_param([branch '/PV_y_Boost/Ventana_raw'],'Time',num2str(p.duration-.2));
 set_param(model,'Description','Control combinado V7 recuperado exactamente. Panel de50W; solo V/I y reloj. Comparacion con PO e INC ajustados y ablacion.');
 mw.DataSource='Model File';save_system(model);
 if limite>=numel(plan.trabajos),state='terminado';else,state='comparacion_terminada';end
 writeStatus(state,k,'','');
 assert(strcmp(fileHash(codeFile),plan.codigo_sha256));
 assert(strcmp(fileHash(fullfile(common,'MPPT_50W_Unificado.slx')),plan.modelo_base_sha256));
 fprintf('V7_LOTE %s %d/%d\n',state,k,numel(plan.trabajos));
catch e
 writeStatus('error',k,'',getReport(e,'extended','hyperlinks','off'));
 fprintf('%s\n',getReport(e,'extended','hyperlinks','off'));rethrow(e)
end

 function row=runCase(job,isRegression)
  name=[job.perfil '__' job.variante];dest=fullfile(destRoot,[name '.mat']);
  cfg=[0 0 .002 0 .4 0 .7 .02 10 plan.intervalo_sondeo_s*job.sondeo plan.modo job.memoria job.adaptativo plan.paso_max panel.Vm/panel.Im];
  if isRegression,cfg(3)=.004;cfg(11)=0;end
  if isfile(dest)
   q=load(dest,'data');data=q.data;
   assert(strcmp(data.controller_code,code) && isequal(data.config,cfg));
   assert(strcmp(data.protocolo_sha256,fileHash(planFile)));
   row=data.metricas;row.sha256=fileHash(dest);
   fprintf('REUTILIZADO %s %s eta=%.9f\n',job.perfil,job.variante,row.eta_E);return
  end
  p=cargar_perfil(job.perfil,panel);fijar_configuracion(mw,cfg);asignar_perfil(mw,p);
  set_param([branch '/PV_y_Boost/Ventana_raw'],'Time',num2str(p.duration-.2));
  set_param(model,'StopTime',num2str(p.duration));writeStatus('simulando',k,job.perfil,job.variante);
  w=tic;o=sim(model);elapsed=toc(w);
  [t,y]=unpack(o.mppt_log);[tr,yr]=unpack(o.raw_Hibrido_VI_Supervisor);[td,diag]=unpack(o.diagnostico_vi_nuevo);
  assert(all(isfinite(y(:,[1:4 8:9])),'all') && all(isnan(y(t>=.002,5:7)),'all'));
  reference=interp1(p.t,p.reference,t,'previous');
  energy=trapz(t,y(:,1));eref=trapz(t,reference);
  rw=tr>=p.duration-.18 & tr<=p.duration-.01;
  rawRef=interp1(t,reference,tr(rw)+1e-12,'previous','extrap');error=yr(rw,1)-rawRef;
  fw=t>=p.duration-.18 & t<=p.duration-.01;
  starts=find(diff([false;diag(:,2)>0])==1);nScans=sum(td(starts)<p.duration-1e-9);
  events=unique(p.events(:));recover=struct([]);
  for e=1:numel(events)
   event=events(e);if event>=p.duration,continue;end
   finish=p.duration;if e<numel(events),finish=events(e+1);end
   ix=find(t>=event+.001 & t<=finish);run=[];tau=[];
   for j=reshape(ix,1,[])
    if y(j,1)>=.95*reference(j)
     if isempty(run),run=j;end
     if t(j)-t(run)>=.05-1e-9,tau=t(run)-event;break;end
    else,run=[];end
   end
   item=struct('evento_s',event,'recuperacion_s',tau,'censura_s',finish-event);
   if isempty(recover),recover=item;else,recover(end+1)=item;end
  end
  row=struct('perfil',job.perfil,'variante',job.variante,'eta_E',100*energy/eref, ...
   'energia_J',energy,'referencia_J',eref,'rizado_W',max(error)-min(error), ...
   'eta_final',100*mean(y(fw,1))/mean(reference(fw)), ...
   'exploraciones',nScans,'recuperaciones',recover,'archivo',['datos_v7/' name '.mat'],'sha256','');
  data=struct('t',t,'y',y,'reference',reference,'t_raw',tr,'P_raw',yr(:,1),'diagnostico',diag,'t_diagnostico',td, ...
   'perfil_t',p.t,'G',p.G,'R',p.R,'events',p.events,'duration',p.duration,'elapsed_s',elapsed, ...
   'controller_code',code,'config',cfg,'panel',panel,'paso_electrico_s',plan.paso_electrico_s, ...
   'perfil',job.perfil,'variante',job.variante,'matlab',version,'protocolo_sha256',fileHash(planFile),'metricas',row);
  save(dest,'data','-v7');row.sha256=fileHash(dest);
  fprintf('LISTO %d/%d %s %s eta %.9f rango %.9gW tiempo %.1fs\n',k,numel(plan.trabajos),job.perfil,job.variante,row.eta_E,row.rizado_W,elapsed);
 end
 function writeStatus(state,index,profile,message)
  writeJson(fullfile(folder,'estado_v7.json'),struct('estado',state,'indice',index,'total',numel(plan.trabajos),'perfil',profile,'mensaje',message));
 end
end

function [t,y]=unpack(s)
t=s.Time;y=squeeze(s.Data);if size(y,1)~=numel(t),y=y.';end
end
function writeJson(path,value)
f=fopen(path,'w','n','UTF-8');assert(f~=-1);clean=onCleanup(@()fclose(f));fprintf(f,'%s',jsonencode(value,'PrettyPrint',true));
end
function hash=fileHash(path)
f=fopen(path,'rb');assert(f~=-1);clean=onCleanup(@()fclose(f));bytes=fread(f,Inf,'*uint8');
digest=java.security.MessageDigest.getInstance('SHA-256');digest.update(bytes);hash=lower(reshape(dec2hex(typecast(digest.digest(),'uint8'),2).',1,[]));
end
