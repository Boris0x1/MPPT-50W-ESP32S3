function test_extension
folder=fileparts(mfilename('fullpath'));root=fileparts(folder);addpath(folder,root,fullfile(root,'fuentes'));
q=load(fullfile(root,'fuentes','muestras_equivalencia.mat'));
modes=[0 1 2 2 6 6 6];memory=[1 1 1 1 1 0 1];adaptive=[1 1 0 1 1 1 0];largest=0;
for a=1:numel(modes)
    clear mppt_extendido_50w mppt_unificado_50w
    cfg=[0 0 .002 0 .4 0 .7 .02 10 1 modes(a) memory(a) adaptive(a) .006 18.25/2.74];
    for k=1:numel(q.t)
        [d1,h1,f1,g1]=mppt_unificado_50w(q.V(k),q.I(k),q.t(k),cfg,0);
        [d2,h2,f2,g2]=mppt_extendido_50w(q.V(k),q.I(k),q.t(k),cfg,0);
        delta=max(abs([d1 h1 f1 g1]-[d2 h2 f2 g2]));largest=max(largest,delta);
        assert(delta==0,'A historical reference branch changed.');
    end
end
for mode=[7 8]
    clear mppt_extendido_50w
    cfg=[0 0 .024 0 .4 0 .7 .02 10 1 mode 1 1 .040 18.25/2.74];
    for k=1:numel(q.t)
        [d,h,f,g]=mppt_extendido_50w(q.V(k),q.I(k),q.t(k),cfg,0);
        assert(all(isfinite([d h f g])) && d>=0 && d<=716/1024);
    end
end
clear mppt_extendido_50w mppt_unificado_50w
report=struct('referencias_sin_cambios',true,'configuraciones_historicas',numel(modes),'muestras_por_configuracion',numel(q.t), ...
    'max_delta_referencias',largest,'extension_saturacion_y_finitud',true);
f=fopen(fullfile(folder,'prueba_codigo.json'),'w');fprintf(f,'%s',jsonencode(report,'PrettyPrint',true));fclose(f);
fprintf('PRUEBA_EXTENSION: siete referencias identicas, 2001 muestras; nuevas salidas finitas y acotadas.\n');
end
