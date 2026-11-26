function diagnosticar_perdidas
folder = fileparts(mfilename('fullpath'));
root = fileparts(folder);
plan = jsondecode(fileread(fullfile(root,'manifiesto_final.json')));
cases = unique({plan.trabajos.perfil},'stable');
report = struct([]);
for c=1:numel(cases)
 for control={'Integrado','Sondeo_base','Meng_VI','PO'}
  variant=control{1};
  if strcmp(variant,'PO')
   file=fullfile(root,'revision_docente','datos',[cases{c} '__PO__h4000.mat']);
  else
   file=fullfile(root,'datos',['final__' cases{c} '__' variant '.mat']);
  end
  q=load(file,'data');d=q.data;t=d.t;y=d.y;
  sampleTimes=unique([0 .02 .04 .08 .12 .20 .30 .5 1 1.2 2 2.5 3 4 5 d.duration]);
  sampleTimes=sampleTimes(sampleTimes<=d.duration);
  ix=arrayfun(@(x)find(t>=x-1e-9,1),sampleTimes);
  row=struct('perfil',cases{c},'control',variant,'energia_J',trapz(t,y(:,1)), ...
   'eta_E',100*trapz(t,y(:,1))/trapz(t,d.reference), ...
   'muestras_t',sampleTimes,'muestras_y',y(ix,[1 2 3 4 8 9]));
  if isfield(d,'diagnostico')
   diag=d.diagnostico;td=d.t_diagnostico;phase=interp1(td,diag(:,1),t,'previous','extrap');
   losses=zeros(1,5);durations=zeros(1,5);
   for ph=0:4
    mask=phase==ph;losses(ph+1)=trapz(t,max(0,d.reference-y(:,1)).*mask);
    durations(ph+1)=trapz(t,double(mask));
   end
   row.deficit_por_fase_J=losses;row.tiempo_por_fase_s=durations;
  else
   row.deficit_por_fase_J=[];row.tiempo_por_fase_s=[];
  end
  if isempty(report),report=row;else,report(end+1)=row;end
 end
end
fid=fopen(fullfile(folder,'diagnostico_perdidas.json'),'w','n','UTF-8');
fprintf(fid,'%s',jsonencode(report,'PrettyPrint',true));fclose(fid);
disp('DIAGNOSTICO_COMPLETO');
end
