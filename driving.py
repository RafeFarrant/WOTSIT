#MOTOR DRIVER
#Motor driver => Raspberry Pi
#PWMA => pin GP10
#AI1 => pin GP11      
#AI2 => pin GP12
#PWMB => pin GP13
#BI1 => pin GP14      
#BI2 => pin GP15
#VM => battery +
#VCC => 3.3V
#GND => GND & battery -
#STBY => 3.3V
#Motor driver => Encoder
#Encoder pins are flipped     
#AO1 => GND      
#AO2 => B
#BO1 => GND      
#BO2 => B

#ENCODER
#M1 => GND
#M2 (Encoder left A) => pin GP26
#VCC (Encoder left B) => pin GP27
#M2 (Encoder right A) => pin GP20
#VCC (Encoder right B) => pin GP21 
#A => 3.3V
#B =>A02 / B02
#GND =>A01 / B01

# Import functions Pin, PWM and Sleep
from machine import Pin, PWM, disable_irq, enable_irq
from time import sleep, ticks_ms, ticks_diff
import sensor

# --- Hardware & Maze Constants ---
FREQUENCY = 10000
TICKS_PER_REV = 85
WHEEL_DIAMETER_MM = 30.0
WHEEL_BASE_MM = 82.5

CELL_SIZE_MM = 170.0
MIN_FRONT_MM = 65
GAP_TO_CENTRE_MM = 45.0

WALL_PRESENT_MM = 70.0                     # Used for smooth corridor centring
TARGET_WALL_MM = sensor.TARGET_SIDE_MM     # 50mm

# --- Speed & PWM Tuning ---
MIN_PWM_DUTY = 0
MIN_SPEED = 12

# --- Calibration Multipliers ---
TURN_SCALE = 0.31
WHEEL_RATIO = 1.0

MM_PER_TICK = (3.14159 * WHEEL_DIAMETER_MM) / TICKS_PER_REV
TURN_TICKS = ((3.14159 * WHEEL_BASE_MM) / 4.0) / MM_PER_TICK * TURN_SCALE
CELL_TICKS = CELL_SIZE_MM / ((3.14159 * WHEEL_DIAMETER_MM) /34)

class Motor:
    def __init__(self, pinA, pinB, enable_pin, enc_a, enc_b, invert_enc=False, freq=FREQUENCY, min_duty=MIN_PWM_DUTY, max_duty=65535):
        self.pinA = Pin(pinA, Pin.OUT, value=0)
        self.pinB = Pin(pinB, Pin.OUT, value=0)
        self.enable_pin = PWM(Pin(enable_pin), freq=freq)
        self.enable_pin.duty_u16(0)

        self.min_duty = min_duty
        self.max_duty = max_duty
        self.speed = 0
        self.invert_enc = invert_enc

        self.enc_count = 0
        self.enc_a = Pin(enc_a, Pin.IN, Pin.PULL_UP)
        self.enc_b = Pin(enc_b, Pin.IN, Pin.PULL_UP)
        self.enc_a.irq(trigger=Pin.IRQ_RISING, handler=self.count_pulse)

    def count_pulse(self, pin):
        direction = 1 if self.enc_b.value() == 0 else -1
        if self.invert_enc:
            direction = -direction
        self.enc_count += direction

    def reset_encoder(self):
        state = disable_irq()
        self.enc_count = 0
        enable_irq(state)

    def duty_cycle(self, speed) -> int:
        speed = max(0, min(100, speed))
        if speed <= 0:
            return 0
        return int(self.min_duty + (self.max_duty - self.min_duty) * (speed / 100.0))

    def forward(self, speed):
        self.speed = speed
        self.enable_pin.duty_u16(self.duty_cycle(self.speed))
        self.pinA.value(0)
        self.pinB.value(1)

    def backward(self, speed):
        self.speed = speed
        self.enable_pin.duty_u16(self.duty_cycle(self.speed))
        self.pinA.value(1)
        self.pinB.value(0)

    def stop(self):
        self.speed = 0
        self.enable_pin.duty_u16(0)
        self.pinA.value(0)
        self.pinB.value(0)

    def brake(self):
        self.speed = 0
        self.enable_pin.duty_u16(65535)
        self.pinA.value(1)
        self.pinB.value(1)

