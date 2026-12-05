"""Prepara solo copias nuevas P4/P6. No ejecuta ni genera mediciones.

P4: edición acotada de cuatro bytes ASCII del retardo del generador,
sin desplazar registros. La compilación nativa posterior valida el proyecto.
P6: modelo SPICE analítico, no curva experimental ni reemplazo de CSV4.
"""
from pathlib import Path
from hashlib import sha256
import json,zipfile
H=Path(__file__).resolve().parent
sha=lambda x:sha256(x).hexdigest()

def main():
    p4=H/'P4_escalon_carga_20_30_20/Boost_P4_escalon_carga_20_30_20.pdsprj'
    assert not (p4.parent/'esp32model_ESP1.log').exists(),'No alterar corrida ejecutada'
    before=p4.read_bytes()
    with zipfile.ZipFile(p4) as z:infos=z.infolist();data={i.filename:z.read(i) for i in infos};comment=z.comment
    old=b'{TD=640m}';new=b'{TD=1.2s}'
    assert data['ROOT.DSN'].count(old)==1 and len(old)==len(new)
    data['ROOT.DSN']=data['ROOT.DSN'].replace(old,new)
    with zipfile.ZipFile(p4,'w') as z:
        z.comment=comment
        for i in infos:z.writestr(i,data[i.filename])
    p6=H/'P6_sombreado_parcial_PSC'
    assert not (p6/'esp32model_ESP1.log').exists(),'No alterar corrida ejecutada'
    base=(p6/'ZY50M2C-36.lib').read_bytes()
    (p6/'ZY50M2C_STC_base.lib').write_bytes(base)
    # N aggregates eleven series cells. Normal SPICE diode law is smooth;
    # bypass is a 0.3 V source plus a steep diode and 1 mOhm series resistance.
    model='''* Analytical three-group plant; manuscript section 2.1 / Table 2.
* Fixed asymmetric irradiance [1000,350,100] W/m2; no measured curve fabricated.
* Simulator 27 C; N is adjusted by 298.15/300.15 to represent 25 C cells.
* No temperature transient. Bypass smooth approximation: 0.3 V + diode + 1 mOhm.
.SUBCKT ZY50M2C36 P M
XG1 P N1 GROUP1000
XG2 N1 N2 GROUP350
XG3 N2 M GROUP100
.ENDS ZY50M2C36
'''
    n=1.0068*11*298.15/300.15
    for g in [1000,350,100]:
        model+=f'''\n.SUBCKT GROUP{g} P M
IPH M J DC {2.8521*g/1000:.12g}
DREC J M DPV{g}
RSH J M 6554.1264
RS J P 0.21261
VBYP M B DC 0.3
DBYP B P DB{g}
.MODEL DPV{g} D(IS=9.4809e-12 N={n:.12g} TNOM=27)
.MODEL DB{g} D(IS=1e-3 N=0.01 RS=0.001 TNOM=27)
.ENDS GROUP{g}
'''
    (p6/'ZY50M2C_3G_PSC.lib').write_text(model,encoding='ascii')
    (p6/'ZY50M2C-36.lib').write_text(model,encoding='ascii')
    report=dict(P4=dict(retardo_s=1.2,ancho_pulso_s=.5,carga_ohm=[20,30,20],
                       sha256_proyecto_base=sha(before),sha256_proyecto_modificado=sha(p4.read_bytes()),
                       modificacion='ROOT.DSN: {TD=640m} -> {TD=1.2s}; todos los demás bytes de miembros idénticos'),
                P6=dict(tipo='Modelo físico-analítico SPICE, no medición',G_W_m2=[1000,350,100],Nc=11,
                        Iph_ref_A=2.8521,I0_ref_A=9.4809e-12,n=1.0068,Rs_ohm=.21261,Rsh_ohm=6554.1264,
                        bypass='Aproximación suave de fuente 0.3 V + diodo N=0.01 y Rs=0.001 ohm',
                        sha256_modelo=sha(model.encode('ascii'))))
    (H/'configuracion_planta_carga.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Copias P4 y P6 preparadas; requieren ejecución real en Proteus.')
if __name__=='__main__':main()
