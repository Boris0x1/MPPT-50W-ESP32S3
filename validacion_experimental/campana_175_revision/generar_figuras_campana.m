function generar_figuras_campana(mode)
if nargin<1, mode='all'; end
% Figures use ONLY the four supplied CSVs through audited datos_figuras.json.
% No resampling, smoothing, interpolation, synthetic reconstruction or new runs.
here=fileparts(mfilename('fullpath')); out=fullfile(here,'figuras');
if ~isfolder(out), mkdir(out); end
s=jsondecode(fileread(fullfile(here,'datos_figuras.json')));
set(groot,'defaultAxesFontName','Arial','defaultAxesFontSize',8,...
 'defaultTextFontName','Arial','defaultTextFontSize',8,'defaultLineLineWidth',1.05,...
 'defaultAxesTitleFontSizeMultiplier',1.08,'defaultAxesLabelFontSizeMultiplier',1.05,...
 'defaultLegendInterpreter','none','defaultTextInterpreter','none');
C=[.15 .35 .65;.48 .44 .70;.55 .35 .15;.12 .55 .45;.70 .48 .05;.83 .20 .17;.24 .24 .24];
traceColors=C([1 4 6 7],:); names={'Tuned P&O','Meng V/I+','Final Combination+','Combination+ without probing'};
styles={'-','--','-','-.'};
if ~strcmp(mode,'ablation')
% 1. All 5002 original temporal rows, four real CSV columns, no missing algorithms.
f=canvas(18,13.1); L=tiledlayout(f,2,2,'TileSpacing','compact','Padding','compact');
for row=1:2
 for j=1:2
  q=s.traces(j); ax=nexttile(L,(row-1)*2+j); hold(ax,'on');
  if row==1, vals=q.P; else, vals=q.V; end
  for a=1:4, plot(ax,q.t,vals(:,a),'Color',traceColors(a,:),'LineStyle',styles{a}); end
  if row==1, plot(ax,q.t,q.reference,':','Color','k','LineWidth',1.3); end
  changes=find(diff(q.reference)~=0)+1;
  for z=changes(:)', xline(ax,q.t(z),'--','Color',[.7 .7 .7],'HandleVisibility','off'); end
  xlim(ax,[q.t(1),q.t(end)]); grid(ax,'on'); xlabel(ax,'Time (s)');
  if row==1, ylabel(ax,'PV power (W)'); else, ylabel(ax,'PV voltage (V)'); end
  title(ax,sprintf('(%c) %s',char(96+(row-1)*2+j),q.profile));
  if row==1 && j==1, lg=legend(ax,[names,{'GMPP reference'}],'NumColumns',3,'FontSize',7); lg.Layout.Tile='north'; end
 end
