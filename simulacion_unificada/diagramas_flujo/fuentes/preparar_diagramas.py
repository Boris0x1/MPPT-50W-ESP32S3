"""Prepare eight flowcharts from the existing MPPT controller sources.

Only diagram assets are written. Controller code and research data are read-only.
Labels remain editable SVG text. DOT nodes carry source-function identifiers.
"""
from pathlib import Path
import csv
import hashlib
import json
import re

H = Path(__file__).resolve().parent
OUT = H.parent
PROJECT = OUT.parents[1]
BASE = PROJECT / 'simulacion_unificada/mppt_unificado_50w.m'
PLUS = PROJECT / 'simulacion_unificada/mejora_control/mppt_combinacion_mejorada_50w.m'
EXT = PROJECT / 'simulacion_unificada/mejora_control/mppt_extendido_50w.m'
JOBS = PROJECT / 'simulacion_unificada/mejora_control/ejecutar_mejora.m'
RET = PROJECT / 'simulacion_unificada/mejora_control/ejecutar_retorno.m'
BASE_JOBS = PROJECT / 'simulacion_unificada/ejecutar_lote.m'
SELECT = PROJECT / 'simulacion_unificada/mejora_control/seleccion_congelada.json'


class Flow:
    def __init__(self, stem, title, subtitle, source, functions):
        self.stem, self.title, self.subtitle = stem, title, subtitle
        self.source, self.functions = source, functions
        self.nodes, self.edges, self.ranks, self.notes = [], [], [], []

    def node(self, key, text, kind='process', function='localArticle', source=None):
        self.nodes.append(dict(id=key, text=text, kind=kind, function=function,
                               source=str(source.relative_to(PROJECT)).replace('\\','/') if source else None))
        return key

    def edge(self, a, b, text='', back=False):
        self.edges.append(dict(source=a, target=b, text=text, back=back))

    def rank(self, *nodes):
        self.ranks.append(nodes)

    def note(self, title, *lines):
        self.notes.append(dict(title=title, lines=list(lines)))

    def dot(self):
        q = json.dumps
        lines = ['digraph controller {',
                 'graph [rankdir=TB, bgcolor="transparent", pad="0.15", nodesep="0.38", ranksep="0.38", splines=polyline, outputorder=edgesfirst, charset="UTF-8"];',
                 'node [shape=box, style="rounded,filled", color="#334A56", fillcolor="#F2F7F8", fontcolor="#152D38", fontname="Arial", fontsize=17, penwidth=1.25, margin="0.18,0.12"];',
                 'edge [color="#526B77", fontcolor="#344F5A", fontname="Arial", fontsize=14, penwidth=1.2, arrowsize=0.75];']
        styles = {
            'terminal': 'shape=oval,fillcolor="#DDEEF0",style=filled',
            'decision': 'shape=diamond,fillcolor="#FFF5DE",style=filled,margin="0.12,0.05",fontsize=16',
            'call': 'shape=box,peripheries=2,fillcolor="#E7EFF8",style=filled',
            'state': 'shape=box,fillcolor="#EAF3F3",style="rounded,filled"',
            'connector': 'shape=circle,width=0.42,height=0.42,fixedsize=true,fillcolor="#FFFFFF",style=filled',
        }
        for n in self.nodes:
            extra = styles.get(n['kind'], '')
            lines.append(f'{n["id"]} [label={q(n["text"],ensure_ascii=False)}, id={q(n["id"])}, tooltip={q(n["function"])}' + (','+extra if extra else '') + '];')
        for e in self.edges:
            options = []
            if e['text']:
                options.append('label='+q(e['text'],ensure_ascii=False))
            if e['back']:
                options.append('constraint=false')
            lines.append(f'{e["source"]} -> {e["target"]}'+(' ['+','.join(options)+']' if options else '')+';')
        for rank in self.ranks:
            lines.append('{rank=same; '+';'.join(rank)+';}')
        lines.append('}')
        return '\n'.join(lines)+'\n'


