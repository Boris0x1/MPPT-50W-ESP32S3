function verificar_mejora
% Check raw evidence independently of the result-table generator.
folder=fileparts(mfilename('fullpath'));root=fileparts(folder);addpath(root,fullfile(root,'fuentes'));
plan=jsondecode(fileread(fullfile(folder,'protocolo_diseno.json')));
frozen=jsondecode(fileread(fullfile(folder,'seleccion_congelada.json')));
closed=jsondecode(fileread(fullfile(folder,'cierre_definitivo.json')));
assert(strcmp(sha(fullfile(folder,'mppt_extendido_50w.m')),frozen.codigo_sha256));
assert(strcmp(sha(fullfile(root,'MPPT_50W_Unificado.slx')),plan.modelo_base_sha256));
assert(strcmp(sha(fullfile(root,'mppt_unificado_50w.m')),plan.control_base_sha256));
training=jsondecode(fileread(fullfile(folder,'ajuste.json')));
testing=jsondecode(fileread(fullfile(folder,'evaluacion.json')));
combined=jsondecode(fileread(fullfile(folder,'retorno_completo.json')));
ablationM=jsondecode(fileread(fullfile(folder,'ablacion_meng.json')));
ablationC=jsondecode(fileread(fullfile(folder,'retorno_ablacion.json')));
reserved=jsondecode(fileread(fullfile(folder,'reservado_final.json')));
assert(numel(training)==24 && numel(testing)==14 && numel(combined)==10 && numel(ablationM)==4 && numel(ablationC)==11 && numel(reserved)==4);
assert(strcmp(sha(fullfile(folder,'mppt_combinacion_mejorada_50w.m')),closed.codigo_sha256.Combinacion_ext));
assert(strcmp(frozen.codigo_sha256,closed.codigo_sha256.Meng_ext));
reservedState=jsondecode(fileread(fullfile(folder,'estado_reservado_final.json')));
assert(reservedState.indice==4 && strcmp(reservedState.estado,'terminado'));
original=jsondecode(fileread(fullfile(root,'metricas.json')));original=original(strcmp({original.etapa},'final'));
largest=0;
groups={training,testing,combined,ablationM,ablationC,reserved};
for g=1:numel(groups)
    group=groups{g};
    for k=1:numel(group)
        row=group(k);file=fullfile(folder,row.archivo);assert(strcmp(sha(file),row.sha256));
        loaded=load(file,'data');d=loaded.data;
        expected=frozen.codigo_sha256;source=fullfile(folder,'mppt_extendido_50w.m');
        if g==3 || g==5 || (g==6 && strcmp(row.control,'Combinacion_ext'))
            expected=closed.codigo_sha256.Combinacion_ext;source=fullfile(folder,'mppt_combinacion_mejorada_50w.m');
        end
        assert(strcmp(d.codigo_sha256,expected)&&strcmp(d.controller_code,fileread(source)));
        assert(abs(d.config(3)-row.ganancia)<1e-12 && d.paso_electrico_s==2e-6);
        keys={'Pm','Ncell','Vm','Im','Voc','Isc'};values=[50.005 33 18.25 2.74 22.56 2.79];
        for a=1:numel(keys),assert(abs(d.panel.(keys{a})-values(a))<1e-9);end
        assert(d.t(1)==0 && abs(d.t(end)-d.duration)<1e-9 && all(diff(d.t)>0));
        assert(all(abs(diff(d.t_raw)-2e-6)<1e-12));
        assert(all(abs(diff(d.t_diagnostico)-.002)<1e-12));
        assert(all(isfinite(d.y(:,[1:4 8:9])),'all') && all(isnan(d.y(d.t>=.002,5:7)),'all'));
        dt=diff(d.t);E=sum(dt.*(d.y(1:end-1,1)+d.y(2:end,1))/2);
        Er=sum(dt.*(d.reference(1:end-1)+d.reference(2:end))/2);eta=100*E/Er;
        largest=max(largest,abs(eta-row.eta_E));
        assert(abs(E-row.energia_J)<1e-8 && abs(Er-row.referencia_J)<1e-8 && abs(eta-row.eta_E)<1e-8);
        w=d.t_raw>=d.duration-.18 & d.t_raw<=d.duration-.01;
        error=d.P_raw(w)-interp1(d.t,d.reference,d.t_raw(w)+1e-12,'previous','extrap');
        assert(abs((max(error)-min(error))-row.rizado_W)<1e-8);
        if ~strcmp(row.perfil,'R9')
            p=cargar_perfil(row.perfil,d.panel);
            assert(isequal(d.G,p.G) && isequal(d.R,p.R));
            assert(isequal(d.reference,interp1(p.t,p.reference,d.t,'previous')));
            old=original(strcmp({original.perfil},row.perfil) & strcmp({original.variante},'PO'));
            assert(numel(old)==1 && abs(Er-old.referencia_J)<1e-8);
        else
            scene=jsondecode(fileread(fullfile(folder,'perfil_reservado_R9.json')));
            assert(strcmp(d.perfil_sha256,sha(fullfile(folder,'perfil_reservado_R9.json'))));
            tp=(0:.001:scene.duracion_s)';
            assert(isequal(d.G,interp1(scene.G(:,1),scene.G(:,2:4),tp,'previous')));
            assert(isequal(d.R,interp1(scene.R(:,1),scene.R(:,2),tp,'previous')));
            [patterns,~,ix]=unique(d.G,'rows');ref=zeros(size(patterns,1),1);
            for a=1:numel(ref),ref(a)=referencia_psc(patterns(a,:),d.panel);end
            assert(isequal(d.reference,interp1(tp,ref(ix),d.t,'previous')));
        end
    end
