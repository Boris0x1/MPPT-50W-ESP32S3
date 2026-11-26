function test_poda
folder=fileparts(mfilename('fullpath'));root=fileparts(folder);addpath(folder,root,fullfile(root,'fuentes'));
q=load(fullfile(root,'fuentes','muestras_equivalencia.mat'));maxDelta=0;
for mode=[7 8]
    clear mppt_extendido_50w mppt_combinacion_poda_50w
    cfg=[0 1 .024 0 .4 0 .7 .02 10 1 mode 1 1 .040 18.25/2.74];
    for k=1:numel(q.t)
        [d1,s1,h1,g1]=mppt_extendido_50w(q.V(k),q.I(k),q.t(k),cfg,0);
        [d2,s2,h2,g2]=mppt_combinacion_poda_50w(q.V(k),q.I(k),q.t(k),cfg,0);
        delta=max(abs([d1 s1 h1 g1]-[d2 s2 h2 g2]));maxDelta=max(maxDelta,delta);assert(delta==0);
    end
end
p=load(fullfile(root,'datos','final__U2_rampa__PO.mat'),'data');panel=p.data.panel;
patterns=[1050 1050 1050;750 150 100;700 220 100;900 720 480;850 290 165];
maxV=0;maxI=0;upperError=0;lowerError=0;
for a=1:size(patterns,1)
    [~,~,~,curve]=referencia_psc(patterns(a,:),panel);V=curve.V;I=curve.I;P=curve.P;
    assert(all(diff(V)>=-1e-9) && all(diff(I)<=1e-9));
    assert(max(V)<24 && max(I)<3.2);
    upper=flipud(cummax(flipud(P)));lower=cummax(P);
    upperError=max(upperError,max(upper-24*I));lowerError=max(lowerError,max(lower-3.2*V));
    assert(all(upper<=24*I+1e-8) && all(lower<=3.2*V+1e-8));
    maxV=max(maxV,max(V));maxI=max(maxI,max(I));
end
clear mppt_extendido_50w mppt_combinacion_poda_50w
report=struct('correcta',true,'regresion_sin_poda_delta',maxDelta,'muestras',numel(q.t), ...
    'Meng_sin_cambios',true,'cotas_curva_estacionaria_verificadas',true,'Vmax_conservador',24,'Imax_conservador',3.2, ...
    'max_V_curvas',maxV,'max_I_curvas',maxI,'max_error_cota_alta',upperError,'max_error_cota_baja',lowerError, ...
    'alcance','Cotas de curvas estacionarias del modelo; la implementacion con medidas retardadas se valida empiricamente en dinamica.');
f=fopen(fullfile(folder,'prueba_poda.json'),'w');fprintf(f,'%s',jsonencode(report,'PrettyPrint',true));fclose(f);
fprintf('PRUEBA_PODA: regresion exacta sin poda y cotas estacionarias verificadas.\n');
end
