function [D,step,holdFlag,diag]=mppt_combinado_v7(V,I,t,cfg,algorithm)
%#codegen
% MPPT at 2 ms. V and I are the only measurements. t is a local clock.
% Diagnostic phases: 0 wait, 1 scan, 2 recover, 3 hold, 4 refine.
% cfg(9)=0 is reserved for an ablation without global search.
% cfg(10) is the scout interval in seconds. Zero disables only scouts.
% diag(5) gives the exploration type: 1 full, 2 short scout, 3 deep scout.
persistent priorLocalDP pausedLast resumeDirection
persistent phase entered d vRef beforeEventV beforeEventP pendingAudit lastAudit
persistent lastScout kind shortNext lowerVoltageNext localRiseCount
persistent previousV previousP vFilt pFast iFast pSlow iSlow eventCount
persistent localStarted direction ringV ringP ringD ringNext ringCount
persistent incumbentV incumbentP incumbentD firstEdge secondEdge leg edgeCount
persistent bestScore bestV bestD measuredD targetD testPeak approach confirmCount confirmPower

% cfg(11): 0 PO, 1 INC, 2 Meng literal, 3 original scout, 4 integrated.
% cfg(12): two-step gate; cfg(13): adaptive V/I step.
% cfg(14): integration step cap (literal Meng always uses 0.05).
% mode 5: pilot with a 0.00035 floor; mode 6 retains the paper floor 0.002.
% Both are normalized by nameplate resistance cfg(15); pauses last one tick.
if cfg(11)<3
    [D,step,holdFlag,diag]=localArticle(V,I,t,cfg);
    return
end
lower=cfg(6);
upper=floor(1024*cfg(7))/1024;
if isempty(phase)
    priorLocalDP=0;pausedLast=false;resumeDirection=-1;phase=0;entered=t;d=cfg(5);vRef=0;beforeEventV=0;beforeEventP=0;
    pendingAudit=false;lastAudit=0;
    lastScout=0;kind=0;localRiseCount=0;shortNext=true;lowerVoltageNext=true;
    previousV=V;previousP=V*I;vFilt=V;
    pFast=V*I;iFast=I;pSlow=pFast;iSlow=I;eventCount=0;
    localStarted=false;direction=-1;
    ringV=zeros(32,1);ringP=zeros(32,1);ringD=zeros(32,1);
    ringNext=1;ringCount=0;
    incumbentV=0;incumbentP=0;incumbentD=d;
    firstEdge=0;secondEdge=0;leg=1;edgeCount=0;
    bestScore=0;bestV=0;bestD=d;measuredD=d;targetD=d;
    testPeak=false;approach=false;confirmCount=0;confirmPower=0;
end
P=V*I;
D=d;step=0;holdFlag=double(phase==3);
lowRegion=vRef>0 && vRef<=8.5;
eligibleRegion=vRef>0 && (vRef<15 || d>=.58);
diag=[min(phase,4) double(phase==1) vRef 0 kind double(eligibleRegion)];
if phase==5,diag(1)=2;end
if algorithm<0 || ~isfinite(P) || V<.10 || I<.001,return;end

oldD=d;
oldVFilt=vFilt;
vFilt=vFilt+.30*(V-vFilt);
pFast=pFast+.20*(P-pFast);
iFast=iFast+.20*(I-iFast);
trigger=0;
if phase==0 && t>=cfg(8)
    phase=4;entered=t;
end

if phase~=3,localRiseCount=0;end

