"""Portado mecánico del C congelado; compatible con CPython y MicroPython.

Academic License: for teaching, academic research and degree coursework only.
Not for government, commercial or other organizational use. MATLAB Coder 24.2.
Las funciones mantienen ramas y orden aritmético del C original. Regenerar con
generar_nucleo_desde_c.py; validar con cotejar_micropython_vs_c.py antes de usar.
"""
from math import sqrt, floor, isnan, isinf
try:
    from micropython import native as _native
except ImportError:
    def _native(function):
        return function
_NAN = float('nan')
_INF = float('inf')

def b_mod(x):
    return x % 32.0

class _Memory:
    def __init__(self):
        self.d = 0.0
        self.d_not_empty = False
        self.v1 = 0.0
        self.p1 = 0.0
        self.started = False
        self.b_d = 0.0
        self.b_d_not_empty = False
        self.previousV = 0.0
        self.previousP = 0.0
        self.previousDP = 0.0
        self.paused = False
        self.resume = 0.0
        self.b_started = False
        self.trust = 0.0
        self.trust_not_empty = False
        self.lastDirection = 0.0
        self.priorLocalDP = 0.0
        self.pausedLast = False
        self.resumeDirection = 0.0
        self.failedScoutCount = 0.0
        self.phase = 0.0
        self.phase_not_empty = False
        self.entered = 0.0
        self.c_d = 0.0
        self.vRef = 0.0
        self.beforeEventV = 0.0
        self.pendingAudit = False
        self.lastAudit = 0.0
        self.lastScout = 0.0
        self.kind = 0.0
        self.shortNext = False
        self.lowerVoltageNext = False
        self.b_previousV = 0.0
        self.b_previousP = 0.0
        self.vFilt = 0.0
        self.pFast = 0.0
        self.iFast = 0.0
        self.pSlow = 0.0
        self.iSlow = 0.0
        self.eventCount = 0.0
        self.localStarted = False
        self.ringV = [0.0] * 32
        self.ringP = [0.0] * 32
        self.ringD = [0.0] * 32
        self.ringNext = 0.0
        self.ringCount = 0.0
        self.incumbentV = 0.0
        self.incumbentP = 0.0
        self.incumbentD = 0.0
        self.firstEdge = 0.0
        self.secondEdge = 0.0
        self.leg = 0.0
        self.edgeCount = 0.0
        self.bestScore = 0.0
        self.bestV = 0.0
        self.bestD = 0.0
        self.measuredD = 0.0
        self.targetD = 0.0
        self.testPeak = False
        self.approach = False
        self.confirmCount = 0.0
        self.confirmPower = 0.0
        self.b_trust = 0.0
        self.b_trust_not_empty = False
        self.b_lastDirection = 0.0

def localArticle_init(SD):
    SD.d_not_empty = False
    SD.started = False
    return None

@_native
def quietWindow(v, p, d, next, V, P, D):
    earlier = 0.0
    later = 0.0
    sumD = 0.0
    sumOldP = 0.0
    sumOldV = 0.0
    sumP = 0.0
    sumV = 0.0
    k = 0
    quiet = 0
    sumOldV = 0.0
    sumOldP = 0.0
    sumV = 0.0
    sumP = 0.0
    sumD = 0.0
    first = int(next)
    for k in range(16):
        earlier = (first - 1 + k) & 31
        later = (first + 15 + k) & 31
        sumOldV += v[earlier]
        sumOldP += p[earlier]
        sumV += v[later]
        sumP += p[later]
        sumD += d[later]
    V = (sumV / 16.0)
    P = (sumP / 16.0)
    D = (sumD / 16.0)
    sumV = (0.011 * P)
    if ((sumV <= 0.09) or isnan(sumV)):
        sumV = 0.09
    if (abs((P - (sumOldP / 16.0))) <= sumV):
        sumV = (0.011 * V)
        if ((sumV <= 0.07) or isnan(sumV)):
            sumV = 0.07
        if (((abs((V - (sumOldV / 16.0))) <= sumV) and ((max(d) - min(d)) <= 0.016)) and ((max(v) - min(v)) <= 0.8)):
            quiet = True
        else:
            quiet = False
    else:
        quiet = False
    return (quiet, V, P, D,)

def fastLocal_init(SD):
    SD.b_d_not_empty = False
    SD.previousDP = 0.0
    SD.paused = False
    SD.resume = (-1.0)
    SD.b_started = False
    return None

def fastRule_init(SD):
    SD.trust_not_empty = False
    return None

