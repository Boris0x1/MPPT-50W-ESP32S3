function test_algoritmo_meng
% Exact branch and bounds tests of the implementation used inside Simulink.
cfg=[0 0 .002 0 .4 0 .7 .02 10 1 2 1 0 .006];
clear mppt_unificado_50w
[D,~,~,~]=mppt_unificado_50w(10,1,0,cfg,0);assert(abs(D-.4)<1e-12);
[D,~,~,~]=mppt_unificado_50w(10,1,.020,cfg,0);assert(abs(D-.398)<1e-12);
[D,~,~,~]=mppt_unificado_50w(11,1,.022,cfg,0);assert(abs(D-.398)<1e-12); % previous dP=0: hold
[D,~,~,~]=mppt_unificado_50w(12,1,.024,cfg,0);assert(abs(D-.396)<1e-12); % +,+V,+previous
[D,~,~,~]=mppt_unificado_50w(13,11/13,.026,cfg,0);assert(abs(D-.398)<1e-12); % -,+V,+previous
[D,~,~,~]=mppt_unificado_50w(12,10/12,.028,cfg,0);assert(abs(D-.398)<1e-12); % -,-V,-previous: hold
clear mppt_unificado_50w
cfg(13)=1;[D,~,~,~]=mppt_unificado_50w(10,1,.020,cfg,0);assert(abs(D-.38)<1e-12);
clear mppt_unificado_50w
[D,~,~,~]=mppt_unificado_50w(100,1,.020,cfg,0);assert(abs(D-.35)<1e-12); % cap .05
clear mppt_unificado_50w
[D,~,~,~]=mppt_unificado_50w(.1,10,.020,cfg,0);assert(abs(D-.398)<1e-12); % min .002
clear mppt_unificado_50w
cfg(13)=0;cfg(12)=0;
mppt_unificado_50w(10,1,0,cfg,0);mppt_unificado_50w(10,1,.020,cfg,0);
[D,~,~,~]=mppt_unificado_50w(11,1,.022,cfg,0);assert(abs(D-.396)<1e-12); % ablation removes only gate
clear mppt_unificado_50w
fprintf('TEST_MENG: reglas de memoria, igualdad, signo, ablacion y cotas verificados.\n');
end
