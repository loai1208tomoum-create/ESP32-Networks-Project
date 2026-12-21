# ESP32 Networks Project

CSEN B403 - Introduction to Communication Networks

## Overview

The ESP32 hosts a local Wi-Fi network and HTTP dashboard. Registered clients can control an LED, view a touch counter, and monitor connected devices without internet access.

## Hardware and software

- ESP32-D0WD board, USB-C data cable, one jumper wire.
- GPIO 2: built-in LED. GPIO 4: capacitive touch input.
- Leave the other wire end free; do not connect to power.
- MicroPython 1.29.0, esptool, mpremote, HTML/CSS/JS.

## Network and design decisions

- **Link layer:** WPA2-PSK protects the access point.
- **SSID:** CN-TeamNN (placeholder retained by team).
- **IP layer:** DHCP assigns client addresses automatically.
- **ESP32:** 192.168.4.1/24; TCP port 80.
- **TCP:** Non-blocking sockets and `select.poll()` manage up to eight connections; incomplete requests time out.
- **HTTP:** GET reads information; POST changes LED state. JSON provides a machine-readable response.
- **Status polling:** 500 ms; client polling: 2000 ms.
- **Touch sampling:** 100 ms; startup baseline calibration, 70% touch threshold and 85% release threshold.

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/` | Dashboard |
| GET | `/api/status` | LED and touches |
| POST | `/api/led` | Body: `{"state":"on"}` or `{"state":"off"}` |
| GET | `/api/clients` | MAC, IP and allowed status |

**HTTP responses:** 200 success, 400 invalid request, 403 denied, 404 unknown route/method, 500 internal server error.

## Installation and upload (Windows CMD)

Install Python and run:

```cmd
py -m pip install esptool mpremote
```

Download ESP32_GENERIC v1.29.0 from:

https://micropython.org/download/ESP32_GENERIC/

Save the binary as `firmware.bin` and check the COM port.

**Warning:** Erasing removes existing data. The following commands are documentation only. Do not erase or reflash the working project board.

```cmd
py -m esptool --chip esp32 --port COM3 erase-flash
py -m esptool --chip esp32 --port COM3 --baud 460800 write-flash 0x1000 firmware.bin
py -m mpremote connect COM3 fs cp index.html :index.html
py -m mpremote connect COM3 fs cp main.py :main.py
py -m mpremote connect COM3 fs ls
```

Run commands from the folder containing the required files.

Restart with EN, leave the touch wire untouched during calibration, connect to the Wi-Fi and open:

http://192.168.4.1/

Ask the project owner for the Wi-Fi password.

## MAC access control

The server matches client IP to the Wi-Fi station MAC. Unknown or unregistered clients receive HTTP 403.

To register a client, open the serial console:

```cmd
py -m mpremote connect COM3 repl
```

Press Ctrl+C, then enter at the `>>>` prompt:

```python
register_mac("aa:bb:cc:dd:ee:ff")
```

Replace the example with the MAC shown on the 403 page. Restart with EN. The allow-list persists in JSON.

**Limitations:** MAC addresses can be spoofed; private MACs can rotate; station IP information may be unavailable; HTTP is not encrypted end to end. MAC filtering is not strong identity verification.

## Results and team

See `TEST_RESULTS.md` for measurements and limitations.

**Team members and contributions:**
- [Member 1 name and ID]: [actual contribution]
- [Member 2 name and ID]: [actual contribution]
- [Member 3 name and ID]: [actual contribution]