def fastRule(SD, V, b_I, oldV, oldP, priorDP, paused, resume, newLocal, cfg, h):
    P = 0.0
    d = 0.0
    direction = 0.0
    dp = 0.0
    dv = 0.0
    relativeSlope = 0.0
    if ((not SD.b_trust_not_empty) or newLocal):
        SD.b_trust = 1.0
        SD.b_trust_not_empty = True
        SD.b_lastDirection = (-1.0)
    P = (V * b_I)
    dp = (P - oldP)
    dv = (V - oldV)
    if newLocal:
        direction = (-1.0)
        relativeSlope = 1.0
        paused = False
        resume = (-1.0)
    else:
        if (abs(dv) > 0.0025):
            dv = (dp / dv)
            if isnan(dv):
                direction = _NAN
            else:
                if (dv < 0.0):
                    direction = 1.0
                else:
                    direction = (-float((dv > 0.0)))
            if (b_I >= 0.05):
                d = b_I
            else:
                d = 0.05
            dv = (abs(dv) / d)
            if ((dv >= 1.5) or isnan(dv)):
                relativeSlope = 1.5
            else:
                relativeSlope = dv
        else:
            direction = resume
            relativeSlope = 0.025
        if (direction == 0.0):
            direction = resume
        dv = (0.12 * P)
        if ((dv <= 0.5) or isnan(dv)):
            dv = 0.5
        if ((abs(dp) > dv) and (not (SD.b_trust >= 0.5))):
            SD.b_trust = 0.5
        if (direction != SD.b_lastDirection):
            dv = (0.55 * SD.b_trust)
            if ((dv <= 0.03) or isnan(dv)):
                SD.b_trust = 0.03
            else:
                SD.b_trust = dv
        else:
            dv = (1.12 * SD.b_trust)
            if ((dv >= 1.0) or isnan(dv)):
                SD.b_trust = 1.0
            else:
                SD.b_trust = dv
    if (b_I >= 0.001):
        d = b_I
    else:
        d = 0.001
    dv = ((V / d) / cfg[14])
    if ((dv <= 0.25) or isnan(dv)):
        dv = 0.25
    if (dv >= 4.0):
        dv = 4.0
    if (relativeSlope <= 0.015):
        d = 0.015
    else:
        d = relativeSlope
    dv = (((cfg[2] * sqrt(dv)) * d) * SD.b_trust)
    if ((dv <= 0.00015) or isnan(dv)):
        dv = 0.00015
    if (dv >= 0.04):
        h = 0.04
    else:
        h = dv
    if (cfg[12] <= 0.0):
        h = 0.004
    if (((not newLocal) and (cfg[11] > 0.0)) and (relativeSlope < 0.5)):
        if paused:
            paused = False
        else:
            if ((dp * priorDP) <= 0.0):
                resume = direction
                direction = 0.0
                paused = True
    else:
        paused = False
    if (direction != 0.0):
        resume = direction
        SD.b_lastDirection = direction
    return (direction, paused, resume, h,)

def b_fastRule_init(SD):
    SD.b_trust_not_empty = False
    return None

def c_mppt_combinacion_mejorada_50w(SD):
    SD.phase_not_empty = False
    SD.priorLocalDP = 0.0
    SD.pausedLast = False
    SD.resumeDirection = (-1.0)
    SD.failedScoutCount = 0.0
    SD.phase = 0.0
    SD.vRef = 0.0
    SD.beforeEventV = 0.0
    SD.pendingAudit = False
    SD.lastAudit = 0.0
    SD.lastScout = 0.0
    SD.kind = 0.0
    SD.shortNext = True
    SD.lowerVoltageNext = True
    SD.eventCount = 0.0
    SD.localStarted = False
    SD.ringV = [0.0] * 32
    SD.ringP = [0.0] * 32
    SD.ringD = [0.0] * 32
    SD.ringNext = 1.0
    SD.ringCount = 0.0
    SD.incumbentV = 0.0
    SD.incumbentP = 0.0
    SD.firstEdge = 0.0
    SD.secondEdge = 0.0
    SD.leg = 1.0
    SD.edgeCount = 0.0
    SD.bestScore = 0.0
    SD.bestV = 0.0
    SD.testPeak = False
    SD.approach = False
    SD.confirmCount = 0.0
    SD.confirmPower = 0.0
    return None