if phase==4
    % Local hill climb during acquisition and after confirmed disturbance.
    % A 64 ms window screens drift before committing to a voltage reference.
    ringV(ringNext)=V;ringP(ringNext)=P;ringD(ringNext)=d;
    ringNext=mod(ringNext,32)+1;
    ringCount=min(32,ringCount+1);
    deltaP=P-previousP;
    newLocal=~localStarted;
    if ~localStarted
        direction=-1;
        localStarted=true;
        priorLocalDP=0;pausedLast=false;resumeDirection=-1;
    elseif deltaP~=0
        if (P>previousP)==(V>previousV),direction=-1;else,direction=1;end
        % Literal Algorithm 2: all four branches require prior deltaP>0.
        if cfg(11)==4 && cfg(12)>0 && priorLocalDP<=0,direction=0;end
    else
        direction=0;
    end
    % Integration guard: the literal two-step pause lasts at most one tick.
    % A fresh physical perturbation is then required; a flat quantized sample
    % alone is not evidence that a maximum has been found.
    if cfg(11)>=5 && cfg(11)<7 && ~newLocal && cfg(12)>0
        if pausedLast
            if direction==0,direction=resumeDirection;end
            pausedLast=false;
        elseif priorLocalDP<=0
            if direction~=0,resumeDirection=direction;end
            direction=0;pausedLast=true;
        end
    end
    if direction~=0,resumeDirection=direction;end
    localStep=cfg(3);
    if cfg(11)==4 && cfg(13)>0
        localStep=clamp((V/max(I,.001))*cfg(3),.002,cfg(14));
    elseif cfg(11)>=5 && cfg(13)>0
        minimum=.00035;if cfg(11)==6,minimum=.002;end
        localStep=clamp((V/max(I,.001))/cfg(15)*cfg(3),minimum,cfg(14));
    end
    if cfg(11)>=7
        % Relative slope shrinks the V/I step near a measured stationary point.
        % The power memory attenuates one update at a positive-to-negative
        % crossing. A later disturbance can restore a larger local step.
        relativeSlope=1;
        if ~newLocal && abs(V-previousV)>.02
            relativeSlope=abs(deltaP/max(P,.5)*V/(V-previousV));
        end
        memoryScale=1;
        if ~newLocal && cfg(12)>0 && deltaP<=0 && priorLocalDP>0
            memoryScale=.5;
        end
        localStep=cfg(3)*memoryScale;
        if cfg(13)>0
            localStep=clamp(memoryScale*cfg(3)*V/max(I,.001)*clamp(relativeSlope,.05,1),.0008,cfg(14));
        end
    end
    priorLocalDP=deltaP;
    d=clamp(d+direction*localStep,lower,upper);
    if ringCount==32 && t-entered>=.12
        [quiet,centerV,centerP,centerD]=quietWindow(ringV,ringP,ringD,ringNext);
        if cfg(11)==11
            quiet=localPlateau(ringV,ringP);
        end
        if quiet
            gainRecovered=beforeEventP>0 && centerP>1.10*beforeEventP;
            pendingAudit=beforeEventV>0 && ~gainRecovered && ...
                abs(centerV-beforeEventV)>max(1.0,.18*beforeEventV);
            if gainRecovered,lastScout=t;end
            beforeEventV=0;beforeEventP=0;
            vRef=centerV;d=centerD;pSlow=centerP;iSlow=centerP/centerV;
            pFast=P;iFast=I;eventCount=0;
            phase=3;entered=t;kind=0;
        end
    end
