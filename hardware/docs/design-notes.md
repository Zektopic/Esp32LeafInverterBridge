# Design notes, board v1.0

Why the board looks the way it does, and where the numbers come from. Sources were read on 26 December 2026.

> [!WARNING]
> Nobody has built this board. Figures marked "calculated" have not been measured.

## 1. What the board has to do

The bridge sits behind the glove box, at the left VCM connector, in the cut EV-CAN pair, and gets a permanent 12 V feed [1]. So it is inside the cabin, it lives on a car supply with all its spikes, and it must not talk to the inverter by accident. The firmware already exists, so its pins and its 8 MHz crystal were fixed from the start.

## 2. Decisions

| Decision | Reason |
|---|---|
| **No pin of the firmware is changed** | Both firmwares run without an edit. GPIO5 and GPIO4 are the VCM side, SCK 26, MOSI 19, MISO 18, CS 15 and INT 22 the inverter side, GPIO2 the light |
| **ESP32-WROOM-32E, 4 MB** | The module has the approvals, the antenna and the flash the firmware's partition table expects, and is rated for -40 to 85 °C [2] |
| **MCP2515 at 3.3 V** | It runs from 2.7 to 5.5 V [3], so its SPI lines suit the ESP32 directly. Many modules run it from 5 V, which puts 5 V on the ESP32's pins |
| **MCP2515 reset tied to the ESP32's EN line** | While the ESP32 is held in reset, by its button, by USB or by the supervisor, the MCP2515 is silent too |
| **TJA1042T/3 on both buses** | A real 5 V bus side with a 3.3 V logic pin. The bus pins survive 58 V, a transmit line stuck low is cut off after 0.3 to 5 ms, and without supply the chip leaves the bus alone [4] |
| **NUP2105L on both buses** | Takes static and spikes at the terminals, before the transceiver |
| **Supervisor chip, 2.93 V, 0.2 s** | Espressif asks for one where the supply rises slowly or comes and goes [5]. A 12 V system in a car does both |
| **Push-in spring terminals** | A screw can work loose with vibration, a spring keeps its force. Phoenix tests them to IEC 60068-2-6 [6]. Each contact has two solder pins, no crimp tool is needed, and the wire can be taken out again |
| **USB chip powered only by USB** | In the car it is dead, so it cannot restart the bridge. A diode and a bleed resistor stop the ESP32 from feeding it backwards |
| **USB cannot power the CAN chips** | With only USB plugged in, the bridge stays off both buses while you load firmware |
| **No expansion header** | Loose wires next to a torque path are not worth the risk. An unfitted 6-pin serial header is the spare way to load firmware |
| **No bypass relay** | A relay that joins the two buses when the bridge fails would pass unscaled torque requests to an inverter with a different power rating. Without it the inverter simply hears nothing |
| **Switchable end resistors, normally ON** | See section 4 |
| **Notch under the antenna** | Espressif wants no copper and, better, no board there [5]. No copper within about 15 mm on either side |
| **Two layers** | Cheap to make. The bottom is almost a complete ground plane, and only short jumps cross it |

`firmware/debug.cfg` and `debug_custom.json` describe a JTAG debugger. JTAG needs GPIO15, which is the MCP2515's chip select, so it cannot be used together with the default pins.

## 3. Supply

12 V → 1 A fuse → SMBJ33CA → SS210 against reversed polarity → **LMR51610X** buck converter, 5 V → **LDL1117** linear regulator, 3.3 V.

**Why not one of the common cheap regulators:**

| Part | Highest input | Problem in a car |
|---|---|---|
| LM2596 | 45 V [7] | The SMBJ33CA lets spikes reach 53 V |
| MP1584 | 28 V | Below a 24 V jump start with charger, and far below 53 V |
| L7805 | 35 V | 0.2 A from 14 V makes 1.8 W of heat, and up to 5 W while Wi-Fi sends (calculated) |
| **LMR51610X** | 65 V, survives 70 V [8] | None of these. About 0.32 USD at LCSC on the day of reading |

The SMBJ33CA does not conduct at a 24 V jump start, and clamps at 53 V. That leaves 12 V of margin to the converter.

- Output: 0.8 V x (1 + 52.3 / 10) = 4.98 V.
- Load: about 0.2 A on average and 0.55 A in short peaks, while Wi-Fi sends and both buses are dominant (calculated). The converter gives 1 A. Espressif asks for at least 0.5 A on 3.3 V [2].
- The 3.3 V regulator turns about 0.2 W into heat (calculated).
- A fixed fuse, not a self-resetting one: those trip far too early in a hot car. It breaks 50 A at most, so the wire itself still needs its own fuse at the source.

**Battery drain.** The bridge takes roughly 1 W while it runs, which is 75 to 100 mA or about 2 Ah a day (calculated). The firmware has no sleep mode. GPIO16 and GPIO17 can put the two transceivers to sleep, for a later firmware.

## 4. End resistors

A CAN bus has a 120 ohm resistor at each end. On the EV-CAN the inverter is the end opposite the VCM [9]. The cut leaves each half with one resistor, so the bridge has to be the missing end of both. That is why both TERM switches are normally ON.

This is read from documents, not from your car. Measure it, with the car off and the 12 V battery disconnected, between H and L of each half before the bridge is connected: **120 ohm means ON, 60 ohm means OFF**.

## 5. What was checked, and what was not

Checked, by software only:

- KiCad 10 finds no errors and no warnings in the schematic or on the board, and both match.
- A second script, which does not use KiCad's rules, finds all 49 nets connected and no gap between two nets under 0.19 mm.
- The pins of every chip, diode and connector were compared with tables typed from the makers' data sheets, not with KiCad's symbols.
- The label beside every terminal, header pin, switch and test point was compared with the net under it.
- The case was compared with the 3D model of the board: nothing touches, and a USB-C plug of the largest allowed size fits.

**Not proven until someone builds it:** everything electrical. That includes the supply under load and in the heat, both CAN buses, radio interference in both directions, the Wi-Fi range from behind a glove box, and the fit of the print. It is also unknown how a car reacts when the bridge loses power while driving. Expect a fault code and a loss of drive.

## 6. Sources

1. Nissan LEAF inverter upgrade, installation: <https://github.com/dalathegreat/Nissan-LEAF-Inverter-Upgrade>
2. Espressif, ESP32-WROOM-32E data sheet: <https://www.espressif.com/sites/default/files/documentation/esp32-wroom-32e_esp32-wroom-32ue_datasheet_en.pdf>
3. Microchip, MCP2515 data sheet DS20001801: <https://ww1.microchip.com/downloads/en/DeviceDoc/MCP2515-Stand-Alone-CAN-Controller-with-SPI-20001801J.pdf>
4. NXP, TJA1042 data sheet: <https://www.nxp.com/docs/en/data-sheet/TJA1042.pdf>
5. Espressif, ESP32 hardware design guidelines: <https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32/>
6. Phoenix Contact, SPT 2.5/3-H-5.0: <https://www.phoenixcontact.com/us/products/1990986/pdf>
7. Texas Instruments, LM2596 data sheet: <https://www.ti.com/lit/ds/symlink/lm2596.pdf>
8. Texas Instruments, LMR51610 data sheet: <https://www.ti.com/lit/ds/symlink/lmr51610.pdf>
9. EV-CAN and inverter notes: <https://bladlus.se/wiki/inverter/>
10. STMicroelectronics, LDL1117 data sheet: <https://www.st.com/resource/en/datasheet/ldl1117.pdf>
11. Texas Instruments, TLV803S data sheet: <https://www.ti.com/lit/ds/symlink/tlv803.pdf>
