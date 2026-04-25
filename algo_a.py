# Algo A: Inefficient summation
# Output: sum of numbers from 0 to N-1

N = 20_000_000
total = 0

for i in range(N):
    total += i

print(total)