def local_shell(stem, title, subtitle):
    f = Flow(stem, title, subtitle, BASE, ['localArticle'])
    f.node('start', 'Start / reset with first V, I', 'terminal')
    f.node('init', 'Initialize once\nD=0.4; started=false\nVprev=V; Pprev=Pprev2=V I')
    f.node('read', 'Read V, I, t\nP=V I; ΔP=P−Pprev; ΔV=V−Vprev')
    f.node('valid', 't ≥ 0.020 s\nand valid sample?', 'decision')
    f.node('keep', 'Keep D')
    f.node('first', 'First perturbation?', 'decision')
    f.node('seed', 's=−1\nstarted=true')
    f.node('apply', 'D ← clamp(D+s h, 0, 716/1024)')
    f.node('history', 'Update histories\nPprev2 ← Pprev; Pprev ← P; Vprev ← V')
    f.node('out', 'Return D; next call after 2 ms', 'terminal')
    for a,b in [('start','init'),('init','read'),('read','valid')]: f.edge(a,b)
    f.edge('valid','keep','No'); f.edge('valid','first','Yes')
    f.edge('first','seed','Yes'); f.edge('keep','history',back=True)
    f.edge('apply','history'); f.edge('history','out'); f.edge('out','read','Next update',True)
    f.note('INPUTS AND LIMITS', 'V [V], I [A], local t [s]; P=V I [W].',
           'Valid means finite P, V ≥ 0.10 V and I ≥ 0.001 A.',
           'D is dimensionless; 0 ≤ D ≤ 716/1024. Histories also update when a perturbation is inhibited.')
    return f


def po():
    f = local_shell('01_PO', 'Perturb and Observe', 'Selected reference controller · fixed step h = 0.004')
    f.node('dp', 'ΔP ≠ 0?', 'decision')
    f.node('sign', '(ΔP > 0) = (ΔV > 0)?', 'decision')
    f.node('down', 's=−1\nDecrease duty')
    f.node('up', 's=+1\nIncrease duty')
    f.node('zero', 's=0\nHold duty')
    f.edge('first','dp','No'); f.edge('dp','zero','No'); f.edge('dp','sign','Yes')
    f.edge('sign','down','Yes'); f.edge('sign','up','No')
    for a in ['seed','down','up','zero']: f.edge(a,'apply')
    f.rank('down','up')
    f.note('DISCRETE RULE', 'The Boolean sign test preserves the implemented ΔV=0 branch.',
           'Diagram 5 uses the same P&O direction rule with its own fixed local step, h=0.002.')
    return f


def inc():
    f = local_shell('02_INC', 'Incremental Conductance', 'Selected reference controller · fixed step h = 0.004')
    f.node('oldi', 'Iprev=Pprev / max(Vprev, 0.1)\nΔI=I−Iprev')
    f.node('dv', '|ΔV| > 0.0001 V?', 'decision')
    f.node('conductance', 'g=I+V ΔI/ΔV\nε=0.002 A')
    f.node('current', 'g=ΔI\nε=0.00001 A')
    f.node('compare', 'Compare g with ±ε', 'decision')
    f.node('down', 's=−1\nDecrease duty')
    f.node('up', 's=+1\nIncrease duty')
    f.node('zero', 's=0\nHold duty')
    f.edge('first','oldi','No'); f.edge('oldi','dv')
    f.edge('dv','conductance','Yes'); f.edge('dv','current','No')
    f.edge('conductance','compare'); f.edge('current','compare')
    f.edge('compare','down','g > ε'); f.edge('compare','zero','Otherwise'); f.edge('compare','up','g < −ε')
    for a in ['seed','down','up','zero']: f.edge(a,'apply')
    f.rank('conductance','current'); f.rank('down','zero','up')
    f.note('BOOST CONVENTION', 'Positive incremental-conductance residual decreases D.',
           'The ΔV test is evaluated before division. Startup uses the common negative seed.')
    return f


