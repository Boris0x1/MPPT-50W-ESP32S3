"""Update evaluators and prose to the final closure, keeping prior records."""
from pathlib import Path
P=Path(__file__).resolve().parent
for name in ['ejecutar_reservado_final.m','ejecutar_sensibilidad_final.m','verificar_mejora.m',
             'preparar_tablas_mejora.py','verificar_modelos_extensiones.py','actualizar_documentos.py',
             'REPRODUCIR_MEJORAS.md','DESCRIPCION_EXTENSION.md']:
    f=P/name;s=f.read_text(encoding='utf-8')
    s=s.replace('cierre_final.json','cierre_definitivo.json').replace('perfil_reservado_final.json','perfil_reservado_R9.json')
    s=s.replace('R8','R9')
    if name=='actualizar_documentos.py':
        s=s.replace('Al regresar a una referencia ya medida y sin candidato por validar, la aproximación admite 0,100 por llamada;',
                    'Al regresar a una referencia ya medida y sin candidato por validar, la aproximación admite 0,100 por llamada sólo si aumenta el duty; al disminuirlo conserva 0,030;')
        s=s.replace('Tras observar una pérdida en X5 se modifica sólo el retorno de la combinación, sin cambiar su ganancia, y se repiten los diez perfiles.',
                    'Tras observar una pérdida en X5 se ensaya un retorno acelerado. La aceleración en ambas direcciones perjudica X3 y se descarta; la versión final acelera sólo cuando aumenta el duty hacia una referencia ya medida, sin cambiar la ganancia. Se repiten los diez perfiles.')
    elif name=='DESCRIPCION_EXTENSION.md':
        s=s.replace('0.100 por llamada si no existe candidato nuevo por confirmar.',
                    '0.100 por llamada sólo si aumenta duty y no existe candidato nuevo por confirmar; al disminuir duty conserva 0.030.')
        s=s.replace('El antiguo\nH8 planificado no se ejecutó ni se contabiliza como resultado.',
                    'Los planes anteriores H8 y R8 no se ejecutaron ni se contabilizan como resultados.')
        s=s.replace('retorno 0.05 y una prueba de condición adicional de pico',
                    'retorno 0.05, retorno 0.10 en ambas direcciones (que perjudicó X3) y una condición adicional de pico')
    f.write_text(s,encoding='utf-8')
print('Evaluadores y textos preparados para el cierre definitivo y R9.')
