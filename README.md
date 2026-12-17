# Waveshare RP2350-LCD-1.28: guide and starter code

A small round-screen dev board: Raspberry Pi RP2350 + 1.28" 240×240 round IPS LCD + 6-axis IMU + Li-ion charger.
This repo has **CircuitPython** drivers and examples (display test, lean angle, turn-by-turn arrows,
images/video), the Mac-side tools to feed them, and an untested MicroPython version of the same.

> **Tested on the board (2026-12-17), CircuitPython 11.0.0:** every example in `circuitpython/` runs.
> Confirmed: screen colours and orientation (`MADCTL = 0x08`), QMI8658 at I2C 0x6B (WHO_AM_I 0x05),
> battery pin 2.10 V = 4.2 V (×2 divider), lean stream at 20 lines/s, the full nav demo route,
> video at 15 fps (120×120) and ~16 fps max full screen.
> The generic MicroPython `RPI_PICO2` v1.29.0 build flashed but never appeared on USB, so the
> `micropython/` folder is kept for reference only and has not run on the board.

## 1. What's on the board

| Part | Detail |
|---|---|
| MCU | RP2350A: 2× Arm Cortex-M33 **or** 2× Hazard3 RISC-V, 150 MHz (overclocks to 200-300 MHz), 520 KB SRAM, FPU, DSP, 12 PIO state machines, TrustZone/secure boot |
| Flash | 4 MB QSPI NOR (no PSRAM, no SD card) |
| Display | 1.28" round IPS, 240×240, 65K colours, **GC9A01A** controller over SPI, PWM backlight, no touch on this model |
| IMU | **QMI8658** 6-axis: accelerometer ±2/4/8/16 g + gyroscope ±16…±2048 °/s, 2 interrupt pins. No magnetometer (no compass heading) |
| Power | USB-C, ETA6096 Li-ion charger, MX1.25 battery connector, battery voltage on an ADC pin |
| I/O | 1.27 mm-pitch header with the free GPIOs: UART, I2C, SPI, PWM, ADC (GP26-28) |
| Buttons | BOOT and RESET |
| Wireless | **None.** No Wi-Fi, no Bluetooth. Anything phone-related needs a cable or an add-on module (see §5) |
| Variants | RP2350-LCD-1.28 (bare) and RP2350-LCD-1.28-B (CNC metal case) |

### Pin map

From the CircuitPython board definition for this board (`waveshare_rp2350_lcd_1_28/pins.c`), also in
[`micropython/lib/board.py`](micropython/lib/board.py).

| Function | GPIO | | Function | GPIO |
|---|---|---|---|---|
| LCD DC | 8 | | IMU SDA (I2C1) | 6 |
| LCD CS | 9 | | IMU SCL (I2C1) | 7 |
| LCD CLK (SPI1 SCK) | 10 | | IMU INT1 | 23 |
| LCD DIN (SPI1 TX) | 11 | | IMU INT2 | 24 |
| LCD RST | 12 | | Battery ADC (ADC3) | 29 |
| LCD backlight (PWM) | 25 | | Free | GP0-5, GP13-22, GP26-28 |