def meng():
    f = local_shell('03_Meng_original', 'Meng fixed-step / Meng V/I', 'Literal two-increment gate · original V/I step rule')
    f.node('dp', 'ΔP ≠ 0?', 'decision')
    f.node('prior', 'ΔPprev=Pprev−Pprev2 ≤ 0?', 'decision')
    f.node('sign', '(ΔP > 0) = (ΔV > 0)?', 'decision')
    f.node('down', 's=−1'); f.node('up','s=+1'); f.node('zero','s=0')
    f.node('adaptive', 'V/I step selected?', 'decision')
    f.node('fixed', 'h=0.002')
    f.node('vi', 'h=clamp(0.002 V/max(I,0.001),\n0.002, 0.05)')
    f.edge('first','dp','No'); f.edge('dp','zero','No'); f.edge('dp','prior','Yes')
    f.edge('prior','zero','Yes'); f.edge('prior','sign','No')
    f.edge('sign','down','Yes'); f.edge('sign','up','No')
    for a in ['seed','down','up','zero']: f.edge(a,'adaptive')
    f.edge('adaptive','vi','Yes'); f.edge('adaptive','fixed','No')
    f.edge('vi','apply'); f.edge('fixed','apply'); f.rank('fixed','vi'); f.rank('down','up')
    f.note('ORIGINAL GATE', 'For finite histories, the ordinary branches require a strictly positive previous ΔP.',
           'The first perturbation uses the common seed. The V/I rule has no normalized-slope or contraction factor.')
    return f


def meng_plus():
    f = Flow('04_Meng_VI_plus', 'Meng V/I+', 'Improved local kernel · κ = 0.032 · same rule called by Combination+ with κ = 0.024', EXT, ['fastLocal','fastRule'])
    n = f.node
    n('start','Start / reset','terminal','fastLocal')
    n('init','Initialize D=0.4 and measurement histories\nstarted=false; paused=false; resume=−1','process','fastLocal')
    n('read','Read V, I, t; P=V I\nΔP=P−Pprev; ΔV=V−Vprev','process','fastLocal')
    n('valid','t ≥ 0.020 s\nand valid sample?','decision','fastLocal')
    n('keep','Keep D','process','fastLocal')
    n('new','New local step?','decision','fastRule')
    n('seed','s=−1; ρ=1\nz=1; lastDir=−1\npaused=false; resume=−1','process','fastRule')
    n('dv','|ΔV| > 0.0025 V?','decision','fastRule')
    n('slope','s=−sign(ΔP/ΔV)\nρ=min(1.5, |ΔP/ΔV|/max(I,0.05))','process','fastRule')
    n('flat','s=resume; ρ=0.025','process','fastRule')
    n('fallback','If s=0, use resume\nIf |ΔP|>max(0.5,0.12 P), z←max(z,0.5)','process','fastRule')
    n('changed','s ≠ lastDir?','decision','fastRule')
    n('contract','z←max(0.03,0.55 z)','process','fastRule')
    n('expand','z←min(1,1.12 z)','process','fastRule')
    n('step','r=√clamp((V/max(I,0.001))/Rn, 0.25, 4)\nh=clamp(κ r max(0.015,ρ) z, 0.00015, 0.040)\nIf adaptation disabled, h=0.004','process','fastRule')
    n('memory','Not new, memory enabled\nand ρ < 0.50?','decision','fastRule')
    n('paused','Previous call paused?','decision','fastRule')
    n('product','ΔP ΔPprev ≤ 0?','decision','fastRule')
    n('pause','resume←s; s←0\npaused←true','process','fastRule')
    n('resume','paused←false','process','fastRule')
    n('remember','If s≠0, resume←s and lastDir←s','process','fastRule')
    n('apply','D←clamp(D+s h,0,716/1024)\nstarted←true','process','fastLocal')
    n('hist','Update ΔPprev, Pprev and Vprev','process','fastLocal')
    n('out','Return D; next call after 2 ms','terminal','fastLocal')
    for a,b in [('start','init'),('init','read'),('read','valid')]:f.edge(a,b)
    f.edge('valid','keep','No');f.edge('keep','hist',back=True);f.edge('valid','new','Yes')
    f.edge('new','seed','Yes');f.edge('new','dv','No');f.edge('dv','slope','Yes');f.edge('dv','flat','No')
    f.edge('slope','fallback');f.edge('flat','fallback');f.edge('fallback','changed')
    f.edge('changed','contract','Yes');f.edge('changed','expand','No')
    for a in ['seed','contract','expand']:f.edge(a,'step')
    f.edge('step','memory');f.edge('memory','paused','Yes');f.edge('memory','resume','No')
    f.edge('paused','resume','Yes');f.edge('paused','product','No')
    f.edge('product','pause','Yes');f.edge('product','resume','No')
    f.edge('pause','remember');f.edge('resume','remember');f.edge('remember','apply');f.edge('apply','hist');f.edge('hist','out');f.edge('out','read','Next update',True)
    f.rank('contract','expand');f.rank('pause','resume')
    f.note('MEASUREMENTS AND MEMORY', 'V [V], I [A], local clock t [s]; finite P, V ≥ 0.10 and I ≥ 0.001.',
           'Rn=18.25/2.74 Ω. A new local segment resets z and lastDir.',
           'A pause lasts at most one valid local update; the next eligible call clears paused.')
    return f


