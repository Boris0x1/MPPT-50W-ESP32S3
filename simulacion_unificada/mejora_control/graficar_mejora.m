function graficar_mejora
folder=fileparts(mfilename('fullpath'));root=fileparts(folder);
proof=jsondecode(fileread(fullfile(folder,'verificacion_final.json')));assert(proof.correcta);
selected=jsondecode(fileread(fullfile(folder,'seleccion_congelada.json')));
train=jsondecode(fileread(fullfile(folder,'ajuste.json')));test=jsondecode(fileread(fullfile(folder,'evaluacion.json')));new=[train(:);test(:)];
new=new(strcmp({new.control},'Meng_ext'));
combined=jsondecode(fileread(fullfile(folder,'retorno_completo.json')));new=[new(:);combined(:)];
old=jsondecode(fileread(fullfile(root,'revision_docente','resultados.json')));
dest=fullfile(folder,'figuras');if ~isfolder(dest),mkdir(dest);end
cases={'E1_escalones_articulo','U2_rampa','X1_escalones_y_carga','X3_lobulo_remoto'};
titles={'(a) E1: uniform steps','(b) U2: wide ramp','(c) X1: irradiance and load','(d) X3: remote maximum'};
colors=[.30 .47 .65;.82 .40 .12;.03 .49 .39];
fig=figure('Visible','off','Units','centimeters','Position',[0 0 18 11],'Color','w');
layout=tiledlayout(fig,2,2,'TileSpacing','compact','Padding','compact');handles=[];
for c=1:4
    profile=cases{c};ax=nexttile(layout);hold(ax,'on');grid(ax,'on');
    row=old(strcmp({old.perfil},profile)&strcmp({old.variante},'PO')&abs([old.paso]-.004)<1e-12);assert(numel(row)==1);
    q=load(fullfile(root,'revision_docente',row.archivo),'data');d=q.data;
    ix=1:10:numel(d.t);
    h0=plot(ax,d.t(ix),d.reference(ix),'k:','LineWidth',1);
    h1=plot(ax,d.t(ix),d.y(ix,1),'Color',colors(1,:),'LineWidth',.9);
    for a=1:2
        name='Meng_ext';if a==2,name='Combinacion_ext';end
        row=new(strcmp({new.perfil},profile)&strcmp({new.control},name)&abs([new.ganancia]-selected.seleccion.(name))<1e-12);
        assert(numel(row)==1);q=load(fullfile(folder,row.archivo),'data');d=q.data;ix=1:10:numel(d.t);
        line=plot(ax,d.t(ix),d.y(ix,1),'Color',colors(a+1,:),'LineWidth',.95);
        if a==1,h2=line;else,h3=line;end
    end
    title(ax,titles{c},'Interpreter','none','FontWeight','normal');
    xlabel(ax,'Time (s)');ylabel(ax,'PV power (W)');xlim(ax,[0 d.duration]);
    set(ax,'FontName','Arial','FontSize',8);handles=[h0 h1 h2 h3];
end
lg=legend(handles,{'External GMPP','Tuned P&O','Meng V/I+','Combination+'},'Orientation','horizontal','FontSize',8,'Interpreter','none');
lg.Layout.Tile='south';
renombrar_figura_mppt(fig);
exportgraphics(fig,fullfile(dest,'comparacion_extensiones.pdf'),'ContentType','vector','BackgroundColor','white');close(fig);

fig=figure('Visible','off','Units','centimeters','Position',[0 0 18 6.5],'Color','w');
layout=tiledlayout(fig,1,2,'TileSpacing','compact','Padding','compact');
allData=cell(1,3);
row=old(strcmp({old.perfil},cases{1})&strcmp({old.variante},'PO')&abs([old.paso]-.004)<1e-12);
q=load(fullfile(root,'revision_docente',row.archivo),'data');allData{1}=struct('t',q.data.t_raw,'P',q.data.P_raw);
for a=1:2
    name='Meng_ext';if a==2,name='Combinacion_ext';end
    row=new(strcmp({new.perfil},cases{1})&strcmp({new.control},name)&abs([new.ganancia]-selected.seleccion.(name))<1e-12);
    q=load(fullfile(folder,row.archivo),'data');allData{a+1}=struct('t',q.data.t_raw,'P',q.data.P_raw);
end
ax=nexttile(layout);hold(ax,'on');grid(ax,'on');
rawHandles=[];
for a=1:3,d=allData{a};w=d.t>=.95&d.t<=.98;h=plot(ax,d.t(w),d.P(w),'Color',colors(a,:),'LineWidth',.9);rawHandles=[rawHandles h];end
title(ax,'Unaveraged electrical power','FontWeight','normal','Interpreter','none');ylabel(ax,'PV power (W)');xlabel(ax,'Time (s)');
xlim(ax,[.95 .98]);
ax=nexttile(layout);hold(ax,'on');grid(ax,'on');
for a=2:3,d=allData{a};w=d.t>=.95&d.t<=.98;plot(ax,d.t(w),1000*(d.P(w)-mean(d.P(w))),'Color',colors(a,:),'LineWidth',.9);end
title(ax,'Extension detail','FontWeight','normal','Interpreter','none');ylabel(ax,'Deviation from mean (mW)');xlabel(ax,'Time (s)');
xlim(ax,[.95 .98]);
axesList=findall(fig,'Type','axes');set(axesList,'FontName','Arial','FontSize',8);
lg=legend(rawHandles,{'Tuned P&O','Meng V/I+','Combination+'},'Orientation','horizontal','FontSize',8,'Interpreter','none');lg.Layout.Tile='south';
renombrar_figura_mppt(fig);
exportgraphics(fig,fullfile(dest,'rango_extensiones_E1.pdf'),'ContentType','vector','BackgroundColor','white');close(fig);
fprintf('FIGURAS_MEJORA_COMPLETAS\n');
end
