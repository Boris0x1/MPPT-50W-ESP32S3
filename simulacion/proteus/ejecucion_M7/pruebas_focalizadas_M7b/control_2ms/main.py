"""Local Adaptive Meng rule from adaptive_meng_mppt.m, with one acquisition per control update."""

from machine import I2C, Pin, PWM
from time import sleep_us, ticks_add, ticks_diff, ticks_us


INA219_ADDR = 0x40
INA219_CONFIG = 0x399F  # 32 V range, +/-320 mV shunt, continuous 12-bit conversions
R_SHUNT_OHM = 0.05
PWM_HZ = 75_000
PERIOD_US = 2_000
DUTY_START = 0.40
DUTY_MAX = 716 / 1024
REPORT_EVERY = 10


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



class AdaptiveMeng:
    """Port of fastRule (mode 7): two-increment gate and adaptive V/I step."""

    def __init__(self):
        self.power = self.voltage = None
        self.previous_dp = 0.0
        self.paused = False
        self.resume = self.last_direction = -1
        self.trust = 1.0

    def adjust(self, duty, voltage, current):
        power = voltage * current
        if self.power is None:
            direction = -1
            relative_slope = 1.0
            dp = 0.0
        else:
            dp = power - self.power
            dv = voltage - self.voltage
            if abs(dv) > 0.0025:
                slope = dp / dv
                direction = -1 if slope > 0.0 else 1 if slope < 0.0 else self.resume
                relative_slope = min(1.5, abs(slope) / max(current, 0.05))
            else:
                direction = self.resume
                relative_slope = 0.025
            if abs(dp) > max(0.5, 0.12 * power):
                self.trust = max(self.trust, 0.5)
            if direction != self.last_direction:
                self.trust = max(0.03, 0.55 * self.trust)
            else:
                self.trust = min(1.0, 1.12 * self.trust)

        resistance_ratio = (voltage / max(current, 0.001)) / (18.25 / 2.74)
        resistance_scale = min(4.0, max(0.25, resistance_ratio)) ** 0.5
        step = min(0.040, max(0.00015,
            0.032 * resistance_scale * max(0.015, relative_slope) * self.trust))
        if self.power is not None and relative_slope < 0.50:
            if self.paused:
                self.paused = False
            elif dp * self.previous_dp <= 0.0:
                self.resume = direction
                direction = 0
                self.paused = True
        else:
            self.paused = False
        if direction:
            self.resume = self.last_direction = direction

        self.previous_dp = dp
        self.voltage = voltage
        self.power = power
        return min(DUTY_MAX, max(0.0, duty + direction * step))


def run():
    bus = I2C(0, scl=Pin(27), sda=Pin(26), freq=400_000)
    pwm = PWM(Pin(13), freq=PWM_HZ, duty_u16=0)
    try:
        bus.writeto_mem(INA219_ADDR, 0x00, INA219_CONFIG.to_bytes(2, "big"))
        sleep_us(3_000)
        if read_register(bus, 0x00) != INA219_CONFIG:
            raise ValueError("INA219 configuration readback failed")
        print("step,t_ms,V_pv_V,I_pv_A,P_pv_W,duty,algo,updates,dt_min_us,dt_max_us")
        duty = DUTY_START
        pwm.duty_u16(round(duty * 65_535))
        step = 0
        controller = AdaptiveMeng()
        previous_elapsed = None
        min_interval = max_interval = PERIOD_US
        updates = 0
        origin = ticks_us()
        target = origin
        while True:
            wait_us = ticks_diff(target, ticks_us())
            if wait_us > 0:
                sleep_us(wait_us)
            elapsed_us = ticks_diff(ticks_us(), origin)
            if previous_elapsed is not None:
                interval = elapsed_us - previous_elapsed
                min_interval = min(min_interval, interval)
                max_interval = max(max_interval, interval)
            previous_elapsed = elapsed_us
            voltage, current = read_panel(bus)
            power = voltage * current
            applied_duty = duty
            if voltage >= 0.1 and current >= 0.001:
                duty = controller.adjust(duty, voltage, current)
                pwm.duty_u16(min(round(duty * 65_535), int(DUTY_MAX * 65_535)))
                updates += 1
            if step % REPORT_EVERY == REPORT_EVERY - 1:
                print("{},{:.3f},{:.5f},{:.5f},{:.5f},{:.6f},AdaptiveMeng2ms,{},{},{}".format(
                    step, elapsed_us / 1_000, voltage, current, power, applied_duty,
                    updates, min_interval, max_interval
                ))
                min_interval = max_interval = PERIOD_US
            step += 1
            target = ticks_add(target, PERIOD_US)
            now = ticks_us()
            if ticks_diff(now, target) >= PERIOD_US:
                target = ticks_add(now, PERIOD_US)
    finally:
        pwm.duty_u16(0)


if __name__ == "__main__":
    run()