def mppt_combinacion_mejorada_50w(SD, V, b_I, t, step, holdFlag, diag):
    dv = [0.0, 0.0, 0.024, 0.0, 0.4, 0.0, 0.7, 0.02, 10.0, 1.0, 8.0, 1.0, 1.0, 0.04, 6.6605839416058386]
    D = 0.0
    P = 0.0
    localStep = 0.0
    oldD = 0.0
    oldVFilt = 0.0
    trigger = 0
    clampedReady = 0
    confirmed = 0
    eligibleRegion = 0
    fullDue = 0
    guard1 = 0
    guard2 = 0
    guard3 = 0
    guard4 = 0
    lowRegion = 0
    if (not SD.phase_not_empty):
        SD.phase_not_empty = True
        SD.entered = t
        SD.c_d = 0.4
        SD.b_previousV = V
        SD.b_previousP = (V * b_I)
        SD.vFilt = V
        SD.pFast = SD.b_previousP
        SD.iFast = b_I
        SD.pSlow = SD.pFast
        SD.iSlow = b_I
        SD.incumbentD = 0.4
        SD.bestD = 0.4
        SD.measuredD = 0.4
        SD.targetD = 0.4
    P = (V * b_I)
    D = SD.c_d
    step = 0.0
    holdFlag = (SD.phase == 3.0)
    if ((SD.vRef > 0.0) and (SD.vRef <= 8.5)):
        lowRegion = True
    else:
        lowRegion = False
    if ((SD.vRef > 0.0) and ((SD.vRef < 15.0) or (SD.c_d >= 0.58))):
        eligibleRegion = True
    else:
        eligibleRegion = False
    if (SD.phase <= 4.0):
        diag[0] = SD.phase
    else:
        diag[0] = 4.0
    diag[1] = (SD.phase == 1.0)
    diag[2] = SD.vRef
    diag[3] = 0.0
    diag[4] = SD.kind
    diag[5] = eligibleRegion
    if (SD.phase == 5.0):
        diag[0] = 2.0
    if ((((not isinf(P)) and (not isnan(P))) and (not (V < 0.1))) and (not (b_I < 0.001))):
        oldD = SD.c_d
        oldVFilt = SD.vFilt
        SD.vFilt += (0.3 * (V - SD.vFilt))
        SD.pFast += (0.2 * (P - SD.pFast))
        SD.iFast += (0.2 * (b_I - SD.iFast))
        trigger = 0
        if ((SD.phase == 0.0) and (t >= 0.02)):
            SD.phase = 4.0
            SD.entered = t
        if (SD.phase == 4.0):
            SD.ringV[(int(SD.ringNext) - 1)] = V
            SD.ringP[(int(SD.ringNext) - 1)] = P
            SD.ringD[(int(SD.ringNext) - 1)] = SD.c_d
            SD.ringNext = (b_mod(SD.ringNext) + 1.0)
            if (((SD.ringCount + 1.0) >= 32.0) or isnan((SD.ringCount + 1.0))):
                SD.ringCount = 32.0
            else:
                SD.ringCount += 1
            confirmed = (not SD.localStarted)
            if confirmed:
                SD.localStarted = True
                SD.priorLocalDP = 0.0
                SD.pausedLast = False
                SD.resumeDirection = (-1.0)
            oldVFilt, SD.pausedLast, SD.resumeDirection, localStep = fastRule(SD, V, b_I, SD.b_previousV, SD.b_previousP, SD.priorLocalDP, SD.pausedLast, SD.resumeDirection, confirmed, dv, localStep)
            SD.priorLocalDP = (P - SD.b_previousP)
            D = (SD.c_d + (oldVFilt * localStep))
            if ((D <= 0.0) or isnan(D)):
                D = 0.0
            if (D >= 0.69921875):
                SD.c_d = 0.69921875
            else:
                SD.c_d = D
            if ((SD.ringCount == 32.0) and ((t - SD.entered) >= 0.08)):
                confirmed, oldVFilt, localStep, SD.b_previousP = quietWindow(SD.ringV, SD.ringP, SD.ringD, SD.ringNext, oldVFilt, localStep, SD.b_previousP)
                if confirmed:
                    if (SD.beforeEventV > 0.0):
                        D = (0.18 * SD.beforeEventV)
                        if (D <= 1.0):
                            D = 1.0
                        if (abs((oldVFilt - SD.beforeEventV)) > D):
                            SD.pendingAudit = True
                        else:
                            SD.pendingAudit = False
                    else:
                        SD.pendingAudit = False
                    SD.beforeEventV = 0.0
                    SD.vRef = oldVFilt
                    SD.c_d = SD.b_previousP
                    SD.pSlow = localStep
                    SD.iSlow = (localStep / oldVFilt)
                    SD.pFast = P
                    SD.iFast = b_I
                    SD.eventCount = 0.0
                    SD.phase = 3.0
                    SD.entered = t
                    SD.kind = 0.0
        else:
            guard1 = False
            guard2 = False
            guard3 = False
            if (SD.phase == 3.0):
                SD.b_previousP = (t - SD.entered)
                SD.pendingAudit = ((not (SD.b_previousP > 0.25)) and SD.pendingAudit)
                SD.b_previousV = (SD.vFilt - SD.vRef)
                D = (0.0025 * SD.vRef)
                SD.measuredD = abs(SD.b_previousV)
                if ((D <= 0.035) or isnan(D)):
                    D = 0.035
                if (SD.measuredD > D):
                    D = (0.003 * SD.b_previousV)
                    if ((D <= (-0.006)) or isnan(D)):
                        D = (-0.006)
                    if (D >= 0.006):
                        D = 0.006
                    D += SD.c_d
                    if ((D <= 0.0) or isnan(D)):
                        D = 0.0
                    if (D >= 0.69921875):
                        SD.c_d = 0.69921875
                    else:
                        SD.c_d = D
                D = (0.105 * SD.pSlow)
                if ((D <= 0.5) or isnan(D)):
                    D = 0.5
                localStep = (abs((SD.pFast - SD.pSlow)) / D)
                D = (0.13 * SD.iSlow)
                if ((D <= 0.045) or isnan(D)):
                    D = 0.045
                D = (abs((SD.iFast - SD.iSlow)) / D)
                if ((localStep <= D) or isnan(D)):
                    D = localStep
                localStep = (SD.measuredD / 0.8)
                if ((localStep >= D) or isnan(D)):
                    oldVFilt = localStep
                else:
                    oldVFilt = D
                if ((oldVFilt >= 1.0) and (SD.b_previousP >= 0.05)):
                    SD.eventCount += 1
                else:
                    if (oldVFilt < 0.65):
                        SD.eventCount = 0.0
                    else:
                        if (((SD.eventCount - 1.0) <= 0.0) or isnan((SD.eventCount - 1.0))):
                            SD.eventCount = 0.0
                        else:
                            SD.eventCount -= 1
                if (SD.eventCount < 2.0):
                    SD.pSlow += (0.035 * (P - SD.pSlow))
                    SD.iSlow += (0.035 * (b_I - SD.iSlow))
                if (SD.eventCount >= 4.0):
                    SD.failedScoutCount = 0.0
                    SD.beforeEventV = SD.vRef
                    SD.eventCount = 0.0
                    SD.entered = t
                    SD.ringCount = 0.0
                    SD.ringNext = 1.0
                    SD.localStarted = False
                    if (SD.measuredD > 0.65):
                        localStep = (SD.iFast - SD.iSlow)
                        if ((abs(localStep) > 0.02) and ((SD.b_previousV * localStep) < 0.0)):
                            SD.phase = 5.0
                        else:
                            SD.phase = 4.0
                    else:
                        SD.phase = 4.0
                else:
                    if ((SD.b_previousP >= 0.05) and (oldVFilt < 0.65)):
                        D = (0.02 * SD.vRef)
                        if ((D <= 0.18) or isnan(D)):
                            D = 0.18
                        confirmed = (SD.measuredD < D)
                        if ((oldD >= 0.69721875) and (SD.b_previousV > 0.0)):
                            D = (0.03 * SD.iSlow)
                            if ((D <= 0.015) or isnan(D)):
                                D = 0.015
                            if (abs((SD.iFast - SD.iSlow)) < D):
                                clampedReady = True
                            else:
                                clampedReady = False
                        else:
                            clampedReady = False
                        oldVFilt = floor((SD.failedScoutCount / 2.0))
                        if confirmed:
                            localStep = (t - SD.lastAudit)
                            if ((localStep >= 6.0) or (SD.pendingAudit and (localStep >= 1.2))):
                                fullDue = True
                            else:
                                fullDue = False
                        else:
                            fullDue = False
                        if (eligibleRegion and (not SD.pendingAudit)):
                            if (((oldVFilt + 1.0) >= 3.0) or isnan((oldVFilt + 1.0))):
                                SD.b_previousV = 3.0
                            else:
                                SD.b_previousV = (oldVFilt + 1.0)
                            if (((t - SD.lastScout) >= SD.b_previousV) and (confirmed or clampedReady)):
                                D = (0.03 * SD.pSlow)
                                if ((D <= 0.12) or isnan(D)):
                                    D = 0.12
                                if ((abs((SD.pFast - SD.pSlow)) < D) and ((not lowRegion) or (oldD >= 0.06))):
                                    confirmed = True
                                else:
                                    confirmed = False
                            else:
                                confirmed = False
                        else:
                            confirmed = False
                        if (fullDue or confirmed):
                            SD.phase = 1.0
                            SD.entered = t
                            SD.lastScout = t
                            trigger = 1
                            SD.pendingAudit = False
                            SD.incumbentV = SD.vRef
                            SD.incumbentP = SD.pSlow
                            SD.incumbentD = oldD
                            SD.leg = 1.0
                            SD.edgeCount = 0.0
                            SD.bestScore = 0.0
                            SD.bestV = 0.0
                            SD.bestD = SD.c_d
                            if fullDue:
                                SD.kind = 1.0
                                SD.lastAudit = t
                                if (SD.c_d <= (0.69921875 - SD.c_d)):
                                    SD.firstEdge = 0.0
                                    SD.secondEdge = 0.69921875
                                else:
                                    SD.firstEdge = 0.69921875
                                    SD.secondEdge = 0.0
                            else:
                                if lowRegion:
                                    SD.kind = 3.0
                                    if SD.shortNext:
                                        SD.kind = 2.0
                                    SD.shortNext = (not SD.shortNext)
                                    SD.firstEdge = 0.0
                                else:
                                    SD.kind = 3.0
                                    if ((SD.lowerVoltageNext and ((0.69921875 - SD.c_d) >= 0.06)) or (SD.c_d < 0.06)):
                                        SD.firstEdge = 0.69921875
                                    else:
                                        SD.firstEdge = 0.0
                                    SD.lowerVoltageNext = (not SD.lowerVoltageNext)
            else:
                if (SD.phase == 5.0):
                    SD.b_previousV = (SD.vFilt - SD.vRef)
                    localStep = (SD.b_previousV + (3.0 * (SD.vFilt - oldVFilt)))
                    D = (0.0025 * SD.vRef)
                    if ((D <= 0.035) or isnan(D)):
                        D = 0.035
                    if (abs(localStep) > D):
                        D = (0.003 * localStep)
                        if ((D <= (-0.006)) or isnan(D)):
                            D = (-0.006)
                        if (D >= 0.006):
                            D = 0.006
                        D += SD.c_d
                        if ((D <= 0.0) or isnan(D)):
                            D = 0.0
                        if (D >= 0.69921875):
                            SD.c_d = 0.69921875
                        else:
                            SD.c_d = D
                    localStep = (t - SD.entered)
                    if (((localStep >= 0.018) and (abs(SD.b_previousV) < 0.3)) or (localStep >= 0.082)):
                        SD.phase = 4.0
                        SD.entered = t
                else:
                    if (SD.phase == 1.0):
                        D = (0.12 * SD.incumbentV)
                        localStep = (0.065 * V)
                        if ((P <= SD.b_previousP) or isnan(SD.b_previousP)):
                            SD.b_previousP = P
                        if ((t - SD.entered) >= 0.01):
                            if ((D <= 0.45) or isnan(D)):
                                D = 0.45
                            if (abs((V - SD.incumbentV)) >= D):
                                if ((localStep <= 0.3) or isnan(localStep)):
                                    localStep = 0.3
                                if ((abs((V - SD.b_previousV)) <= localStep) and (SD.b_previousP > SD.bestScore)):
                                    SD.bestScore = SD.b_previousP
                                    SD.bestV = (0.5 * (V + SD.b_previousV))
                                    SD.bestD = (0.5 * (SD.c_d + SD.measuredD))
                        oldVFilt = SD.firstEdge
                        if (SD.leg == 2.0):
                            oldVFilt = SD.secondEdge
                        D = (oldVFilt - SD.c_d)
                        if ((D <= (-0.03)) or isnan(D)):
                            D = (-0.03)
                        if (D >= 0.03):
                            D = 0.03
                        SD.c_d += D
                        if (abs((SD.c_d - oldVFilt)) < 1.0E-9):
                            SD.edgeCount += 1
                        else:
                            SD.edgeCount = 0.0
                        localStep = (V - SD.incumbentV)
                        if ((localStep >= 0.5) and (SD.b_previousP < (0.8 * SD.incumbentP))):
                            confirmed = True
                        else:
                            confirmed = False
                        D = (0.35 * SD.incumbentV)
                        guard4 = False
                        if (SD.kind == 2.0):
                            if confirmed:
                                guard4 = True
                            else:
                                if ((D <= 2.4) or isnan(D)):
                                    D = 2.4
                                if (localStep >= D):
                                    guard4 = True
                                else:
                                    confirmed = False
                        else:
                            confirmed = False
                        if guard4:
                            D = (0.012 * SD.incumbentP)
                            if ((D <= 0.08) or isnan(D)):
                                D = 0.08
                            if (SD.bestScore <= (SD.incumbentP + D)):
                                confirmed = True
                            else:
                                confirmed = False
                        if ((SD.edgeCount >= 7.0) or confirmed):
                            if ((SD.kind == 1.0) and (SD.leg == 1.0)):
                                SD.leg = 2.0
                                SD.edgeCount = 0.0
                            else:
                                SD.phase = 2.0
                                SD.entered = t
                                D = (0.012 * SD.incumbentP)
                                if ((D <= 0.08) or isnan(D)):
                                    D = 0.08
                                SD.testPeak = (SD.bestScore > (SD.incumbentP + D))
                                if SD.testPeak:
                                    SD.vRef = SD.bestV
                                    SD.targetD = SD.bestD
                                else:
                                    SD.vRef = SD.incumbentV
                                    SD.targetD = SD.incumbentD
                                SD.approach = True
                                SD.confirmCount = 0.0
                                SD.confirmPower = 0.0
                    else:
                        if (SD.phase == 2.0):
                            if SD.approach:
                                oldVFilt = 0.03
                                if ((not SD.testPeak) and (SD.targetD > SD.c_d)):
                                    oldVFilt = 0.1
                                D = (SD.targetD - SD.c_d)
                                if (((-oldVFilt) >= D) or isnan(D)):
                                    D = (-oldVFilt)
                                if (oldVFilt <= D):
                                    D = oldVFilt
                                SD.c_d += D
                                SD.approach = (abs((SD.c_d - SD.targetD)) > 0.001)
                            else:
                                SD.b_previousV = (SD.vFilt - SD.vRef)
                                oldVFilt = (SD.vFilt - oldVFilt)
                                localStep = (SD.b_previousV + (3.0 * oldVFilt))
                                D = (0.0025 * SD.vRef)
                                if ((D <= 0.035) or isnan(D)):
                                    D = 0.035
                                if (abs(localStep) > D):
                                    D = (0.004 * localStep)
                                    if ((D <= (-0.01)) or isnan(D)):
                                        D = (-0.01)
                                    if (D >= 0.01):
                                        D = 0.01
                                    D += SD.c_d
                                    if ((D <= 0.0) or isnan(D)):
                                        D = 0.0
                                    if (D >= 0.69921875):
                                        SD.c_d = 0.69921875
                                    else:
                                        SD.c_d = D
                                D = (0.018 * SD.vRef)
                                if ((D <= 0.18) or isnan(D)):
                                    D = 0.18
                                if ((abs(SD.b_previousV) < D) and (abs(oldVFilt) < 0.07)):
                                    SD.confirmCount += 1
                                    SD.confirmPower += P
                                else:
                                    SD.confirmCount = 0.0
                                    SD.confirmPower = 0.0
                            confirmed = (SD.confirmCount >= 8.0)
                            if (confirmed or ((t - SD.entered) >= 0.26)):
                                if (SD.kind >= 2.0):
                                    guard4 = False
                                    if (SD.testPeak and confirmed):
                                        D = (0.012 * SD.incumbentP)
                                        if ((SD.confirmCount <= 1.0) or isnan(SD.confirmCount)):
                                            SD.b_previousV = 1.0
                                        else:
                                            SD.b_previousV = SD.confirmCount
                                        if ((D <= 0.08) or isnan(D)):
                                            D = 0.08
                                        if ((SD.confirmPower / SD.b_previousV) > (SD.incumbentP + D)):
                                            SD.failedScoutCount = 0.0
                                        else:
                                            guard4 = True
                                    else:
                                        guard4 = True
                                    if (guard4 and ((not SD.testPeak) and confirmed)):
                                        if (((SD.failedScoutCount + 1.0) >= 6.0) or isnan((SD.failedScoutCount + 1.0))):
                                            SD.failedScoutCount = 6.0
                                        else:
                                            SD.failedScoutCount += 1
                                if SD.testPeak:
                                    if (not confirmed):
                                        guard2 = True
                                    else:
                                        D = (0.012 * SD.incumbentP)
                                        if ((SD.confirmCount <= 1.0) or isnan(SD.confirmCount)):
                                            SD.b_previousV = 1.0
                                        else:
                                            SD.b_previousV = SD.confirmCount
                                        if ((D <= 0.08) or isnan(D)):
                                            D = 0.08
                                        if ((SD.confirmPower / SD.b_previousV) <= (SD.incumbentP + D)):
                                            guard2 = True
                                        else:
                                            guard3 = True
                                else:
                                    guard3 = True
            if guard3:
                if (confirmed and (not SD.testPeak)):
                    D = (0.012 * SD.incumbentP)
                    localStep = (SD.confirmPower / SD.confirmCount)
                    if ((D <= 0.08) or isnan(D)):
                        D = 0.08
                    if (abs((localStep - SD.incumbentP)) <= D):
                        SD.phase = 3.0
                        SD.entered = t
                        SD.kind = 0.0
                        SD.pSlow = localStep
                        SD.iSlow = b_I
                        SD.pFast = P
                        SD.iFast = b_I
                        SD.eventCount = 0.0
                    else:
                        guard1 = True
                else:
                    guard1 = True
            if guard2:
                SD.vRef = SD.incumbentV
                SD.targetD = SD.incumbentD
                SD.testPeak = False
                SD.approach = True
                SD.entered = t
                SD.confirmCount = 0.0
                SD.confirmPower = 0.0
            if guard1:
                SD.phase = 4.0
                SD.entered = t
                SD.ringCount = 0.0
                SD.ringNext = 1.0
                SD.localStarted = False
                SD.beforeEventV = 0.0
        SD.measuredD = oldD
        SD.b_previousV = V
        SD.b_previousP = P
        if ((SD.c_d <= 0.0) or isnan(SD.c_d)):
            D = 0.0
        else:
            D = SD.c_d
        if (D >= 0.69921875):
            D = 0.69921875
        SD.c_d = D
        step = (D - oldD)
        holdFlag = (SD.phase == 3.0)
        localStep = SD.phase
        if (SD.phase == 5.0):
            localStep = 2.0
        diag[0] = localStep
        diag[1] = (SD.phase == 1.0)
        diag[2] = SD.vRef
        diag[3] = trigger
        diag[4] = SD.kind
        diag[5] = eligibleRegion
    return (D, step, holdFlag,)

