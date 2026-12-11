import API

def main():
    API.init()
    print("wall follower start")
    heading = 0 
    
    for n in range (100):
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
            
        API.moveForward()
            
            
    API.stop()
    print("done")