elseif phase==3
    % Voltage servo and a fast/slow detector. Gradual drift updates its anchors.
    % A queued event is relevant only near the quiet point that armed it.
    if t-entered>.250,pendingAudit=false;end
    e=vFilt-vRef;
    % Retain the achieved constrained point when the old target is beyond
    % the PWM limit and the acquired voltage/current have settled.
    saturationStable=oldD>=upper-.002 && e>max(.18,.02*vRef) && ...
        abs(vFilt-oldVFilt)<.02 && abs(iFast-iSlow)<max(.015,.03*iSlow);
    if cfg(11)==11 && saturationStable
        vRef=vFilt;e=0;pendingAudit=false;
    end
    d=voltageStep(d,e,vRef,.0016,.0035,lower,upper);
    relativeP=abs(pFast-pSlow)/max(.5,.105*pSlow);
    relativeI=abs(iFast-iSlow)/max(.045,.13*iSlow);
    deviation=max(abs(e)/.80,min(relativeP,relativeI));
    if deviation>=1 && t-entered>=.050
        eventCount=eventCount+1;
    elseif deviation<.65
        eventCount=0;
    else
        eventCount=max(0,eventCount-1);
    end
    if eventCount<2
        pSlow=pSlow+.035*(P-pSlow);
        iSlow=iSlow+.035*(I-iSlow);
    end
    if eventCount>=4
        beforeEventV=vRef;beforeEventP=pSlow;
        eventCount=0;entered=t;
        ringCount=0;ringNext=1;localStarted=false;
        % Opposing V/I movement is consistent with restoring this reference.
        % This test does not identify the physical cause of the disturbance.
        if abs(e)>.65 && abs(iFast-iSlow)>.020 && e*(iFast-iSlow)<0
            phase=5;
        else
            phase=4;
        end
        % A large joint power/current loss invalidates the old local lobe.
        % Start a measured audit immediately, anchored to the current power.
        suddenLoss=P<.55*pSlow && I<.65*iSlow && vRef>=8.5;
        if cfg(9)>0 && cfg(10)>0 && suddenLoss
            phase=1;kind=1;lastAudit=t;lastScout=t;trigger=1;
            pendingAudit=false;beforeEventV=0;beforeEventP=0;
            incumbentV=V;incumbentP=P;incumbentD=oldD;
            firstEdge=upper;secondEdge=lower;leg=1;edgeCount=0;
            bestScore=P;bestV=V;bestD=oldD;
        end
    elseif cfg(9)>0 && t-entered>=.050 && deviation<.65
        voltageReady=abs(e)<max(.18,.02*vRef);
        % The voltage target may be unreachable at the upper PWM limit.
        % Stable measured P/I permit probing toward lower duty from that limit.
        clampedReady=oldD>=upper-.002 && e>0 && ...
            abs(iFast-iSlow)<max(.015,.03*iSlow);
        % A small sustained positive local change can expose a changed
        % remote lobe even when the local power remains near its old peak.
        localRise=eligibleRegion && pFast>1.012*pSlow && iFast>1.005*iSlow && ...
            pFast<1.08*pSlow && iFast<1.08*iSlow;
        if localRise,localRiseCount=min(localRiseCount+1,6);else,localRiseCount=0;end
        earlyDue=cfg(10)>0 && (voltageReady || clampedReady) && ...
            localRiseCount>=6 && t-lastAudit>=.20;
        fullDue=earlyDue || (voltageReady && ...
            (t-lastAudit>=4.0 || (pendingAudit && t-lastAudit>=1.20)));
        scoutDue=cfg(10)>0 && eligibleRegion && ~pendingAudit && t-lastScout>=cfg(10) && ...
            (voltageReady || clampedReady) && abs(pFast-pSlow)<max(.12,.03*pSlow) && ...
            (~lowRegion || oldD-lower>=.06);
        if fullDue || scoutDue
            phase=1;entered=t;lastScout=t;trigger=1;
            pendingAudit=false;
            incumbentV=vRef;incumbentP=pSlow;incumbentD=oldD;
            leg=1;edgeCount=0;bestScore=0;bestV=0;bestD=d;
            if fullDue
                kind=1;lastAudit=t;
                if cfg(11)==11 && lowRegion
                    % The retained lowest-voltage lobe is screened upward.
                    kind=2;firstEdge=lower;
                elseif d-lower<=upper-d
                    firstEdge=lower;secondEdge=upper;
                else
                    firstEdge=upper;secondEdge=lower;
                end
            elseif lowRegion
                kind=3;
                if shortNext,kind=2;end
                shortNext=~shortNext;
                if cfg(11)==11,kind=2;end
                firstEdge=lower;
            else
                kind=3;
                if (lowerVoltageNext && upper-d>=.06) || d-lower<.06
                    firstEdge=upper;
                else
                    firstEdge=lower;
                end
                lowerVoltageNext=~lowerVoltageNext;
                if cfg(11)==11 && firstEdge==lower,kind=2;end
            end
        end
    end
