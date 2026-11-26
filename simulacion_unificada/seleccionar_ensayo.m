function seleccionar_ensayo(perfil,estrategia)
% Open a reproducible case from the locked experiment manifest.
if nargin<1,perfil='X1_escalones_y_carga';end
if nargin<2,estrategia='Integrado';end
root=fileparts(mfilename('fullpath'));cd(root);addpath(root);addpath(fullfile(root,'fuentes'));
plan=jsondecode(fileread('manifiesto_final.json'));
j=find(strcmp({plan.trabajos.perfil},perfil) & strcmp({plan.trabajos.variante},estrategia),1);
assert(~isempty(j),'La pareja perfil/estrategia no aparece en el manifiesto.');job=plan.trabajos(j);
m='MPPT_50W_Unificado';load_system(fullfile(root,[m '.slx']));branch=[m '/Hibrido_VI_Supervisor'];
mw=get_param(m,'ModelWorkspace');panel=getVariable(mw,'Panel50W');
rt=sfroot;ctl=rt.find('-isa','Stateflow.EMChart','Path',[branch '/MPPT']);ctl.Script=plan.codigo_controlador;
preparar_configuracion_variable(m,branch,mw);
cfg=[0 0 .002 0 .4 0 .7 .02 10 job.sondeo job.modo job.dos_pasos job.adaptativo plan.paso_max_integrado panel.Vm/panel.Im];
fijar_configuracion(mw,cfg);p=cargar_perfil(perfil,panel);asignar_perfil(mw,p);
assignin(mw,'TsPower',job.paso_electrico_s);assignin(mw,'AverageN',round(.001/job.paso_electrico_s));
set_param([branch '/PV_y_Boost/Ventana_raw'],'Time',num2str(p.duration-.2));
set_param(m,'StopTime',num2str(p.duration),'SimulationMode','accelerator');set_param(0,'GlobalUseClassicAccelMode','off');
open_system(m);fprintf('Preparado: %s / %s, panel %.3fW, paso %.3gus.\n',perfil,estrategia,panel.Pm,job.paso_electrico_s*1e6);
end