def supervisor():
    f=Flow('05_Sondeo_previo','Prior probing supervisor','State transitions · P&O local step h = 0.002 · programmed probing and full audits',BASE,['mppt_unificado_50w','quietWindow','voltageStep','margin'])
    n=f.node
    n('reset','Start / reset\nD=0.4; state=S0; initialize histories and timers','terminal','mppt_unificado_50w')
    n('s0','S0 · WAIT\nKeep initial duty until t ≥ 0.020 s','state','mppt_unificado_50w')
    n('s4','S4 · LOCAL REFINEMENT\nP&O local update; fill 32-sample window\nTest quietWindow after 120 ms','state','quietWindow')
    n('s3','S3 · VOLTAGE HOLD\nVoltage servo; fast/slow change detector\nEvaluate audit and probing eligibility','state','voltageStep')
    n('s5','S5 · LOCAL RECOVERY\nVoltage-lead servo around retained Vref','state','voltageStep')
    n('s1','S1 · EXPLORATION\nScore separated, settled candidates\nFull audit: two ends; probe: one side','state','mppt_unificado_50w')
    n('s2','S2 · RETURN AND CONFIRM\nApproach selected target; then voltage servo\nConfirm 8 settled samples or wait up to 260 ms','state','mppt_unificado_50w')
    f.edge('reset','s0');f.edge('s0','s4','t ≥ 20 ms')
    f.edge('s4','s3','32 samples and quiet\nSet Vref, Dcenter and slow anchors')
    f.edge('s3','s5','4 confirmed change samples\nOpposing V/I movement')
    f.edge('s3','s4','4 confirmed change samples\nOther movement',True)
    f.edge('s5','s4','After 18 ms and |e|<0.30 V\nor after 82 ms',True)
    f.edge('s3','s1','Enabled, stable and\nfullDue or scoutDue')
    f.edge('s1','s1','First audit end reached\nSwitch to second end',True)
    f.edge('s1','s2','Final end / shallow probe complete\nSelect candidate or previous reference')
    f.edge('s2','s2','Candidate fails confirmation / margin\nRestore previous reference and restart',True)
    f.edge('s2','s3','Previous reference confirmed\nand power within margin',True)
    f.edge('s2','s4','Other completed return cases',True)
    f.note('CALL SEMANTICS', 'Every 2 ms, a valid V/I sample updates filters, the stored state and D.',
           'Invalid sample or disabled algorithm returns current outputs without advancing histories or state.',
           'Otherwise remain in the current state. S0 can enter and execute S4 in the same call.',
           'Internal S5 is logged as diagnostic phase 2; S2 is the return / confirmation state.')
    f.note('GUARDS AND PERIODS', 'Hold servo: gain 0.0016; |ΔD|≤0.0035. Scan / approach: |ΔD|≤0.018.',
           'Nominal probe period 1 s; full audit 4 s. Eligibility and stability gates remain active.',
           'Recovery requires |e|>0.65 V, |Ifast−Islow|>0.020 A and e(Ifast−Islow)<0.',
           'Candidate margin max(0.08 W,0.012 Pinc). The function-level mapping identifies the complete predicates.')
    return f


