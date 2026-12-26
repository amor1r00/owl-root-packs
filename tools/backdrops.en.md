# Moving backdrops for OWL ROOT

A moving backdrop is a scene of glowing letters behind the start page and the terminal. You describe the scene, and the application draws it. It is only data: points, colors and movements. No code of yours runs on anyone's computer, so there is nothing to compile and no permission to ask for.

## Without code

In the application, open Extensions, then the menu with three dots, then Make a moving backdrop. Choose a picture, or a 3D model (OBJ, STL or GLB). You see the result move while you change it. Then add it to your own application, or save a file to share.

## With code

Get `owl_backdrop.py`, one file for Python 3.8 or newer with nothing to install. The whole example is `galaxy.py` beside it.

```
from owl_backdrop import Scene

s = Scene("مكعب", name_en="Cube")
for x in range(-5, 6):
    for y in range(-5, 6):
        s.point((x / 8, y / 8, 0.6), normal=(0, 0, 1), size=4)
s.move(0, "sway", "y", 0.5, 0.4)
s.save("cube.owlpack", id="you.cube", publisher="You")
```

Any other language works too: write the same JSON. `owl_backdrop.py` describes every field where it writes it, and its `check` says what is wrong and where.

## The place

- The viewer stands at `far` (4.4 unless you say otherwise) and looks at the middle. `x` goes right, `y` up, and `z` toward the viewer. Seen well are `x` from -1.6 to 1.6 and `y` from -1.1 to 1.1.
- The start page shows its name above and its buttons below, so keep what matters in the middle.
- Behind a terminal the place is low and wide, and the scene stands at the right. Scenes without edges, such as a sea, say `covers` and fill the width.

## Points

| Value | Meaning |
|---|---|
| `at` | The place |
| `colour` | `"#rrggbb"`, three numbers from 0 to 1, or `"accent"` for the color of the user's theme |
| `light`, `white` | With `accent`: how bright it is, and how much white is in it |
| `size` | 1 is small, up to 12. Letters `step` apart close a surface at size `step / CELL` |
| `strength` | How clearly it shows, up to 2 |
| `letter` | One character of `GLYPHS`. Left out, any |
| `normal` | Which way the surface looks. Such a point is lit and hides what is behind it. Left out, it is loose dust |
| `group` | 0 to 7. Each group moves by itself. Accent and other colors cannot share a group |

For words in any language use `word()`. Arabic is joined and written right.

## Movements

| Movement | What it does |
|---|---|
| `spin`, axis, speed | Turns without end, in radians a second |
| `sway`, axis, how far, speed | Goes and comes |
| `turn`, axis, angle | Stands at an angle |
| `shift`, x, y, z | Stands somewhere else |
| `fall`, height, seconds | Falls slowly and begins again above |
| `march`, x, y, z, seconds | Goes that far and begins again, for corridors and roads |
| `beat`, how much, how often | Grows a little like a heart |

A group can have up to 8, applied in order. Whole groups can also do one of these: `sea` moves in waves, `flow` travels (with `travel()`), `blink` comes and goes, `typed` is written letter by letter, `scan` has a line of light, and `follow` looks at the pointer.

## Limits

They keep every computer quick and every eye safe. A file past them is refused, and the reason names the place.

- 60,000 points in a scene, 8 scenes and 2 MB in a file. 5,000 to 25,000 points are enough for most.
- Nothing flashes: at most twice a second.
- No movement is quicker than the application allows.
- A computer without a graphics card shows a still picture, so make sure the scene is beautiful at rest.

## Try it

```
python3 owl_backdrop.py check cube.owlpack
```

In the application: Extensions, the menu with three dots, Install from a file. The page shows a picture of each scene before you install.

## Publish it

Send the file to the store's repository, as `packs/<you>.<name>/1.0.0.owlpack`. The steps are in its `PUBLISHING.md`. A person of the team looks at it, then it appears in the store for everyone.

Send only what is yours. Shots of films, faces of real people, logos and characters of others, and pictures or models without a license that allows it are not accepted. An update is a new file with a higher version.
