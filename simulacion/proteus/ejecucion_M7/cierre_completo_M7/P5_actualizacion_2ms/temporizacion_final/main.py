"""Adquisición real INA219 en el banco auxiliar Proteus; lógica C equivalente.

Las mediciones se leen por I2C. No usa un oráculo de potencia ni mediciones
precalculadas. RUN_CASE se sustituye al empaquetar cada imagen.
"""
from machine import I2C, Pin, PWM
from time import sleep_us, ticks_add, ticks_diff, ticks_us
import gc
from mppt_nucleo_c_equivalente import POController, AdaptiveMengController, AdaptiveMengProbingController

RUN_CASE = 'P5'
ALGORITHM = 'AMP'
PERIOD_US = 2000
HOLD_SAMPLES = 1
DISCARD_SAMPLES = 0
REPORT_EVERY = 10
INA219_ADDR = 0x40
INA219_CONFIG = 0x399F
R_SHUNT_OHM = 0.05
PWM_HZ = 75000
DUTY_MAX = 716 / 1024

def read_register(bus, register):
    high, low = bus.readfrom_mem(INA219_ADDR, register, 2)
    return (high << 8) | low

def read_panel(bus):
    shunt_raw = read_register(bus, 1)
    bus_raw = read_register(bus, 2)
    if bus_raw & 1:
        raise ValueError('INA219 overflow')
    if shunt_raw & 0x8000:
        shunt_raw -= 0x10000
    shunt_v = shunt_raw * 0.00001
    return (bus_raw >> 3) * 0.004 + shunt_v, shunt_v / R_SHUNT_OHM

def run():
    controller = {'PO': POController, 'AM': AdaptiveMengController, 'AMP': AdaptiveMengProbingController}[ALGORITHM]()
    bus = I2C(0, scl=Pin(27), sda=Pin(26), freq=400000)
    pwm = PWM(Pin(13), freq=PWM_HZ, duty_u16=0)
    try:
        bus.writeto_mem(INA219_ADDR, 0, INA219_CONFIG.to_bytes(2, 'big'))
        sleep_us(3000)
        if read_register(bus, 0) != INA219_CONFIG:
            raise ValueError('INA219 configuration readback failed')
        print('case,step,t_ms,V_pv_V,I_pv_A,P_pv_W,duty_applied,duty_next,algo,state,probe_count,hold_flag,scan_type,trigger,updates,dt_min_us,dt_max_us,compute_max_us,status')
        duty = 0.4
        pwm.duty_u16(int(duty * 65535))
        step = updates = 0
        vsum = isum = 0.0
        gc.collect()
        origin = ticks_us()
        target = ticks_add(origin, PERIOD_US)
        last_update = None
        dt_min = 2147483647
        dt_max = compute_max = 0
        while True:
            gc.collect()
            wait = ticks_diff(target, ticks_us())
            if wait > 0:
                sleep_us(wait)
            now = ticks_us()
            elapsed = ticks_diff(now, origin)
            voltage, current = read_panel(bus)
            phase = step % HOLD_SAMPLES
            if phase >= DISCARD_SAMPLES:
                vsum += voltage
                isum += current
            if phase == HOLD_SAMPLES - 1:
                count = HOLD_SAMPLES - DISCARD_SAMPLES
                voltage = vsum / count
                current = isum / count
                power = voltage * current
                applied = duty
                if last_update is not None:
                    dt = ticks_diff(now, last_update)
                    dt_min = min(dt_min, dt)
                    dt_max = max(dt_max, dt)
                last_update = now
                cstart = ticks_us()
                duty = controller.update(voltage, current, elapsed / 1000000)
                compute_max = max(compute_max, ticks_diff(ticks_us(), cstart))
                pwm.duty_u16(min(int(round(duty * 65535)), int(DUTY_MAX * 65535)))
                updates += 1
                if updates % REPORT_EVERY == 0:
                    print('{},{},{:.3f},{:.5f},{:.5f},{:.5f},{:.9f},{:.9f},{},{},{},{},{},{},{},{},{},{},{}'.format(
                        RUN_CASE,step,elapsed/1000,voltage,current,power,applied,duty,ALGORITHM,
                        controller.state,controller.probe_count,int(controller.hold_flag),int(controller.diag[4]),int(controller.diag[3]),
                        updates,0 if dt_min == 2147483647 else dt_min,dt_max,compute_max,controller.status))
                vsum = isum = 0.0
            step += 1
            target = ticks_add(target, PERIOD_US)
            current_time = ticks_us()
            if ticks_diff(current_time, target) >= PERIOD_US:
                target = ticks_add(current_time, PERIOD_US)
    finally:
        pwm.duty_u16(0)

if __name__ == '__main__':
    run()