def base_integration():
    f=Flow('06_Combinacion_base','Base Combination','Shared supervisor (Diagram 5) · bounded memory and normalized V/I local step',BASE,['mppt_unificado_50w','quietWindow'])
    n=f.node
    n('start','MPPT call / initialize once','terminal','mppt_unificado_50w')
    n('valid','Valid sample and\nalgorithm enabled?','decision','mppt_unificado_50w')
    n('keep','Return current outputs\nPreserve histories and state','terminal','mppt_unificado_50w')
    n('filter','Update filters\nAdvance S0 to S4 when t ≥ 20 ms','process','mppt_unificado_50w')
    n('local','State S4?','decision','mppt_unificado_50w')
    n('shared','Execute the current shared state\nS0, S1, S2, S3 or S5\nSupervisor transitions in Diagram 5','call','mppt_unificado_50w')
    n('window','Append V, P, D to 32-sample window','process','mppt_unificado_50w')
    n('first','First local decision?','decision','mppt_unificado_50w')
    n('seed','s=−1; localStarted=true\nprior ΔP=0; paused=false\nresume=−1','process','mppt_unificado_50w')
    n('direction','P&O Boolean sign rule\nIf ΔP=0, set s=0','process','mppt_unificado_50w')
    n('memory','Memory enabled?','decision','mppt_unificado_50w')
    n('paused','Previous decision paused?','decision','mppt_unificado_50w')
    n('resume','Clear pause\nIf s=0, use saved nonzero direction','process','mppt_unificado_50w')
    n('prior','Previous local ΔP ≤ 0?','decision','mppt_unificado_50w')
    n('pause','Save nonzero direction\ns=0; paused=true','process','mppt_unificado_50w')
    n('step','If adaptation enabled:\nh=clamp(0.002 (V/max(I,0.001))/Rn,0.002,0.006)\nOtherwise h=0.002','process','mppt_unificado_50w')
    n('apply','Update prior ΔP and saved direction\nD←clamp(D+s h,0,716/1024)','process','mppt_unificado_50w')
    n('quiet','32 samples, ≥120 ms\nand quietWindow?','decision','quietWindow')
    n('hold','Set Vref; D←Dcenter\nUpdate anchors; enter S3','process','mppt_unificado_50w')
    n('history','Update histories and diagnostic outputs','process','mppt_unificado_50w')
    n('out','Return D; next call after 2 ms','terminal','mppt_unificado_50w')
    for a,b in [('start','valid'),('filter','local'),('window','first'),('direction','memory'),('resume','step'),('pause','step'),('step','apply'),('apply','quiet'),('hold','history'),('history','out')]:f.edge(a,b)
    f.edge('valid','keep','No');f.edge('valid','filter','Yes')
    f.edge('local','shared','No');f.edge('local','window','Yes');f.edge('shared','history',back=True)
    f.edge('first','seed','Yes');f.edge('seed','step');f.edge('first','direction','No')
    f.edge('memory','step','No');f.edge('memory','paused','Yes');f.edge('paused','resume','Yes');f.edge('paused','prior','No');f.edge('prior','pause','Yes');f.edge('prior','step','No')
    f.edge('quiet','hold','Yes');f.edge('quiet','history','No');f.edge('out','valid','Next update',True)
    f.note('BASE FAMILY', 'Rn=18.25/2.74 Ω. The integrated memory pause is bounded to one valid local call.',
           'Prior probing is mode 6 with memory and adaptation both disabled.',
           'The state transitions, 1 s probes and 4 s audits are shared with Diagram 5.')
    return f


