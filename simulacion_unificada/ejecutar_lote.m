function ejecutar_lote(manifestFile)
root=fileparts(mfilename('fullpath'));cd(root);addpath(root);addpath(fullfile(root,'fuentes'));
if nargin<1,manifestFile='manifiesto_final.json';end
k=0;name='';variant='';plan=jsondecode(fileread(manifestFile));code=strrep(fileread('mppt_unificado_50w.m'),char(13),'');
assert(strcmp(strtrim(code),strtrim(plan.codigo_controlador)),'El controlador cambió desde el cierre del diseño.');
set_param(0,'GlobalUseClassicAccelMode','off');test_algoritmo_meng;test_sondeo_conservado;
m='MPPT_50W_Unificado';load_system(fullfile(root,[m '.slx']));
branch=[m '/Hibrido_VI_Supervisor'];cfgBlock=[branch '/Configuracion'];
mw=get_param(m,'ModelWorkspace');panel=getVariable(mw,'Panel50W');
assert(panel.Ncell==33 && abs(panel.Pm-50.005)<1e-8 && abs(panel.Vm-18.25)<1e-8 && abs(panel.Im-2.74)<1e-8);
assert(getVariable(mw,'TsMPPT')==.002);
rt=sfroot;ctl=rt.find('-isa','Stateflow.EMChart','Path',[branch '/MPPT']);ctl.Script=code;
preparar_configuracion_variable(m,branch,mw);
base=[0 0 .002 0 .4 0 .7 .02 10 1];
if getSimulinkBlockHandle([branch '/PV_y_Boost/PWM_12kHz'])~=-1,set_param([branch '/PV_y_Boost/PWM_12kHz'],'Name','PWM_75kHz');end
set_param(m,'SimulationMode','accelerator','SimCompilerOptimization','off');
set_param([m '/powergui'],'EnableUseOfTLC','on');
try
 for k=1:numel(plan.trabajos)
   job=plan.trabajos(k);name=job.perfil;variant=job.variante;
   cfg=[base job.modo job.dos_pasos job.adaptativo plan.paso_max_integrado panel.Vm/panel.Im];
   cfg(10)=job.sondeo;
   electricalStep=plan.paso_electrico_s;if isfield(job,'paso_electrico_s'),electricalStep=job.paso_electrico_s;end
   assignin(mw,'TsPower',electricalStep);assignin(mw,'AverageN',round(.001/electricalStep));
   assert(abs(getVariable(mw,'AverageN')*electricalStep-.001)<1e-12);
   dest=fullfile(root,'datos',[plan.etapa '__' name '__' variant '.mat']);
   p=cargar_perfil(name,panel);
   if isfile(dest)
    q=load(dest,'data');q=q.data;
    assert(strcmp(q.controller_code,code) && isequal(q.config,cfg) && q.duration==p.duration && q.paso_electrico_s==electricalStep,'Archivo previo incompatible.');
    fprintf('REUTILIZADO %d/%d %s %s\n',k,numel(plan.trabajos),name,variant);continue
   end
   fijar_configuracion(mw,cfg);
   asignar_perfil(mw,p);
   set_param([branch '/PV_y_Boost/Ventana_raw'],'Time',num2str(p.duration-.2));
   set_param(m,'StopTime',num2str(p.duration));
   status('simulando',k,name,variant,'');w=tic;o=sim(m);elapsed=toc(w);
   [t,y]=unpack(o.mppt_log);[tr,yr]=unpack(o.raw_Hibrido_VI_Supervisor);[td,diag]=unpack(o.diagnostico_vi_nuevo);
   assert(all(isfinite(y(:,[1:4 8:9])),'all') && all(isnan(y(t>=.002,5:7)),'all'));
   data=struct('t',t,'y',y,'reference',interp1(p.t,p.reference,t,'previous'),'raw',struct('t',tr,'y',yr), ...
    'G',interp1(p.t,p.G,t,'previous'),'R',interp1(p.t,p.R,t,'previous'),'events',p.events, ...
    'duration',p.duration,'elapsed_s',elapsed,'controller_code',code,'config',cfg,'diagnostico',diag,'t_diagnostico',td, ...
    'panel',panel,'paso_electrico_s',getVariable(mw,'TsPower'),'powergui_TLC',true,'etapa',plan.etapa,'perfil',name,'variante',variant,'matlab',version);
   if strcmp(name,'U2_rampa') && strcmp(variant,'Sondeo_base') && isfile(fullfile(root,'datos','calibracion__U2_rampa__Sondeo_2us.mat'))
     validation=load(fullfile(root,'datos','calibracion__U2_rampa__Sondeo_2us.mat'),'data');
     assert(max(abs(t-validation.data.t))<1e-10);
     comparison=max(abs(y(:,[1:4 8:9])-validation.data.y(:,[1:4 8:9])),[],'all');
     comparison_per_channel=max(abs(y(:,[1:4 8:9])-validation.data.y(:,[1:4 8:9])),[],1);
     eta_validation=100*trapz(validation.data.t,validation.data.y(:,1))/trapz(validation.data.t,validation.data.reference);
     eta_candidate=100*trapz(t,y(:,1))/trapz(t,data.reference);
     save(fullfile(root,'registros','equivalencia_runtime.mat'),'data','comparison','comparison_per_channel','eta_validation','eta_candidate','-v7');
     fprintf('EQUIVALENCIA_PARAMETROS_RUNTIME %.12g; delta_eta %.12gpp\n',comparison,eta_candidate-eta_validation);assert(comparison<1e-8);
   end
   save(dest,'data','-v7');eta=100*trapz(t,y(:,1))/trapz(t,data.reference);
   fprintf('LISTO %d/%d %s %s eta %.6f elapsed %.1fs\n',k,numel(plan.trabajos),name,variant,eta,elapsed);
   status('guardado',k,name,variant,sprintf('eta %.6f; %.1fs',eta,elapsed));
 end
 % The deliverable opens on the locked integrated controller and X1.
 assignin(mw,'TsPower',plan.paso_electrico_s);assignin(mw,'AverageN',round(.001/plan.paso_electrico_s));
 p=cargar_perfil('X1_escalones_y_carga',panel);
 asignar_perfil(mw,p);
 fijar_configuracion(mw,[base 6 1 1 plan.paso_max_integrado panel.Vm/panel.Im]);
 set_param([branch '/PV_y_Boost/Ventana_raw'],'Time',num2str(p.duration-.2));set_param(m,'StopTime',num2str(p.duration));
 mw.DataSource='Model File';save_system(m);close_system(m,0);load_system(fullfile(root,[m '.slx']));check=get_param(m,'ModelWorkspace');panelCheck=getVariable(check,'Panel50W');assert(getVariable(check,'TsPower')==plan.paso_electrico_s && abs(panelCheck.Pm-50.005)<1e-8);close_system(m,0);status('terminado',numel(plan.trabajos),'','','');
catch e
 fprintf('%s\n',getReport(e,'extended','hyperlinks','off'));
 status('error',k,name,variant,getReport(e,'extended','hyperlinks','off'));rethrow(e)
end
 function status(state,k,name,label,msg)
  f=fopen(fullfile(root,'registros',['estado_' plan.etapa '.json']),'w');
  fprintf(f,'%s',jsonencode(struct('estado',state,'indice',k,'total',numel(plan.trabajos),'perfil',name,'variante',label,'mensaje',msg)));fclose(f);
 end
end
function [t,y]=unpack(s)
t=s.Time;y=squeeze(s.Data);if size(y,1)~=numel(t),y=y';end
end
