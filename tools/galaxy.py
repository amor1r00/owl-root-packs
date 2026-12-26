#!/usr/bin/env python3
"""A whole example: a galaxy with two arms, a planet with a ring, and a signal between them.

    python3 galaxy.py        writes galaxy.owlpack

Then, in OWL ROOT: Extensions, the menu with three dots, Install from a file.
"""
import math
import random

from owl_backdrop import CELL, Scene

random.seed(7)  # the same galaxy every time
s = Scene("مجرة وكوكب", name_en="Galaxy and planet")

# Group 0: the arms. Stars lie thick along two spirals, warm in the middle and in the colour of
# the user's theme outside. Points in the accent colour need a group of their own: that is 1.
for i in range(9000):
    r = random.random() ** 0.6 * 2.3
    arm = math.pi * random.randrange(2)
    a = r * 2.1 + arm + random.gauss(0, 0.30 / (r + 0.35))
    at = (r * math.cos(a), random.gauss(0, 0.05 + 0.10 * math.exp(-r * 2)), r * math.sin(a))
    size = 0.7 + random.random() ** 6 * 2.2
    if r < 0.75:
        s.point(at, colour=(1, 0.80 - r * 0.25, 0.52 - r * 0.3), size=size, strength=0.9, group=0)
    else:
        s.point(at, light=1.0, white=random.random() * 0.5, size=size, strength=0.35 + random.random() * 0.6, group=1)

# Group 2: a planet. Its points know which way they look (normal), so it is round and solid.
R, step = 0.42, 0.030
for j in range(int(math.pi * R / step)):
    lat = (j + 0.5) * step / R - math.pi / 2
    around = max(1, int(2 * math.pi * R * math.cos(lat) / step))
    for i in range(around):
        a = 2 * math.pi * i / around
        n = (math.cos(lat) * math.cos(a), math.sin(lat), math.cos(lat) * math.sin(a))
        band = 0.5 + 0.5 * math.sin(lat * 14 + math.sin(a * 2) * 0.8)
        s.point([v * R for v in n], colour=(0.55 + band * 0.4, 0.42 + band * 0.2, 0.75), size=step / CELL * 1.08, strength=1.2, normal=n, group=2)
for i in range(900):
    a, r = random.random() * 2 * math.pi, random.uniform(0.58, 0.86)
    s.point((r * math.cos(a), 0, r * math.sin(a)), colour=(0.95, 0.85, 0.7), size=0.8, strength=0.7, normal=(0, 1, 0.2), group=2)

# Group 3: a signal that travels from the planet to the heart of the galaxy, in a bow.
for i in range(40):
    s.travel((1.4, 0.74, 0.4), (0, 0, 0), bend=(0, 0.35, 0.25), turn=i * 0.006, white=0.6, size=1.9 - i * 0.03, strength=1.6 * (1 - i / 40), letter="01"[i % 2], group=3)
s.flow(3, seconds=6)

s.move(0, "spin", "y", 0.05)
s.move(1, "spin", "y", 0.05)
s.move(2, "shift", 1.4, 0.74, 0.4)
s.move(2, "turn", "z", 0.35)
s.move(2, "spin", "y", 0.25)
s.view(far=4.6, tilt=0.55, sides=True, wide=1.6)

if __name__ == "__main__":
    print("Wrote", s.save("galaxy.owlpack", id="example.galaxy", publisher="Example", about_ar="مجرة بذراعين وكوكب حوله حلقة، وإشارة تعبر بينهما.", about_en="A galaxy with two arms, a ringed planet, and a signal that crosses between them."))
