from machine import Pin, I2C
import time
import math
import _thread
from adafruit_vl53l0x import VL53L0X

I2C_ID = 0
SDA_PIN = 4
SCL_PIN = 5
I2C_FREQ = 100000

SENSORS = {
    "front": (2, 0x30, 0),
    "left": (3, 0x31, 0),
    "right": (6, 0x32, 0),
}

TIMING_BUDGET = 20000
RESET_DELAY_MS = 50
IO_TIMEOUT_S = 0.5
INIT_RETRIES = 3

NOTHING_SEEN_MM = 8190

FRONT_NO_WALL_MM = 60
SIDE_NO_WALL_MM = 60      # Restored to baseline sweet spot so initial right turn triggers reliably

ANGLE = 45
TARGET_SIDE_MM = 60

DIAG = math.cos(math.radians(ANGLE))
SENSOR_ERRORS = (OSError, RuntimeError, ValueError)

_tofs = {}
_xshut = {}
_raw = {"front": None, "left": None, "right": None}
_last = {"front": None, "left": None, "right": None}
_seq = {"front": 0, "left": 0, "right": 0}
_ok = {"front": False, "left": False, "right": False}
_thread_running = False


def _front_mm(raw):
    if raw >= NOTHING_SEEN_MM:
        return None
    distance = raw - SENSORS["front"][2]
    return None if distance > FRONT_NO_WALL_MM else distance


def _side_mm(raw, name):
    if raw >= NOTHING_SEEN_MM:
        return None
    perpendicular_distance = (raw - SENSORS[name][2]) * DIAG
    return None if perpendicular_distance > SIDE_NO_WALL_MM else perpendicular_distance


def _start_sensor(i2c, name, pin, addr):
    for attempt in range(INIT_RETRIES):
        try:
            _xshut[name].value(0)
            time.sleep_ms(RESET_DELAY_MS)
            _xshut[name].value(1)
            time.sleep_ms(RESET_DELAY_MS)

            tof = VL53L0X(i2c, io_timeout_s=IO_TIMEOUT_S)
            tof.set_address(addr)
            tof.measurement_timing_budget = TIMING_BUDGET
            tof.start_continuous()

            _tofs[name] = tof
            _ok[name] = True
            return True
        except SENSOR_ERRORS as e:
            print("sensor", name, "attempt", attempt + 1, "failed:", e)
            _xshut[name].value(0)
            time.sleep_ms(RESET_DELAY_MS)
    _ok[name] = False
    return False


def _sensor_loop():
    global _thread_running
    _thread_running = True
    while _thread_running:
        for name, tof in _tofs.items():
            if not _ok[name]:
                continue
            try:
                if tof.data_ready:
                    raw = tof.range
                    _raw[name] = raw
                    if name == "front":
                        _last[name] = _front_mm(raw)
                    else:
                        _last[name] = _side_mm(raw, name)
                    _seq[name] += 1
            except SENSOR_ERRORS as e:
                print("sensor", name, "read failed:", e)
                _ok[name] = False
                _last[name] = None
        time.sleep_ms(5)


def init():
    global _tofs, _xshut, _raw, _last, _seq, _ok, _thread_running

    _thread_running = False
    time.sleep_ms(30)

    _tofs = {}
    _xshut = {}
    _raw = {"front": None, "left": None, "right": None}
    _last = {"front": None, "left": None, "right": None}
    _seq = {"front": 0, "left": 0, "right": 0}
    _ok = {"front": False, "left": False, "right": False}

    i2c = I2C(I2C_ID, sda=Pin(SDA_PIN), scl=Pin(SCL_PIN), freq=I2C_FREQ)

    for name, (pin, addr, off) in SENSORS.items():
        _xshut[name] = Pin(pin, Pin.OUT, value=0)

    time.sleep_ms(RESET_DELAY_MS)

    for name, (pin, addr, off) in SENSORS.items():
        _start_sensor(i2c, name, pin, addr)

    if all(_ok.values()):
        _thread.start_new_thread(_sensor_loop, ())
        time.sleep_ms(50)

    return status()


def wait_fresh(name="front", samples=2, timeout_ms=250):
    target = _seq[name] + samples
    start = time.ticks_ms()
    while _seq[name] < target and _ok[name]:
        if time.ticks_diff(time.ticks_ms(), start) > timeout_ms:
            break
        time.sleep_ms(5)
    return _last[name]


def flush(samples=2, timeout_ms=250):
    for name in ("front", "left", "right"):
        wait_fresh(name, samples=samples, timeout_ms=timeout_ms)
    return read()


def read():
    return dict(_last)


def raw_values():
    return dict(_raw)


def walls():
    return {name: _last[name] is not None for name in _last}


def centring_error():
    l = _last["left"]
    r = _last["right"]
    if l is not None and r is not None:
        return (l - r) / 2
    return 0


def status():
    return dict(_ok)