import API

DX = [0, 1, 0, -1]     
DY = [1, 0, -1, 0]

GOAL = [(5, 5), (5, 6), (6, 5), (6, 6)]


def main():
    API.init()
    print("wall follower start")
    heading = 0
    x = 0
    y = 0
    
    for n in range (150):
        w = API.getWalls()
       
        
         
        
        if not w["right"]:
            API.turnRight()
            heading = (heading + 1) % 4
            
        elif not w["front"]:
            pass
        elif not w["left"]:
            API.turnLeft()
            heading = (heading + 3) % 4
            
        else:
            API.turnLeft()
            API.turnLeft()
            heading = (heading + 2) %4
            
        moved = API.moveForward()
        if moved:
            x = x + DX[heading]
            y = y + DY[heading]
            
            if (x, y) in GOAL:
                API.stop()
                
                return
        
            
    API.stop()
    
    
main()

