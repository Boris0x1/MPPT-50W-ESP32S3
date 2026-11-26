"""Locations of documents; scientific data paths remain relative to the repository root."""
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
DOCUMENTOS={'main.pdf': 'docs/manuscrito/main.pdf', 'main.tex': 'docs/fuentes_latex/main.tex', 'Respuestas_observaciones.pdf': 'docs/respuestas/Respuestas_observaciones.pdf', 'Respuestas_observaciones.tex': 'docs/fuentes_latex/Respuestas_observaciones.tex', 'Suplemento_R9.pdf': 'docs/suplementos/Suplemento_R9.pdf', 'Suplemento_R9.tex': 'docs/fuentes_latex/Suplemento_R9.tex', 'Suplemento_Campana_175.pdf': 'docs/suplementos/Suplemento_Campana_175.pdf', 'Suplemento_Campana_175.tex': 'docs/fuentes_latex/Suplemento_Campana_175.tex', 'Suplemento_Incertidumbre.pdf': 'docs/suplementos/Suplemento_Incertidumbre.pdf', 'Suplemento_Incertidumbre.tex': 'docs/fuentes_latex/Suplemento_Incertidumbre.tex', 'Suplemento_Presupuesto_Conservador.pdf': 'docs/suplementos/Suplemento_Presupuesto_Conservador.pdf', 'Suplemento_Presupuesto_Conservador.tex': 'docs/fuentes_latex/Suplemento_Presupuesto_Conservador.tex', 'Informe_Verificacion_Campana_175.pdf': 'docs/verificacion/Informe_Verificacion_Campana_175.pdf', 'Informe_Verificacion_Campana_175.tex': 'docs/fuentes_latex/Informe_Verificacion_Campana_175.tex', 'referencias.bib': 'docs/fuentes_latex/referencias.bib', 'referencias_vi.bib': 'docs/fuentes_latex/referencias_vi.bib', 'elsarticle.cls': 'docs/fuentes_latex/elsarticle.cls', 'elsarticle-num.bst': 'docs/fuentes_latex/elsarticle-num.bst', 'LEEME.txt': 'docs/LEEME.txt', 'compilar.ps1': 'reproducibilidad/compilar.ps1'}
def relativo(nombre):
    return DOCUMENTOS.get(str(nombre).replace('\\','/'),nombre)
def fuente(stem):
    return ROOT/DOCUMENTOS[stem+'.tex']
def pdf(stem):
    return ROOT/DOCUMENTOS[stem+'.pdf']
