# BCKings2

**BCKings2** is an experimental 3D first-person game built with Python, GLFW and OpenGL. It combines on-foot exploration, a large procedural world, vehicles, aircraft, an airport, wildlife and weapons in one continuous environment.

The game window is titled **College**. The project is an evolving personal game-engine and world-building experiment.

> **Content notice:** This project contains adult nudity and sexualized character content. Intended for adults (18+) only.

## Features

### 🌍 Explore a Large World
- First-person movement with walking, running, swimming and diving.
- A college campus with multi-floor buildings, classrooms, corridors, gates and interactive doors.
- Procedural outdoor terrain with hills, roads, coastline, beaches, forests and open water.
- An Antarctic region with ice terrain, snow and penguins.
- The Great Tower: a 30-floor structure with themed floors, stairs, a lift and rooftop access.

### ✈️ Travel by Land, Sea and Air
- **Cars:** Enter, drive, steer, brake and use the handbrake.
- **Aircraft:** Fly a propeller aircraft with throttle, pitch, roll and rudder controls.
- **Ships:** Navigate along the coastline with throttle, rudder and docking.
- **Skyport:** An airport environment with a terminal, control tower, radar, runway, hangars, parked aircraft, airliners and a car park.

### 🦌 Wildlife and Characters
- Procedurally generated human characters.
- Skeletal hierarchy and character animation.
- Character behaviour and animation updates.
- Deer with roaming behaviour.
- Penguins in the Antarctic region.

### ⚔️ Weapons and Effects
- Pistol.
- Rifle.
- Mjölnir.
- Aiming, ammunition, reloading and firing effects.
- Projectile behaviour and lightning effects.

### 🎮 Rendering and Capture
- Custom OpenGL renderer using GLSL shaders.
- Procedural meshes and geometry.
- Lighting, fog and animated water.
- Shadow mapping.
- Screenshot capture.
- Automatic MP4 gameplay recording using H.264 encoding.

## Requirements

- Python 3.9+
- GLFW
- PyOpenGL
- NumPy
- Pillow
- PyAV
- A desktop environment with a compatible OpenGL driver.

Install dependencies:

```bash
python -m pip install glfw PyOpenGL numpy Pillow av
```

## Installation and Running

```bash
git clone https://github.com/infinity390/bckings2.git
cd bckings2
python main.py
```

The game launches in fullscreen mode.

## Controls

### On Foot

| Key | Action |
|---|---|
| W / A / S / D | Movement |
| Shift | Run |
| Mouse | Look around |
| Left Click | Fire |
| Right Click | Aim |
| 1 / 2 / 3 | Select weapon |
| R | Reload / Recall Mjölnir |
| G | Enter / Exit vehicle |
| V | Toggle chase camera |
| P | Save screenshot |
| E | Interact with objects |
| Q | Descend / Tower lift |
| Space | Rise while swimming |
| Esc | Release mouse cursor |
| Click after Esc | Recapture mouse |
| X | Exit game |

### Aircraft

| Key | Action |
|---|---|
| G | Enter / Exit aircraft |
| W / S | Throttle |
| Arrow Keys | Pitch and roll |
| A / D | Rudder |
| Space / B | Brake |
| V | Toggle cockpit / chase view |
| F / Left Click | Fire while airborne |
| R | Reset aircraft |

### Car

| Key | Action |
|---|---|
| G | Enter / Exit |
| W / S | Accelerate / Brake |
| A / D | Steering |
| Space | Handbrake |
| V | Chase camera |
| R | Reset car |

### Ship

| Key | Action |
|---|---|
| G | Board / Leave helm |
| W / S | Throttle |
| A / D | Rudder |
| Mouse | Look around |
| V | Chase camera |
| J | Step ashore near the ice |

### Swimming

| Key | Action |
|---|---|
| WASD | Swim |
| Shift | Swim faster |
| Q / Ctrl | Dive |
| Space | Rise |
| G | Climb aboard nearby ship |

### Tower

| Key | Action |
|---|---|
| E | Go up one floor |
| Q | Go down one floor |
| Shift + E | Go to top floor |
| Shift + Q | Go to ground floor |

## Gameplay Recording

Gameplay recording starts automatically when the game launches.

Output:

```text
recording.mp4
```

The recording system uses:
- H.264 video encoding.
- 60 FPS target.
- CRF 18 quality setting.
- Background encoding to reduce gameplay interruption.
- Frame timestamps to preserve gameplay timing.

The recorder captures the rendered back buffer before presentation. Encoding runs on a separate worker thread.

Recording performance depends on GPU readback speed, resolution and hardware.

Press **P** to save a screenshot as:

```text
scene.png
```

## Project Structure

```text
bckings2/
├── main.py
├── record.py
├── aircraft.py
├── airport.py
├── arena_building.py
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
    ├── animations.py
    └── girl2.py
```

### Module Descriptions

| Module | Responsibility |
|---|---|
| `main.py` | Main game loop, input, camera and rendering |
| `record.py` | Asynchronous MP4 recording |
| `aircraft.py` | Aircraft and flight mechanics |
| `airport.py` | Airport environment and infrastructure |
| `arena_building.py` | College campus and building |
| `car.py` | Car physics and driving |
| `forest.py` | Forest generation and wildlife |
| `hills.py` | Terrain and hills |
| `ice.py` | Antarctic environment and penguins |
| `mjolnir.py` | Mjölnir model and mechanics |
| `oak.py` | Procedural tree generation |
| `sea.py` | Water, coastline and ship |
| `tower.py` | Tower, floors and lift |
| `weapons.py` | Weapon mechanics |
| `human/` | Character models, skeletons and animations |

## Technical Details

- Python-based game architecture.
- GLFW for window management and input.
- PyOpenGL for graphics rendering.
- GLSL shaders for rendering.
- NumPy for numerical operations.
- Procedural mesh generation.
- OpenGL vertex buffers.
- Depth-texture shadow mapping.
- Animated water and lighting.
- PyAV for H.264 video encoding.

Most environment and character geometry is generated procedurally.

## Project Status

BCKings2 is an experimental game under active development.

Features, controls, world layout, performance and compatibility may change. The project is not yet a packaged commercial release.

## License

No license file is currently provided. All rights are reserved by the copyright holder unless a license is added.

## Screenshots

<img width="1280" height="749" alt="image" src="https://github.com/user-attachments/assets/708b411f-770a-49e1-a41b-440a66582cd7" />

<img width="1280" height="749" alt="image" src="https://github.com/user-attachments/assets/cba1ac1c-472c-44e6-b2b7-a66436ce4ce5" />

---

**BCKings2 - Explore. Fly. Drive. Sail. Build.**
