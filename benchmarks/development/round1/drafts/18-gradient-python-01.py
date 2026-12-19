import sys
import numpy as np
a = np.loadtxt(sys.argv[1], delimiter=",")
dx = a[1:-1,2:] - a[1:-1,:-2]
dy = a[2:,1:-1] - a[:-2,1:-1]
g = dx**2 + dy**2
print(g.sum(), g.max(), (g > 100).sum())
