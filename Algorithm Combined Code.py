from machine import Pin
Pin("LED", Pin.OUT).on()
import time
import sensor
from driving import robot

SIZE = 12

NORTH = 0
EAST = 1
SOUTH = 2
WEST = 3

DX = [0, 1, 0, -1]
DY = [1, 0, -1, 0]

CENTRE = [(5, 5), (5, 6), (6, 5), (6, 6)]

# Where the mouse starts, counted from the bottom-left cell (it must face "north")
START_X = 0
START_Y = 0
# True = always turn into an unexplored side opening. False = shortest route only
TURN_AT_GAPS = True
x = START_X
y = START_Y

heading = NORTH

walls = [
    [[False, False, False, False] for _ in range(SIZE)]
    for _ in range(SIZE)
]

open_edges = [
    [[False, False, False, False] for _ in range(SIZE)]
    for _ in range(SIZE)
]

visited = [[False for _ in range(SIZE)] for _ in range(SIZE)]
distance = [[255 for _ in range(SIZE)] for _ in range(SIZE)]

def set_boundary_walls():
    for i in range(SIZE):
        walls[i][0][SOUTH] = True
        walls[i][SIZE - 1][NORTH] = True
    for j in range(SIZE):
        walls[0][j][WEST] = True
        walls[SIZE - 1][j][EAST] = True

def mark_open(cx, cy, direction):
    open_edges[cx][cy][direction] = True
    walls[cx][cy][direction] = False

    nx = cx + DX[direction]
    ny = cy + DY[direction]

    if 0 <= nx < SIZE and 0 <= ny < SIZE:
        opp = (direction + 2) % 4
        open_edges[nx][ny][opp] = True
        walls[nx][ny][opp] = False

def set_wall(cx, cy, direction, has_wall):
    if open_edges[cx][cy][direction]:
        return

    if cx == 0 and direction == WEST:
        has_wall = True
    elif cx == SIZE - 1 and direction == EAST:
        has_wall = True
    elif cy == 0 and direction == SOUTH:
        has_wall = True
    elif cy == SIZE - 1 and direction == NORTH:
        has_wall = True

    walls[cx][cy][direction] = has_wall

    nx = cx + DX[direction]
    ny = cy + DY[direction]

    if 0 <= nx < SIZE and 0 <= ny < SIZE:
        walls[nx][ny][(direction + 2) % 4] = has_wall

def force_wall(cx, cy, direction):
    if open_edges[cx][cy][direction]:
        log("Ignored false wall on known open edge:", cx, cy, direction)
        return

    nx = cx + DX[direction]
    ny = cy + DY[direction]

    if 0 <= nx < SIZE and 0 <= ny < SIZE:
        opp = (direction + 2) % 4
        walls[nx][ny][opp] = True
        open_edges[nx][ny][opp] = False

def log(*args):
    line = " ".join(str(a) for a in args)
    print(line)
    with open("log.txt", "a") as f:
        f.write(line + "\n")

def can_move(cx, cy, direction):
    if walls[cx][cy][direction]:
        return False

    nx = cx + DX[direction]
    ny = cy + DY[direction]

    if nx < 0 or nx >= SIZE or ny < 0 or ny >= SIZE:
        return False

    return True

def update_walls():
    visited[x][y] = True

    # Use the walls recorded during the last drive; read live only at the start
    detected = robot.last_cell_walls
    if detected is None:
        sensor.flush(6)
        detected = sensor.walls()
    log("pos", x, y, "heading", heading, "walls:", detected, "raw:", sensor.read())

    for name, offset in (("front", 0), ("left", 3), ("right", 1)):
        direction = (heading + offset) % 4
        set_wall(x, y, direction, detected[name])
        if walls[x][y][direction] and not detected[name]:
            log("WARNING:", name, "is open but the map says it is the maze edge. Check START_X, START_Y and SIZE")

def flood_fill():
    for i in range(SIZE):
        for j in range(SIZE):
            distance[i][j] = 255

    queue = []

    for tx, ty in CENTRE:
        distance[tx][ty] = 0
        queue.append((tx, ty))

    index = 0

    while index < len(queue):
        cx, cy = queue[index]
        index += 1

        for direction in range(4):
            if can_move(cx, cy, direction):
                nx = cx + DX[direction]
                ny = cy + DY[direction]
                new_distance = distance[cx][cy] + 1

                if new_distance < distance[nx][ny]:
                    distance[nx][ny] = new_distance
                    queue.append((nx, ny))

def choose_direction():
    if TURN_AT_GAPS:
        unvisited = []
    for direction in (heading, (heading + 1) % 4, (heading + 3) % 4):
        if can_move(x, y, direction) and not visited[x + DX[direction]][y + DY[direction]]:
            unvisited.append(direction)
    if unvisited:
        return min(unvisited, key=lambda d: distance[x + DX[d]][y + DY[d]])

    best_direction = None
    best_score = 999999
    
    for turn_cost, offset in ((0, 0), (1, 1), (1, 3), (2, 2)):
        direction = (heading + offset) % 4
        if can_move(x, y, direction):
            nx = x + DX[direction]
            ny = y + DY[direction]

            visit_penalty = 250 if visited[nx][ny] else 0
            centre_bias = abs(nx - 5.5) + abs(ny - 5.5)
            score = (distance[nx][ny] * 100) + visit_penalty + int(centre_bias * 5) + turn_cost

            if score < best_score:
                best_score = score
                best_direction = direction

    if best_direction is None:
        return (heading + 2) % 4

    return best_direction

def turn_to(direction):
    global heading

    difference = (direction - heading) % 4
    if difference == 0:
        return True

    log("turn from", heading, "to", direction)
    if difference == 1:
        success = robot.right()
    elif difference == 2:
        success = robot.turn_around()
    else:
        success = robot.left()

    heading = direction
    return success

def move_forward():
    global x, y

    cells_moved = robot.forward_to_junction()
    log("moved", cells_moved, "cell(s)")

    if cells_moved == 0:
        force_wall(x, y, heading)
        return

    mark_open(x, y, heading)
    x = max(0, min(SIZE - 1, x + DX[heading]))
    y = max(0, min(SIZE - 1, y + DY[heading]))

def main():
    time.sleep(3)
    log("--- new run ---")
    status = sensor.init()
    log("sensors:", status)
    if not all(status.values()):
        log("A sensor failed to start")
        return

    set_boundary_walls()

    try:
        while True:
            update_walls()
            flood_fill()

            if (x, y) in CENTRE:
                log("Maze centre reached!")
                break

            # --- ADD tried_dirs RIGHT HERE ---
            tried_dirs = set()

            # Try up to 4 directions until the front sensor confirms an open path
            for _ in range(4):
                direction = choose_direction()
                if direction in tried_dirs:
                    candidates = [d for d in range(4) if d not in tried_dirs and can_move(x, y, d)]
                    if not candidates:
                        break
                    direction = min(candidates, key=lambda d: distance[x + DX[d]][y + DY[d]])
                tried_dirs.add(direction)
                # ---------------------------------

                if not turn_to(direction):
                    log("Turn timed out, stopping")
                    return

                time.sleep(0.15)  # let the mouse settle
                sensor.flush(4)   # wait for fresh readings
                front = sensor.read()["front"]
                log("heading", heading, "front:", front)

                if front is None or front > 70:
                    break
            else:
                log("Boxed in: every direction reads as a wall")
                break

            move_forward()

    except Exception as e:
        log("CRASH:", repr(e))

    finally:
        robot.stop_both()

if __name__ == "__main__":
    main()