class Micromouse:
    def __init__(self, l_motor, r_motor):
        self.l_motor = l_motor
        self.r_motor = r_motor
        self.integral = 0.0
        self.last_cell_walls = None

    def straight(self, speed):
        self.l_motor.forward(speed)
        self.r_motor.forward(speed)

    def reset_encs(self):
        self.l_motor.reset_encoder()
        self.r_motor.reset_encoder()

    def stop_both(self, use_brake=True):
        if use_brake:
            self.l_motor.brake()
            self.r_motor.brake()
            sleep(0.03)
        self.l_motor.stop()
        self.r_motor.stop()

    def turn(self, speed=16, direction=1, target_ticks=TURN_TICKS, timeout_ms=1500):
        self.reset_encs()
        start = ticks_ms()
        success = False
        turn_pwr = max(22, speed)

        while True:
            l = abs(self.l_motor.enc_count)
            r = abs(self.r_motor.enc_count)

            if (l + r) / 2.0 >= target_ticks:
                success = True
                break

            if ticks_diff(ticks_ms(), start) > timeout_ms:
                break

            if direction == 1:  # turns LEFT
                self.l_motor.forward(turn_pwr)
                self.r_motor.backward(turn_pwr)
            else:               # turns RIGHT 
                self.l_motor.backward(turn_pwr)
                self.r_motor.forward(turn_pwr)

            sleep(0.005)

        self.stop_both(use_brake=True)
        self.last_cell_walls = None
        return success

    def left(self, speed=23, target_ticks=TURN_TICKS):
        return self.turn(speed, 1, target_ticks)

    def right(self, speed=23, target_ticks=TURN_TICKS):
        return self.turn(speed, 0, target_ticks)

    def turn_around(self, speed=23):
        return self.turn(speed, 0, TURN_TICKS * 2, timeout_ms=2500)

    def _compute_safe_wall_error(self, readings):
        left_dist = readings.get("left")
        right_dist = readings.get("right")

        has_left = left_dist is not None and left_dist < WALL_PRESENT_MM
        has_right = right_dist is not None and right_dist < WALL_PRESENT_MM

        if has_left and has_right:
            return True, (left_dist - right_dist)
        elif has_left:
            return True, (left_dist - TARGET_WALL_MM) * 1.5
        elif has_right:
            return True, (TARGET_WALL_MM - right_dist) * 1.5
        else:
            return False, 0.0

    def forward_to_junction(self, speed=20, kp=0.6, ki=0.5, c=0.25, wall_kp=-0.28, wall_kd=-0.04, max_cells=1, detect_gaps=False):
        self.reset_encs()
        self.integral = 0.0
        last = ticks_ms()
        start = last
        max_ticks = CELL_TICKS * max_cells

        last_wall_err = None
        enc_offset = 0.0

        init_readings = sensor.read()
        started_left_open = init_readings.get("left") is None
        started_right_open = init_readings.get("right") is None

        left_open_count = 0
        right_open_count = 0
        saw_left_gap = False
        saw_right_gap = False
        stop_at_ticks = None
        hit_front_wall = False

        while True:
            l = self.l_motor.enc_count
            r = self.r_motor.enc_count
            avg_ticks = (l + r) / 2.0

            if avg_ticks >= max_ticks:
                break

            if stop_at_ticks is not None and avg_ticks >= stop_at_ticks:
                break

            if ticks_diff(ticks_ms(), start) > 15000:
                break

            readings = sensor.read()
            front_dist = readings.get("front")
            l_dist = readings.get("left")
            r_dist = readings.get("right")

            if front_dist is not None and front_dist <= MIN_FRONT_MM:
                hit_front_wall = True
                break

            # Require 3 consecutive >82mm readings to confirm a true opening (prevents random turns)
            if detect_gaps and avg_ticks >= CELL_TICKS * 0.45 and stop_at_ticks is None:
                if l_dist is not None:
                    started_left_open = False
                    left_open_count = 0
                elif not started_left_open:
                    left_open_count += 1
                    if left_open_count >= 3:
                        saw_left_gap = True

                if r_dist is not None:
                    started_right_open = False
                    right_open_count = 0
                elif not started_right_open:
                    right_open_count += 1
                    if right_open_count >= 3:
                        saw_right_gap = True

                if saw_left_gap or saw_right_gap:
                    stop_at_ticks = avg_ticks + (GAP_TO_CENTRE_MM / MM_PER_TICK)

            now = ticks_ms()
            dt = max(0.005, ticks_diff(now, last) / 1000.0)
            last = now

            use_walls, wall_err = self._compute_safe_wall_error(readings)

            if use_walls and last_wall_err is not None and abs(wall_err - last_wall_err) > 20:
                use_walls = False

            if use_walls:
                wall_deriv = 0.0 if last_wall_err is None else (wall_err - last_wall_err) / dt
                total_correction = (wall_kp * wall_err) + (wall_kd * wall_deriv)
                enc_offset = (l * WHEEL_RATIO) - r
                self.integral = 0.0
                last_wall_err = wall_err
            else:
                enc_error = c * (((l * WHEEL_RATIO) - r) - enc_offset)
                self.integral = max(-8.0, min(8.0, self.integral + enc_error * dt))
                total_correction = (kp * enc_error) + (ki * self.integral)
                last_wall_err = None

            max_corr = speed * 0.65
            total_correction = max(-max_corr, min(max_corr, total_correction))

            self.l_motor.forward(speed - total_correction)
            self.r_motor.forward(speed + total_correction)
            sleep(0.005)

        self.stop_both(use_brake=True)

        final_ticks = (self.l_motor.enc_count + self.r_motor.enc_count) / 2.0
        # Report 0 if we barely moved, so the map position doesn't run ahead of the robot
        cells_moved = int((final_ticks / CELL_TICKS) + 0.5)

        sensor.flush(6)  # wait for readings taken after we stopped
        final_walls = sensor.walls()
        if hit_front_wall:
            final_walls["front"] = True
        if saw_left_gap:
            final_walls["left"] = False
        if saw_right_gap:
            final_walls["right"] = False
        self.last_cell_walls = final_walls

        return cells_moved

    def forward_16(self, speed=20):
        return self.forward_to_junction(speed)

l_motor = Motor(14, 15, 13, 26, 27, invert_enc=True, min_duty=MIN_PWM_DUTY)
r_motor = Motor(11, 12, 10, 20, 21, invert_enc=False, min_duty=MIN_PWM_DUTY)

robot = Micromouse(l_motor, r_motor)
