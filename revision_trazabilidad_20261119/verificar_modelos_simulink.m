function verificar_modelos_simulink
% Prepare all published modes and run one short, separate switched-plant check.
% This is a numerical execution test, not a physical measurement or MCU emulation.
here=fileparts(mfilename('fullpath'));root=fileparts(here);
work=fullfile(here,'modelo_trabajo');if ~isfolder(work),mkdir(work);end
copyfile(fullfile(root,'simulacion'),fullfile(work,'simulacion'),'f');
copyfile(fullfile(root,'reproducibilidad'),fullfile(work,'reproducibilidad'),'f');
addpath(fullfile(work,'reproducibilidad','scripts'));
meta=jsondecode(fileread(fullfile(work,'reproducibilidad','configuracion','PARAMETROS_CONTROLADORES.json')));
prepared=struct([]);runResult=struct;sourceHashes=struct([]);
sourceFiles=dir(fullfile(root,'simulacion','modelos','*.slx'));
for k=1:numel(sourceFiles)
    p=fullfile(sourceFiles(k).folder,sourceFiles(k).name);
    sourceHashes(k).archivo=['simulacion/modelos/' sourceFiles(k).name]; %#ok<AGROW>
    sourceHashes(k).sha256=filehash(p);
end
old=pwd;cleanup=onCleanup(@()cd(old));cd(work);
for k=1:numel(meta)
    model=preparar_simulacion(meta(k).function,'E1_escalones_articulo',work);
    mw=get_param(model,'ModelWorkspace');panel=getVariable(mw,'Panel50W');
    q=struct('controlador',meta(k).name,'funcion',meta(k).function,'modelo',model, ...
        'panel_W',panel.Pm,'celdas',panel.Ncell,'TsMPPT_s',getVariable(mw,'TsMPPT'), ...
        'paso_electrico_s',getVariable(mw,'TsPower'),'preparacion_correcta',true);
    if isempty(prepared),prepared=q;else,prepared(end+1)=q;end %#ok<AGROW>
    if strcmp(meta(k).function,'adaptive_meng_with_probing_mppt')
        set_param(model,'StopTime','0.04');
        simout=sim(model,'StopTime','0.04','ReturnWorkspaceOutputs','on');
        log=simout.mppt_log;
        if isa(log,'timeseries')
            t=log.Time;y=squeeze(log.Data);if size(y,1)~=numel(t),y=y.';end
        else
            t=log.time;y=log.signals.values;
        end
        assert(t(1)==0 && abs(t(end)-.04)<1e-10);
        assert(all(isfinite(y(:,[1:4,8:9])),'all'));
        assert(all(y(:,4)>=-1e-12 & y(:,4)<=716/1024+1e-12));
        runResult=struct('ejecutada',true,'controlador',meta(k).name,'modelo',model, ...
            'horizonte_s',.04,'muestras_registradas',numel(t),'TsMPPT_s',.002, ...
            'paso_electrico_s',2e-6,'salidas_electricas_finitas',true, ...
            'duty_min',min(y(:,4)),'duty_max',max(y(:,4)), ...
            'resultado_usado_en_tablas_publicadas',false, ...
            'alcance','Short switched-plant execution test; no emulation of ESP32-S3 peripherals or new physical experiment.');
        save(fullfile(here,'prueba_ejecucion_simulink_40ms.mat'),'t','y','runResult','-v7');
    end
    close_system(model,0);
end
for k=1:numel(sourceHashes)
    assert(strcmp(filehash(fullfile(root,sourceHashes(k).archivo)),sourceHashes(k).sha256));
end
report=struct('fecha_revision','2026-11-19','matlab',version,'preparaciones',prepared, ...
    'modelos_originales',sourceHashes,'ejecucion',runResult, ...
    'modelos_originales_modificados',false,'mediciones_fisicas_nuevas',0, ...
    'emulacion_ESP32_S3_INA226_MCPWM_IR2110',false);
f=fopen(fullfile(here,'verificacion_modelos_Simulink.json'),'w','n','UTF-8');
assert(f>0);fprintf(f,'%s',jsonencode(report,PrettyPrint=true));fclose(f);
fprintf('%s\n',jsonencode(report));
end
function h=filehash(file)
f=fopen(file,'rb');assert(f>0);c=onCleanup(@()fclose(f));data=fread(f,Inf,'*uint8');
md=java.security.MessageDigest.getInstance('SHA-256');md.update(data);
h=lower(reshape(dec2hex(typecast(md.digest(),'uint8'),2).',1,[]));
end
