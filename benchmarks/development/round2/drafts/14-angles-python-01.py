import sys
import numpy as np
x, y = np.loadtxt(sys.argv[1], delimiter=",", ndmin=2).T
dot = x @ y
print(dot, dot / np.linalg.norm(x) / np.linalg.norm(y), np.sum((x-y)**2))
