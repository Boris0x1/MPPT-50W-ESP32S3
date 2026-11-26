"""Keep the ten-profile main bank and document R9 fully in supplement S1."""
from pathlib import Path
import json, hashlib, zipfile, re

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def fmt(v,n=3):return f'{v:.{n}f}'.replace('.',',')
def edit(file,old,new):
    p=ROOT/file;s=p.read_text(encoding='utf-8-sig')
    if old in s:s=s.replace(old,new,1)
    elif new not in s:raise ValueError(f'No se encontro el texto esperado en {file}')
    p.write_text(s,encoding='utf-8')

def generar_fragmentos():
    assert read(HERE/'verificacion_final.json')['correcta']
    rows=read(HERE/'reservado_final.json');r={v['control']:v for v in rows}
    profile=read(HERE/'perfil_reservado_R9.json')
    closure=read(HERE/'cierre_definitivo.json')
    assert profile['cierre_sha256']==sha(HERE/'cierre_definitivo.json')
    for q in rows:assert sha(HERE/q['archivo'])==q['sha256']
    reference=r['PO']['referencia_J']
    assert all(abs(q['referencia_J']-reference)<1e-8 for q in rows)
    brief=('R9 se utiliza como comprobación adicional, ejecutada tras el cierre de los códigos y sin reajuste. '
           'Meng V/I+ obtiene '+fmt(r['Meng_ext']['eta_E'])+'\\%, frente a '+fmt(r['PO']['eta_E'])+
           '\\% de P\\&O y '+fmt(r['INC']['eta_E'])+'\\% de INC seleccionados; Combinación+ obtiene '+
           fmt(r['Combinacion_ext']['eta_E'])+'\\% y presenta una limitación de recuperación global. '
           'El protocolo, la tabla completa y la trazabilidad se conservan en el material suplementario S1.\n')
    (HERE/'reservado_manuscrito.tex').write_text(brief,encoding='utf-8')

    names={'PO':r'P\&O','INC':'INC','Meng_ext':'Meng V/I+','Combinacion_ext':'Combinación+'}
    table=r'''\begin{center}\small
\begin{tabular}{lrrrrrr}\toprule
Control & $E$ (J) & $\eta_E$ (\%) & $\eta_f$ (\%) & Rango (mW) & $N$ & $N_a$\\\midrule
'''
    for name in names:
        q=r[name]
        table+=' & '.join([names[name],fmt(q['energia_J']),fmt(q['eta_E']),fmt(q['eta_final']),
                            fmt(1000*q['rizado_W']),str(q['exploraciones']),str(q['auditorias_completas'])])+r'\\'+'\n'
    table+='\\bottomrule\n\\end{tabular}\n\\end{center}\n'
    (HERE/'tabla_R9_suplementaria.tex').write_text(table,encoding='utf-8')
    gtable=[]
    for i,row in enumerate(profile['G'][:-1]):
        stop=profile['G'][i+1][0]
        gtable.append(' & '.join([f'{fmt(row[0],1)}--{fmt(stop,1)}']+[str(int(v)) for v in row[1:]]+['20'])+r'\\')
    files=[]
    for name in names:
        q=r[name]
        files.append(r'\noindent\textbf{'+names[name]+r'.} \path{'+q['archivo']+r'}\par'+
                     '\n'+r'{\footnotesize SHA-256: \path{'+q['sha256']+r'}}\par\smallskip')
    deltaM=r['Meng_ext']['eta_E']-r['PO']['eta_E']
    deltaC=r['Combinacion_ext']['eta_E']-r['PO']['eta_E']
    supplement=r'''\documentclass[10pt,a4paper]{article}
\usepackage[T1]{fontenc}
\usepackage[utf8]{inputenc}
\usepackage{lmodern}
\usepackage[spanish,es-tabla,es-nodecimaldot]{babel}
\usepackage[margin=2cm]{geometry}
\usepackage{amsmath,booktabs,siunitx,microtype,xurl,hyperref}
\hypersetup{hidelinks,pdftitle={Material suplementario S1: comprobación adicional R9}}
\sisetup{output-decimal-marker={,}}
\setlength{\parindent}{0pt}\setlength{\parskip}{5pt}
\renewcommand{\thesection}{S\arabic{section}}
\begin{document}
\begin{center}
{\Large\bfseries Material suplementario S1}\par
{\large Comprobación adicional R9}\par
Chambi Caceres Diego Boris y Falcon Chavez Alejandro\par
13 de noviembre de 2026
\end{center}
El banco principal del artículo comprende diez perfiles de desarrollo. R9 es una comprobación adicional de alcance limitado: se conservan todos sus resultados, incluido el caso adverso de Combinación+, y se documentan aquí sin mezclarlo con la media del banco principal. Esta revisión modifica su presentación; mantiene los controladores, las ganancias y los datos archivados.

\section{Protocolo y condiciones comunes}
R9 se generó una sola vez después del cierre definitivo de ambos códigos y se ejecutó sin reajuste posterior. La semilla archivada es \texttt{@@SEED@@}. Los planes previos H8 y R8 no llegaron a ejecutarse y no se contabilizan como evidencia. La generación de R9 y el cierre están identificados por sus huellas en la sección~S4.

Se conserva el panel de \SI{50.005}{W}: 33 celdas en tres grupos con bypass, $V_m=\SI{18.25}{V}$, $I_m=\SI{2.74}{A}$, $V_{oc}=\SI{22.56}{V}$ e $I_{sc}=\SI{2.79}{A}$. El boost utiliza $L=\SI{2.2}{mH}$ y $C_1=C_2=\SI{2}{mF}$; carga de \SI{20}{\ohm} y temperatura fija de \SI{25}{\celsius}. La PWM es de \SI{75}{kHz}, con consigna de 10 bits, duty inicial 0,4 y búsqueda desde \SI{20}{ms}.

\textbf{Tabla S1.} Irradiancia por grupo, retenida cada \SI{1}{ms}. Los tres cambios internos ocurren a 1,3; 3,7 y \SI{6.9}{s}.
\begin{center}\small
\begin{tabular}{lrrrr}\toprule
Intervalo (s) & $G_1$ (W/m$^2$) & $G_2$ (W/m$^2$) & $G_3$ (W/m$^2$) & $R$ ($\Omega$)\\\midrule
@@G_ROWS@@
\bottomrule\end{tabular}\end{center}

Las cuatro estrategias comparten adquisición cada \SI{2}{ms}, paso eléctrico de \SI{2}{\micro\second}, promedio retenido de \SI{1}{ms} y registro de potencia promediada cada \SI{0.1}{ms}. P\&O e INC conservan el paso seleccionado 0,004; Meng V/I+ y Combinación+ mantienen ganancias 0,032 y 0,024. El horizonte de ocho segundos incluye el vencimiento nominal de auditoría de seis segundos, sujeto a habilitación. Irradiancia, carga y GMPP no son entradas del controlador.

\section{Resultados completos}
La energía integra todo el horizonte, incluidos arranque, exploración y retorno: $\eta_E=100E/E_{GMPP}$. La energía de referencia común es \SI{@@REFERENCE@@}{J}. $\eta_f$ usa la ventana $[7{,}82;7{,}99]$ s; el rango pico a pico se calcula sobre $P_{pv,raw}-P_{GMPP}$ en esa misma ventana de \SI{170}{ms}, sin promediar la potencia eléctrica. $N$ cuenta exploraciones iniciadas antes del fin y $N_a$ las auditorías completas.

\textbf{Tabla S2.} Resultados de las cuatro configuraciones en R9.
\input{simulacion_unificada/mejora_control/tabla_R9_suplementaria.tex}

\clearpage
\section{Interpretación y alcance}
Meng V/I+ obtiene @@M_ETA@@\% y supera al mejor de los dos clásicos seleccionados, P\&O con @@PO_ETA@@\%, en @@M_DELTA@@ puntos porcentuales. Combinación+ obtiene @@C_ETA@@\%, @@C_LOSS@@ puntos por debajo de P\&O y también por debajo de INC. Esta diferencia se conserva como resultado adverso.

La eficiencia final de Combinación+ es @@C_FINAL@@\%, pese a un rango de @@C_RANGE@@\,mW. Por tanto, la retención estable termina en una región inferior al GMPP. Se observaron dos exploraciones, incluida una auditoría completa. Estos registros no aíslan por sí solos la contribución causal de cada mecanismo a toda la pérdida; no se realizó una ablación específica en R9.

R9 complementa el banco principal y no se utilizó para escoger ganancias ni corregir retrospectivamente el controlador. Un único perfil adicional no demuestra generalización, significancia estadística ni superioridad universal. Las conclusiones del artículo distinguen la ventaja de Meng V/I+ en este caso y la mayor eficiencia media de Combinación+ en los diez perfiles principales, con su limitación de recuperación en R9.

\section{Trazabilidad y reproducción}
Los archivos siguientes son relativos a \path{simulacion_unificada/mejora_control/}. Cada MAT conserva señales, configuración, panel, código exacto y referencia externa. El archivo \path{verificacion_final.json} documenta la integración independiente y las entradas comunes.

@@DATA_FILES@@

\textbf{Cierre de códigos.} \path{cierre_definitivo.json}\par
{\footnotesize SHA-256: \path{@@CLOSURE_HASH@@}}\par
\textbf{Perfil y semilla.} \path{perfil_reservado_R9.json}\par
{\footnotesize SHA-256: \path{@@PROFILE_HASH@@}}\par
\textbf{Métricas sin redondear.} \path{reservado_final.json}\par
{\footnotesize SHA-256: \path{@@RESULT_HASH@@}}\par

La ejecución está en \path{ejecutar_reservado_final.m} y las instrucciones generales en \path{REPRODUCIR_MEJORAS.md}. Se mantienen el perfil y la selección archivados; las tablas se reconstruyen a partir de las métricas verificadas. Estos resultados proceden de simulación y no validan físicamente las extensiones.
\end{document}
'''
    values={'SEED':str(profile['semilla']),'G_ROWS':'\n'.join(gtable),'REFERENCE':f'{reference:.6f}',
            'M_ETA':fmt(r['Meng_ext']['eta_E']),'PO_ETA':fmt(r['PO']['eta_E']),
            'C_ETA':fmt(r['Combinacion_ext']['eta_E']),'M_DELTA':fmt(deltaM),'C_LOSS':fmt(-deltaC),
            'C_FINAL':fmt(r['Combinacion_ext']['eta_final']),'C_RANGE':fmt(1000*r['Combinacion_ext']['rizado_W']),
            'DATA_FILES':'\n'.join(files),'CLOSURE_HASH':sha(HERE/'cierre_definitivo.json'),
            'PROFILE_HASH':sha(HERE/'perfil_reservado_R9.json'),'RESULT_HASH':sha(HERE/'reservado_final.json')}
    for key,value in values.items():supplement=supplement.replace('@@'+key+'@@',value)
    assert '@@' not in supplement
    (ROOT/'Suplemento_R9.tex').write_text(supplement,encoding='utf-8')

