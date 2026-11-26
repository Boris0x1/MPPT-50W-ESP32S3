function verificar_integrales_mat
% Reintegrate archived numerical traces. Never modify a source MAT or controller.
here=fileparts(mfilename('fullpath')); root=fileparts(here);
files=dir(fullfile(root,'simulacion_unificada','**','*.mat'));
rows=struct([]); auxiliary={}; failures={};
for k=1:numel(files)
    file=fullfile(files(k).folder,files(k).name);
    try
        raw=load(file,'data');
        if ~isfield(raw,'data') || ~isstruct(raw.data) || ~all(isfield(raw.data,{'t','y','reference'}))
            auxiliary{end+1}=relative(file,root); %#ok<AGROW>
            continue
        end
        d=raw.data; t=double(d.t(:)); y=double(d.y); ref=double(d.reference(:));
        assert(size(y,1)==numel(t) && numel(ref)==numel(t));
        assert(all(diff(t)>0) && all(isfinite(t)) && all(isfinite(ref)) && all(isfinite(y(:,1))));
        A=trapz(t,y(:,1)); B=trapz(t,ref); assert(B>0);
        duration=t(end); if isfield(d,'duration'),duration=double(d.duration);end
        win=t>=duration-.18 & t<=duration-.01;
        q=struct('archivo',relative(file,root),'sha256',filehash(file),'muestras',numel(t), ...
            't_inicio_s',t(1),'t_fin_s',t(end),'E_PV_J',A,'E_GMPP_J',B, ...
            'eta_E_pct',100*A/B,'eta_f_pct',100*mean(y(win,1))/mean(ref(win)), ...
            'perfil',stringfield(d,'perfil'),'variante',stringfield(d,'variante'), ...
            'control',stringfield(d,'control'),'etapa',stringfield(d,'etapa'));
        if isempty(rows),rows=q;else,rows(end+1)=q;end %#ok<AGROW>
        if mod(k,25)==0,fprintf('Reintegrated %d/%d MAT files.\n',k,numel(files));end
    catch ex
        failures{end+1}=struct('archivo',relative(file,root),'error',ex.message); %#ok<AGROW>
    end
end
T=struct2table(rows);
writetable(T,fullfile(here,'integrales_MAT_recalculadas.csv'),'Encoding','UTF-8');
report=struct('fecha_revision','2026-11-19','matlab',version,'MAT_enumerados',numel(files), ...
    'trazas_reintegradas',numel(rows),'archivos_auxiliares',{auxiliary},'fallos',{failures}, ...
    'ecuacion','eta_E = 100*trapz(t,P_PV)/trapz(t,P_GMPP)', ...
    'convencion','Numerator and denominator use the same archived time vector; final efficiency uses [tf-0.18,tf-0.01].', ...
    'simulaciones_nuevas',0,'archivos_originales_modificados',false);
f=fopen(fullfile(here,'verificacion_integrales_MAT.json'),'w','n','UTF-8');
assert(f>0);fprintf(f,'%s',jsonencode(report,PrettyPrint=true));fclose(f);
fprintf('%s\n',jsonencode(report));
assert(isempty(failures),'Some archived files could not be reintegrated; inspect the report.');
end

function r=relative(p,root)
r=strrep(extractAfter(string(p),strlength(string(root))+1),'\','/');r=char(r);
end
function v=stringfield(d,key)
v='';if isfield(d,key),v=char(string(d.(key)));end
end
function h=filehash(file)
f=fopen(file,'rb');assert(f>0);c=onCleanup(@()fclose(f));data=fread(f,Inf,'*uint8');
md=java.security.MessageDigest.getInstance('SHA-256');md.update(data);
h=lower(reshape(dec2hex(typecast(md.digest(),'uint8'),2).',1,[]));
end