def combination_plus():
    f=Flow('07_Combinacion_plus','Combination+ · previous and final return','Kernel in Diagram 4 with κ = 0.024 · adaptive probing wait · directional return',PLUS,['mppt_combinacion_mejorada_50w','fastRule','voltageStep'])
    n=f.node
    n('start','MPPT call / initialize once','terminal','mppt_combinacion_mejorada_50w')
    n('valid','Valid sample and\nalgorithm enabled?','decision','mppt_combinacion_mejorada_50w')
    n('keep','Return current outputs\nPreserve histories and state','terminal','mppt_combinacion_mejorada_50w')
    n('filter','Update filters; S0→S4 at t ≥20 ms','process','mppt_combinacion_mejorada_50w')
    n('local','State S4?','decision','mppt_combinacion_mejorada_50w')
    n('kernel','Call improved kernel (Diagram 4)\nκ=0.024; update ring and D\nIf quiet after ≥80 ms: D←Dcenter; enter S3','call','fastRule')
    n('return','State S2?','decision','mppt_combinacion_mejorada_50w')
    n('shared','Execute S0 / S1 / S3 / S5\nDiagram 5 supervisor; apply parameters below\nHold, event recovery, probes and audits','call','mppt_combinacion_mejorada_50w')
    n('approach','Approaching target duty?','decision','mppt_combinacion_mejorada_50w')
    n('fast','Final policy enabled,\nreturning to old measured reference,\nand targetD > D?','decision','mppt_combinacion_mejorada_50w')
    n('accelerated','Return limit = 0.100 per call','process','mppt_combinacion_mejorada_50w')
    n('ordinary','Return limit = 0.030 per call','process','mppt_combinacion_mejorada_50w')
    n('move','D←D+clamp(targetD−D,−limit,+limit)\nKeep approach until |D−targetD|≤0.001','process','mppt_combinacion_mejorada_50w')
    n('servo','Voltage-lead servo\ngain 0.004; |ΔD|≤0.010\nUpdate settled-sample confirmation','process','voltageStep')
    n('done','8 settled samples\nor elapsed time ≥260 ms?','decision','mppt_combinacion_mejorada_50w')
    n('failed','New candidate AND\n(unconfirmed OR\nimprovement ≤ margin)?','decision','mppt_combinacion_mejorada_50w')
    n('restore','Restore incumbent reference / target\nReset approach, timer and confirmation','process','mppt_combinacion_mejorada_50w')
    n('old','Previous reference confirmed\nand power within margin?','decision','mppt_combinacion_mejorada_50w')
    n('hold','Enter S3; update anchors','process','mppt_combinacion_mejorada_50w')
    n('refine','Enter S4; restart local window','process','mppt_combinacion_mejorada_50w')
    n('hist','Clamp D; update histories / diagnostics','process','mppt_combinacion_mejorada_50w')
    n('out','Return D; next call after 2 ms','terminal','mppt_combinacion_mejorada_50w')
    for a,b in [('start','valid'),('filter','local'),('kernel','hist'),('shared','hist'),('accelerated','move'),('ordinary','move'),('move','done'),('servo','done'),('restore','hist'),('hold','hist'),('refine','hist'),('hist','out')]:f.edge(a,b)
    f.edge('valid','keep','No');f.edge('valid','filter','Yes');f.edge('local','kernel','Yes');f.edge('local','return','No');f.edge('return','shared','No');f.edge('return','approach','Yes')
    f.edge('approach','fast','Yes');f.edge('approach','servo','No');f.edge('fast','accelerated','Yes');f.edge('fast','ordinary','No')
    f.edge('done','hist','No',True);f.edge('done','failed','Yes');f.edge('failed','restore','Yes');f.edge('failed','old','No');f.edge('old','hold','Yes');f.edge('old','refine','No')
    f.edge('out','valid','Next update',True)
    f.note('SUPERVISOR PARAMETERS', 'Hold servo: gain 0.003, |ΔD|≤0.006. Scan and new-candidate approach: |ΔD|≤0.030.',
           'Full audit nominal period 6 s. Probe wait = Ts min(3,1+floor(f/2)), Ts=1 s.',
           'A confirmed change resets f. For probes, confirmed improvement resets f; confirmed return without improvement increments f (cap 6).')
    f.note('RETURN POLICY', 'Final: cfg(1)=0. Previous / ablated accelerated return: cfg(1)=1.',
           'The 0.100 limit applies only to increasing duty towards a previously measured reference.',
           'The previous policy uses 0.030. Both policies retain the same candidate margin and confirmation tests.')
    return f