def mppt_reference(SD, V, b_I, t, kind, D, step, holdFlag, diag):
    b_diag = [4, 0, 0, 0, 0, 0]
    P_tmp = 0.0
    d = 0.0
    direction = 0.0
    dp = 0.0
    dv = 0.0
    old = 0.0
    b_direction = 0
    newLocal = 0
    if (kind == 0):
        if (not SD.d_not_empty):
            SD.d = 0.4
            SD.d_not_empty = True
            SD.v1 = V
            SD.p1 = (V * b_I)
        dv = (V * b_I)
        dp = (dv - SD.p1)
        old = SD.d
        b_direction = 0
        if ((((t >= 0.02) and ((not isinf(dv)) and (not isnan(dv)))) and (V >= 0.1)) and (b_I >= 0.001)):
            if (not SD.started):
                b_direction = (-1)
                SD.started = True
            else:
                if (dp != 0.0):
                    if ((dp > 0.0) == ((V - SD.v1) > 0.0)):
                        b_direction = (-1)
                    else:
                        b_direction = 1
            d = (SD.d + (float(b_direction) * 0.004))
            if ((d <= 0.0) or isnan(d)):
                d = 0.0
            if (d >= 0.69921875):
                SD.d = 0.69921875
            else:
                SD.d = d
        SD.p1 = dv
        SD.v1 = V
        D = SD.d
        step = (SD.d - old)
        if (SD.started and (b_direction == 0)):
            newLocal = True
        else:
            newLocal = False
        holdFlag = newLocal
        b_direction = 0
        while (b_direction < 6):
            diag[b_direction] = b_diag[b_direction]
            b_direction += 1
    else:
        if (kind == 1):
            if (not SD.b_d_not_empty):
                SD.b_d = 0.4
                SD.b_d_not_empty = True
                SD.previousV = V
                SD.previousP = (V * b_I)
            old = SD.b_d
            P_tmp = (V * b_I)
            direction = 0.0
            if ((((t >= 0.02) and ((not isinf(P_tmp)) and (not isnan(P_tmp)))) and (V >= 0.1)) and (b_I >= 0.001)):
                newLocal = (not SD.b_started)
                if ((not SD.trust_not_empty) or newLocal):
                    SD.trust = 1.0
                    SD.trust_not_empty = True
                    SD.lastDirection = (-1.0)
                dp = (P_tmp - SD.previousP)
                dv = (V - SD.previousV)
                if newLocal:
                    direction = (-1.0)
                    dv = 1.0
                    SD.paused = False
                    SD.resume = (-1.0)
                else:
                    if (abs(dv) > 0.0025):
                        dv = (dp / dv)
                        if isnan(dv):
                            direction = _NAN
                        else:
                            if (dv < 0.0):
                                direction = 1.0
                            else:
                                direction = (-float((dv > 0.0)))
                        if (b_I >= 0.05):
                            SD.previousV = b_I
                        else:
                            SD.previousV = 0.05
                        d = (abs(dv) / SD.previousV)
                        if ((d >= 1.5) or isnan(d)):
                            dv = 1.5
                        else:
                            dv = d
                    else:
                        direction = SD.resume
                        dv = 0.025
                    if (direction == 0.0):
                        direction = SD.resume
                    d = (0.12 * P_tmp)
                    if (d <= 0.5):
                        d = 0.5
                    if ((abs(dp) > d) and (not (SD.trust >= 0.5))):
                        SD.trust = 0.5
                    if (direction != SD.lastDirection):
                        d = (0.55 * SD.trust)
                        if ((d <= 0.03) or isnan(d)):
                            SD.trust = 0.03
                        else:
                            SD.trust = d
                    else:
                        d = (1.12 * SD.trust)
                        if ((d >= 1.0) or isnan(d)):
                            SD.trust = 1.0
                        else:
                            SD.trust = d
                d = ((V / b_I) / 6.6605839416058386)
                if ((d <= 0.25) or isnan(d)):
                    d = 0.25
                if (d >= 4.0):
                    d = 4.0
                if (dv <= 0.015):
                    SD.previousV = 0.015
                else:
                    SD.previousV = dv
                d = (((0.032 * sqrt(d)) * SD.previousV) * SD.trust)
                if ((d <= 0.00015) or isnan(d)):
                    d = 0.00015
                if ((not newLocal) and (dv < 0.5)):
                    if SD.paused:
                        SD.paused = False
                    else:
                        if ((dp * SD.previousDP) <= 0.0):
                            SD.resume = direction
                            direction = 0.0
                            SD.paused = True
                else:
                    SD.paused = False
                if (direction != 0.0):
                    SD.resume = direction
                    SD.lastDirection = direction
                SD.b_started = True
                if (d >= 0.04):
                    d = 0.04
                d = (SD.b_d + (direction * d))
                if ((d <= 0.0) or isnan(d)):
                    d = 0.0
                if (d >= 0.69921875):
                    SD.b_d = 0.69921875
                else:
                    SD.b_d = d
            SD.previousDP = (P_tmp - SD.previousP)
            SD.previousP = P_tmp
            SD.previousV = V
            D = SD.b_d
            step = (SD.b_d - old)
            if (SD.b_started and (direction == 0.0)):
                newLocal = True
            else:
                newLocal = False
            holdFlag = newLocal
            b_direction = 0
            while (b_direction < 6):
                diag[b_direction] = b_diag[b_direction]
                b_direction += 1
        else:
            D, step, holdFlag = mppt_combinacion_mejorada_50w(SD, V, b_I, t, step, holdFlag, diag)
    return (D, step, holdFlag,)

