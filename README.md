# BCKings2

**BCKings2** is an experimental 3D first-person game built with Python, GLFW and OpenGL. It features a large explorable environment with procedural geometry, on-foot exploration, vehicles, aircraft, a drivable ship, wildlife and weapons.

The current game window is titled **College**.

> **Content notice:** This project contains adult nudity and sexualized character content. It is intended for adults (18+) and is not suitable for minors.

## Features

- **First-person exploration** - walk, run, swim and dive through a connected environment.
- **College campus** - a three-floor college building with classrooms, corridors, stairs, gates and interactive doors.
- **Large outdoor world** - procedural hills, roads, coast, beach, forest, ponds and open water.
- **Wildlife** - roaming deer, grazing behaviour and penguins in the Antarctic region.
- **The Great Tower** - a 30-floor tower with themed interiors, stairs, a lift and a roof deck.
- **Aircraft** - board and fly a propeller aircraft with cockpit and chase-camera views.
- **Cars** - drive with steering, braking and a handbrake.
- **Ship** - board and pilot a ship along the coast.
- **Weapons** - pistol, rifle and Mjölnir, with aiming, ammunition, reloading and firing effects.
- **Procedural human character** - generated character geometry, a joint hierarchy, animations and proximity-triggered behaviour.
- **Custom OpenGL rendering** - shaders, lighting, fog, water effects and shadow mapping.
- **Screenshot capture** - save the current scene to `scene.png`.

Most environment and character geometry is generated procedurally in Python.

## Requirements

- Python 3
- GLFW
- PyOpenGL
- NumPy
- Pillow
- A desktop environment with a working OpenGL driver

Install dependencies:

```bash
python -m pip install glfw PyOpenGL numpy Pillow
```

## Run

```bash
git clone https://github.com/infinity390/bckings2.git
cd bckings2
python main.py
```

Run from the repository root so Python can import the game modules.

## Controls

### On foot

| Input | Action |
|---|---|
| WASD | Move |
| Shift | Run |
| Mouse | Look around |
| Left mouse | Fire |
| Right mouse | Aim |
| 1 / 2 / 3 | Select pistol / rifle / Mjölnir |
| R | Reload or recall Mjölnir |
| G | Enter or leave a nearby vehicle |
| V | Toggle chase camera |
| P | Save screenshot |
| E | Interact with doors or tower lift |
| Q | Descend in water or use tower lift |
| Space | Rise while swimming |
| Esc | Release cursor; press again to close |

### Aircraft

| Input | Action |
|---|---|
| G | Board / leave aircraft |
| W / S | Throttle |
| Arrow keys | Pitch and roll |
| A / D | Rudder |
| Space / B | Brake |
| V | Toggle cockpit / chase view |
| F / left mouse | Fire while airborne |
| R | Reset aircraft |

Land and stop before leaving the aircraft.

### Car

| Input | Action |
|---|---|
| G | Enter / leave |
| W / S | Accelerate / brake or reverse |
| A / D | Steer |
| Space | Handbrake |
| V | Toggle chase camera |
| R | Reset car |

### Ship

| Input | Action |
|---|---|
| G | Board / leave helm |
| W / S | Throttle |
| A / D | Rudder |
| Mouse | Look around |
| V | Toggle chase camera |
| J | Step ashore near the ice |

### Swimming

| Input | Action |
|---|---|
| WASD | Swim |
| Shift | Swim faster |
| Q / Ctrl | Dive |
| Space | Rise |
| G | Climb aboard the nearby ship |

Press **P** to capture a screenshot. The image is saved as `scene.png` in the working directory.

## Project structure

```text
bckings2/
├── main.py
├── arena_building.py
├── aircraft.py
├── car.py
├── forest.py
├── hills.py
├── ice.py
├── mjolnir.py
├── oak.py
├── sea.py
├── tower.py
├── weapons.py
└── human/
    ├── __init__.py
    ├── body.py
    ├── human.py
    ├── skeleton.py
    └── animations.py
```

| Module | Responsibility |
|---|---|
| `main.py` | Game loop, input, camera and rendering |
| `arena_building.py` | College campus and building geometry |
| `aircraft.py` | Aircraft model and flight mechanics |
| `car.py` | Car model and driving mechanics |
| `forest.py` | Forest generation and deer |
| `hills.py` | Terrain and sky |
| `ice.py` | Antarctic terrain and icebergs |
| `sea.py` | Coast, water and ship |
| `tower.py` | Tower, interiors, lift and collision |
| `weapons.py` | Weapons and firing behaviour |
| `mjolnir.py` | Mjölnir model and mechanics |
| `human/` | Procedural character, skeleton and animations |

## Technical notes

- World meshes are generated in Python and uploaded to OpenGL vertex buffers.
- The main renderer uses GLSL shaders.
- Geometry uses a custom vertex format containing position, normal and colour.
- The human subsystem uses NumPy and OpenGL compatibility functions.
- A 4096 × 4096 depth texture is used for shadow mapping.
- No separate asset download or build step is currently required.

## Project status

BCKings2 is a work in progress and should be considered an experimental game prototype. Features, controls, performance and compatibility may change during development. There is currently no packaged installer or formal release.

## License

No license file is currently provided. All rights are reserved by the copyright holder unless a license is added. Contact the author before redistributing or reusing the code.

## Game Screenshots

<img width="1280" height="749" alt="scene" src="https://github.com/user-attachments/assets/874001a9-1451-46de-bed0-03ca63761a14" />
<img width="1280" height="749" alt="scene2" src="https://github.com/user-attachments/assets/87c0fea5-388a-4537-8bd2-859c97a75f31" />

