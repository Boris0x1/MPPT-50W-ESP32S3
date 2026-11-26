function seleccionar_extension(control,profile)
% Prepare a selected controller in memory on the separate, portable model.
if nargin<1,control='Combinacion_ext';end
if nargin<2,profile='X1_escalones_y_carga';end
folder=fileparts(mfilename('fullpath'));root=fileparts(folder);cd(root);addpath(root,folder,fullfile(root,'fuentes'));
selected=jsondecode(fileread(fullfile(folder,'seleccion_congelada.json')));
names={'PO','INC','Meng_replica','Meng_ext','Combinacion_base','Combinacion_ext'};modes=[0 1 2 7 6 8];
k=find(strcmp(names,control),1);assert(~isempty(k),'Control desconocido.');
gain=.004;memory=1;adaptive=1;cap=.040;
if strcmp(control,'Meng_replica'),gain=.002;cap=.006;end
if strcmp(control,'Combinacion_base'),gain=.002;cap=.006;end
if isfield(selected.seleccion,control),gain=selected.seleccion.(control);end
model='MPPT_50W_Extendido';
if strcmp(control,'Combinacion_ext'),model='MPPT_50W_Combinacion_Mejorada';end
load_system(fullfile(folder,[model '.slx']));branch=[model '/Hibrido_VI_Supervisor'];
mw=get_param(model,'ModelWorkspace');panel=getVariable(mw,'Panel50W');preparar_configuracion_variable(model,branch,mw);
cfg=[0 0 gain 0 .4 0 .7 .02 10 1 modes(k) memory adaptive cap panel.Vm/panel.Im];
fijar_configuracion(mw,cfg);p=cargar_perfil(profile,panel);asignar_perfil(mw,p);
assignin(mw,'TsPower',2e-6);assignin(mw,'AverageN',500);
set_param([branch '/PV_y_Boost/Ventana_raw'],'Time',num2str(p.duration-.2));set_param(model,'StopTime',num2str(p.duration));
open_system(model);fprintf('Preparado %s / %s, panel %.3f W, parametro %.6g.\n',profile,control,panel.Pm,gain);
end
