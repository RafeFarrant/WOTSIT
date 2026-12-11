import time
import sensor
import driving

FORWARD_SPEED = 20
TURN_SPEED = 23
SETTLE_MS = 50

def init():
    sensor_status = sensor.init()

    for name, working in sensor_status.items():
        if not working:
            raise RuntimeError(
                "Sensor initialisation failed: " + name
            )

def getWalls():
    sensor_status = sensor.status()

    for name, working in sensor_status.items():
        if not working:
            raise RuntimeError(
                "Sensor failure: " + name
            )

    if driving.robot.last_cell_walls is not None:
        walls = dict(driving.robot.last_cell_walls)
        driving.robot.last_cell_walls = None
        return walls

    return sensor.walls()

def wallFront():
    return sensor.read().get("front") is not None

def wallLeft():
    return sensor.read().get("left") is not None

def wallRight():
    return sensor.read().get("right") is not None

def moveForward():
    if wallFront():
        return 0

    cells_moved = driving.robot.forward_to_junction(FORWARD_SPEED)
    sensor.flush(3)
    return cells_moved

def turnLeft():
    driving.robot.left(TURN_SPEED)
    time.sleep_ms(SETTLE_MS)
    sensor.flush(4)  # Guarantee fresh front reading after turn

def turnRight():
    driving.robot.right(TURN_SPEED)
    time.sleep_ms(SETTLE_MS)
    sensor.flush(4)  # Guarantee fresh front reading after turn

def turnAround():
    driving.robot.turn_around(TURN_SPEED)
    time.sleep_ms(SETTLE_MS)
    sensor.flush(4)

def stop():
    driving.robot.stop_both()

def setText(x, y, text):
    pass

def setColor(x, y, color):
    pass
