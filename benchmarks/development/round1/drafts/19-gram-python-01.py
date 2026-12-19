import sys
import numpy as np
x = np.loadtxt(sys.argv[1], delimiter=",", ndmin=2)
g = x.T @ x
off = g - np.diag(np.diag(g))
print(g.trace(), np.square(g).sum(), np.abs(off).max())
