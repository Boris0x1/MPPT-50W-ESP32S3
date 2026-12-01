"""P&O isolation test with settled measurement windows and an ideal driver."""

from machine import I2C, Pin, PWM
from time import sleep_us, ticks_add, ticks_diff, ticks_us


INA219_ADDR = 0x40
INA219_CONFIG = 0x399F  # 32 V range, +/-320 mV shunt, continuous 12-bit conversions
R_SHUNT_OHM = 0.05
PWM_HZ = 75_000
PERIOD_US = 2_000
DUTY_START = 0.40
DUTY_MAX = 716 / 1024
PERTURBATION = 0.004
HOLD_SAMPLES = 10
DISCARD_SAMPLES = 5


def read_register(bus, register):
    high, low = bus.readfrom_mem(INA219_ADDR, register, 2)
    return (high << 8) | low


def read_panel(bus):
    shunt_raw = read_register(bus, 0x01)
    bus_raw = read_register(bus, 0x02)
    if bus_raw & 1:  # INA219 math overflow flag
        raise ValueError("INA219 overflow")
    if shunt_raw & 0x8000:
        shunt_raw -= 0x10000
    shunt_v = shunt_raw * 0.00001
    # INA219 measures bus voltage at IN-. Add the shunt drop for panel voltage.
    panel_v = (bus_raw >> 3) * 0.004 + shunt_v
    return panel_v, shunt_v / R_SHUNT_OHM


def run():
    bus = I2C(0, scl=Pin(27), sda=Pin(26), freq=400_000)
    pwm = PWM(Pin(13), freq=PWM_HZ, duty_u16=0)
    try:
        bus.writeto_mem(INA219_ADDR, 0x00, INA219_CONFIG.to_bytes(2, "big"))
        sleep_us(3_000)
        if read_register(bus, 0x00) != INA219_CONFIG:
            raise ValueError("INA219 configuration readback failed")
        print("step,t_ms,V_pv_V,I_pv_A,P_pv_W,duty,algo")
        duty = DUTY_START
        pwm.duty_u16(round(duty * 65_535))
        step = 0
        direction = -1
        previous_power = None
        voltage_sum = current_sum = 0.0
        origin = ticks_us()
        target = origin
        while True:
            wait_us = ticks_diff(target, ticks_us())
            if wait_us > 0:
                sleep_us(wait_us)
            elapsed_us = ticks_diff(ticks_us(), origin)
            phase = step % HOLD_SAMPLES
            voltage, current = read_panel(bus)
            if phase >= DISCARD_SAMPLES:
                voltage_sum += voltage
                current_sum += current
            if phase == HOLD_SAMPLES - 1:
                count = HOLD_SAMPLES - DISCARD_SAMPLES
                voltage = voltage_sum / count
                current = current_sum / count
                power = voltage * current
                applied_duty = duty
                if voltage >= 0.1 and current >= 0.001:
                    # The sign of the actual perturbation is known even if the measured
                    # voltage change is obscured by switching ripple.
                    if previous_power is not None and power < previous_power:
                        direction = -direction
                    trial = duty + direction * PERTURBATION
                    if trial < 0.0 or trial > DUTY_MAX:
                        direction = -direction
                        trial = duty + direction * PERTURBATION
                    duty = min(DUTY_MAX, max(0.0, trial))
                    pwm.duty_u16(min(round(duty * 65_535), int(DUTY_MAX * 65_535)))
                    previous_power = power
                print("{},{:.3f},{:.5f},{:.5f},{:.5f},{:.6f},PO".format(
                    step, elapsed_us / 1_000, voltage, current, power, applied_duty
                ))
                voltage_sum = current_sum = 0.0
            step += 1
            target = ticks_add(target, PERIOD_US)
            now = ticks_us()
            if ticks_diff(now, target) >= PERIOD_US:
                target = ticks_add(now, PERIOD_US)
    finally:
        pwm.duty_u16(0)


if __name__ == "__main__":
    run()
