import numpy as np
import sys
x = np.loadtxt(sys.argv[1], delimiter=",")
d = x - x.mean(axis=0)
print(np.sum(d*d), np.max(np.abs(d)))