def mppt_reference_initialize(SD):
    localArticle_init(SD)
    fastLocal_init(SD)
    fastRule_init(SD)
    c_mppt_combinacion_mejorada_50w(SD)
    b_fastRule_init(SD)
    return None

class _Controller:
    KIND = 0
    def __init__(self):
        self.reset()
    def reset(self):
        self.memory = _Memory()
        mppt_reference_initialize(self.memory)
        self.duty = 0.4
        self.last_time = None
        self.step = 0.0
        self.hold_flag = False
        self.diag = [0.0] * 6
        self.state = 0 if self.KIND == 2 else 4
        self.probe_count = 0
        self.last_exploring = False
        self.status = 0
    def update(self, voltage, current, time_s):
        if isnan(time_s) or isinf(time_s) or time_s < 0 or (self.last_time is not None and time_s <= self.last_time):
            self.status = 2
            self.step = 0.0
            return self.duty
        self.last_time = time_s
        if isnan(voltage) or isinf(voltage) or isnan(current) or isinf(current) or isnan(voltage*current) or isinf(voltage*current) or voltage < 0.1 or current < 0.001:
            self.status = 1
            self.step = 0.0
            return self.duty
        self.duty, self.step, self.hold_flag = mppt_reference(self.memory, voltage, current, time_s, self.KIND, self.duty, self.step, self.hold_flag, self.diag)
        self.state = int(self.memory.phase) if self.KIND == 2 else 4
        exploring = bool(self.diag[1])
        if exploring and not self.last_exploring:
            self.probe_count += 1
        self.last_exploring = exploring
        self.status = 0
        return self.duty
    def outputs(self):
        return (self.duty, self.step, float(self.hold_flag)) + tuple(float(x) for x in self.diag)

class POController(_Controller):
    KIND = 0

class AdaptiveMengController(_Controller):
    KIND = 1

class AdaptiveMengProbingController(_Controller):
    KIND = 2
