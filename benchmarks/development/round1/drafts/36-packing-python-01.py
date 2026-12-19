import sys
dp = [0]*38
with open(sys.argv[1]) as f:
    for line in f:
        w, v = map(int, line.split(","))
        for j in range(37, w-1, -1):
            dp[j] = max(dp[j], dp[j-w]+v)
print(dp[37])