end
algorithms={'Meng_ext','Combinacion_ext'};
for a=1:2
    name=algorithms{a};
    for gain=reshape(plan.ganancias,1,[])
        chosen=training(strcmp({training.control},name) & abs([training.ganancia]-gain)<1e-12);
        assert(numel(chosen)==3);
        score=frozen.puntuaciones(strcmp({frozen.puntuaciones.control},name) & abs([frozen.puntuaciones.ganancia]-gain)<1e-12);
        assert(abs(mean([chosen.eta_E])-score.media_eta_E)<1e-10);
    end
    chosen=testing(strcmp({testing.control},name));assert(numel(chosen)==7);
    assert(all(abs([chosen.ganancia]-frozen.seleccion.(name))<1e-12));
    if a==1,chosen=ablationM;else,chosen=ablationC;end
    assert(all(abs([chosen.ganancia]-frozen.seleccion.(name))<1e-12));
end
assert(all(abs([combined.ganancia]-closed.ganancias.Combinacion_ext)<1e-12));
scene=jsondecode(fileread(fullfile(folder,'perfil_reservado_R9.json')));
assert(strcmp(scene.cierre_sha256,sha(fullfile(folder,'cierre_definitivo.json'))));
oldX5=testing(strcmp({testing.perfil},'X5_lobulos_secundarios')&strcmp({testing.control},'Combinacion_ext'));
regression=ablationC(strcmp({ablationC.variante},'Retorno_original_regresion'));
assert(numel(oldX5)==1 && numel(regression)==1 && abs(oldX5.eta_E-regression.eta_E)<1e-10);
assert(abs(oldX5.energia_J-regression.energia_J)<1e-10);
proof=jsondecode(fileread(fullfile(folder,'prueba_codigo.json')));assert(proof.referencias_sin_cambios);
proof2=jsondecode(fileread(fullfile(folder,'prueba_retorno.json')));assert(proof2.correcta);
defaultsM=auditDefaults(folder,'MPPT_50W_Extendido',7,closed.ganancias.Meng_ext);
defaultsC=auditDefaults(folder,'MPPT_50W_Combinacion_Mejorada',8,closed.ganancias.Combinacion_ext);
report=struct('correcta',true,'codigo_original_conservado',true,'modelo_original_conservado',true, ...
    'ajuste',numel(training),'evaluacion_version_previa',numel(testing),'combinacion_final_desarrollo',numel(combined), ...
    'ablacion_Meng',numel(ablationM),'ablacion_combinacion',numel(ablationC),'reservado',numel(reserved), ...
    'seleccion_congelada',true,'entradas_comunes_verificadas',true,'panel_50W_verificado',true, ...
    'regresion_retorno_desactivado_identica',true,'potencia_y_referencia_integradas_independientemente',true, ...
    'modelos_por_defecto',[defaultsM defaultsC],'max_delta_eta_pp',largest);
file=fopen(fullfile(folder,'verificacion_final.json'),'w');fprintf(file,'%s',jsonencode(report,'PrettyPrint',true));fclose(file);
fprintf('VERIFICACION_MEJORA_COMPLETA: delta maxima %.3g pp\n',largest);
end

function result=auditDefaults(folder,model,mode,gain)
load_system(fullfile(folder,[model '.slx']));closer=onCleanup(@()close_system(model,0));
mw=get_param(model,'ModelWorkspace');cfg=getVariable(mw,'ConfigControl');series=getVariable(mw,'cfg_profile');
assert(cfg(11)==mode && abs(cfg(3)-gain)<1e-12 && all(cfg(12:13)==1));
assert(all(series.Data==repmat(cfg,size(series.Data,1),1),'all'));
assert(getVariable(mw,'TsPower')==2e-6 && getVariable(mw,'AverageN')==500 && getVariable(mw,'TsMPPT')==.002);
panel=getVariable(mw,'Panel50W');assert(panel.Ncell==33 && abs(panel.Pm-50.005)<1e-9);
assert(strcmp(get_param(model,'StopTime'),'4'));
result=struct('modelo',model,'modo',mode,'ganancia',gain,'paso_electrico_s',2e-6,'promedio_s',.001,'adquisicion_s',.002,'panel_W',panel.Pm);
end

function value=sha(file)
f=fopen(file,'rb');assert(f~=-1);c=onCleanup(@() fclose(f));bytes=fread(f,Inf,'*uint8');md=java.security.MessageDigest.getInstance('SHA-256');md.update(bytes);
value=lower(reshape(dec2hex(typecast(md.digest(),'uint8'),2).',1,[]));
end
