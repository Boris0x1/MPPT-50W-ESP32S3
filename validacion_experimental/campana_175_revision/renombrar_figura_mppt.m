function renombrar_figura_mppt(f)
% Apply approved display names to graphics without changing plotted values.
here=fileparts(mfilename('fullpath'));
pairs=jsondecode(fileread(fullfile(here,'..','..','simulacion_unificada','nombres_controladores.json')));
objects=findall(f,'-property','String');
for i=1:numel(objects)
    value=get(objects(i),'String');
    if ischar(value) || isstring(value) || iscellstr(value)
        for j=1:numel(pairs), pair=pairs{j}; value=strrep(value,pair{1},pair{2}); end
        set(objects(i),'String',value);
    end
end
legends=findall(f,'Type','legend');
for i=1:numel(legends)
    if numel(legends(i).String)>2, legends(i).NumColumns=2; end
end
end
