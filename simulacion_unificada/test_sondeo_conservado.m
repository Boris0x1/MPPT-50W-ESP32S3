function test_sondeo_conservado
root=fileparts(mfilename('fullpath'));addpath(fullfile(root,'fuentes'));
clear mppt_unificado_50w gmppt_supervisor_sondeo_vi_50w
p=load(fullfile(root,'fuentes','muestras_equivalencia.mat'));
cfg=[0 0 .002 0 .4 0 .7 .02 10 1];maxDelta=0;
for k=1:numel(p.t)
 t=p.t(k);V=p.V(k);I=p.I(k);
 [D1,s1,h1,g1]=gmppt_supervisor_sondeo_vi_50w(V,I,t,cfg,0);
 [D2,s2,h2,g2]=mppt_unificado_50w(V,I,t,[cfg 3 1 1 .006 18.25/2.74],0);
 maxDelta=max(maxDelta,max(abs([D1 s1 h1 g1]-[D2 s2 h2 g2])));
end
assert(maxDelta==0,'La incorporación de variantes alteró el sondeo original.');
fprintf('TEST_SONDEO: equivalencia exacta de duty, paso, retencion y diagnostico en2001muestras.\n');
clear mppt_unificado_50w gmppt_supervisor_sondeo_vi_50w
end
