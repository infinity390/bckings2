import numpy as np

# name: (parent, male offset in metres, (xmin,xmax), (ymin,ymax), (zmin,zmax))
JOINTS = {
 "hips": (None,(0,.95,0),(-180,180),(-180,180),(-180,180)),
 "spine": ("hips",(0,.08,0),(-30,70),(-40,40),(-30,30)),
 "chest": ("spine",(0,.17,0),(-20,40),(-35,35),(-25,25)),
 "neck": ("chest",(0,.27,0),(-40,50),(-60,60),(-30,30)),
 "head": ("neck",(0,.08,0),(-30,30),(-40,40),(-25,25)),
}
for s, k in (("l", 1), ("r", -1)):   # +x is the character's left
    zs = (-20,170) if k > 0 else (-170,20)
    zh = (-25,70) if k > 0 else (-70,25)
    JOINTS.update({
     f"shoulder_{s}": ("chest",(.20*k,.21,0),(-180,60),(-90,90),zs),
     f"elbow_{s}": (f"shoulder_{s}",(0,-.29,0),(-145,0),(-90,90),(-5,5)),
     f"wrist_{s}": (f"elbow_{s}",(0,-.26,0),(-70,70),(-90,90),(-30,30)),
     f"fingers_{s}": (f"wrist_{s}",(0,-.085,0),(-20,20),(-10,10),(-90,90)),
     f"hip_{s}": ("hips",(.095*k,-.02,0),(-120,40),(-45,45),zh),
     f"knee_{s}": (f"hip_{s}",(0,-.43,0),(0,150),(-5,5),(-5,5)),
     f"ankle_{s}": (f"knee_{s}",(0,-.43,0),(-35,50),(-20,20),(-20,20)),
    })

def matrix(offset, angles):
    x, y, z = np.radians(angles)
    c, s = np.cos, np.sin
    rx = np.array([[1,0,0],[0,c(x),-s(x)],[0,s(x),c(x)]])
    ry = np.array([[c(y),0,s(y)],[0,1,0],[-s(y),0,c(y)]])
    rz = np.array([[c(z),-s(z),0],[s(z),c(z),0],[0,0,1]])
    m = np.eye(4)
    m[:3,:3] = rz @ ry @ rx
    m[:3,3] = offset
    return m
