"""Generate locators, verify scope, and package the Observation 5 revision."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import json,re,hashlib,sys,shutil
from pypdf import PdfReader
H=Path(__file__).resolve().parent;R=H.parents[1];B=R/'.build_campaign'
import sys
sys.path.insert(0,str(R/'reproducibilidad'))
from rutas_documentos import relativo as ruta_relativa_documento
DOCS=['main','Respuestas_observaciones','Suplemento_Campana_175','Suplemento_Incertidumbre','Suplemento_Presupuesto_Conservador']
def label(stem,key):
    t=(B/(stem+'.aux')).read_text(encoding='utf-8')
    m=re.search(r'\\newlabel\{'+re.escape(key)+r'\}\{\{([^{}]+)\}\{([^{}]+)\}',t)
    assert m,(stem,key)
    return m[1],int(m[2])
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def locators():
    sec,pg=label('main','sec:incertidumbre_exp');_,end=label('main','fin:incertidumbre_exp')
    eqs=[label('main',k)[0] for k in ['eq:estadistica_exp','eq:inc_potencia','eq:inc_energia','eq:inc_eficiencia']]
    fn,fp=label('main','fig:campana_eficiencia')
    sn,sp=label('Suplemento_Campana_175','tab:s3_estadistica')
    lines=[r'\begin{itemize}',f'\\item Manuscrito, sección {sec}, páginas {pg}--{end}: ecuaciones ({eqs[0]})--({eqs[-1]}) de estadística y propagación. Figura {fn}, página {fp}: IC95 de cinco repeticiones por grupo.']
    lines.append(f'\\item Suplemento S2, tabla {sn}, página {sp}: 35 grupos con media, SD, IC95 y expansión reportada $k=2$.')
    for key,description in [('tab:s3_presupuesto','presupuesto de la cadena INA226--shunt'),('tab:s3_gmpp','quince máximos de referencia e incertidumbres conservadas'),('tab:s3_contrastes','contrastes estadísticos y sensibilidad a correlación')]:
        n,p=label('Suplemento_Incertidumbre',key)
        lines.append(f'\\item Suplemento S3, tabla {n}, página {p}: {description}.')
    lines.append(r'\item Suplemento S3, secciones 4--7: reconstrucción de columnas, propagación a energía y eficiencia, y límites de la evaluación. Referencias: TI INA226 SBOS547C, JCGM 100:2008 e IEC 60904-1:2020.')
    for key,description in [('sec:s3_clasificacion','clasificación y condición de compatibilidad de cobertura'),('sec:s3_origen','origen documental del coeficiente 0,003'),('sec:s3_convencion','convención revisada de referencia expandida con k=2 y sensibilidad a independencia'),('sec:s3_correlacion','ganancias compartidas, residuos y cotas sin correlación exacta')]:
        n,p=label('Suplemento_Incertidumbre',key)
        lines.append(f'\\item Suplemento S3, sección {n}, página {p}: {description}.')
    for key,description in [('tab:s3_cobertura','interpretaciones compatibles'),('tab:s3_rho_energia','sensibilidad a correlación entre las energías')]:
        n,p=label('Suplemento_Incertidumbre',key)
        lines.append(f'\\item Suplemento S3, tabla {n}, página {p}: {description}.')
    n,p=label('Suplemento_Presupuesto_Conservador','tab:s4_grupos')
    lines.append(f'\\item Suplemento S4, tabla {n}, página {p}: 35 medias con envolventes eléctricas condicionales; secciones 2--3 y 5: límites, propagación y condiciones de aplicación física.')
    n,p=label('Suplemento_Incertidumbre','sec:s3_gum_trazas')
    lines.append(f'\\item Suplemento S3, sección {n}, página {p}: reconstrucción desde el archivo 6, corrección del máximo de offset de bus y exclusión de hipótesis exploratorias.')
    for key,description in [('tab:s3_gum_trazas','ocho trazas con escalas parciales y escenarios de correlación'),('tab:s3_gum_delta','diferencias Combinación+ menos P\\&O con covarianzas y cotas sin acreditar cancelación')]:
        n,p=label('Suplemento_Incertidumbre',key)
        lines.append(f'\\item Suplemento S3, tabla {n}, página {p}: {description}.')
    n,p=label('Suplemento_Incertidumbre','sec:s3_fluke')
    lines.append(f'\\item Suplemento S3, sección {n}, página {p}: contrastación estática con Fluke 87V, rango de corriente y regla de dígitos Hi-Res.')
    for key,description in [('tab:s3_fluke_lecturas','cuatro pares originales y diferencias calculadas'),('tab:s3_fluke_limites','evaluación de la referencia y límites del contraste')]:
        n,p=label('Suplemento_Incertidumbre',key)
        lines.append(f'\\item Suplemento S3, tabla {n}, página {p}: {description}.')
    n,p=label('Suplemento_Incertidumbre','sec:s3_cierre_bloques')
    lines.append(f'\\item Suplemento S3, sección {n}, página {p}: registros adicionales de caracterización térmica y procedimiento por bloques.')
    for key,description in [('tab:s3_termico','cinco condiciones de caracterización térmica'),('tab:s3_bloques','25 referencias enlazadas a las 175 corridas'),('tab:s3_malla_cierre','sensibilidad de la referencia a la malla de cien puntos'),('tab:s3_presupuesto_actual','presupuesto actualizado de las ocho trazas'),('tab:s3_delta_actual','propagación de diferencias con covarianzas y escenarios térmicos'),('tab:s3_pareados','20 contrastes complementarios emparejados por bloque')]:
        n,p=label('Suplemento_Incertidumbre',key)
        lines.append(f'\\item Suplemento S3, tabla {n}, página {p}: {description}.')
    n, p = label('Suplemento_Incertidumbre', 'tab:s3_validacion_fluke')
    lines.append(f'\\item Suplemento S3, tabla {n}, página {p}: contraste funcional, límites aditivos y cocientes $E_n$ de F28.')
    n,p=label('main','par:auditoria_M5')
    lines.append(f'\\item Manuscrito, sección {sec}, página {p}: reejecución consolidada M5/A8.4 y límites de los escenarios conservadores (F28).')
    for key,description in [('sec:s3_auditoria_M5','auditoría consolidada M5/A8.4'),('tab:s3_auditoria_M5','covarianzas y cotas físicas reejecutadas'),('tab:s3_estabilidad_M5','estabilidad de 14 hallazgos bajo cinco escenarios')]:
        n,p=label('Suplemento_Incertidumbre',key)
        lines.append(f'\\item Suplemento S3, sección o tabla {n}, página {p}: {description}. JSON, tablas y reproducción en \\path{{validacion_experimental/observacion_5/}}.')
    lines.append(r'\end{itemize}')
    (H/'localizadores_respuesta_5.tex').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print('\n'.join(lines))

def verify():
    result=json.loads((H/'verificacion.json').read_text(encoding='utf-8'))
    for name,digest in result['source_hashes'].items():
        assert sha(R/'validacion_experimental/campana_175_revision/datos'/name)==digest
        source=Path('C:/Users/dbori/Downloads')/name
        if source.exists():assert sha(source)==digest
    # Existing responses retain their body text. Only their external page locator file changes.
    integrity=json.loads((H/'integridad_revision_integral.json').read_text(encoding='utf-8'))
    new=(R/ruta_relativa_documento('Respuestas_observaciones.tex')).read_text(encoding='utf-8')
    for n in [1,2,3]:
        begin=rf'\section*{{Observación mayor {n}'
        finish=rf'\section*{{Observación mayor {n+1}' if n<3 else r'\end{document}'
        finish_new=finish if n<3 else r'\input{validacion_experimental/observacion_5/respuesta_5}'
        after=new[new.index(begin):new.index(finish_new)].strip()
        assert hashlib.sha256(after.encode()).hexdigest()==integrity['responses_1_2_3_body_sha256'][str(n)],('Existing response changed',n)
    with ZipFile(R/'ENTREGA_ESP32S3_MPPT.zip') as delivery:
        for rel,digest in integrity['protected_files'].items():
            p=R/ruta_relativa_documento(rel)
            if p.exists():assert sha(p)==digest,rel
            else:
                assert rel.startswith('ENTREGA_ESP32S3_MPPT/'),rel
                assert hashlib.sha256(delivery.read(rel)).hexdigest()==digest,rel
    report=[];files=set()
    for stem in DOCS:
        p=B/(stem+'.pdf');reader=PdfReader(p);text='\n'.join(q.extract_text() for q in reader.pages)
        assert 'ESP32-C6' not in text and '??' not in text,stem
        log=(B/(stem+'.log')).read_text(encoding='utf-8',errors='replace')
        assert 'Overfull' not in log and 'undefined' not in log.lower() and 'same identifier' not in log
        shutil.copyfile(p,R/p.name)
        report.append(dict(document=stem,pages=len(reader.pages),sha256=sha(p),compiled=True))
        files.update([R/(ruta_relativa_documento(stem+'.pdf')),R/(ruta_relativa_documento(stem+'.tex'))])
        for line in (B/(stem+'.fls')).read_text(encoding='utf-8',errors='replace').splitlines():
            if not line.startswith('INPUT '):continue
            q=Path(line[6:].strip().strip('"'));q=(R/ruta_relativa_documento(q)).resolve() if not q.is_absolute() else q.resolve()
            if q.is_relative_to(R) and q.is_file() and not q.is_relative_to(B) and q.suffix.lower() in ['.tex','.bib','.pdf','.png','.jpg','.jpeg','.cls','.bst','.sty']:files.add(q)
    figure_files=[R/'simulacion_unificada/figuras/arquitectura_unificada.pdf',*list((R/'simulacion_unificada/mejora_control/figuras').glob('*.pdf')),*list((R/'validacion_experimental/campana_175_revision/figuras').glob('*.pdf'))]
    for p in figure_files:
        txt=PdfReader(p).pages[0].extract_text()
        assert not any(x in txt for x in ['Tiempo','Potencia','Tensión','Corriente','Combinación','seleccionado','máximo remoto']),p
    # Numeric plot code is protected independently of disposable build backups.
    after=(R/'simulacion_unificada/mejora_control/graficar_mejora.m').read_text(encoding='utf-8')
    normalize=lambda t:re.sub(r"'[^'\n]*'","'<STRING>'",t)
    assert hashlib.sha256(normalize(after).encode()).hexdigest()==integrity['graficar_mejora_normalized_sha256']
    code=R/'simulacion_unificada/mejora_control/mppt_combinacion_mejorada_50w.m'
    assert sha(code)=='e8c045d339c498cdd2823339cbce255f5a7789cc9968a516ce493a9a0668215c'
    assert sha(R/ruta_relativa_documento('Suplemento_R9.pdf'))=='e9ef33e73672c125e2b5584ff68562187c32e39ee7dd91e13067fc8e59aaa89d'
    result.update(final_documents=report,original_csvs_unchanged=True,existing_responses_1_2_3_unchanged=True,
                  numerical_control_unchanged=True,simulations_run=0,simulated_plot_changes='Labels translated to English only',all_figure_labels_english=True)
    continuation=H/'aclaracion_metrologica_20261115.json'
    if continuation.exists():
        result['continued_metrological_review']=json.loads(continuation.read_text(encoding='utf-8'))
    adopted=H/'convencion_referencia_k2.json'
    if adopted.exists():
        result['adopted_revised_reference']=json.loads(adopted.read_text(encoding='utf-8'))
        result['observation_5_status']='Convención revisada coherente como componente de referencia; acreditación del presupuesto físico parcial.'
    conservative=H/'presupuesto_conservador.json'
    if conservative.exists():
        result['conditional_electrical_budget']=json.loads(conservative.read_text(encoding='utf-8'))
        result['observation_5_status']='Presupuesto numérico conservador adicional completado; cierre físico pendiente de condiciones de aplicación acreditadas.'
    comparison=H/'contrastacion_fluke_verificacion.json'
    if comparison.exists():
        result['static_Fluke_comparison']=json.loads(comparison.read_text(encoding='utf-8'))
        q=result['static_Fluke_comparison']
        assert sha(H/q['file'])==q['sha256'] and sha(Path(q['source']))==q['sha256']
        result['observation_5_status']='Contrastación estática incorporada; los datos no prueban cobertura uniforme del 0.3%; cierre total parcial.'
    propagation=H/'propagacion_gum_verificacion.json'
    if propagation.exists():
        q=json.loads(propagation.read_text(encoding='utf-8'))
        assert sha(H/q['input_6_name'])==q['input_6_sha256']
        assert sha(Path(q['input_6_source']))==q['input_6_sha256']
        assert q['matched_rows']==8 and max(q['max_six_decimal_residuals'].values())<5.1e-7
        result['trace_GUM_propagation']=q
        result['observation_5_status']='Estadística y propagación de fuentes documentadas subsanadas; presupuesto físico total parcial, sin reutilizar hipótesis exploratorias.'
        result['initial_unresolved_items_historical']=result.pop('unresolved',[])
        result['remaining_scope_limits']=q['residual_sources']
    integral=H/'auditoria_integral_resultados.json'
    if integral.exists():result['independent_integral_audit']=json.loads(integral.read_text(encoding='utf-8'))
    closure=H/'cierre_bloques_verificacion.json'
    if closure.exists():
        q=json.loads(closure.read_text(encoding='utf-8'))
        for source in q['sources'].values():
            assert sha(R/source['copy'])==source['sha256']
            origin=Path(source['source'])
            if origin.exists():assert sha(origin)==source['sha256']
        assert q['trials_linked']==175 and q['n_blocks']==25 and q['thermal_rows']==5
        result['thermal_and_block_procedure_update']=q
        result['observation_5_status']=q['observation_5_status']
        result['remaining_scope_limits_historical']=result.pop('remaining_scope_limits',[])
        result['declared_model_conditions']=q['model_notes']
        result['original_csv_count_preserved']=8
    (H/'verificacion_final.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    for p in H.iterdir():
        if p.is_file():files.add(p)
    h3=R/'validacion_experimental/campana_175_revision'
    files.update((h3/'datos').glob('*.csv'))
    for name in ['fuentes.json','comparar_ablacion_campana.py','generar_figuras_campana.m','datos_figuras.json','localizadores_respuesta_3.tex','compilar_revision.py','actualizar_localizadores.py']:
        files.add(h3/name)
    for p in h3.iterdir():
        if p.is_file() and p.suffix.lower() in ['.py','.m','.json','.csv','.txt','.md','.tex']:files.add(p)
    files.update([R/'simulacion_unificada/mejora_control/graficar_mejora.m',R/'simulacion_unificada/actualizar_arquitectura_s3.py'])
    # Preserve all section files and bibliography used in the manuscript.
    files.update((R/'secciones').glob('*.tex'))
    for name in ['referencias.bib','referencias_vi.bib','elsarticle.cls','elsarticle-num.bst','LEEME.txt','compilar.ps1','Suplemento_R9.pdf','Suplemento_R9.tex','LIMPIEZA_PROYECTO_20261115.txt']:files.add(R/ruta_relativa_documento(name))
    archive=R/'Revision_Observacion_5.zip'
    with ZipFile(archive,'w',ZIP_DEFLATED,compresslevel=7) as z:
        for p in sorted(files):
            assert p.is_relative_to(R) and p.is_file(),p
            z.write(p,p.relative_to(R).as_posix())
    with ZipFile(archive) as z:
        assert z.testzip() is None
        for q in report:assert hashlib.sha256(z.read(q['document']+'.pdf')).hexdigest()==q['sha256']
    print(json.dumps(dict(documents=report,archive=str(archive),files=len(files),archive_bytes=archive.stat().st_size,
                         status=result['observation_5_status']),ensure_ascii=False,indent=2))

if __name__=='__main__':
    if len(sys.argv)>1 and sys.argv[1]=='verify':verify()
    else:locators()