def ablations():
    f=Flow('08_Ablaciones','Ablation configuration','Fixed configuration before execution · one declared mechanism removed per individual ablation',JOBS,['ejecutar_mejora','ejecutar_retorno'])
    n=f.node
    n('start','Choose controller family and evaluated variant','terminal','ejecutar_mejora')
    n('family','Controller family','decision','ejecutar_mejora')
    n('base','Base Combination / previous supervisor\nMode 6; h0=0.002; step cap=0.006','process','ejecutar_lote',BASE_JOBS)
    n('meng','Meng V/I+\nMode 7; κ=0.032','process','ejecutar_mejora')
    n('plus','Combination+\nMode 8; κ=0.024','process','ejecutar_retorno',RET)
    n('flags','Set M, A, S and F as applicable\nUse the configuration table below','process','ejecutar_retorno',RET)
    n('freeze','Freeze configuration and reset all persistent states','process','ejecutar_retorno',RET)
    n('run','Run the corresponding controller diagram\nwith common inputs, limits and sampling period','call','ejecutar_retorno',RET)
    n('out','Log controller outputs and state','terminal','ejecutar_retorno',RET)
    f.edge('start','family');f.edge('family','base','Base');f.edge('family','meng','Meng+');f.edge('family','plus','Combination+')
    for a in ['base','meng','plus']:f.edge(a,'flags')
    for a,b in [('flags','freeze'),('freeze','run'),('run','out')]:f.edge(a,b)
    f.rank('base','meng','plus')
    f.note('FLAG DEFINITIONS', 'M: memory, cfg(12). A: adaptive step, cfg(13). S: programmed probing, cfg(10)>0.',
           'F: accelerated return enabled, cfg(1)=0. Setting cfg(1)=1 disables only that extension.',
           'Without programmed probing, cfg(9) stays enabled; event recovery and full audits remain active.')
    return f


def function_ranges(path):
    lines=path.read_text(encoding='utf-8').splitlines()
    starts=[]
    for i,line in enumerate(lines):
        if line.startswith('function '):
            match=re.search(r'=\s*(\w+)\(',line) or re.search(r'^function\s+(\w+)\s*(?:\(|$)',line)
            if match:starts.append((match[1],i+1))
    return {name:(start,starts[i+1][1]-1 if i+1<len(starts) else len(lines))
            for i,(name,start) in enumerate(starts)}


