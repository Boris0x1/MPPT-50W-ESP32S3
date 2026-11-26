function test_retorno
folder=fileparts(mfilename('fullpath'));root=fileparts(folder);addpath(root,folder,fullfile(root,'fuentes'));
q=load(fullfile(root,'fuentes','muestras_equivalencia.mat'));largest=0;
for mode=[7 8]
    clear mppt_extendido_50w mppt_combinacion_mejorada_50w
    cfg=[1 1 .024 0 .4 0 .7 .02 10 1 mode 1 1 .040 18.25/2.74];
    for k=1:numel(q.t)
        [d1,s1,h1,g1]=mppt_extendido_50w(q.V(k),q.I(k),q.t(k),cfg,0);
        [d2,s2,h2,g2]=mppt_combinacion_mejorada_50w(q.V(k),q.I(k),q.t(k),cfg,0);
        delta=max(abs([d1 s1 h1 g1]-[d2 s2 h2 g2]));largest=max(largest,delta);assert(delta==0);
    end
end
clear mppt_extendido_50w mppt_combinacion_mejorada_50w
report=struct('correcta',true,'Meng_sin_cambios',true,'version_previa_identica_al_desactivar_mejoras',true,'muestras',numel(q.t),'max_delta',largest);
f=fopen(fullfile(folder,'prueba_retorno.json'),'w');fprintf(f,'%s',jsonencode(report,'PrettyPrint',true));fclose(f);
fprintf('PRUEBA_RETORNO: M+ identico; con ambas retiradas, C+ reproduce V1 exactamente.\n');
end
