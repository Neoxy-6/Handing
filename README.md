<p align="center">
  <img src="assets/icon/handing.png" width="96" alt="Handing icon">
</p>

<h1 align="center">Handing</h1>

<b><p align="center">Control your Windows PC with hand gestures and a webcam.</p></b>

Handing runs in the system tray.  
It watches your hand through an ordinary webcam and turns the gestures you teach it into mouse movement, clicks, scrolling, key presses and macros.  
You can lean back while you watch videos, scroll Reels or read, and still control the PC without reaching for the mouse or keyboard.

## Demo

| Move the cursor | Drag a window |
|---|---|
| <img src="docs/demo/cursor.gif" width="400" alt="moving the cursor"> | <img src="docs/demo/drag.gif" width="400" alt="dragging a window"> |
| **Click** | **Custom gesture** |
| <img src="docs/demo/click.gif" width="400" alt="clicking"> | <img src="docs/demo/record.gif" width="400" alt="recording a gesture"> |

## Features

- **Custom gestures.** Record a few seconds of any hand pose and give it a name. Recognition uses k-nearest neighbours on the hand's shape, so no training step or GPU is needed.
- **Modes per gesture.**

  | Mode | What it does |
  |---|---|
  | `mouse` | Moves the cursor. The `relative` style works like a touchpad. The `joystick` style works like a stick: the farther you push from a center circle, the faster the cursor moves. |
  | `drag` | Holds the left button while you move. |
  | `scroll` | Moves your hand up or down to turn the mouse wheel. |
  | `trigger` | Fires an action when you swipe left, right, up or down. |
  | `action` | Runs a key combo, a click or a macro, once or repeatedly while you hold the gesture. |
  | `lock` | Pauses control until you show the unlock gesture. |

- **Gamepad mode.** Both hands become a virtual Xbox controller for any game that supports one. Each palm drives a stick, and gestures hold buttons and triggers, with optional repeat.
- **VR mode** (experimental). Both arms become SteamVR controllers through VMT, with no headset and no VR controllers. Arm reach toward the camera sets depth, gestures hold the trigger, grip and buttons, and turning your head turns the view.
- **Left and right hand.** A gesture can do something different on each hand (`fist@left`, `fist@right`), and you can limit control to one hand.
- **Macros.** Chain key taps, holds, typed text, waits, clicks, moves and scrolls.
- **Rotation alignment** (optional). Turns poses upright before comparing them, so a gesture still matches when you tilt your hand. Handing warns you when this would merge two of your gestures.
- **Stable output.** A hysteresis filter stops brief misreads from switching gestures, and a One Euro filter keeps the cursor smooth without lag.
- **Safety.**
  - Output starts **off**. Press `Ctrl+Alt+Q` to turn it on or off. The same hotkey is the emergency stop: it also cancels running macros and releases any held keys or buttons.
  - You can set Handing to lock itself when no hand is seen for a while.
- **Lightweight.** A typical PC runs at about 28 fps, with about 7 ms per detection, about 1% CPU and about 155 MB of RAM. When no hand is in view, Handing lowers its frame rate.

## Install

Requires Python 3.10 or later on Windows.

```powershell
git clone https://github.com/Neoxy-6/Handing.git
cd Handing
python -m venv .venv
.venv\Scripts\pip install -e .
.venv\Scripts\handing
```

For gamepad mode, install the extra as well. It opens the ViGEmBus driver installer:

```powershell
.venv\Scripts\pip install -e .[gamepad]
```

## Usage

1. Start Handing. The preview shows the camera image and the hand landmarks.
2. Click **Start** or press `Ctrl+Alt+Q` to turn output on. The button turns red and reads **Stop** while output is on.
3. The default gestures:

   | Gesture | Mode |
   |---|---|
   | `point` | Moves the cursor with the joystick style, following the index fingertip. |
   | `fist` | Scrolls. |
   | `peace` | Left click. |

