import sys
import numpy as np
d = np.abs(np.diff(np.loadtxt(sys.argv[1]), n=2))
print(d.sum(), d @ d, d.max())
