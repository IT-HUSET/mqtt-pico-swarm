# MQTT Pico Swarm

> Lightweight MQTT orchestration for Raspberry Pi Pico W and ESP32 devices running MicroPython.

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![MicroPython](https://img.shields.io/badge/MicroPython-1.20+-blue.svg)](https://micropython.org/)
[![Platform](https://img.shields.io/badge/Platform-Pico%20W%20%7C%20ESP32-red.svg)](#supported-boards)

**Using the library in another project?** Read [CHANGELOG.md](CHANGELOG.md) first: `[Unreleased]` lists what is on `main` but not in the published package.

## Overview

**MQTT Pico Swarm** provides the client-side building blocks for Pico W and ESP32 nodes that talk to an MQTT hub. The library focuses on MQTT only—WiFi handling lives in your own bootstrap code—so you can reuse the same components on the hub, in simulations, and during desktop testing.

```mermaid
graph LR
    subgraph Device["Device (Pico W)"]
        CFG[ConfigManager]
        CMD[CommandHandler]
        MSG[MessageBuilder]
        CON[ConnectionManager]
        MQT[MQTTAdapter]
        CLI[PicoSwarmClient]
    end

    CFG --> CLI
    CMD --> CLI
    MSG --> CLI
    CLI --> CON
    CON --> MQT
    MQT -->|MQTT topics| HUB[(MQTT Broker / Hub)]
```

*Figure 1: Modulernas ansvar och hur data flödar från klienten till MQTT-hubben.*

Key goals:

- Keep the public API tiny and predictable.
- Stay below a 25 KB runtime footprint on MicroPython.
- Use `umqtt.simple2` as the single MQTT dependency.
- Offer parity between MicroPython and desktop (CPython) test environments.

## Highlights

- **Straightforward API** – connect, publish data/events, send heartbeats, and handle commands with a few method calls.
- **Resilient connections** – exponential backoff (5 → 60 s) and detailed error reporting via `ConnectionManager`.
- **Configurable behaviour** – JSON config files managed by `ConfigManager`, including validation and safe updates.
- **Protocol compliance** – topic helpers and payload builders ensure messages match the documented contract in [docs/PROTOCOL.md](docs/PROTOCOL.md).
- **Command routing** – `CommandHandler` supports type-specific callbacks plus wildcards for fleet-wide actions.
- **Ready-to-run example** – `examples/internal-temp-sensor/main.py` demonstrates WiFi setup, MQTT lifecycle, command handling, real temperature telemetry, and optional time synchronisation via broadcast.

## What's inside

| Module | Responsibility |
| --- | --- |
| `client.py` | High-level `PicoSwarmClient` orchestrating config, MQTT, messages, and command callbacks. |
| `connection.py` | Reconnection strategy, last-will configuration, and message pump utilities. |
| `mqtt.py` | Thin wrapper around `umqtt.simple2.MQTTClient` with consistent error surfaces. |
| `messages.py` | Payload builders for status, data, events, command acknowledgements, and heartbeats. |
| `commands.py` | Registration/dispatch of command callbacks with wildcard support. |
| `config.py` | JSON config loading, validation, and persistence with safe defaults. |
| `constants.py`, `errors.py`, `utils.py` | Protocol constants, exception hierarchy, and MicroPython-friendly helpers. |

## Supported boards

| Board | Status |
| --- | --- |
| Raspberry Pi Pico W | The original target; all examples are written for it. Not yet run with 1.2.0 or later. |
| ESP32-S3 | Tested with MicroPython 1.28: connect, reconnect, built-in and custom commands. The examples use Pico W pins and sensors and need adapting. |

### ESP32: put `/lib` first on the import path

The ESP32 firmware has a built-in `umqtt` package without `simple2`. It hides the one in `/lib/umqtt`, so `connect()` fails with "Failed to create MQTT client". Start `main.py` with this, before importing `mqtt_pico_swarm`:

```python
import sys

sys.path.remove("/lib")
sys.path.insert(0, "/lib")
```

## Getting started

```mermaid
graph TD
    A[Your application code] -->|import mqtt_pico_swarm| B[PicoSwarmClient]
    A -->|configure callbacks| C[CommandHandler]
    A -->|publish data/events| D[MessageBuilder]
    B --> E[ConnectionManager]
    E --> F[MQTTAdapter]
    F --> G[(MQTT Broker)]
    B --> H[ConfigManager]
    H -->|config.json| I[(Filesystem)]
```

*Figure 2: Så kopplar du in biblioteket i din egen applikation.*

### Desktop development workflow

1. Clone the repo and install Python ≥3.9.
2. (Optional) Create a virtual environment.
3. Run the unit test suite:

   ```bash
   python -m unittest discover
   ```

   The desktop tests use fakes/mocks so they run without MicroPython tooling.
4. Develop against the library directly from `src/` in your environment:

   ```bash
   # from the repo root
   python -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   export PYTHONPATH="$(pwd)/src:${PYTHONPATH}"
   ```

   Afterwards you can use the same imports on your laptop as you do on the Pico:

   ```python
   from mqtt_pico_swarm import PicoSwarmClient
   ```

   When you are done, unset the `PYTHONPATH` export (or deactivate the virtual environment) to return to the default configuration.

### Deploying to a Pico W

1. Flash MicroPython 1.21+ to the board (see the [official guide](https://micropython.org/download/rp2-pico-w/)).
2. Install the library via `mpremote mip` (requires network access on the Pico W):

   ```bash
   mpremote mip install https://it-huset.github.io/mqtt-pico-swarm/mqtt-pico-swarm.json
   ```

   All modules are placed under `/lib/mqtt_pico_swarm` automatically and are replaced on upgrades.

   This installs the last published build. To get the changes under `[Unreleased]` in the [changelog](CHANGELOG.md), copy the library from a clone of `main` instead:

   ```bash
   mpremote fs cp -r src/mqtt_pico_swarm :/lib/
   ```
3. (Optional) Install the demo and `umqtt.simple2` with the helper script:

   ```bash
   python scripts/deploy_demo.py --port auto --install-umqtt
   ```

   - The script copies the library from your clone, which replaces the one installed via `mip`, copies the demo code to `main.py`, and installs `micropython-umqtt.simple2` under `/lib/umqtt`.
4. Verifiera versionen i REPL:

   ```bash
   mpremote connect auto repl
   ```

   ```python
   >>> import mqtt_pico_swarm
   >>> mqtt_pico_swarm.__version__
   '1.2.2'
   ```

5. Copy `examples/internal-temp-sensor/config.json.example` to the board as `config.json` and update broker credentials.
6. Add WiFi credentials to your bootstrap script before running the example.

```python
import network


def connect_wifi(ssid, password, timeout=15):
    wlan = network.WLAN(network.STA_IF)
    if not wlan.isconnected():
        wlan.active(True)
        wlan.connect(ssid, password)
        while not wlan.isconnected() and timeout > 0:
            time.sleep(1)
            timeout -= 1
    if not wlan.isconnected():
        raise RuntimeError("WiFi connection failed")
    return wlan.ifconfig()
```

> ℹ️ The basic demo reads the Pico W CPU’s internal temperature sensor (`machine.ADC(4)`) once per minute. Use the `TEMPERATURE_CALIBRATION_OFFSET` constant in the example to align readings with an external thermometer if needed.

### Minimal usage example

```python
import time
from mqtt_pico_swarm import PicoSwarmClient

connect_wifi("YourWiFiSSID", "YourWiFiPassword")

client = PicoSwarmClient(config_file="config.json", debug=True)
client.connect()

@client.on_command("action")
def handle_action(command):
    print("received", command)
    client.acknowledge_command(command["command_id"], "success", message="Handled")

client.publish_data("DHT22", {"temperature": 22.5, "humidity": 65.3}, unit="°C")
client.send_heartbeat()
```

See [examples/internal-temp-sensor/main.py](examples/internal-temp-sensor/main.py) for a full loop that connects WiFi, streams the Pico W’s internal temperature sensor, sends heartbeats, and acknowledges commands.

### Example demos

This repository ships with a couple of ready-to-run demo projects that all use `PicoSwarmClient` and the same MQTT protocol:

- **`internal-temp-sensor`** – reads the Pico W CPU temperature via `machine.ADC(4)` and publishes it once per minute.
- **`seesaw-moist-sensor`** – talks to an Adafruit seesaw soil moisture sensor over I²C and reports moisture/temperature.
- **`external-temp-sensor`** – reads a DS18B20 sensor on a GPIO pin using vendored `onewire`/`ds18x20` drivers.
- **`waveshare-oled-HAT`** – drives a Waveshare Pico-OLED-1.3 HAT (SH1107, SPI) and exposes commands to show text and clear the display, plus the standard light command for the onboard LED.

You can deploy any of them to a connected Pico W using the helper script:

```bash
python scripts/deploy_demo.py --port auto --install-umqtt --project waveshare-oled-HAT
```

Change `--project` to `internal-temp-sensor`, `seesaw-moist-sensor` or `external-temp-sensor` to deploy a different demo.

If you omit `--project`, the script will show an interactive, numbered menu of all available demos so you can choose which one to deploy.

## Distributing via `mpremote mip`

We host ready-to-install builds on GitHub Pages so devices can install the library with a single command.

### Install on a Pico W

```bash
mpremote mip install https://it-huset.github.io/mqtt-pico-swarm/mqtt-pico-swarm.json
```

Manifestet använder `urls`-formatet som MicroPython dokumenterar och placerar varje modul under `/lib/mqtt_pico_swarm`. Kör samma kommando igen när en ny release publicerats för att uppgradera in-place.

### Regenerate package artefacts locally

Use the helper script to stage files and refresh the manifest/index in one go before publishing:

```bash
python scripts/prepare_mip_package.py
```

Key options:

- `--mpy-cross PATH` – compile staged modules to `.mpy` (use `--keep-py` to retain `.py`).
- `--skip-stage` / `--skip-manifest` – run only half of the pipeline when you already have staged files or just need to rebuild the manifest.
- `--no-index` – skip generating `index.json` if you only need the manifest file.

Utdata landar i `build/mip/` (manifest i `mqtt-pico-swarm.json`, index i `index.json`, bibliotek i `lib/`). När du är nöjd triggar du workflowet `Publish mip package` ( `.github/workflows/publish-mip.yml`) för att lägga upp artefakterna på GitHub Pages. Efter deploy går det att installera via `mpremote mip` som beskrivet ovan.

> **Obs:** Manifestet måste publiceras på en statisk webbplats (GitHub Pages) och `mpremote` kräver att Pico W är uppkopplad mot internet. Om installationen misslyckas, kontrollera nätverket och att manifestet är åtkomligt via `curl`.

## Configuration

`ConfigManager` merges `config.json` with sane defaults and validates every field. Required sections:

- `device_id` *(string)* – unique per node.
- `device_type` *(string)* – human readable classification.
- `mqtt` *(object)* – at minimum `broker`, optional `port`, `client_id`, `username`, `password`, `keepalive`.
- Behaviour tuning: `heartbeat_interval`, `reconnect_delay`, `max_reconnect_attempts`, `command_ack_timeout`.

Example configuration:

```json
{
  "device_id": "pico-001",
  "device_type": "temperature_sensor",
  "firmware_version": "1.0.0",
  "mqtt": {
    "broker": "192.168.1.100",
    "port": 1883,
    "keepalive": 60,
    "client_id": "pico-001",
    "username": "",
    "password": ""
  },
  "heartbeat_interval": 60,
  "reconnect_delay": 5,
  "max_reconnect_attempts": 10,
  "command_ack_timeout": 30
}
```

⚠️ WiFi credentials are intentionally **not** part of the config file—handle them alongside your bootstrap code so credentials never ship with the library.

## Runtime behaviour

1. **connect()**
   - Loads and validates configuration.
   - Configures an MQTT last will (offline status message).
   - Subscribes to command topics and publishes an `online` status payload.
2. **publish_data / publish_event / acknowledge_command**
   - Build JSON payloads via `MessageBuilder` and publish with the configured QoS/retain strategy.
3. **send_heartbeat() / start()**
   - Publish uptime, free memory, and accumulated command errors.
   - `start()` reconnects to the broker when the connection drops, but raises `NetworkUnavailableError` when WiFi is down and `ConnectionError` when the reconnect attempts run out. Catch them and restart WiFi or the board.
4. **Command handling**
   - Topic-to-callback routing with wildcard option; exceptions increment an internal error counter to surface issues.

## Testing & quality

- `python -m unittest discover` currently runs **48 tests** covering happy paths and a wide range of negative scenarios (reconnect failures, malformed payloads, corrupt configs, etc.).
- Desktop tests rely on pure-Python fakes so contributors can validate changes without MicroPython hardware.

## Project layout

```text
├── docs/
│   ├── API.md
│   ├── ARCHITECTURE.md
│   ├── PROTOCOL.md
│   └── SETUP.md
├── examples/
│   └── basic/
│       ├── config.json.example
│       └── main.py
├── src/
│   └── mqtt_pico_swarm/
│       ├── __init__.py
│       ├── client.py
│       ├── commands.py
│       ├── config.py
│       ├── connection.py
│       ├── constants.py
│       ├── errors.py
│       ├── messages.py
│       ├── mqtt.py
│       └── utils.py
├── tests/
│   ├── test_client.py
│   ├── test_commands.py
│   ├── test_config.py
│   ├── test_connection.py
│   ├── test_messages.py
│   └── test_mqtt_adapter.py
├── CHANGELOG.md
├── LICENSE
└── README.md
```

## Documentation & support

- [CHANGELOG.md](CHANGELOG.md) – what has changed, including unreleased changes.
- [docs/API.md](docs/API.md) – the public API.
- [docs/PROTOCOL.md](docs/PROTOCOL.md) – topics, payloads and the capabilities contract, with its own version history.
- Other notes live in [docs/](docs/).
- Raise questions or issues via the issue tracker of your upstream repository.

## License

Released under the MIT License. See [LICENSE](LICENSE) for full text.

---

Built with robustness in mind for fleets of Pico W devices. Happy swarming! 😄
