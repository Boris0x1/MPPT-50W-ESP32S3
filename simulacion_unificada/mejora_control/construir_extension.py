"""Derive an explicitly named extension, preserving the published replica."""
from pathlib import Path
import json, hashlib

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
source = ROOT / 'mppt_unificado_50w.m'
plan = json.loads((HERE / 'protocolo_diseno.json').read_text(encoding='utf-8'))
assert hashlib.sha256(source.read_bytes()).hexdigest() == plan['control_base_sha256']
s = source.read_text(encoding='utf-8-sig').replace('\r', '')
s = s.replace('=mppt_unificado_50w(', '=mppt_extendido_50w(', 1)
s = s.replace('persistent priorLocalDP pausedLast resumeDirection',
              'persistent priorLocalDP pausedLast resumeDirection failedScoutCount', 1)
s = s.replace('if cfg(11)<3', '''if cfg(11)==7
    [D,step,holdFlag,diag]=fastLocal(V,I,t,cfg);
    return
end
if cfg(11)<3''', 1)
s = s.replace('priorLocalDP=0;pausedLast=false;resumeDirection=-1;phase=0;',
              'priorLocalDP=0;pausedLast=false;resumeDirection=-1;failedScoutCount=0;phase=0;', 1)
start = s.index('    deltaP=P-previousP;\n')
end = s.index('    priorLocalDP=deltaP;', start)
old = s[start:end]
s = s[:start] + '''    deltaP=P-previousP;
    newLocal=~localStarted;
    if cfg(11)>=8
        if newLocal
            localStarted=true;priorLocalDP=0;pausedLast=false;resumeDirection=-1;
        end
        [direction,localStep,pausedLast,resumeDirection]=fastRule( ...
            V,I,previousV,previousP,priorLocalDP,pausedLast,resumeDirection,newLocal,cfg);
    else
''' + old + '    end\n' + s[end:]
s = s.replace('    if ringCount==32 && t-entered>=.12',
              '    minimumRefine=.12;if cfg(11)>=8,minimumRefine=.08;end\n    if ringCount==32 && t-entered>=minimumRefine', 1)
s = s.replace('    d=voltageStep(d,e,vRef,.0016,.0035,lower,upper);', '''    if cfg(11)>=8
        d=voltageStep(d,e,vRef,.0030,.0060,lower,upper);
    else
        d=voltageStep(d,e,vRef,.0016,.0035,lower,upper);
    end''', 1)
s = s.replace('    if eventCount>=4\n        beforeEventV=vRef;',
              '    if eventCount>=4\n        if cfg(11)>=8,failedScoutCount=0;end\n        beforeEventV=vRef;', 1)
s = s.replace('        fullDue=voltageReady && ...\n            (t-lastAudit>=4.0', '''        auditInterval=4.0;effectiveScout=cfg(10);
        if cfg(11)>=8
            auditInterval=6.0;
            effectiveScout=cfg(10)*min(3,1+floor(failedScoutCount/2));
        end
        fullDue=voltageReady && ...
            (t-lastAudit>=auditInterval''', 1)
s = s.replace('t-lastScout>=cfg(10) && ...', 't-lastScout>=effectiveScout && ...', 1)
s = s.replace('    d=d+clamp(edge-d,-.018,.018);',
              '    scanSlew=.018;if cfg(11)>=8,scanSlew=.030;end\n    d=d+clamp(edge-d,-scanSlew,scanSlew);', 1)
s = s.replace('        d=d+clamp(targetD-d,-.018,.018);',
              '        returnSlew=.018;if cfg(11)>=8,returnSlew=.030;end\n        d=d+clamp(targetD-d,-returnSlew,returnSlew);', 1)
s = s.replace('        d=voltageStep(d,lead,vRef,.0025,.0060,lower,upper);', '''        if cfg(11)>=8
            d=voltageStep(d,lead,vRef,.0040,.0100,lower,upper);
        else
            d=voltageStep(d,lead,vRef,.0025,.0060,lower,upper);
        end''', 1)
s = s.replace('    if confirmed || expired\n        if testPeak', '''    if confirmed || expired
        if cfg(11)>=8 && kind>=2
            if testPeak && confirmed && confirmPower/max(1,confirmCount)>incumbentP+margin(incumbentP)
                failedScoutCount=0;
            elseif ~testPeak && confirmed
                failedScoutCount=min(6,failedScoutCount+1);
            end
        end
        if testPeak''', 1)
s += r'''

function [D,step,holdFlag,diag]=fastLocal(V,I,t,cfg)
% Own extension of the two-increment/V-I rule; not the Meng replica.
persistent d previousV previousP previousDP paused resume started
if isempty(d)
    d=cfg(5);previousV=V;previousP=V*I;previousDP=0;
    paused=false;resume=-1;started=false;
end
old=d;P=V*I;direction=0;
if t>=cfg(8) && isfinite(P) && V>=.10 && I>=.001
    [direction,h,paused,resume]=fastRule(V,I,previousV,previousP,previousDP,paused,resume,~started,cfg);
    started=true;
    d=clamp(d+direction*h,cfg(6),floor(1024*cfg(7))/1024);
end
previousDP=P-previousP;previousP=P;previousV=V;
D=d;step=d-old;holdFlag=double(started && direction==0);diag=[4 0 0 0 0 0];
end

function [direction,h,paused,resume]=fastRule(V,I,oldV,oldP,priorDP,paused,resume,newLocal,cfg)
% V/I normalization, measured normalized slope and a bounded trust factor.
% All decisions use current/past V and I plus fixed nameplate constants.
persistent trust lastDirection
if isempty(trust) || newLocal,trust=1;lastDirection=-1;end
P=V*I;dp=P-oldP;dv=V-oldV;
if newLocal
    direction=-1;relativeSlope=1;paused=false;resume=-1;
else
    if abs(dv)>.0025
        slope=dp/dv;
        direction=-sign(slope);
        relativeSlope=min(1.5,abs(slope)/max(I,.05));
    else
        direction=resume;relativeSlope=.025;
    end
    if direction==0,direction=resume;end
    if abs(dp)>max(.5,.12*P),trust=max(trust,.5);end
    if direction~=lastDirection
        trust=max(.03,.55*trust);
    else
        trust=min(1,1.12*trust);
    end
end
resistanceScale=sqrt(clamp((V/max(I,.001))/cfg(15),.25,4));
h=clamp(cfg(3)*resistanceScale*max(.015,relativeSlope)*trust,.00015,.040);
if cfg(13)<=0,h=.004;end
if ~newLocal && cfg(12)>0 && relativeSlope<.50
    if paused
        paused=false;
    elseif dp*priorDP<=0
        resume=direction;direction=0;paused=true;
    end
else
    paused=false;
end
if direction~=0,resume=direction;lastDirection=direction;end
end
'''
(HERE / 'mppt_extendido_50w.m').write_text(s, encoding='utf-8')
print('Own extension written. Original controller untouched.')
