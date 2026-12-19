import numpy as np
import sys
t, x = np.loadtxt(sys.argv[1], delimiter=",").T
areas = 0.5 * np.diff(t) * (x[:-1] + x[1:])
print(areas.sum(), areas.sum() / (t[-1]-t[0]), np.abs(areas).sum())
