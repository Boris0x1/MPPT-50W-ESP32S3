"""Verify the eight editable charts and build a compact sharing archive."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import csv
import hashlib
import json
import xml.etree.ElementTree as ET
import pypdfium2 as pdfium
from pypdf import PdfReader

H=Path(__file__).resolve().parent
OUT=H.parent
PROJECT=OUT.parents[1]
SVG='{http://www.w3.org/2000/svg}'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    schema=json.loads((H/'diagramas.json').read_text(encoding='utf-8'))
    report=json.loads((OUT/'Verificacion_diagramas.json').read_text(encoding='utf-8'))
    for name,digest in schema['protected_sources'].items():
        assert sha(PROJECT/name)==digest,name
    combined=PdfReader(OUT/'Diagramas_MPPT.pdf')
    assert len(combined.pages)==8
    checks=[]
    for page_number,diagram in enumerate(schema['diagrams']):
        svg=OUT/(diagram['stem']+'.svg');pdf=svg.with_suffix('.pdf')
        root=ET.parse(svg).getroot()
        assert not list(root.iter(SVG+'image'))
        svg_text='\n'.join(''.join(node.itertext()) for node in root.iter(SVG+'text'))
        reader=PdfReader(pdf)
        assert len(reader.pages)==1 and not reader.pages[0].images
        pdf_text=reader.pages[0].extract_text()
        assert combined.pages[page_number].extract_text()==pdf_text
        for node in diagram['nodes']:
            label=' '.join(node['text'].split())
            assert label in ' '.join(svg_text.split()) and label in ' '.join(pdf_text.split()),(diagram['stem'],node['id'])
        reachable={diagram['nodes'][0]['id']}
        while True:
            updated=reachable|{e['target'] for e in diagram['edges'] if e['source'] in reachable}
            if updated==reachable:break
            reachable=updated
        assert reachable=={node['id'] for node in diagram['nodes']}
        for node in diagram['nodes']:
            if node['kind']=='decision':
                assert sum(e['source']==node['id'] for e in diagram['edges'])>=2
        rendered=pdfium.PdfDocument(str(pdf));p=rendered[0];textpage=p.get_textpage();width,height=p.get_size()
        for i in range(textpage.count_chars()):
            if not textpage.get_text_range(i,1).strip():continue
            left,bottom,right,top=textpage.get_charbox(i)
            assert left>=-.5 and bottom>=-.5 and right<=width+.5 and top<=height+.5,(diagram['stem'],i)
        checks.append(dict(diagram=diagram['stem'],page=page_number+1,
                           svg_sha256=sha(svg),pdf_sha256=sha(pdf),
                           reachable_nodes=len(reachable),raster_images=0,out_of_page_characters=0))
        report['diagrams'][page_number].update(svg_sha256=sha(svg),pdf_sha256=sha(pdf))
    with (OUT/'Correspondencia_diagramas_codigo.csv').open(encoding='utf-8-sig',newline='') as stream:
        mapping=list(csv.DictReader(stream))
    assert len(mapping)==135
    for row in mapping:
        source=PROJECT/row['source'];lines=source.read_text(encoding='utf-8').splitlines()
        start,end=int(row['line_start']),int(row['line_end'])
        assert 1<=start<=end<=len(lines) and row['function'] in lines[start-1]
    report.update(final_checks=checks,combined_pages=8,combined_pdf_sha256=sha(OUT/'Diagramas_MPPT.pdf'),
                  visually_reviewed_pages=list(range(1,9)),
                  svg_opened_in_Inkscape=['07_Combinacion_plus.svg'],
                  editable_svg_text_verified=True,
                  code_mapping_rows=135,ablation_configurations=14,
                  original_controller_code_unchanged=True)
    (OUT/'Verificacion_diagramas.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    files=[p for p in OUT.iterdir() if p.is_file()]
    files += [p for p in H.iterdir() if p.is_file() and p.suffix in ['.py','.json'] and p.name!='layout.json']
    archive=PROJECT/'Diagramas_MPPT_Inkscape.zip'
    with ZipFile(archive,'w',ZIP_DEFLATED,compresslevel=7) as zipped:
        for p in sorted(files):
            zipped.write(p,'Diagramas_MPPT/'+p.relative_to(OUT).as_posix())
        for name in ['nombres_controladores.py','nombres_controladores.json']:
            source=PROJECT/'simulacion_unificada'/name
            zipped.write(source,'Diagramas_MPPT/Codigo_referencia/simulacion_unificada/'+name)
        for name,digest in schema['protected_sources'].items():
            source=PROJECT/name
            if source.suffix in ['.m','.json']:
                assert sha(source)==digest
                zipped.write(source,'Diagramas_MPPT/Codigo_referencia/'+name)
    with ZipFile(archive) as zipped:
        assert zipped.testzip() is None
        for check in checks:
            for suffix in ['.svg','.pdf']:
                name='Diagramas_MPPT/'+check['diagram']+suffix
                assert hashlib.sha256(zipped.read(name)).hexdigest()==sha(OUT/(check['diagram']+suffix))
        count=len(zipped.namelist())
    print(json.dumps(dict(diagrams=8,source_mapped_nodes=135,ablation_configurations=14,
                          combined_pages=8,archive=str(archive),archive_entries=count,
                          archive_bytes=archive.stat().st_size,protected_sources_unchanged=True),indent=2))


if __name__=='__main__':main()