end
footer(f,'Experimental records | repetition 3 | sample interval: 2 ms');
export(f,out,'campaign_time_X1_X3');
% 2. All 35 group means; t(4) intervals from five energy ratios, no pooled/paired inference.
f=canvas(18,11.7); L=tiledlayout(f,1,1,'Padding','compact');ax=nexttile(L);hold(ax,'on');
M=zeros(5,7);E=M;
for j=1:5,for a=1:7, q=s.stats((j-1)*7+a); M(j,a)=q.mean_eta; E(j,a)=q.ci95_halfwidth;end,end
b=bar(ax,1:5,M,'grouped');
for a=1:7,b(a).FaceColor=C(a,:); b(a).EdgeColor='none';end
drawnow;
for a=1:7,errorbar(ax,b(a).XEndPoints,M(:,a),E(:,a),'k.','CapSize',3,'LineWidth',.7,'HandleVisibility','off');end
xticks(ax,1:5);xticklabels(ax,cellstr(s.profiles));ylabel(ax,'Mean energy efficiency (%)');xlabel(ax,'Profile');
ylim(ax,[80 101]);yticks(ax,80:5:100);grid(ax,'on');title(ax,'Seven controllers and five profiles');
lg=legend(ax,cellstr(s.labels),'NumColumns',2,'FontSize',7.5);lg.Layout.Tile='south';
footer(f,'Mean and 95% Student t CI | n = 5 per controller and profile');
export(f,out,'campaign_efficiency_35_groups');
end
% 3. Requested scheduled-probing contrast, including adverse X5.
f=canvas(18,7.4); L=tiledlayout(f,1,3,'Padding','compact','TileSpacing','compact');
for j=1:3
 p={'X1','X3','X5'}; idx=find(strcmp(cellstr(s.profiles),p{j}));
 qa=s.stats((idx-1)*7+6);qb=s.stats((idx-1)*7+7);ax=nexttile(L);hold(ax,'on');
 vals=[qa.mean_eta qb.mean_eta];errs=[qa.ci95_halfwidth qb.ci95_halfwidth];
 for k=1:2,bar(ax,k,vals(k),.55,'FaceColor',C(5+k,:),'EdgeColor','none');end
 errorbar(ax,1:2,vals,errs,'k.','CapSize',5,'HandleVisibility','off');
 xticks(ax,1:2);xticklabels(ax,{'Final','Without probing'});xtickangle(ax,15);ylabel(ax,'Energy efficiency (%)');
 ylim(ax,[82 100]);
 grid(ax,'on'); title(ax,sprintf('%s | observed difference: %+.3f pp',p{j},vals(1)-vals(2)),'FontSize',7.5);
end
footer(f,'Mean and 95% Student t CI, n = 5 | global audits and recovery retained');
export(f,out,'campaign_probing_contrast');
if ~strcmp(mode,'ablation')
% 4. Three shaded windows; every displayed maximum is an existing CSV sample.
selected=[9 11 12]; % X1 .83-2.43; X3 0-1.13; X3 1.13-6
f=canvas(18,8.5);L=tiledlayout(f,1,2,'TileSpacing','compact','Padding','compact');
curveColors=C([1 6 4],:);curveNames=cell(1,3);
for panel=1:2
 ax=nexttile(L);hold(ax,'on');hh=gobjects(1,3);
 for k=1:3
  q=s.curves(selected(k));curveNames{k}=sprintf('%s, %s s',q.profile,q.window);
  if panel==1,y=q.I;else,y=q.P;end
  hh(k)=plot(ax,q.V,y,'-o','MarkerSize',2,'Color',curveColors(k,:),'LineWidth',.8);
  gm=q.gmpp_index;plot(ax,q.V(gm),y(gm),'p','MarkerSize',9,'Color',curveColors(k,:),'MarkerFaceColor',curveColors(k,:),'HandleVisibility','off');
  if panel==2
   for v=q.local_indices(:)'
    if v~=gm,plot(ax,q.V(v),y(v),'s','MarkerSize',5,'Color',curveColors(k,:),'HandleVisibility','off');end
   end
  end
 end
 xlabel(ax,'PV voltage (V)');grid(ax,'on');xlim(ax,[0 23]);
 if panel==1,ylabel(ax,'PV current (A)');title(ax,'(a) I-V curves');else,ylabel(ax,'PV power (W)');title(ax,'(b) P-V curves');end
 if panel==1,lg=legend(ax,hh,curveNames,'FontSize',7.5);lg.Layout.Tile='north';end