elseif phase==5
    % Brief, bounded recovery around the last reference with voltage lead.
    e=vFilt-vRef;
    lead=e+3*(vFilt-oldVFilt);
    d=voltageStep(d,lead,vRef,.0030,.0060,lower,upper);
    if (t-entered>=.018 && abs(e)<.30) || t-entered>=.082
        phase=4;entered=t;
    end
elseif phase==1
    % A full audit covers both ends. A scout visits just one voltage side.
    separated=abs(V-incumbentV)>=max(.45,.12*incumbentV);
    nearby=abs(V-previousV)<=max(.30,.065*V);
    score=min(P,previousP);
    if t-entered>=.010 && separated && nearby && score>bestScore
        bestScore=score;bestV=.5*(V+previousV);bestD=.5*(d+measuredD);
    end
    edge=firstEdge;
    if leg==2,edge=secondEdge;end
    d=d+clamp(edge-d,-.018,.018);
    if abs(d-edge)<1e-9,edgeCount=edgeCount+1;else,edgeCount=0;end
    % A shallow scout samples beyond the local lobe, then returns if no
    % advantage is visible. Its paired deep scout covers the rest of that side.
    shallowDecline=V-incumbentV>=.50 && score<.80*incumbentP;
    shallowExtent=V-incumbentV>=max(2.4,.35*incumbentV);
    shallowDone=kind==2 && V>previousV && t-entered>=.012 && ...
        (shallowDecline || shallowExtent) && ...
        bestScore<=incumbentP+margin(incumbentP);
    % A monotone static I-V curve bounds all higher-voltage powers by
    % VocUpper * I. Two recent samples and a 10% current margin screen
    % the moving measurement. This is a development rule for this panel.
    anchorV=incumbentV;anchorP=incumbentP;
    if bestScore>anchorP,anchorV=bestV;anchorP=bestScore;end
    higherVoltage=V>anchorV+.65 && V>previousV;
    remoteBound=24.816*(1.10*max(I,previousP/max(previousV,.1))+.010);
    boundedReturn=cfg(11)==11 && higherVoltage && nearby && ...
        remoteBound<anchorP-margin(anchorP);
    if edgeCount>=7 || shallowDone || boundedReturn
        if kind==1 && leg==1
            leg=2;edgeCount=0;
        else
            phase=2;entered=t;
            testPeak=bestScore>incumbentP+margin(incumbentP);
            if testPeak
                vRef=bestV;targetD=bestD;
            else
                vRef=incumbentV;targetD=incumbentD;
            end
            approach=true;confirmCount=0;confirmPower=0;
        end
    end
elseif phase==2
    % Revisit the measured candidate. A settled confirmation prevents
    % accepting a transient as an improved equilibrium point.
    if approach
        if cfg(11)==11 && ~testPeak
            % Restore the previously measured duty directly after rejection.
            d=targetD;approach=false;
        else
            d=d+clamp(targetD-d,-.018,.018);
            approach=abs(d-targetD)>.001;
        end
    else
        e=vFilt-vRef;
        if cfg(11)==11 && ~testPeak && oldD>=upper-.002 && e>0 && ...
                abs(vFilt-oldVFilt)<.02 && abs(P-incumbentP)<=margin(incumbentP)
            vRef=vFilt;e=0;
        end
        lead=e+3*(vFilt-oldVFilt);
        d=voltageStep(d,lead,vRef,.0025,.0060,lower,upper);
        if abs(e)<max(.18,.018*vRef) && abs(vFilt-oldVFilt)<.07
            confirmCount=confirmCount+1;confirmPower=confirmPower+P;
        else
            confirmCount=0;confirmPower=0;
        end
    end
    confirmed=confirmCount>=8;
    expired=t-entered>=.260;
    if confirmed || expired
        if testPeak && (~confirmed || confirmPower/max(1,confirmCount)<=incumbentP+margin(incumbentP))
            vRef=incumbentV;targetD=incumbentD;
            testPeak=false;approach=true;entered=t;
            confirmCount=0;confirmPower=0;
        elseif confirmed && ~testPeak && abs(confirmPower/confirmCount-incumbentP)<=margin(incumbentP)
            phase=3;entered=t;kind=0;pSlow=confirmPower/confirmCount;iSlow=I;
            pFast=P;iFast=I;eventCount=0;
        else
            phase=4;entered=t;
            ringCount=0;ringNext=1;localStarted=false;beforeEventV=0;beforeEventP=0;
        end
    end
