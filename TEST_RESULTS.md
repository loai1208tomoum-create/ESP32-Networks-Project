# Test Results

## 1. Test Environment

- **Board:** ESP32-D0WD
- **Firmware:** MicroPython 1.29.0
- **Computer:** Windows laptop
- **Client devices:** Phones connected to the ESP32 Wi-Fi network
- **Protocol:** HTTP over TCP
- **Server port:** 80

## 2. Functional Test Results

The following results were reported by the project team. They must be confirmed against the actual test evidence.

| Test | Reported Result |
|---|---|
| WPA2 access point and DHCP | Passed |
| Dashboard and LED ON/OFF | Passed |
| Touch counter | Passed |
| MAC registration and 403 page | Passed |
| Multiple-client synchronization | Passed |
| Incomplete TCP connection recovery | Passed |
| GET status and clients / POST LED | HTTP 200 |
| Invalid JSON request | HTTP 400 |
| Unauthorized API request | HTTP 403 |
| Unknown path | HTTP 404 |

**Validation note:** These are team-reported results, not independently verified measurements in this document.

## 3. Laptop API Latency Measurements

Ten curl requests were measured for each distance condition. The near/far batch order and distances must be confirmed.

| Trial | Near (1 m) (ms) | Far (ms) |
|---:|---:|---:|
| 1 | 47.306 | 50.611 |
| 2 | 37.805 | 45.909 |
| 3 | 49.962 | 36.329 |
| 4 | 42.968 | 44.473 |
| 5 | 46.864 | 64.802 |
| 6 | 40.196 | 52.306 |
| 7 | 38.161 | 45.489 |
| 8 | 39.956 | 42.345 |
| 9 | 57.072 | 38.260 |
| 10 | 42.858 | 51.353 |
| **Mean** | **44.315** | **47.188** |

### Latency Analysis

The far-distance average latency was 47.188 ms, compared with 44.315 ms for the near-distance measurements.

The difference was 2.873 ms, approximately 6.48% higher for the far batch.

Both averages were below 50 ms in this experiment.

**Important:** These measurements were collected using a laptop and curl. They are not phone latency measurements. The near/far batch labels and distances still require confirmation.

## 4. Touch Response Delay

The following values are preliminary visual estimates from the original demonstration