end
footer(f,'Measured samples; lines connect points | stars: sampled GMPP; squares: sampled local maxima');
export(f,out,'campaign_IV_PV_selected');
% 5. Complete set, 15 windows x 100 original points.
f=canvas(18,27);L=tiledlayout(f,5,2,'TileSpacing','compact','Padding','compact');
for j=1:5
 ids=find(strcmp({s.curves.profile},s.profiles{j}));
 for panel=1:2
  ax=nexttile(L,(j-1)*2+panel);hold(ax,'on');h=gobjects(1,numel(ids));labels=cell(1,numel(ids));
  for k=1:numel(ids)
   q=s.curves(ids(k));if panel==1,y=q.I;else,y=q.P;end
   h(k)=plot(ax,q.V,y,'-o','MarkerSize',1.6,'Color',C(k,:),'LineWidth',.7);labels{k}=[q.window ' s'];
   gm=q.gmpp_index;plot(ax,q.V(gm),y(gm),'p','MarkerSize',6,'Color',C(k,:),'MarkerFaceColor',C(k,:),'HandleVisibility','off');
   if panel==2
    for v=q.local_indices(:)',if v~=gm,plot(ax,q.V(v),y(v),'s','MarkerSize',4,'Color',C(k,:),'HandleVisibility','off');end,end
   end
  end
  title(ax,[s.profiles{j} ' | ' char('I'*(panel==1)+'P'*(panel==2)) '-V']);xlabel(ax,'PV voltage (V)');
  if panel==1,ylabel(ax,'PV current (A)');else,ylabel(ax,'PV power (W)');end
  grid(ax,'on');xlim(ax,[0 23]);legend(ax,h,labels,'FontSize',6.5,'Location','northeast');
 end
end
footer(f,'Measured samples; no interpolation | 100 points per window');
export(f,out,'campaign_IV_PV_all_windows');
% 6. Current columns and supplied Combination+ state/flag labels. No duty column exists.
f=canvas(18,14);L=tiledlayout(f,3,2,'TileSpacing','compact','Padding','compact');
for j=1:2
 q=s.traces(j);ax=nexttile(L,j);hold(ax,'on');
 for a=1:4,plot(ax,q.t,q.I(:,a),'Color',traceColors(a,:),'LineStyle',styles{a});end
 xlabel(ax,'Time (s)');ylabel(ax,'PV current (A)');title(ax,q.profile);grid(ax,'on');
 if j==1,lg=legend(ax,names,'NumColumns',2,'FontSize',7);lg.Layout.Tile='north';end
 ax=nexttile(L,2+j);stairs(ax,q.t,q.state,'Color',C(6,:));yticks(ax,0:2);yticklabels(ax,{'Startup','Voltage hold','Probing'});ylim(ax,[-.2 2.2]);xlabel(ax,'Time (s)');ylabel(ax,'Recorded state');grid(ax,'on');
 ax=nexttile(L,4+j);hold(ax,'on');stairs(ax,q.t,q.probing,'Color',C(6,:));stairs(ax,q.t,q.audit,':','Color','k');ylim(ax,[-.1 1.1]);yticks(ax,[0 1]);xlabel(ax,'Time (s)');ylabel(ax,'Recorded flag');grid(ax,'on');
 if j==1,legend(ax,{'Probing active','Full audit active'},'FontSize',7,'Location','south');end
end
footer(f,'Recorded current and controller state | repetition 3');
export(f,out,'campaign_current_states');
end
fclose(fopen(fullfile(out,'MATLAB_completed.txt'),'w'));
if strcmp(mode,'ablation'),fprintf('Updated the ablation PDF and PNG with vector bars.\n');else,fprintf('Created six vector PDFs and six 300 dpi PNGs from audited supplied samples.\n');end
end
function f=canvas(w,h)
f=figure('Visible','off','Color','w','Units','centimeters','Position',[1 1 w h]);
end
function footer(f,t)
annotation(f,'textbox',[.015 .005 .97 .045],'String',t,'EdgeColor','none','HorizontalAlignment','center','FontSize',6.4,'Interpreter','none');
end
function export(f,out,name)
renombrar_figura_mppt(f);
% Reserve space for the explicit source note.
children=f.Children;
for k=1:numel(children)
 if isa(children(k),'matlab.graphics.layout.TiledChartLayout'), children(k).Units='normalized'; children(k).OuterPosition=[0 .08 1 .92]; end
end
exportgraphics(f,fullfile(out,[name '.pdf']),'ContentType','vector','BackgroundColor','white');
exportgraphics(f,fullfile(out,[name '.png']),'Resolution',300,'BackgroundColor','white');
close(f);
end