4. To make a new gesture, click **Add**, name it, and hold the pose while it records. Then click **Edit** to choose its mode.
5. Minimizing the window hides it to the tray. Closing the window quits Handing.
6. While the tutorial is on, hovering any button, option or input shows what it does. It is on at first; turn it off in **Settings / General**.

### Gamepad mode

1. Click **GAMEPAD** in the switch above the status card, or pick it from the tray menu under **Mode**. Output turns off while the mode changes.
2. Gamepad mode needs the ViGEmBus driver once. If it is missing, Handing shows the path of its installer.
3. The preview shows a stick ring for each hand. Move a palm away from its ring's center to push that stick.
4. Select a gesture and click **Edit** to choose, for each hand:
   - **Button**: held while the gesture is, like `RT` or `A`.
   - **Repeat**: press and release the button every `repeat ms` instead of holding it.
   - **Stick**: this gesture drives the stick.
5. In **Settings / Modes / GAMEPAD**:
   - **Sticks**: `always` lets a palm in view drive its stick, `gesture` only during gestures marked stick, `off` uses buttons only.
   - **Swap**: the left hand drives the right stick and the other way round.
   - Center, radius, deadzone and curve tune the feel.
6. No buttons are bound by default, since every game wants its own. `point` is marked stick on both hands.
7. `Ctrl+Alt+Q` still turns output on and off, and releases every button and stick.

### VR mode

VR mode is experimental. It lets you play SteamVR games on a normal monitor with only a webcam.

**What you need**

- [SteamVR](https://store.steampowered.com/app/250820/SteamVR/), installed from Steam.
- [VRto3D](https://github.com/oneup03/VRto3D), a SteamVR driver that acts as a headset and shows the game in a window on your monitor. Install it as its README describes.
- [Virtual Motion Tracker (VMT)](https://github.com/gpsnmeajp/VirtualMotionTracker/releases), a SteamVR driver for virtual controllers. Run `vmt_manager`, click **Install**, then **Restart SteamVR**. In the **Room Setup** tab, click **Set Room Matrix**. Allow it through the firewall if Windows asks.

**Framing**

Stand back far enough that your **head, shoulders and both elbows** are in view. Handing cannot track your arms without them, and the status card tells you what is missing.

**Steps**

1. Start SteamVR, then Handing.
2. Click **VR** in the mode switch, or pick it from the tray menu.
3. Click **Calibrate** and follow the orange text in the status card:
   1. Face the screen and hold both arms straight out to the sides.
   2. Turn your head slowly to the right, then to the left, as far as you can while still seeing the screen.
   
   Calibration is saved, so you only need it once per person. The button reads **Recalibrate** after that. It still works when you move closer to the camera afterwards.
4. Click **Start** or press `Ctrl+Alt+Q` to turn output on. Two controllers appear in SteamVR and follow your hands.

**Controls**

| You do | The game gets |
|---|---|
| Move your hand | The controller moves. Reaching toward the camera moves it forward. |
| Turn your hand | The controller turns with your palm. |
| `fist` | Grip |
| `point` | Trigger |
| `peace` | A |
| Turn your head | The right thumbstick turns left or right. A small turn does nothing, and a larger turn turns faster. Face the screen again to stop. |

Each hand presses on its own controller. Select a gesture and click **Edit** to choose its input for each hand: trigger, grip, A, B or system, with optional repeat.

**Settings / Modes / VR**

- **Shoulders** and **Height**: your shoulder width and the height of your shoulders above the floor, in meters. They set the scale of every move.
- **Arms** and **Head Turn**: calibration fills these in. You can also type them in yourself. Set all four arm values to 0 to calibrate again.
- **Port**: where VMT listens. Keep 39570 unless you changed it in VMT.

When output is off, the controllers stay where they are and every input is released.

The **Defaults** button in settings puts everything back, gesture modes, gamepad buttons and VR inputs included, and clears the VR calibration. Recorded gestures and macros stay.

Settings are saved in `%APPDATA%\Handing\config.yaml`, and your gesture samples in `%APPDATA%\Handing\gestures.npz`.