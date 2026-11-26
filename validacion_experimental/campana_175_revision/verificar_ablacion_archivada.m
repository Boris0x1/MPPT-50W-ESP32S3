function verificar_ablacion_archivada()
% Read existing MAT files only: no simulation, controller call or source mutation.
h=fileparts(mfilename('fullpath'));root=fileparts(fileparts(h));
folder=fullfile(root,'simulacion_unificada','mejora_control','datos_retorno');
profiles={'U2_rampa','X1_escalones_y_carga','X3_lobulo_remoto','X5_lobulos_secundarios'};rows=struct([]);
expected='e8c045d339c498cdd2823339cbce255f5a7789cc9968a516ce493a9a0668215c';
for k=1:4
 a=load(fullfile(folder,[profiles{k} '__Completo__e8c045d3.mat']),'data');
 b=load(fullfile(folder,[profiles{k} '__Sin_sondeo__e8c045d3.mat']),'data');
 a=a.data;b=b.data;diffs=find(a.config~=b.config);
 assert(isequal(diffs,10));assert(a.config(10)==1&&b.config(10)==0);
 assert(a.config(9)==10&&b.config(9)==10);assert(a.config(3)==.024&&b.config(3)==.024);
 assert(strcmp(a.codigo_sha256,expected)&&strcmp(b.codigo_sha256,expected));
 assert(strcmp(a.controller_code,b.controller_code));
 assert(isequal(a.panel,b.panel)&&isequal(a.G,b.G)&&isequal(a.R,b.R)&&isequal(a.events,b.events));
 assert(a.paso_electrico_s==b.paso_electrico_s&&strcmp(a.modelo_base_sha256,b.modelo_base_sha256));
 rows(k).profile=profiles{k};rows(k).changed_config_index=diffs;rows(k).full_config=a.config;rows(k).no_probing_config=b.config;
 rows(k).same_code_and_model=true;rows(k).same_environment_and_panel=true;rows(k).numerical_ablation_verified=true;rows(k).physical_ablation_verified=false;
end
f=fopen(fullfile(h,'ablacion_MAT_verificada.json'),'w','n','UTF-8');c=onCleanup(@()fclose(f));fprintf(f,'%s',jsonencode(rows,'PrettyPrint',true));
fprintf('Verified four archived numerical ablation pairs; physical firmware not supplied. No simulations executed.\n');
end
