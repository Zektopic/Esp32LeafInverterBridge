# Esp32LeafInverterBridge

[![CI](https://github.com/Zektopic/Esp32LeafInverterBridge/actions/workflows/ci.yml/badge.svg)](https://github.com/Zektopic/Esp32LeafInverterBridge/actions/workflows/ci.yml)
[![License: GPL-3.0](https://img.shields.io/badge/license-GPL--3.0-blue.svg)](LICENSE)

An ESP32-based CAN bridge that lets you fit a **110 kW or 160 kW (EM57, 2018+ "ZE1") inverter** to an
older **Nissan LEAF** or **e-NV200**. The bridge sits between the car's VCM and the inverter on the EV-CAN.
It rescales the torque request, reports the expected torque back to the VCM, and synthesises the messages
the newer inverter expects but an older car never sends. Settings are changed from a phone over Wi-Fi.

It is an ESP32 port of the Muxsan / Dala
[inverter-upgrade CAN bridge](https://github.com/dalathegreat/Nissan-LEAF-Inverter-Upgrade), created because
the original Microchip/STM32 boards were hard to source.

> [!WARNING]
> This device rewrites the torque commands of a high-voltage drivetrain. Incorrect wiring, configuration or
> firmware can cause unexpected acceleration, loss of regenerative braking, fault codes or damage to the
> vehicle. Only install it if you understand the risks, test on a lifted or stationary vehicle first, and
> check local road-legal requirements. The software is provided **without any warranty** (see [LICENSE](LICENSE)).

| Live dashboard | Settings | First login |
|---|---|---|
| <img src="docs/images/ui-phone-dashboard.png" alt="Live dashboard" width="240"> | <img src="docs/images/ui-phone-settings.png" alt="Settings" width="240"> | <img src="docs/images/ui-phone-set-password.png" alt="Forced password change" width="240"> |

*The web UI of the ESP-IDF firmware. It works on a phone over the bridge's own Wi-Fi, with no app and no
internet connection. See [`firmware-idf/README.md`](firmware-idf/README.md).*

---

## Contents

- [How it works](#how-it-works)
- [Repository layout](#repository-layout)
- [Hardware](#hardware)
- [Choosing a firmware](#choosing-a-firmware)
- [Building and flashing](#building-and-flashing)
- [Configuration](#configuration)
- [HTTP API](#http-api)
- [Reusing the CAN library](#reusing-the-can-library)
- [Testing](#testing)
- [What changed in 2.0](#what-changed-in-20)
- [Status and limitations](#status-and-limitations)
- [Credits and license](#credits-and-license)

## How it works

```mermaid
flowchart LR
    VCM["VCM / rest of EV-CAN"] <-- "VCM bus<br/>ESP32 TWAI" --> BRIDGE
    BRIDGE["ESP32 bridge<br/>leaf_can"] <-- "Inverter bus<br/>MCP2515 (SPI)" --> INV["110 / 160 kW inverter"]
    PHONE["Phone / laptop"] -. "Wi-Fi AP 192.168.4.1" .-> BRIDGE
```

Every frame is forwarded transparently in both directions. On the way through:

| Message | Direction | What the bridge does (only in **D**) |
|---|---|---|
| `0x1D4` torque request | VCM → inverter | Positive torque × drive multiplier, regen × regen multiplier, saturated to the 12-bit signal range, CRC-8 recalculated |
| `0x1DA` torque response | inverter → VCM | Replaced by the VCM's original request (so the VCM sees exactly what it asked for), CRC-8 recalculated |
| `0x11A` shifter | VCM | Read: torque is only modified in **D** |
| `0x1F2` charge status | VCM | Read: message emulation pauses while AC charging (would interrupt charging on 62 kWh cars) |
| `0x55B` SOC | VCM | Read: optional "no boost below x % SOC" fuse protection for small packs |

Synthesised towards the inverter, timed from VCM-side messages, to keep the 2018+ inverter free of DTCs
(`P3197`, `P318E`, `U1000`, `U214E`, `U215B`):

| Trigger | Generated frames |
|---|---|
| `0x284` (20 ms) | `0x355` every 40 ms |
| `0x50C` (100 ms) | `0x4B9`, `0x625`, `0x5C5`, `0x3B8` every 100 ms; `0x5EC`, `0x5EB` every 500 ms; `0x5CD` every 1 s |
| `0x603` (wake-up) | `0x605`, `0x607` |
| `0x1F2` (10 ms, off by default) | `0x1C2`, `0x108`, `0x1CB`, `0x1ED`. Keep disabled with a 62 kWh pack |

All of this lives in the hardware-independent [`lib/leaf_can`](lib/leaf_can) library, which both firmwares share.

## Repository layout

```text
.
├── lib/
│   ├── leaf_can/          Reusable EV-CAN library: frame type, IDs, CRC-8, signal codecs,
│   │                      inverter-upgrade state machine, host + differential tests
│   └── bridge_settings/   Web-UI settings model, JSON parser, NVS key map
├── firmware-idf/          ESP-IDF 6.1 firmware (recommended): web UI in main/www,
│                          REST API, QEMU end-to-end and browser tests
├── firmware/              Arduino-ESP32 firmware (PlatformIO / Arduino IDE)
├── web/                   Configuration page of the Arduino firmware (SPIFFS)
├── hardware/              Bridge board v1.0
│   ├── kicad/             KiCad 10 project
│   ├── fab/               Gerbers, parts list, positions, drawings, 3D model
│   ├── enclosure/         3D printable case, STL, STEP, FreeCAD and source
│   └── docs/              Design notes with sources, measurements
├── docs/specs/            CAN specification slides and the Leaf TX schedule
└── tools/ci_local.sh      Runs every CI job locally in containers
```

## Hardware

A ready-made board and a printable case are in [`hardware/`](hardware). Both firmwares run on it without a change.

> [!CAUTION]
> The board is new and has been **checked by software only**. Nobody has built it or tried it in a car. Test it
> on a bench with two CAN interfaces before it goes near a vehicle.

| Board | Case |
|---|---|
| ![The board at an angle](hardware/docs/images/board-3d.png) | ![The closed case](hardware/docs/images/case-closed.png) |
| **Top** | **Bottom** |
| ![Top of the board](hardware/docs/images/board-top.png) | ![Bottom of the board](hardware/docs/images/board-bottom.png) |

| | |
|---|---|
| Processor | ESP32-WROOM-32E with 4 MB flash |
| VCM side | The ESP32's own CAN controller (TWAI) and a TJA1042 transceiver |
| Inverter side | MCP2515 on SPI with an 8 MHz crystal, and a second TJA1042 |
| Supply | 12 V from the car, 9 to 16 V. Protected against reversed polarity, a 24 V jump start and spikes |
| USB-C | Loading firmware and reading the log. Switched off while the board runs in the car |
| Size | 78 x 55 mm, two layers. Case 84 x 61 x 26 mm |

**Why this supply:** car spikes are clamped at 53 V, which is more than an LM2596 (45 V) or an MP1584 (28 V) survives.
The LMR51610X takes 65 V, runs cool and costs about 0.32 USD. All decisions, with sources, are in the
[design notes](hardware/docs/design-notes.md).

### Connections

Strip 10 mm and push the wire in. For stranded wire, open the spring first: press a small flat screwdriver into the slot
above the hole. The same frees the wire again.

| Terminal | Pin | Goes to |
|---|---|---|
| **INVERTER** | H, L | EV-CAN pair on the harness side of the cut, towards the inverter |
| | G | Leave open, or the cable's shield |
| **VCM** | H, L | EV-CAN pair on the side of the VCM plug |
| | G | Leave open, or the cable's shield |
| **12V IN** | + | Permanent 12 V, through a 1 A fuse where the wire leaves the car's supply |
| | G | Chassis ground |

Keep H and L twisted up to the terminals. The bridge normally sits behind the glove box, and the
[upstream guide](https://github.com/dalathegreat/Nissan-LEAF-Inverter-Upgrade) shows where to cut. Check which wire is
H and which is L in the wiring diagram of your model year.

| Switch, button, light | Meaning |
|---|---|
| **TERM 1** | 120 ohm across the inverter side. Normally ON |
| **TERM 2** | 120 ohm across the VCM side. Normally ON |
| **RESET, BOOT** | Hold BOOT, press RESET, let go of BOOT: the ESP32 waits for firmware. USB does this by itself |
| **PWR** | 3.3 V is there |
| **STATUS** | ESP-IDF firmware: slow blink means both CAN controllers run, fast blink means one of them failed |

The cut splits the EV-CAN in two, and each half keeps one of its two end resistors. That is why the bridge normally adds
one on each side. Measure first, with the car off, the 12 V battery disconnected and the bridge not yet connected:
120 ohm between H and L means ON, 60 ohm means OFF.

### First power-up

Do this on a bench, with nothing on the CAN terminals.

1. Look for solder bridges. Measure that the test points 5V and 3V3 are not shorted to GND.
2. Connect 12 V from a supply limited to 0.3 A. PWR lights up. Expect 4.8 to 5.2 V on 5V, 3.2 to 3.4 V on 3V3, and
   less than about 0.15 A on average.
3. Connect USB-C and [load the firmware](#building-and-flashing). On Windows you may need the CH340 driver.
4. STATUS blinks slowly. Join the bridge's Wi-Fi and [set your passwords](#configuration).
5. Connect a CAN interface to each side at 500 kbit/s. Send frames both ways and check that they arrive, and that only
   the torque frames change.
6. Only then fit it in the car. Start with the wheels off the ground.

> [!IMPORTANT]
> - Never connect USB while the car is ready to drive. Some programs restart the ESP32 when they open the port.
> - If the bridge loses power, the inverter hears nothing from the VCM. Expect a fault code and a loss of drive.
> - The bridge draws roughly 75 to 100 mA all the time (calculated), about 2 Ah a day. Pull its fuse if the car stands
>   for weeks. A supply that switches off with the ignition also switches the bridge off while charging.

### Order and build it

| File in [`hardware/fab/`](hardware/fab) | For |
|---|---|
| [`gerbers.zip`](hardware/fab/gerbers.zip) | The board maker: 2 layers, 1.6 mm, 1 oz copper, lead-free HASL or ENIG |
| [`bom.csv`](hardware/fab/bom.csv), [`positions.csv`](hardware/fab/positions.csv) | Assembly. All parts are on the top side |
| [`schematic.pdf`](hardware/fab/schematic.pdf), [`assembly.pdf`](hardware/fab/assembly.pdf) | Reading and repairing |
| [`board.step`](hardware/fab/board.step) | Other CAD programs |

- Most parts carry an LCSC number. C303, Q501, Q502, R302 and the three terminals do not, so search for their maker's
  number. The terminals are easy to solder by hand.
- Check stock before you order, and check the rotation of every chip and diode in the assembler's preview.
- J201 is a spare serial header and stays empty.
- Order five boards without parts first if you want to try the case.

### Case

Two printed parts, four screws, openings for every cable and light, and a shelf where the cables are tied down.
Printing and assembly are explained in [`hardware/enclosure/`](hardware/enclosure), measurements for your own case in
[`mechanical.md`](hardware/docs/mechanical.md).

| | |
|---|---|
| ![The case from the terminal side](hardware/docs/images/case-terminals.png) | ![The parts of the case](hardware/docs/images/case-open.png) |

<details>
<summary><b>Schematic</b></summary>

![ESP32](hardware/docs/images/schematic-esp32.png)
![Power](hardware/docs/images/schematic-power.png)
![CAN](hardware/docs/images/schematic-can.png)
![USB](hardware/docs/images/schematic-usb.png)

</details>

### Pins, and building your own

Default wiring (changeable in `firmware-idf` menuconfig or `firmware/config.h`):

| Signal | ESP32 GPIO |
|---|---|
| TWAI TX → transceiver TXD | 5 |
| TWAI RX ← transceiver RXD | 4 |
| MCP2515 SCK | 26 |
| MCP2515 SI (MOSI) | 19 |
| MCP2515 SO (MISO) | 18 |
| MCP2515 CS | 15 |
| MCP2515 INT | 22 |
| Status LED | 2 |
| Sleep, VCM transceiver (board v1.0 only, not used by the firmware yet) | 16, high = asleep |
| Sleep, inverter transceiver (board v1.0 only, not used by the firmware yet) | 17, high = asleep |

You can also wire it from modules:

- ESP32 module with the on-chip **TWAI** (CAN 2.0) controller plus a 3.3 V CAN transceiver (for example SN65HVD230).
  This connects to the **VCM side** of the EV-CAN.
- **MCP2515** CAN controller with a transceiver (TJA1050 / MCP2551 or similar) on SPI. This connects to the
  **inverter**.
- 12 V → 5 V/3.3 V supply from the vehicle's 12 V system.

The MCP2515 crystal is 8 MHz by default, as on the board. 16 MHz modules are supported through the menuconfig choice or
`MCP2515_QUARTZ_HZ`. Both buses run at 500 kbit/s. The slides of the first prototype are kept in
[`Schematic.pptx`](hardware/Schematic.pptx); see [Status and limitations](#status-and-limitations) for what has and has
not been verified.

## Choosing a firmware

| | `firmware-idf/` (ESP-IDF 6.1) | `firmware/` (Arduino) |
|---|---|---|
| Recommended for | New installs | Existing Arduino users |
| CAN drivers | ESP-IDF TWAI node driver, own MCP2515 driver with fault recovery; CAN on CPU 1, network on CPU 0 | ESP-IDF legacy TWAI driver, ACAN2515 |
| Web UI | Live dashboard (WebSocket), settings, firmware update, device management; embedded in the image (20 KB gzip); captive portal | Settings page from SPIFFS (`pio run -t uploadfs`) |
| Security | Own admin password required before any change (PBKDF2 hash, sessions, lockout); Wi-Fi password changeable in the UI | Wi-Fi password; OTA password set at build time |
| Firmware update | From the UI or `curl`, image checked before flashing, automatic rollback if the new image fails its self test | ElegantOTA at `/update` |
| Diagnostics | Bus error states and counters, latency, task stacks, reset reason, crash-dump download | `/api/status` counters |
| Tested | Host tests, ~100 QEMU end-to-end checks, browser test (Playwright) | Host tests, build only |

Both read and write the same NVS keys as v1.x, so a device keeps its settings when you update or switch
between them. Both use the Arduino `default.csv` partition layout.

## Building and flashing

### ESP-IDF firmware (recommended)

Requires ESP-IDF **v6.1** (or use the official container, as below).

```bash
cd firmware-idf
idf.py menuconfig          # "LEAF inverter bridge": pins, crystal, factory Wi-Fi / admin passwords
                           # "leaf_can": torque multipliers, 0x1F2 emulation, SOC guard
idf.py build
idf.py -p /dev/ttyUSB0 flash monitor
```

Without a local ESP-IDF install:

```bash
docker run --rm -v "$PWD":/project -w /project/firmware-idf espressif/idf:v6.1.1 idf.py build
```

Later updates are installed from the web UI (**Firmware** page) or with `curl` (see
[`firmware-idf/README.md`](firmware-idf/README.md#firmware-updates)). This only works with the car in **P**,
and an image that does not bring both CAN controllers up is rolled back automatically.

### Arduino firmware

**PlatformIO** (recommended for this firmware; library versions are pinned in `platformio.ini`):

```bash
cd firmware
pio run -t upload          # firmware
pio run -t uploadfs        # web UI from ../web into SPIFFS
```

`pio run -e esp32dev` builds against Arduino-ESP32 3.3.12. `-e esp32dev-arduino2` builds against 2.0.17,
the core v1.x was developed on.

**Arduino IDE / arduino-cli**:

1. Install the ESP32 board package (3.3.x) and these libraries: **ACAN2515** 2.1.5, **ESP32Async/AsyncTCP**
   3.5.0, **ESP32Async/ESPAsyncWebServer** 3.12.1, **ElegantOTA** 3.1.7.
2. In `ElegantOTA.h`, set `#define ELEGANTOTA_USE_ASYNC_WEBSERVER 1`.
3. Copy or symlink `lib/leaf_can` and `lib/bridge_settings` into your `Arduino/libraries` folder, or pass them
   to arduino-cli:
   ```bash
   arduino-cli compile --fqbn esp32:esp32:esp32 \
       --library lib/leaf_can --library lib/bridge_settings firmware
   ```
4. Open `firmware/firmware.ino`, set `WIFI_AP_PASSWORD` in `config.h`, build and upload. Upload the
   contents of `web/` to SPIFFS with an ESP32 filesystem uploader.

## Configuration

Connect to the Wi-Fi network **`Can-bridgeINV`** (password `Password`) and open **http://192.168.4.1/**.
With the ESP-IDF firmware most phones offer to open the page by themselves (captive portal).

> [!IMPORTANT]
> **ESP-IDF firmware:** the first login with the factory password asks you to set your own admin password.
> Until then the bridge refuses every change. Change the Wi-Fi password under *Device → Wi-Fi network*. See the
> [first-time setup](firmware-idf/README.md#first-time-setup).
>
> **Arduino firmware:** the Wi-Fi password is also the firmware-update password (user `admin`). Change
> `WIFI_AP_PASSWORD` / `OTA_PASSWORD` in `firmware/config.h` before installing the bridge in a car. Anyone who
> knows it can change the torque settings.

Settings can only be changed with the car in **P**. Writing flash briefly stalls both CPU cores, and a new
torque map takes effect immediately.

| Setting | Options | Effect today |
|---|---|---|
| Inverter Upgrade | 110 kW, 160 kW, Disabled | **Active.** Selects the drive multiplier; *Disabled* passes torque frames through untouched |
| Vehicle | LEAF 2010–2019, e-NV200, ZE0, AZE0, ZE1 | Stored only |
| Battery | 24 / 30 / 40 / 62 kWh, brute force | Stored only |
| Battery Saver | 50 / 60 / 80 %, off | Stored only |
| Glide in Drive | on / off | Stored only |
| Capacity Boost | on / off | Stored only |
| Current Control | 1–6 kW, unrestricted | Stored only |

"Stored only" settings are kept in NVS for future features. Both web UIs mark them as such.

Build-time tuning (`leaf_can` menuconfig or `-D` defines):

| Option | Default | Notes |
|---|---|---|
| Drive multiplier, 110 kW | 0.900 | Value carried over from v1.3.0; it **reduces** torque. Upstream uses 1.32 |
| Drive multiplier, 160 kW | 1.600 | Upstream uses 1.40 (1.4–1.6 suggested) |
| Regen multiplier | 1.100 | |
| 0x1F2 message group | off | Leave off with a 62 kWh pack |
| Minimum SOC for boost | 0 (off) | Upstream used 70 % for 24 kWh packs |

## HTTP API

**ESP-IDF firmware:** a REST API with login, live WebSocket feed, settings, Wi-Fi, diagnostics, restart,
factory reset and OTA. It is documented in [`firmware-idf/README.md`](firmware-idf/README.md#rest-api).

```console
$ curl -s http://192.168.4.1/api/status | jq '{shifter, inverter: .inverter.label, torque: .torque}'
{ "shifter": "P", "inverter": "EM57 motor with 160 kW inverter",
  "torque": { "vcm_request_nm": 0.00, "out_request_nm": 0.00, "response_nm": 0.0 } }
```

**Arduino firmware:**

| Method | Path | Description |
|---|---|---|
| `GET` | `/` | Configuration page |
| `POST` | `/settings` | JSON body, for example `{"Inverter":"160"}`. Replies `200` saved/unchanged, `400` invalid, `409` not in P, `500` flash error |
| `GET` | `/api/status` | Firmware version, gear, torque request/response in Nm, SOC, charge state, per-bus RX/TX/drop/bus-off counters |
| `WS` | `/ws` | Pushes the selected radio-button ids (`Inverter2`, …) on connect and after every change |
| `GET` | `/update` | ElegantOTA firmware update page (HTTP basic auth) |

## Reusing the CAN library

[`lib/leaf_can`](lib/leaf_can) has no dependency on any CAN controller, RTOS or framework (plain C99, no
heap). It can be used with an MCP2515, ESP32 TWAI, STM32 bxCAN, Linux SocketCAN or a log replayer. It is
packaged as an Arduino library, a PlatformIO library, an ESP-IDF component and a plain CMake target.

```c
#include "leaf_can.h"

static leaf_inverter_t inverter;

static void send(void *ctx, leaf_bus_t bus, const leaf_can_frame_t *frame) {
    my_can_transmit(bus, frame);                  /* your driver */
}

void setup(void) {
    leaf_inverter_config_t cfg;
    leaf_inverter_default_config(&cfg, LEAF_INVERTER_UPGRADE_160KW);
    leaf_inverter_init(&inverter, &cfg);
}

void on_frame(leaf_bus_t from, leaf_can_frame_t *frame) {
    if (leaf_inverter_process(&inverter, from, frame, send, NULL)) {
        my_can_transmit(leaf_bus_other(from), frame);   /* forward after processing */
    }
}
```

The signal helpers can be used on their own, for example in a logger or dashboard:

```c
int16_t request = leaf_can_1d4_get_torque_request(&frame);   /* 0.25 Nm */
uint16_t soc    = leaf_can_55b_get_soc_permille(&frame);     /* 0.1 %   */
bool valid      = leaf_can_frame_crc8_ok(&frame);
```

See [`lib/leaf_can/README.md`](lib/leaf_can/README.md) for the full API and integration snippets.

## Testing

| Suite | What it covers | Command |
|---|---|---|
| `leaf_can` unit tests | CRC-8 against the original table and a bitwise implementation, every signal codec over its full range, torque gating/scaling/saturation, emulation timing and sequences, AC-charge and SOC guards | `cmake -S lib/leaf_can -B build && cmake --build build && ctest --test-dir build` |
| Differential test | Builds the **original v1.3.0 handler** on the host and replays ~1.7 M frames per run of randomised drive traffic through it and through `leaf_can`, comparing every transmitted frame | part of the `leaf_can` ctest run |
| `bridge_settings` tests | Web-form JSON parsing, rejection paths, v1.3.0 NVS key compatibility | `cmake -S lib/bridge_settings -B build-s && cmake --build build-s && ctest --test-dir build-s` |
| ESP-IDF host tests | The firmware's JSON helpers and captive-portal DNS responder, fuzzed under ASan/UBSan | `cmake -S firmware-idf/test/host -B build-h && …` |
| QEMU end-to-end | ESP-IDF firmware in Espressif QEMU, about 100 checks: boot, NVS, web assets and security headers, login, forced password change, lockout, settings, WebSocket feed, Wi-Fi settings, diagnostics, captive portal, OTA validation / install / rollback, restart, factory reset | see `firmware-idf/test/qemu_e2e.py` |
| Browser test | The web UI in Chromium (phone and desktop) against a QEMU device: first-run flow, settings, firmware update through the UI; fails on console errors and CSP violations | see `firmware-idf/test/ui/ui_test.mjs` |
| Firmware builds | ESP-IDF 6.1.1, Arduino-ESP32 3.3.12 and 2.0.17 | |

`tools/ci_local.sh` runs everything above in containers, the same way as
[`.github/workflows/ci.yml`](.github/workflows/ci.yml).

## What changed in 2.0

2.0 extracts the CAN logic into `lib/leaf_can`, adds the ESP-IDF firmware and fixes these problems in v1.3.0:

**Safety**
- **Torque overflow.** Scaling a large request (for example ×1.6 above ~320 Nm) wrapped the 12-bit signal into
  its sign bit, so full throttle could become strong regen. Requests are now saturated.
- **AC-charging guard was dead code.** `charging_state` was never assigned once 0x1F2 generation was turned
  off, so the "don't interrupt AC charging on 62 kWh cars" check never fired. It is read from 0x1F2 again.
- **Half-duplex bridge.** Selecting *e-NV200* in the web UI stopped polling the MCP2515, so inverter → VCM
  traffic stopped while VCM → inverter traffic continued. The bridge no longer depends on the vehicle setting.
- **Settings and OTA while driving.** Both are now refused unless the car is in P.
- **Web parser overflow.** The settings parser wrote into a fixed `String[14]` array without a bounds check,
  so an over-long POST body could crash the bridge. It is replaced by a strict, bounded JSON parser.
- **Unauthenticated OTA.** OTA was open to anyone on the Wi-Fi network. It now requires a password.
- A watchdog reboots the bridge if its main loop or task ever stalls.

**Correctness**
- The VCM-side controller (arduino-CAN) ran the whole CAN handler inside its interrupt and raced the main
  loop on the shared TX buffers, which could lose frames. Frames are now queued and handled in one task. The
  ESP-IDF TWAI driver also removes the "use 1000E3 on ESP32 rev3" bit-rate workaround.
- Translation is direction-aware: 0x1D4 only from the VCM, 0x1DA only from the inverter, and emulation only
  from VCM-side timebases. v1.3.0 could send 0x5CD to the VCM.
- *Inverter: Disabled* now really passes torque frames through. v1.3.0 still re-encoded 0x1D4 and faked
  0x1DA in D.
- Regen scaling is exact. v1.3.0 used one's complement and could be off by 0.25 Nm.
- Removed: the 0x1DB "eco screen" debug code, the commented-out inverter file, the broken config portal,
  vendored library ZIPs and a duplicate schematic.

## Status and limitations

- **Not yet tested in a vehicle.** The firmware is verified by the host tests, the differential test
  against v1.3.0, the QEMU end-to-end and browser tests, and builds. QEMU emulates neither the TWAI controller
  nor an MCP2515, so the two CAN drivers, Wi-Fi (including the captive portal on real phones) and real bus
  timing still need a bench test with two CAN interfaces before driving.
- The 110 kW multiplier of **0.9** is inherited from v1.3.0 and lowers torque. Confirm the intended value
  before use.
- **Board v1.0 and its case have never been built.** They pass the software checks listed in the
  [design notes](hardware/docs/design-notes.md#5-what-was-checked-and-what-was-not). The supply, both CAN buses, the
  Wi-Fi range and the fit still have to be proven on real hardware.
- e-NV200-specific behaviour and the "stored only" features are not implemented.

## Credits and license

- Original ESP32 port (v1.x): **Adam Saiyad** and **Julius Calzada**
  ([NismoBoy34/Esp32LeafInverterBridge](https://github.com/NismoBoy34/Esp32LeafInverterBridge)).
- CAN strategy and message data: **Dala / Muxsan**,
  [Nissan-LEAF-Inverter-Upgrade](https://github.com/dalathegreat/Nissan-LEAF-Inverter-Upgrade) and
  [Nissan-env200-Battery-Upgrade](https://github.com/dalathegreat/Nissan-env200-Battery-Upgrade).
- Project presentation: [Google Slides](https://docs.google.com/presentation/d/1tVNdFFkDKgH11Tu8PEALcjEXmB1ssmy29CsI_P0dAhI/edit?usp=sharing).

Licensed under the [GNU General Public License v3.0](LICENSE), the license of the upstream firmware this
project is derived from.
