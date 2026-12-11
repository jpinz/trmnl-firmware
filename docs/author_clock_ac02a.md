# Author Clock AC-02A (BYOD)

Unofficial TRMNL target for the [Author Clock](https://www.authorandco.com/) AC-02A (Large, board v1).
It **replaces** the Author firmware. To go back, restore a full flash backup taken beforehand.

| | |
|---|---|
| PlatformIO env | `AUTHOR_AC02A` |
| Device model | `author_ac02a` (BYOD) |
| SoC | ESP32-S3 (QFN56), 16 MB flash, 2 MB **quad** PSRAM |
| Display | IT8951 over SPI, 1872x1404, 16 grays |
| Button | crown press (GPIO3); turn clockwise for next screen, counter-clockwise for previous |
| Battery | GPIO5 through an estimated 3:1 divider; GPIO4 appears to detect USB power |

## Hardware notes

Recovered from the stock firmware:

- IT8951 on SPI2: MOSI GPIO35, MISO GPIO37, SCK GPIO36, CS GPIO38 (driven manually), HRDY GPIO10,
  mode 0, 10 MHz.
- Display power-up: GPIO45 high, wait 20 ms, GPIO41 high, wait 100 ms. The firmware keeps this exact
  sequence and powers down in reverse order. It does **not** use FastEPD's `initIT8951()`, which
  switches both enables together and pulses a reset pin.
- VCOM is per-panel calibration. This unit stores 177 (-1.77 V); set it with
  `-D AUTHOR_VCOM_MV=-1770` in `platformio.ini`.
- Crown: press GPIO3 (pull-up, active low), quadrature on GPIO1/GPIO2. The wheel rests with both
  lines high or both low; each click flips both. Before deep sleep the firmware arms wake for the
  opposite level. GPIO1 changing first is clockwise (next screen); GPIO2 first is counter-clockwise
  (previous screen, through the rewind request).
- GPIO0 is the boot strap. The quote library lives on a separate external SPI flash; TRMNL never
  touches it, and `esptool` only reads and writes the ESP32-S3's own flash.
- FastEPD's IT8951 scratch buffer would not fit next to the frame buffer in 2 MB of PSRAM, so
  `scripts/extra/patch_fastepd_it8951.py` shrinks it to one row for this env, and images are limited
  to 400 KB.
- The panel is mounted upside down. With `-D FASTEPD_IT8951_ROTATE_180`, the same script makes each
  full update turn the frame buffer around 180° just before sending it to the IT8951, and back after.
  FastEPD's `setRotation()` can't be used for this: TRMNL's PNG and JPEG renderers write straight into
  the frame buffer.

### Open questions

- **IT8951 reset GPIO**: GPIO18 (push-pull output) or GPIO48 (open-drain, driven low at init). Neither
  is driven by this firmware, and the display comes up without it on the tested unit. If the IT8951
  never reports ready, the log says so and the display is disabled rather than reset.
- **Power-down order** in the stock firmware: reverse of power-up is assumed.
- **Battery divider**: on-screen ADC samples measured GPIO5 at 1355 mV on USB and 1337-1338 mV on
  battery. GPIO4 fell from 1601 mV on USB to 70-76 mV on battery, so it appears to detect USB power;
  GPIO7 read 0 mV. The firmware reads GPIO5 with an estimated 3:1 divider, giving about 4.0 V on
  battery. The ratio has not been checked with a meter.

## Install

1. Take a full backup of the 16 MB flash first, and check it reads back identically:

   ```sh
   esptool --chip esp32s3 read-flash 0 0x1000000 author_ac02a_backup.bin
   ```

2. Build: `pio run -e AUTHOR_AC02A`. The merged image (bootloader, TRMNL partition table, app and
   LittleFS) is `.pio/build/AUTHOR_AC02A/merged_firmware.bin`.
3. Erase and write. This removes the Author firmware, its partition table and its settings:

   ```sh
   esptool --chip esp32s3 erase-flash
   esptool --chip esp32s3 write-flash 0 .pio/build/AUTHOR_AC02A/merged_firmware.bin
   ```

## Restore the Author firmware

Write the full backup back to address 0:

```sh
esptool --chip esp32s3 write-flash 0 author_ac02a_backup.bin
```

This restores the bootloader, the Author partition table, both app slots, its settings and the `quo`
partition exactly as they were.