def aplicar():
    backup=HERE/'antes_reencuadre_R9.zip'
    if not backup.exists():
        targets=[ROOT/n for n in ['main.pdf','main.tex','Respuesta_observaciones.pdf','Respuesta_observaciones.tex',
                                  'compilar.ps1','LEEME.txt','Correcciones_simulacion.json']]
        targets+=list((ROOT/'secciones').glob('*.tex'))
        targets+=[HERE/n for n in ['preparar_tablas_mejora.py','reservado_manuscrito.tex','tabla_reservado.tex',
                                  'INDICE_MEJORAS.json','revision_visual_final.json']]
        with zipfile.ZipFile(backup,'w',compression=zipfile.ZIP_DEFLATED) as z:
            for p in targets:z.write(p,p.relative_to(ROOT).as_posix())
    snapshot=HERE/'reencuadre_R9_protegidos.json'
    if not snapshot.exists():
        paths=[p for p in (ROOT/'simulacion_unificada').rglob('*') if p.is_file() and p.suffix.lower() in ['.m','.mat','.slx']]
        paths+=[HERE/n for n in ['reservado_final.json','perfil_reservado_R9.json','cierre_definitivo.json','seleccion_congelada.json']]
        paths+=[ROOT/'validacion_experimental/Validacion_Experimental_Final_X1_X3_Corregida-v2.csv',ROOT/'secciones/04l_validacion_experimental.tex']
        snapshot.write_text(json.dumps({p.relative_to(ROOT).as_posix():sha(p) for p in paths},indent=2),encoding='utf-8')

    edit('main.tex',
         'En el perfil reservado R9, generado tras el cierre, Meng V/I+ obtiene 96,209\\% y Combinación+ 94,755\\%, frente a 95,767\\% de P\\&O: la combinación no conserva la ventaja. ',
         'Una comprobación adicional delimita la recuperación global de la combinación fuera del banco principal. ')
    edit('main.tex','En diez perfiles, las medias de eficiencia energética son',
         'En el banco principal de diez perfiles, las medias de eficiencia energética son')
    edit('secciones/03_configuracion_validacion.tex',
         r'\caption{Perfiles comunes. Irradiancias',r'\caption{Banco principal de diez perfiles. Irradiancias')
    old='Un perfil R9 de ocho segundos se genera una sola vez después del cierre final de ambos códigos. La semilla, las cuatro condiciones de irradiancia y la huella del cierre se guardan antes de simularlo. Se contrasta con P\\&O e INC seleccionados, sin reajuste posterior. El ensayo observa un horizonte mayor que el periodo nominal de auditoría; un único perfil adicional no demuestra generalización universal. '
    edit('secciones/03_configuracion_validacion.tex',old,
         'R9 se conserva como comprobación adicional tras el cierre de los códigos, sin reajuste posterior. Su protocolo y condiciones completas se documentan en el material suplementario S1. ')
    edit('secciones/04_resultados.tex',
         'Se conservan primero los controles de referencia',
         'Los diez perfiles de la Tabla~\\ref{tab:casos} constituyen el banco principal de desarrollo. Se conservan primero los controles de referencia')
    edit('secciones/04_resultados.tex',r'\subsection{Perfil adicional tras el cierre}',
         r'\subsection{Comprobación adicional R9}')
    edit('secciones/04_resultados.tex',
         r'Fig.~\ref{fig:rango_extensiones}; Tablas~\ref{tab:pasos_evaluacion} y~\ref{tab:reservado_extension}',
         r'Fig.~\ref{fig:rango_extensiones}; Tabla~\ref{tab:pasos_evaluacion}; material suplementario S1')
    p=ROOT/'secciones/05_discusion.tex';s=p.read_text(encoding='utf-8')
    s,n=re.subn(r'R9 delimita la extrapolación del resultado\..*?(?=\n\n)',
                'La comprobación adicional R9 conserva la ventaja energética de Meng V/I+ y muestra una limitación de recuperación global de Combinación+. Se resume en el artículo y se detalla en el material suplementario S1; delimita el alcance de los resultados del banco principal.',s,count=1,flags=re.S)
    assert n==1;p.write_text(s,encoding='utf-8')
    (ROOT/'secciones/06_conclusiones.tex').write_text(r'''\section{Conclusiones}\label{sec:conclusiones}
Se desarrollaron Meng V/I+ y Combinación+ como extensiones propias basadas en tensión y corriente del panel. Se conservaron el panel de \SI{50}{W}, el circuito conmutado, la adquisición y las condiciones iniciales entre comparadores. La réplica publicada y la combinación anterior permanecen como referencias.

Meng V/I+ mejora el aprovechamiento energético del banco principal: alcanza una media de 94,765\%, frente a 93,284\% de la réplica y a 93,679\% y 93,677\% de P\&O e INC seleccionados. Conserva además una ventaja de 0,442 puntos porcentuales frente al mejor de esos clásicos en la comprobación adicional R9.

Combinación+ obtiene la mayor eficiencia media de las nueve configuraciones del banco principal, 95,581\%, con una mejora de 2,667 puntos respecto de la integración base. La comprobación R9 muestra limitaciones de recuperación global, documentadas en el material suplementario S1. Los diez perfiles principales forman parte del desarrollo de esta combinación y se mantiene una ganancia por controlador.

La ablación conserva los efectos favorables y desfavorables de memoria, adaptación, sondeo y retorno. Mantener el sondeo añade 6,781 puntos porcentuales en X3 y resta 0,707 en X5. Las ventajas dependen de las condiciones de funcionamiento y de la interacción temporal del supervisor; no representan una teoría nueva ni superioridad universal. La Tabla~\ref{tab:pasos_evaluacion} mantiene las configuraciones clásicas que todavía ganan en PSC-D.

Las 5002 muestras experimentales conservadas pertenecen al control base en X1 y X3. Las extensiones requieren validación física propia con repeticiones e incertidumbre, además de ampliar ruido, tolerancias, temperatura y comprobaciones adicionales tras el cierre.
''',encoding='utf-8')
    p=ROOT/'Respuesta_observaciones.tex';s=p.read_text(encoding='utf-8')
    s,n=re.subn(r'El respaldo nuevo incluye.*?(?=\n\n)',lambda _:r'El respaldo nuevo incluye Meng V/I+ y Combinación+, con medias de 94,765\% y 95,581\% en el banco principal de diez perfiles, frente a 93,679\% de P\&O y 93,677\% de INC seleccionados. La ablación de Combinación+ reduce X3 de 90,443\% a 83,662\% al retirar el sondeo, mientras en X5 lo eleva de 98,802\% a 99,510\%. R9 se conserva como comprobación adicional: mantiene la ventaja de Meng V/I+ y delimita la recuperación global de Combinación+. El detalle completo se traslada al material suplementario S1.',s,count=1,flags=re.S)
    assert n==1
    s,n=re.subn(r'Meng V/I\+ alcanza una media de.*?(?=\n\n)',lambda _:r'Meng V/I+ y Combinación+ alcanzan medias de 94,765\% y 95,581\% en el banco principal. Superan a ambos clásicos seleccionados con margen mayor que 0,01 puntos porcentuales en diez y nueve perfiles, respectivamente. La tabla conserva las referencias, incluidas las configuraciones clásicas que todavía ganan. Se mantienen la ablación de las reglas nuevas, las trazas, la comprobación numérica de X5 y la comprobación adicional R9, sin reajuste posterior.',s,count=1,flags=re.S)
    assert n==1
    addition=r'''\section*{Presentación de R9 como comprobación adicional}
\textbf{Recomendación.} Conservar R9 y reducir su protagonismo, distinguiendo el banco principal de desarrollo y la comprobación adicional.

\textbf{Respuesta.} Se identifican los diez escenarios originales como banco principal. El artículo conserva un resumen numérico breve de R9 y sus conclusiones diferenciadas: Meng V/I+ mantiene una ventaja; Combinación+ presenta una limitación de recuperación global. El protocolo, la tabla completa, las métricas finales y las huellas de las trazas pasan al material suplementario S1. Las cifras, los controladores y la ablación se conservan. El alcance sigue siendo condicional y no se declara superioridad universal.

'''
    point=r'\section*{Observaciones experimentales pendientes}'
    assert point in s;s=s.replace(point,addition+point,1);p.write_text(s,encoding='utf-8')
    generar_fragmentos()
    print('Banco principal y comprobacion adicional diferenciados; suplemento S1 generado sin cambiar datos ni control.')

if __name__=='__main__':aplicar()