Header positions (from Waveshare's pinout image, `800px-RP2350-LCD-1.28-details-5.jpg` on the wiki):

| H1 pin | Signal | | H2 pin | Signal |
|---|---|---|---|---|
| 1, 3, 5, 7, 9 | GP8-GP12 (used by the LCD) | | 20, 19 | GND |
| 2, 4, 6, 8, 10, 12 | GP0-GP5 (GP0 = UART0 TX, GP1 = UART0 RX) | | 18 | VSYS |
| 11, 13, 15 | GP13-GP15 | | 17 | ADC_AVDD (don't load it) |
| 14, 16 | GP6, GP7 (IMU I2C, shared) | | 16-2 even | GP23, GP22, GP21, GP20, GP19, GP18, GP17, GP16 |
| 17, 19 | SWCLK, SWDIO (debug) | | 15, 13 | BOOT, RUN |
| 18 | VSYS | | 11-1 odd | GP29, GP28, GP27, GP26, GP25, GP24 |
| 20 | GND | | | |

**There is no 3.3 V output on the header**, only VSYS (USB or battery, about 3.7-5 V).
Add-on modules need to accept 3.7-5 V on their supply pin (with their own regulator) and use 3.3 V logic.

## 2. Ways to program it

| Option | Good for | Libraries |
|---|---|---|
| **MicroPython** (this repo) | Fast experiments, no compiler, edit-and-run | Built-in `framebuf`, `machine`; drivers in `micropython/lib/`. For speed later: [russhughes/gc9a01_mpy](https://github.com/russhughes/gc9a01_mpy) (C driver with JPEG + fonts, needs a custom firmware build) or [lv_micropython](https://github.com/lvgl/lv_micropython) (LVGL) |
| **C/C++ Pico SDK** | Best performance: DMA to the display, smooth 30+ fps, LVGL UIs, using both cores | [Pico SDK 2.x](https://github.com/raspberrypi/pico-sdk), Waveshare's demo (`LCD_1in28`, `QMI8658`, `GUI_Paint`, LVGL 8 example) from the [wiki](https://www.waveshare.com/wiki/RP2350-LCD-1.28) |
| **Arduino** | Arduino libraries and familiar API | [arduino-pico core](https://github.com/earlephilhower/arduino-pico) (has RP2350 boards), `Arduino_GFX` or `TFT_eSPI` for GC9A01, `lvgl`, `SensorLib` for QMI8658 |
| **CircuitPython** | Has an official board build (11.x) with named pins | `gc9a01` display library from the CircuitPython bundle |
| Rust | If you like Rust | `embassy-rp` + `mipidsi` (GC9A01 support) |

Recommendation: **use CircuitPython** (what this repo uses and what's tested). It has an official build for
this board and a built-in display system, and the board shows up as a USB drive you save code onto.
Move the idea you keep (likely the lean-angle device) to C/Pico SDK or Arduino later if you need more speed,
BLE-module timing or battery life.

## 3. Getting code onto the board (macOS)

### a) Flash CircuitPython (once)

1. Download the build for this board:
   [`adafruit-circuitpython-waveshare_rp2350_lcd_1_28-en_US-11.0.0.uf2`](https://circuitpython.org/board/waveshare_rp2350_lcd_1_28/).
2. Put the board in BOOT mode: **hold BOOT, tap RESET, keep holding BOOT ~1 s, release**
   (or hold BOOT while plugging in). A drive called `RP2350` appears.
   If a program on the board already uses USB serial, opening its port at 1200 baud does the same with no buttons.
3. Drag the `.uf2` onto it. A few seconds later a `CIRCUITPY` drive and a `/dev/cu.usbmodem*` port appear.
4. macOS asks **"Allow accessory to connect?"** for each new USB device: click Allow,
   or the board never shows up.

The same BOOT + drag-a-`.uf2` method loads MicroPython, C/C++ and Arduino builds (or `picotool load app.uf2`).
Waveshare's factory demo can be put back the same way from their demo zip.

### b) Run an example

`code.py` on the `CIRCUITPY` drive runs at power-up and restarts every time a file on the drive is saved.
The deploy script copies `circuitpython/lib/` to the drive and makes the example you name its `code.py`:

```bash
tools/deploy.sh hello
```

Examples: `hello`, `lean_angle`, `nav`, `map_view`, `mapbox_live`, `slideshow`, `video`, `display_test`.

To see `print()` output and errors, open the serial console (Ctrl-A then K to quit):

```bash
screen /dev/cu.usbmodem* 115200
```

The Mac tools need `pyserial`. This repo keeps it in a local virtualenv:

```bash
python3 -m venv .venv && .venv/bin/pip install pyserial
```

### c) Settings, all confirmed on this board

* Screen orientation: `MADCTL = 0x08` in the init sequence in `circuitpython/lib/rp2350lcd.py`.
* SPI speed: 62.5 MHz requested in `rp2350lcd.display()`. Lower it if you ever see noise.
* Battery: `BAT_DIVIDER = 2.0` (reads 4.2 V on USB power). Fine-tune with a multimeter if needed.
* IMU: QMI8658 at I2C 0x6B; at rest the gyro reads about −6 °/s on X, which the lean calibration removes.

## 4. Repo layout

```
circuitpython/                (tested on the board)
  lib/rp2350lcd.py      display(), imu(), battery_volts(); GC9A01A init sequence
  lib/qmi8658.py        IMU driver
  lib/ui.py             text in the built-in font, polygons, circles, arcs (built-in modules only)
  lib/linereader.py     non-blocking line input from USB or UART
  examples/hello.py         IMU, temperature and battery on screen
  examples/display_test.py  colour/orientation pattern, alternating with text
  examples/lean_angle.py    lean gauge, streams JSON over USB
  examples/nav.py           turn-by-turn arrows, JSON in over USB or BLE-UART
  examples/map_view.py      heading-up route map: GPS positions in, or turn the board (gyro)
  examples/mapbox_live.py   shows Mapbox map images streamed over the USB data port
circuitpython/boot.py       enables a second USB serial port ("data") for fast binary transfers
circuitpython/assets/       files copied to the board root by deploy.sh (straour_logo.bin)
  examples/slideshow.py     shows /images/*.raw
  examples/video.py         plays /clip.rvid
micropython/                  (same examples for MicroPython; not run on the board)
tools/
  deploy.sh       copy libs + set an example as code.py
  img2rgb565.py   photo -> 240x240 .raw (needs ffmpeg)
  make_video.py   video -> .rvid (needs ffmpeg)
  send_nav.py     fake phone: sends a demo route (needs pyserial)
  send_route.py   fake phone GPS: rides a loop and streams positions to map_view
  mapbox_map.py   Mapbox Static Images -> board: test / live ride (BSD or Monas) / snapshot (needs a token)
  make_logo.py    PNG logo -> small palette file for the board (STRAOUR wordmark by default)
  read_lean.py    logs the lean stream to CSV (needs pyserial)
```

## 5. Your four ideas

### 5.1 Google-Maps-style turn arrows

The board has no radio and Google Maps has no public API for live turn-by-turn data,
so the work splits in two:

* **Phone** works out the route and sends tiny messages:
  `{"m":"right","d":250,"s":"Jl. Thamrin"}` (maneuver, metres, street).
* **Board** only draws the arrow, distance and street: [`nav.py`](circuitpython/examples/nav.py)
  draws straight / slight / turn / sharp / U-turn / roundabout / arrive.

Where the phone gets the maneuvers, in order of effort:

1. **Read Google Maps' own navigation notification** (Android `NotificationListenerService`): Maps
   puts the next turn and distance in its notification. Many smartwatch apps do this. Android only, and it
   can break when Google changes the notification.
2. **Use a navigation SDK in your own app**: Mapbox Navigation SDK, HERE SDK, or Google's Navigation SDK
   (needs a Google Maps Platform contract). Routing APIs such as OSRM, GraphHopper or Valhalla give you
   the step list for free and you do the "next maneuver" logic yourself.
3. Inside STRAOUR: you already have GPS and the route, so you can send the next step to the device.

**Heading-up map** ([`map_view.py`](circuitpython/examples/map_view.py)): the route is drawn around you
and rotates so your direction of travel points up, with a north marker on the rim and heading/speed text.
The phone sends `{"route": [[lat, lon], ...]}` once and `{"lat":…, "lon":…, "hdg":…, "v":…}` 1-5 times a second.
Without GPS, turning the board turns the map (gyroscope). Tested on the board: ~16 fps, follows every turn of
the simulated lap from `tools/send_route.py`.

```bash
tools/deploy.sh map_view && .venv/bin/python tools/send_route.py
```

**Real Mapbox map** ([`mapbox_live.py`](circuitpython/examples/mapbox_live.py) + [`tools/mapbox_map.py`](tools/mapbox_map.py)):
the Mac rides a real street route (one Mapbox Directions request; `--area bsd` (default, 17.8 km past The Breeze,
AEON Mall, ICE BSD, QBig and Ocean Park) or `--area monas`), downloads a 240×240 Mapbox Static Images map around
each position, rotated to the heading,
and sends it over a second USB serial port that `circuitpython/boot.py` turns on (press RESET once after
deploying it). Tested on the board: real Mapbox frames arrive and are acknowledged; the link itself handles ~3.5 images/s. Each image is one Mapbox API request, so `live`
sends one per second and stops after 120 by default. This only works over USB: the HM-10 is far too slow for
images, so on Bluetooth use the line-drawn `map_view` with road shapes from Mapbox instead.
The token is read from `MAPBOX_ACCESS_TOKEN` in the environment or in a git-ignored `.env` in the repo root,
and needs the `styles:tiles` scope.

Turn-by-turn on the map: the Directions request also returns the route's turns (BSD: 46). For each frame the Mac
works out the next turn and sends it with the image; the board shows a badge at the top with an arrow and the
distance, drawn straight on the map with no background box: the arrow in STRAOUR orange (`#FC5200`, from
`straour/lib/core/theme/app_theme.dart`) with a thin black edge, the distance in white with a black edge.
"straight 541m" while the next turn is more than 300 m away (`--show-turn-within`), then the turn itself
counting down, e.g. "left 100m" (the distance turns orange under 50 m). Icons: straight, slight/normal/sharp
left and right, U-turn, roundabout. The demo rides the loop lap after lap and the countdown carries across the
finish line; `--start-km` starts part-way round. `mapbox_map.py test` cycles through all nine icons without a token.

The STRAOUR wordmark sits at the bottom of the map: `tools/make_logo.py`
converts the app's `assets/brand/straour_logo_wordmark.png` into `circuitpython/assets/straour_logo.bin`
(104×32, palette with transparency), and `tools/deploy.sh` copies it to the board.

```bash
tools/deploy.sh mapbox_live && .venv/bin/python tools/mapbox_map.py live
```

Link to the phone: USB-OTG cable works for testing. For a real bike setup add a **BLE-UART module**
(HM-10, JDY-23, or nRF52 module) on GP0/GP1 and set `SOURCE = "uart"` in `nav.py`.
Drawing a real map (tiles) is possible but heavy over BLE and 4 MB flash: arrows are the right fit here.

Try it at your desk:

```bash
tools/deploy.sh nav
```

```bash
.venv/bin/python tools/send_nav.py /dev/cu.usbmodem*
```

### 5.2 Images and short video

Convert on the Mac, copy to the board, play:

```bash
python3 tools/img2rgb565.py photo.jpg logo.png -o out/
```

```bash
mkdir -p /Volumes/CIRCUITPY/images && cp -X out/*.raw /Volumes/CIRCUITPY/images/ && tools/deploy.sh slideshow
```

```bash
python3 tools/make_video.py clip.mp4 -o out/clip.rvid --size 120 --fps 15 --seconds 4
```

```bash
cp -X out/clip.rvid /Volumes/CIRCUITPY/clip.rvid && tools/deploy.sh video
```

Measured on the board: 120×120 plays at its full 15 fps; full-screen 240×240 tops out at about **16 fps**.
The bigger limit is **storage**: one full raw frame is 112 KB and the `CIRCUITPY` drive has 3 MB,
so full screen fits about 1 second and 120×120 about 6 seconds.
For longer clips: use C with JPEG frames (MJPEG + TJpgDec, ~5-10 KB a frame, 20-30 fps with DMA),
add an SD-card module on the SPI0 pins, or stream frames from the phone/PC.
For animated UI (loading spinners, logos) LVGL in C is the better tool.

### 5.3 Lean angle for STRAOUR

[`lean_angle.py`](circuitpython/examples/lean_angle.py) shows a gauge (live lean, max left/right)
and streams `{"t":…,"lean":-23.4,"maxL":-41.0,"maxR":38.2,"v":12.5}` 20 times a second.

The important physics: **you cannot get lean from the accelerometer alone.** In a steady corner,
gravity plus centripetal force points straight along the leaned bike, so the accelerometer reads
"upright" at 45° lean. The code therefore:

* integrates the **gyro roll rate** (fast and smooth, drifts slowly),
* corrects it with `lean = atan(speed × yaw_rate / g)` when the phone sends GPS speed (`{"v": 15.2}`),
* without speed, corrects it from the accelerometer only while riding straight.

In a simulated 40° corner at 72 km/h it reads 39.7-40.0° in both modes.
On a real bike expect ±2-3° once mounted well. Mount it rigidly (vibration is the enemy),
set `FORWARD` to the board axis that points forward, and keep the bike upright and still for the
1 second calibration at start-up.

How it fits STRAOUR: your app already records GPS speed, route and ride stats. The device would add
lean angle (and later g-force, wheelie/brake detection):

```
[board: IMU 100-200 Hz -> lean]  --BLE notify 10-20 Hz-->  [STRAOUR app: + GPS, time]  --> STRAOUR API
                                 <--speed 1 Hz-----------
```

* Now: USB cable to a laptop: `tools/deploy.sh lean_angle`, then
  `.venv/bin/python tools/read_lean.py /dev/cu.usbmodem* ride.csv` logs CSV
  (add `--speed 12.5` to try the GPS-corrected mode at a desk).
* Next: add a BLE module to GP0/GP1, or move to a board with BLE built in (see below).
* In the app: a BLE "lean" characteristic, merge it into the ride track by timestamp,
  show lean per corner on the map, max lean per ride, and leaderboards/challenges.

**Hardware tip:** if wireless matters (it does for nav and STRAOUR), Waveshare sells the same round
display + QMI8658 IMU form factor with an **ESP32-S3** (Wi-Fi + BLE built in), for example ESP32-S3-LCD-1.28
and ESP32-S3-Touch-LCD-1.28. The drawing code and lean math here port almost as-is.
Keep the RP2350 board for desk prototyping and the wired/BLE-module version.

### 5.4 More things to try

**Motorcycle / STRAOUR**
* Crash/fall detection: high g spike, then lying at >60° without moving → phone sends the SOS you already have.
* Braking and acceleration g-meter, wheelie/stoppie counter (pitch), cornering score per ride.
* Standalone data logger: add a GPS module (u-blox M10 on UART) → speed + position + lean on the device,
  logged to flash and synced later.
* Shift light / RPM gauge from an OBD-II/K-line adapter (needs extra hardware and a 12 V supply).
* Helmet or handlebar "ride stats" screen: speed, time, battery, next turn.

**Display / UI**
* Watch faces and gauges with LVGL (C or lv_micropython), smooth at 30-60 fps with DMA.
* Tilt-controlled games (marble maze, spirit level, Pong), digital inclinometer.
* Animated pet or status light for your desk.

**RP2350 features worth learning**
* USB device mode: make it a USB **HID** knob/mouse/media-key controlled by tilting (TinyUSB in C, `usb-device-hid` in MicroPython).
* PIO: custom protocols with no CPU load (WS2812 LEDs, extra UARTs, IR remote).
* Two cores: IMU filter on one core, display on the other.
* Switch the same board to the RISC-V cores (Pico SDK `-DPICO_PLATFORM=rp2350-riscv`).
* TinyML gesture recognition from the IMU (Edge Impulse or TFLite Micro): flick-to-switch screens.
* Low-power sleep with IMU wake-on-motion (INT1/INT2) for long battery life.

## Sources

* Product page: <https://www.waveshare.com/rp2350-lcd-1.28.htm>
* Wiki, demos, schematic: <https://www.waveshare.com/wiki/RP2350-LCD-1.28>
* CircuitPython board (pin names): <https://circuitpython.org/board/waveshare_rp2350_lcd_1_28/>
* MicroPython firmware: <https://micropython.org/download/RPI_PICO2/>