def main():
    OUT.mkdir(exist_ok=True)
    expected=json.loads(SELECT.read_text(encoding='utf-8'))['seleccion']
    assert expected['Meng_ext']==.032 and expected['Combinacion_ext']==.024
    code=PLUS.read_text(encoding='utf-8')
    for witness in ['if cfg(13)<=0,h=.004;end',
                    'if cfg(1)==0 && ~testPeak && targetD>d,returnSlew=.100;end',
                    'effectiveScout=cfg(10)*min(3,1+floor(failedScoutCount/2));',
                    'confirmed=confirmCount>=8;',
                    'if direction~=0,resume=direction;lastDirection=direction;end']:
        assert witness in code,witness
    snapshots={str(p.relative_to(PROJECT)).replace('\\','/'):hashlib.sha256(p.read_bytes()).hexdigest()
               for p in [BASE,PLUS,EXT,JOBS,RET,BASE_JOBS,SELECT,PROJECT/'main.pdf',PROJECT/'Respuestas_observaciones.pdf']}
    protection=H/'fuentes_protegidas.json'
    if protection.exists():
        assert json.loads(protection.read_text(encoding='utf-8'))==snapshots
    else:
        protection.write_text(json.dumps(snapshots,indent=2),encoding='utf-8')
    def fast_rule_core(path):
        value=path.read_text(encoding='utf-8').split('function [direction,h,paused,resume]=fastRule',1)[1]
        return '\n'.join(line.split('%',1)[0].strip() for line in value.splitlines() if line.split('%',1)[0].strip())
    assert fast_rule_core(EXT)==fast_rule_core(PLUS)
    flows=[po(),inc(),meng(),meng_plus(),supervisor(),base_integration(),combination_plus(),ablations()]
    import sys
    sys.path.insert(0,str(PROJECT / "simulacion_unificada"))
    from nombres_controladores import display
    for flow in flows:
        flow.title=display(flow.title)
        flow.subtitle=display(flow.subtitle)
        for node in flow.nodes: node["text"]=display(node["text"])
        for edge in flow.edges: edge["text"]=display(edge["text"])
        for note in flow.notes:
            note["title"]=display(note["title"])
            note["lines"]=[display(line) for line in note["lines"]]
    mapping=[]
    schema=[]
    for f in flows:
        ids=[n['id'] for n in f.nodes]
        assert len(set(ids))==len(ids)
        for e in f.edges:assert e['source'] in ids and e['target'] in ids
        for n in f.nodes:
            source=PROJECT/n['source'] if n['source'] else f.source
            ranges=function_ranges(source)
            begin,end=ranges[n['function']]
            mapping.append(dict(diagram=f.stem,node_id=n['id'],visible_label=n['text'],
                                source=str(source.relative_to(PROJECT)).replace('\\','/'),
                                function=n['function'],line_start=begin,line_end=end))
        (H/(f.stem+'.dot')).write_text(f.dot(),encoding='utf-8')
        schema.append(dict(stem=f.stem,title=f.title,subtitle=f.subtitle,
                           source=str(f.source.relative_to(PROJECT)).replace('\\','/'),
                           functions=f.functions,nodes=f.nodes,edges=f.edges,notes=f.notes))
    with (OUT/'Correspondencia_diagramas_codigo.csv').open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(mapping[0]));writer.writeheader();writer.writerows(mapping)
    flags=[]
    for family,variant,m,a,s,fast in [
        ('Base','Complete',1,1,1,''),('Base','Without memory',0,1,1,''),
        ('Base','Without adaptation',1,0,1,''),('Base','Memory and adaptation disabled / previous supervisor',0,0,1,''),
        ('Base','Without probing',1,1,0,''),('Meng+','Complete',1,1,'',''),
        ('Meng+','Without memory',0,1,'',''),('Meng+','Without adaptation',1,0,'',''),
        ('Combination+','Complete final',1,1,1,1),('Combination+','Without memory',0,1,1,1),
        ('Combination+','Without adaptation',1,0,1,1),('Combination+','Memory and adaptation disabled',0,0,1,1),
        ('Combination+','Without probing',1,1,0,1),('Combination+','Without accelerated return / previous',1,1,1,0)]:
        flags.append(dict(family=display(family),variant=display(variant),M=m,A=a,S=s,F=fast,
                          fixed_step_without_adaptation=.002 if family=='Base' else .004))
    with (OUT/'Configuraciones_ablacion.csv').open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(flags[0]));writer.writeheader();writer.writerows(flags)
    (H/'diagramas.json').write_text(json.dumps(dict(diagrams=schema,ablations=flags,protected_sources=snapshots),ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(f'Prepared {len(flows)} diagrams, {len(mapping)} source-mapped nodes and {len(flags)} configurations.')


if __name__=='__main__':main()