end

measuredD=oldD;previousV=V;previousP=P;
D=clamp(d,lower,upper);d=D;step=D-oldD;
holdFlag=double(phase==3);
reportedPhase=phase;
if phase==5,reportedPhase=2;end
diag=[reportedPhase double(phase==1) vRef trigger kind double(eligibleRegion)];
end

function quiet=localPlateau(v,p)
% A settled power neighbourhood can be retained despite local duty dither.
% All 32 samples are measured during the same 64 ms local-search window.
meanP=sum(p)/32;
quiet=max(p)-min(p)<=max(.15,.035*meanP) && max(v)-min(v)<=2.2;
end

function [quiet,V,P,D]=quietWindow(v,p,d,next)
sumOldV=0;sumOldP=0;sumV=0;sumP=0;sumD=0;
for k=0:15
    earlier=mod(next-1+k,32)+1;
    later=mod(next+15+k,32)+1;
    sumOldV=sumOldV+v(earlier);sumOldP=sumOldP+p(earlier);
    sumV=sumV+v(later);sumP=sumP+p(later);sumD=sumD+d(later);
end
V=sumV/16;P=sumP/16;D=sumD/16;
quiet=abs(P-sumOldP/16)<=max(.09,.011*P) && ...
    abs(V-sumOldV/16)<=max(.07,.011*V) && ...
    max(d)-min(d)<=.016 && max(v)-min(v)<=.80;
end

function next=voltageStep(d,error,reference,gain,slew,lo,hi)
if abs(error)>max(.035,.0025*reference)
    next=clamp(d+clamp(gain*error,-slew,slew),lo,hi);
else
    next=d;
end
end

function required=margin(P)
required=max(.08,.012*P);
end

function bounded=clamp(x,lo,hi)
bounded=min(hi,max(lo,x));
end

function [D,step,holdFlag,diag]=localArticle(V,I,t,cfg)
% Direct transcription of Algorithm 2 (p.5332), with section 3.3 step.
% Startup seed and singularity guard are implementation conventions.
persistent d v1 p1 p2 started
if isempty(d),d=cfg(5);v1=V;p1=V*I;p2=p1;started=false;end
P=V*I; dp=P-p1; dpPrevious=p1-p2; dv=V-v1;
old=d; direction=0; h=cfg(3);
lo=cfg(6);hi=floor(1024*cfg(7))/1024;
if t>=cfg(8) && isfinite(P) && V>=.10 && I>=.001
    if ~started
        direction=-1; started=true;
    elseif cfg(11)==1
        if abs(dv)>1e-4
            slope=I+V*(I-p1/max(v1,.1))/dv;
            if slope>.002,direction=-1;elseif slope<-.002,direction=1;end
        else
            di=I-p1/max(v1,.1);
            if di>1e-5,direction=-1;elseif di<-1e-5,direction=1;end
        end
    elseif dp~=0
        if (dp>0)==(dv>0),direction=-1;else,direction=1;end
        if cfg(11)==2 && cfg(12)>0 && dpPrevious<=0,direction=0;end
    end
    if cfg(11)==2 && cfg(13)>0,h=clamp(V/max(I,.001)*cfg(3),.002,.05);end
    d=clamp(d+direction*h,lo,hi);
end
p2=p1;p1=P;v1=V;
D=d;step=d-old;holdFlag=double(started && direction==0);
diag=[4 0 0 0 0 0];
end
