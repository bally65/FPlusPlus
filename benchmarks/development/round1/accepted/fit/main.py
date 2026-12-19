import sys
import numpy as np
x, y = np.loadtxt(sys.argv[1], delimiter=",").T
dx = x - x.mean()
slope = dx @ (y - y.mean()) / (dx @ dx)
offset = y.mean() - slope * x.mean()
print(slope, offset, np.sum((y - slope*x - offset)**2))
