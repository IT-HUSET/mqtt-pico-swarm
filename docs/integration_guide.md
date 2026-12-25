# MQTT Pico Swarm Integration Guide

**Last updated:** December 25, 2026

Welcome to the official integration guide for the MQTT Pico Swarm library. This document is written for developers who want to bring Raspberry Pi Pico W devices online quickly, reliably, and in a way that scales from a single prototype to a managed swarm of devices. The guide assumes limited prior experience with MicroPython, MQTT, or embedded development and will walk you from environment setup to a fully integrated device that reports telemetry, handles commands, and acknowledges actions back to the hub.

This guide is intentionally comprehensive (≈2000–4000 words) to eliminate guesswork. Each section explains **what** to do, **why** it matters, and **how** to adapt the patterns to your own project. If you follow the steps in order, you should be able to onboard a new developer and deliver a working Pico device in 30–45 minutes.

---

## Table of Contents

- [MQTT Pico Swarm Integration Guide](#mqtt-pico-swarm-integration-guide)
  - [Table of Contents](#table-of-contents)
  - [Quick Start (TL;DR)](#quick-start-tldr)
  - [What the Library Provides vs. What You Implement](#what-the-library-provides-vs-what-you-implement)
  - [Already Have a Working Pico Project?](#already-have-a-working-pico-project)
  - [Getting Started](#getting-started)
    - [Prerequisites](#prerequisites)
    - [Install the Toolchain](#install-the-toolchain)
    - [Clone and Verify the Repository](#clone-and-verify-the-repository)
    - [Prepare the Pico W](#prepare-the-pico-w)
    - [Understand the Provisioning Flow](#understand-the-provisioning-flow)
  - [System Architecture Summary](#system-architecture-summary)
    - [Component Overview](#component-overview)
    - [Runtime Interactions](#runtime-interactions)
  - [Development Environment Setup](#development-environment-setup)
    - [Python Environment](#python-environment)
    - [Configuring Secrets and WiFi Credentials](#configuring-secrets-and-wifi-credentials)
    - [Broker Connectivity Checklist](#broker-connectivity-checklist)
  - [End-to-End Tutorial](#end-to-end-tutorial)
    - [Step 1: Create a Configuration](#step-1-create-a-configuration)
    - [Step 2: Inspect the Example Application](#step-2-inspect-the-example-application)
    - [Step 3: Deploy to the Pico W](#step-3-deploy-to-the-pico-w)
    - [Step 4: Exercise the LED Command](#step-4-exercise-the-led-command)
    - [Step 5: Integrate Your Existing Code](#step-5-integrate-your-existing-code)
      - [5.1 Identify Integration Points](#51-identify-integration-points)
      - [5.2 Minimal Integration Pattern](#52-minimal-integration-pattern)
      - [5.3 Add Remote Control (Optional)](#53-add-remote-control-optional)
      - [5.4 Full Before/After Comparison](#54-full-beforeafter-comparison)
      - [Bonus: Extending with Additional Sensors](#bonus-extending-with-additional-sensors)
  - [API Reference](#api-reference)
    - [High-Level Client API](#high-level-client-api)
    - [Command Handling](#command-handling)
    - [Message Building](#message-building)
    - [Command ID Format](#command-id-format)
    - [Constants and Topics](#constants-and-topics)
  - [Common Integration Patterns](#common-integration-patterns)
    - [Timed Telemetry Publishing](#timed-telemetry-publishing)
    - [Command Acknowledgement Workflow](#command-acknowledgement-workflow)
    - [Graceful Degradation on Unsupported Parameters](#graceful-degradation-on-unsupported-parameters)
    - [Broadcast Handling and Time Sync](#broadcast-handling-and-time-sync)
  - [Troubleshooting Guide](#troubleshooting-guide)
    - [Common Mistakes to Avoid](#common-mistakes-to-avoid)
  - [File Structure Reference](#file-structure-reference)
    - [Your Project Structure](#your-project-structure)
  - [Example Project Gallery](#example-project-gallery)
  - [Glossary and Next Steps](#glossary-and-next-steps)
    - [Where to Go Next](#where-to-go-next)

---

## Quick Start (TL;DR)

✓ Flash MicroPython to the Pico W  
✓ Clone repository and install Python tools  
✓ Edit `config.json` with the MQTT settings and `main.py` with the WiFi credentials  
✓ Run `python scripts/deploy_demo.py --install-umqtt --project internal-temp-sensor`  
✓ Send test command: `mosquitto_pub -t hub/devices/.../commands/light ...`  
✓ Time to working device: ~15 minutes

## What the Library Provides vs. What You Implement

| Library provides | You implement |
| --- | --- |
| MQTT connection management and reconnection | Sensor reading logic |
| Command routing & acknowledgement helpers | Hardware-specific actuator control |
| Telemetry publishing helpers | Business/domain logic (e.g., temperature thresholds) |
| Status & heartbeat publishing | When to publish (timing, batching) |
| Errors when WiFi or the broker is down | WiFi connection, and restarting it or the board |

## Already Have a Working Pico Project?

If you already have sensor or actuator code running on a Pico:

1. Keep your existing modules untouched (e.g., `my_sensor.py`, `my_leds.py`).
2. Create a new `main.py` that imports those modules.
3. Connect WiFi, instantiate `PicoSwarmClient` and call `connect()` once.
4. Add publishing, command handling and heartbeats to your main loop, see [Timed Telemetry Publishing](#timed-telemetry-publishing).
5. (Optional) Register command handlers to expose remote control.

Your application logic stays the same—you are only adding networking capabilities.

## Getting Started

This chapter makes sure your workstation, Pico firmware, and MQTT infrastructure are ready. If something fails later, return here and confirm every prerequisite is met.

### Prerequisites

| Requirement | Why it matters | How to verify |
| --- | --- | --- |
| macOS, Linux, or Windows workstation | Provides the tooling required for MicroPython flashing and deployment. | `python3 --version` and `git --version` should succeed. |
| Python 3.10+ | Matches the tooling requirements in `requirements.txt` and ensures compatibility with the scripts. | Run `python3 --version` and confirm ≥ 3.10. |
| USB A-to-Micro-B cable (data capable) | Required for flashing firmware and deploying files via `mpremote`. | Ensure the Pico W appears as a serial device when plugged in. |
| WiFi network credentials | The Pico W must join your network to reach the MQTT broker. | Confirm SSID/password are correct and allow 2.4 GHz devices. |
| MQTT broker (e.g., Mosquitto) | Central hub for device communication. | `mosquitto_pub` and `mosquitto_sub` should connect successfully. |

### Install the Toolchain

Install the Python dependencies and CLI tools used throughout this guide:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt mpremote
mpremote --help
```

**Why:** The virtual environment isolates dependencies (`mpremote` and the unit test tooling) so that system-wide packages do not interfere with Pico deployment scripts.

### Clone and Verify the Repository

```bash
git clone https://github.com/IT-HUSET/mqtt-pico-swarm.git
cd mqtt-pico-swarm
git status
python -m unittest discover
```

**Why:** Running the tests before you start gives you a known-good baseline. If any test fails at this stage, resolve it before modifying the code so you do not chase false positives later.

### Prepare the Pico W

1. **Flash MicroPython** (only required once per board):

   ```bash
   wget https://micropython.org/resources/firmware/RPI_PICO_W-20240222-v1.22.0.uf2
   # Hold BOOTSEL while plugging in the Pico, copy the UF2 to the mounted drive.
   ```

2. **Install the MQTT client dependency** `umqtt.simple2`. The deployment script does it with `--install-umqtt`. To do it by hand, see [SETUP.md](SETUP.md#3-install-umqttsimple2-dependency); it is not in the `mip` index.

3. **Validate the REPL**:

   ```text
   mpremote connect auto repl
   >>> import network
   ```

   Leave the REPL with Ctrl+].

**Why:** Confirming a clean firmware and `umqtt.simple2` installation removes a large class of runtime failures (missing modules, incompatible firmware).

### Understand the Provisioning Flow

The following flowchart summarises how the library, scripts, and infrastructure interact from developer setup to an operational device:

```mermaid
flowchart TD
    A[Install Toolchain] --> B[Clone Repository]
    B --> C[Configure Device Secrets]
    C --> D[Run deploy_demo.py]
    D --> E{Deployment Succeeds?}
    E -- No --> F[Fix connectivity or USB issues]
    F --> D
    E -- Yes --> G[Device boots and connects]
    G --> H[Device publishes telemetry]
    H --> I[Hub issues command]
    I --> J[Device acknowledges]
```

**Key insight:** Deployment is iterative. If deployment fails, address connectivity problems first (USB cable, mpremote access, WiFi credentials) before debugging firmware or application logic.

---

## System Architecture Summary

### Component Overview

The MQTT Pico Swarm stack is structured to separate concerns and keep device firmware maintainable:

- **Application Code (examples or your own project):** Contains sensor logic, command handlers, and device-specific behaviour. Lives in `examples/` or your custom module.
- **PicoSwarmClient:** High-level API encapsulating connection management, telemetry publishing, and command acknowledgement.
- **CommandHandler:** Routes command payloads based on MQTT topics to the correct callback, including the `light` command.
- **ConnectionManager:** Keeps the MQTT connection alive, handles reconnects, and forwards incoming messages.
- **MQTTAdapter:** Thin wrapper around `umqtt.simple2`, normalising publish/subscribe behaviour and handling differences between MicroPython releases.
- **MessageBuilder:** Generates protocol-compliant JSON payloads for status, telemetry, events, and command acknowledgements.
- **Constants and Utilities:** Centralised topic templates, QoS levels, retain flags, and helper functions.

### Runtime Interactions

The runtime responsibilities are easiest to understand using a sequence diagram of the light command flow:

```mermaid
sequenceDiagram
    participant Hub
    participant Broker
    participant Pico as PicoSwarm Device
    participant LED as Onboard LED

    Pico->>Broker: Publish status / heartbeat
    Hub->>Broker: Publish command/light (QoS1)
    Broker->>Pico: Deliver command payload
    Pico->>LED: Apply action (set/toggle)
    Pico->>Broker: Publish command ack (QoS1)
    Broker->>Hub: Deliver acknowledgement
```

**Why it matters:** When you understand the message flow, you can reason about failure modes. For example, if the hub never receives an acknowledgement, trace the arrows backwards: did the Pico publish the ack? Did the broker deliver it? Did the hub subscribe to the ack topic?

---

## Development Environment Setup

### Python Environment

If you skipped the virtual environment earlier, set it up now. Running all scripts through `python -m` ensures the correct interpreter is used:

```bash
source .venv/bin/activate
python -m pip install -r requirements.txt mpremote
python -m unittest discover
```

**Why:** The deployment script runs `mpremote`, which must be on the path.

### Configuring Secrets and WiFi Credentials

The library reads the MQTT settings from `config.json` and never handles WiFi. In the example application, the WiFi credentials are the constants `NETWORK_SSID` and `NETWORK_PASSWORD` in `examples/internal-temp-sensor/main.py`, and the MQTT settings live in `examples/internal-temp-sensor/config.json`:

```json
{
  "device_id": "pico-lab-001",
  "device_type": "temperature_sensor",
  "firmware_version": "1.0.0",
  "heartbeat_interval": 60,
  "mqtt": {
    "broker": "192.168.1.10",
    "port": 1883,
    "username": "pico-swarm",
    "password": "pico-password",
    "client_id": "pico-lab-001"
  }
}
```

All fields are described in the [README](../README.md#configuration).

Both files are tracked by git, so do not commit them with your own secrets in them.

**Why:** Keeping configuration out of code lets you deploy the same code to multiple devices with only configuration changes applied at deployment time.

### Broker Connectivity Checklist

Before deploying the Pico, confirm that the workstation can reach the broker using the same credentials:

```bash
mosquitto_pub -h 192.168.1.10 -u pico-swarm -P pico-password -t "test/topic" -m "ping"
mosquitto_sub -h 192.168.1.10 -u pico-swarm -P pico-password -t "test/topic" -C 1
```

**Why:** If these commands fail, the Pico will fail too. Fix firewall rules or credentials now and avoid late-night debugging on constrained hardware.

---

## End-to-End Tutorial

This chapter walks through creating a configuration, deploying the example, sending an LED command, and extending the example with a custom sensor. The steps build on each other; complete them in order.

### Step 1: Create a Configuration

Copy the template and edit the values for your environment:

```bash
cp examples/internal-temp-sensor/config.json.example examples/internal-temp-sensor/config.json
```

Open `config.json` and set the broker and MQTT credentials verified earlier, and set the WiFi credentials in `main.py`. Double-check the `device_id`; it is used in topic construction and must be unique per device.

> **Device identity cheat sheet**
>
> - `device_id` — appears in every MQTT topic/payload (e.g. `hub/devices/{device_id}/status`). It must be globally unique across your fleet so the hub can route telemetry and commands correctly.
> - `mqtt.client_id` — the session identifier presented to the MQTT broker. If omitted in the config it automatically inherits `device_id`, but you can override it when you need a different broker-side identity.
> - Changing one **does not** update the other; keep them aligned unless you have a specific broker policy that requires distinct values.

**Why:** A misconfigured device ID will lead to clashing MQTT topics when you deploy multiple devices, causing incorrect command routing and telemetry attribution. Likewise, duplicate `mqtt.client_id` values make brokers disconnect existing sessions, so it pays to understand the distinction early.

### Step 2: Inspect the Example Application

Familiarise yourself with `examples/internal-temp-sensor/main.py`. This shortened version shows its structure; the main loop is explained in [Timed Telemetry Publishing](#timed-telemetry-publishing):

```python
from machine import Pin
from mqtt_pico_swarm import PicoSwarmClient
from mqtt_pico_swarm.constants import COMMAND_TYPE_LIGHT

led = Pin("LED", Pin.OUT)

connect_wifi(NETWORK_SSID, NETWORK_PASSWORD)  # defined in the example
client = PicoSwarmClient(config_file="config.json", debug=True)

@client.on_command(COMMAND_TYPE_LIGHT)
def handle_light(command):
    """Respond to LED set/toggle actions from the hub."""
    action = command.get("action") or "set"
    state = command.get("state")
    if action == "toggle":
        led.value(1 - led.value())
    elif action == "set" and state in ("on", "off"):
        led.value(1 if state == "on" else 0)
    else:
        client.acknowledge_command(command["command_id"], "failed", message="Unsupported action or state")
        return
    client.acknowledge_command(
        command["command_id"],
        "success",
        result={"current_state": "on" if led.value() else "off"},
    )

client.connect()
```

**Why:** Reading the example before making changes prevents accidental regressions. You should recognise the command handler registration, telemetry loop, and acknowledgement logic before implementing your own behaviour.

### Step 3: Deploy to the Pico W

Use the helper script to upload the library, its MQTT dependency, the example application and its configuration in one step. It replaces `main.py` and `config.json` on the board:

```bash
python scripts/deploy_demo.py \
  --port auto \
  --install-umqtt \
  --project internal-temp-sensor
```

- `--port auto` asks `mpremote` to find the Pico.
- `--install-umqtt` downloads and installs `umqtt.simple2`. It is only needed the first time.
- `--project` is the name of a directory in `examples/`. Without it, the script shows a menu.
- `--skip-config` leaves the board's `config.json` as it is.

Then start the example and watch its output with `mpremote connect auto repl`, followed by Ctrl+D to restart the board. A successful boot includes lines like these, among others and with a timestamp first:

```text
[Example] WiFi ansluten, IP: 192.168.1.42
[PicoSwarm] MQTT connected
[Example] Mäter intern temperatur: 23.40 °C
```

**Why:** Automating deployment ensures repeatability. Manual copying with `mpremote fs cp` is prone to missing files (e.g., forgetting the `lib/` folder) and increases onboarding time for new developers.

### Step 4: Exercise the LED Command

With the device online, start the `mosquitto_sub` command below in one terminal, and then publish a light command from another (replace the topic with your device ID):

```bash
mosquitto_pub \
  -h 192.168.1.10 \
  -u pico-swarm \
  -P pico-password \
  -t "hub/devices/pico-lab-001/commands/light" \
  -m '{"command_id":"cmd-1","type":"light","action":"toggle"}' \
  -q 1
```

The acknowledgement is not retained, so this must be running when it is sent:

```bash
mosquitto_sub \
  -h 192.168.1.10 \
  -u pico-swarm \
  -P pico-password \
  -t "hub/devices/pico-lab-001/commands/ack" \
  -v
```

Expected payload:

```json
{
  "command_id": "cmd-1",
  "device_id": "pico-lab-001",
  "status": "success",
  "timestamp": "2026-12-25T12:00:00Z",
  "message": "LED uppdaterad",
  "result": {
    "current_state": "on"
  }
}
```

**Why:** Verifying both the command and the acknowledgement confirms that your command handler, LED abstraction, and command ID propagation work end-to-end.

### Step 5: Integrate Your Existing Code

Most developers already have sensor and actuator code. The goal is to wrap that code with MQTT features without rewriting it.

#### 5.1 Identify Integration Points

Look at your existing loop and note where you:

- Read sensors
- Update actuators (LEDs, relays, etc.)
- Wait or sleep

These are the places where you will insert MQTT calls.

#### 5.2 Minimal Integration Pattern

**Before integrating MQTT:**

```python
import time
from my_sensor import read_temperature
from my_leds import update_leds

while True:
    temp = read_temperature()
    update_leds(temp)
    print("Temp:", temp)
    time.sleep(5)
```

**After integrating MQTT:**

```python
import time
from my_sensor import read_temperature
from my_leds import update_leds
from my_wifi import connect_wifi  # your own code, see README.md
from mqtt_pico_swarm import ConnectionError, PicoSwarmClient

PUBLISH_INTERVAL_MS = 5 * 1000

connect_wifi()
client = PicoSwarmClient(config_file="config.json")

@client.on_command("light")  # optional remote control
def remote_led_control(command):
    update_leds(manual_override=command.get("state") == "on")
    client.acknowledge_command(command["command_id"], "success")

client.connect()
connection = client._connection_manager  # internal, see Timed Telemetry Publishing
heartbeat_interval_ms = client.get_config()["heartbeat_interval"] * 1000

last_ticks = time.ticks_ms()
since_publish_ms = PUBLISH_INTERVAL_MS
since_heartbeat_ms = heartbeat_interval_ms

while True:
    ticks = time.ticks_ms()
    elapsed_ms = time.ticks_diff(ticks, last_ticks)
    last_ticks = ticks
    since_publish_ms += elapsed_ms
    since_heartbeat_ms += elapsed_ms

    try:
        connection.ensure_connected()
        connection.process_incoming()
        if since_publish_ms >= PUBLISH_INTERVAL_MS:
            temp = read_temperature()
            update_leds(temp)
            client.publish_data("temperature", {"temperature": temp})
            since_publish_ms = 0
        if since_heartbeat_ms >= heartbeat_interval_ms:
            client.send_heartbeat()
            since_heartbeat_ms = 0
    except ConnectionError as error:
        print("MQTT:", error)  # the next round reconnects

    time.sleep(0.1)
```

**Key insight:** Your sensor and LED modules stay untouched. The long `sleep(5)` is replaced by a timer, because commands are only handled once per round.

#### 5.3 Add Remote Control (Optional)

- Use `@client.on_command("your-command")` to register handlers.
- Use `client.acknowledge_command()` to confirm success or failure.
- Keep handlers short; move slow operations to the main loop if possible.

#### 5.4 Full Before/After Comparison

| Aspect | Before MQTT | After MQTT |
| --- | --- | --- |
| Sensor logic | `read_temperature()` | Same function call |
| Actuator logic | `update_leds(temp)` | Same function call |
| Networking | `print()` only | `client.publish_data()` |
| Remote control | Not available | Optional command handler |
| Error reporting | Serial console | Structured acknowledgements |

Once you validate the integration on one device, apply the same wrapper to other projects. The only parts that change are your domain-specific modules.

#### Bonus: Extending with Additional Sensors

When you are ready to add more sensors, reuse this pattern by importing additional modules and appending fields to the payload before publishing. The MQTT integration code remains identical.

---

## API Reference

This section condenses the most relevant API calls so you can code without reading the source files. Refer back to it as you implement your own application layer.

### High-Level Client API

[API.md](API.md) describes each method in full.

| Method | Description | Notes |
| --- | --- | --- |
| `PicoSwarmClient(config_file="config.json", debug=False)` | Creates a client. | The file is read by `connect()`. |
| `connect()` | Connects to the broker, subscribes to commands and publishes the `online` status. | WiFi must be up. Raises `NetworkUnavailableError` or `ConnectionError` on failure. Does nothing if already connected. |
| `start()` | Handles commands and sends heartbeats until `stop()` is called. | Blocks. Use it when the device has nothing else to do. |
| `stop()` / `disconnect()` | Publishes the `offline` status and closes the MQTT connection. `stop()` also ends `start()`. | WiFi stays up. |
| `publish_data(sensor_type, data, unit=None)` | Publishes sensor data. | `data` is a `dict`; serialisation handled internally. |
| `publish_event(event_type, event_code, message, severity="info")` | Emits event messages for diagnostics or alerts. | Use for non-telemetry, human-readable notifications. |
| `publish_log(level, logger, message, context=None)` | Publishes a log message. | |
| `publish_capabilities(capabilities)` | Describes the device's sensors and commands to the hub. | See [PROTOCOL.md](PROTOCOL.md). |
| `acknowledge_command(command_id, status, message="", result="")` | Sends command acknowledgements with result metadata. | Must be called if the command included a `command_id` (or the accepted `commandId`). |
| `send_heartbeat()` | Publishes a heartbeat now. | Needed only in your own main loop; `start()` does it by itself. |
| `update_config(updates)` | Changes and saves the configuration. | Only while disconnected. |

### Command Handling

| API | Usage |
| --- | --- |
| `@client.on_command(command_type)` | Decorator to register a callback for one command type, such as `COMMAND_TYPE_LIGHT` or a type of your own. There is no catch-all callback. |
| Callback signature | `def handler(command)`, where `command` is the parsed JSON. The return value is ignored. |
| Error propagation | An error raised in a callback is counted in the heartbeat's `error_count`. The hub gets no acknowledgement, so catch errors and send `failed` yourself. |

### Message Building

`MessageBuilder` is used internally, but understanding its outputs helps when inspecting MQTT payloads. Every payload has `device_id` and an ISO 8601 `timestamp`:

- `status_online()` / `status_offline()` → `{ "status": "online" | "offline", ... }`
- `heartbeat(uptime_seconds, memory_free, error_count)` → Keep-alive message consumed by the hub.
- `sensor_data(sensor_type, data, unit)` → Sent by `publish_data`.
- `command_ack(command_id, status, message, result)` → Sent by `acknowledge_command`.

### Command ID Format

Commands from the hub include a `command_id` field (snake_case when accessed from Python dictionaries). Always echo the same ID when acknowledging:

- Incoming: `{ "command_id": "cmd-123", "action": "set" }`
- Outgoing: `{ "command_id": "cmd-123", "status": "success", ... }`

This one-to-one mapping lets the hub correlate requests and responses reliably.

### Constants and Topics

Key constants exported from `mqtt_pico_swarm.constants`:

| Constant | Value | Purpose |
| --- | --- | --- |
| `COMMAND_TYPE_LIGHT` | `"light"` | MQTT topic suffix for light commands. |
| `COMMAND_TYPE_ACTION` | `"action"` | Generic device action commands. |
| `QOS_COMMAND_LIGHT` | `1` | QoS the hub should publish `light` commands with. The library itself subscribes to commands with QoS 0, so they are delivered at most once. |
| `device_command_topic(device_id, command_type)` | | Helper to compute `hub/devices/{device_id}/commands/{type}`. |
| `device_ack_topic(device_id)` | | Helper for `hub/devices/{device_id}/commands/ack`. |

**Best practice:** Always use the helper functions to compose topics. Hard-coded strings drift over time and break when protocol updates land.

---

## Common Integration Patterns

### Timed Telemetry Publishing

If the device only answers commands, call `client.start()` after `connect()`; it also sends the heartbeats. To send readings at an interval, write your own main loop:

```python
import time
from mqtt_pico_swarm import ConnectionError, PicoSwarmClient

from my_sensor import read_temperature
from my_wifi import connect_wifi  # your own code, see README.md

PUBLISH_INTERVAL_MS = 10 * 1000

connect_wifi()
client = PicoSwarmClient(config_file="config.json")
client.connect()
connection = client._connection_manager
heartbeat_interval_ms = client.get_config()["heartbeat_interval"] * 1000

last_ticks = time.ticks_ms()
since_publish_ms = PUBLISH_INTERVAL_MS  # publish in the first round
since_heartbeat_ms = heartbeat_interval_ms

while True:
    ticks = time.ticks_ms()
    elapsed_ms = time.ticks_diff(ticks, last_ticks)
    last_ticks = ticks
    since_publish_ms += elapsed_ms
    since_heartbeat_ms += elapsed_ms

    try:
        connection.ensure_connected()
        connection.process_incoming()
        if since_publish_ms >= PUBLISH_INTERVAL_MS:
            client.publish_data("temperature", {"temperature_c": read_temperature()})
            since_publish_ms = 0
        if since_heartbeat_ms >= heartbeat_interval_ms:
            client.send_heartbeat()
            since_heartbeat_ms = 0
    except ConnectionError as error:
        print("MQTT:", error)  # the next round reconnects

    time.sleep(0.1)
```

- **`_connection_manager` is internal** and may change between versions. The library has no public method for handling commands without blocking, so the examples use it too.
- **Measure with ticks, not `time.time()`.** Time sync can set the clock while the loop runs, and the interval would be wrong.
- **`NetworkUnavailableError` ends the loop** when WiFi is down. Catch it to restart WiFi or the board.

**Why:** Separating the telemetry timer from command processing prevents the device from becoming unresponsive when no sensor update is due.

### Command Acknowledgement Workflow

Explicitly acknowledging commands—even failures—improves operational visibility. The following example surfaces error details to the hub:

```python
from mqtt_pico_swarm.constants import COMMAND_TYPE_ACTION

@client.on_command(COMMAND_TYPE_ACTION)
def handle_action(payload):
    command_id = payload.get("commandId") or payload.get("command_id")
    try:
        perform_action(payload)
    except RuntimeError as error:
        if command_id:
            client.acknowledge_command(
                command_id,
                "failed",
                message=str(error),
                result={"retryable": False},
            )
        return

    if command_id:
        client.acknowledge_command(
            command_id,
            "success",
            result={"performed": True},
        )
```

**Why:** Providing structured failure metadata allows the hub to decide whether to retry automatically or alert an operator.

### Graceful Degradation on Unsupported Parameters

When commands include fields the device cannot honour (e.g., `brightness` for a simple on/off LED), acknowledge the limitation instead of silently dropping the information.

**Without Graceful Degradation:**

- Hub sends: `{ "action": "set", "state": "on", "brightness": 50 }`
- Device: Crashes or ignores `brightness`
- Result: Hub cannot tell what happened ❌

**With Graceful Degradation:**

- Hub sends: `{ "action": "set", "state": "on", "brightness": 50 }`
- Device: Turns on LED, acknowledges with `{ "current_state": "on", "brightness_support": false }`
- Result: Hub updates UI accurately and can hide brightness controls ✓

Implementation example:

```python
from machine import Pin
from mqtt_pico_swarm.constants import COMMAND_TYPE_LIGHT

led = Pin("LED", Pin.OUT)
SUPPORTED_ACTIONS = {"set", "toggle"}
SUPPORTED_STATES = {"on", "off"}

@client.on_command(COMMAND_TYPE_LIGHT)
def handle_light(payload):
    command_id = payload.get("commandId") or payload.get("command_id")
    action = (payload.get("action") or "set").lower()
    state = (payload.get("state") or "off").lower()
    brightness = payload.get("brightness")

    if action not in SUPPORTED_ACTIONS:
        client.acknowledge_command(command_id, "failed", message="Unsupported action")
        return

    if action == "set" and state not in SUPPORTED_STATES:
        client.acknowledge_command(command_id, "failed", message="Unsupported state")
        return

    turn_on = state == "on" if action == "set" else not led.value()
    led.value(1 if turn_on else 0)

    result = {"current_state": "on" if turn_on else "off"}
    if brightness is not None:
        result["brightness_support"] = False
    client.acknowledge_command(command_id, "success", result=result)
```

**Why:** Explicit communication of unsupported parameters keeps the hub team aligned with device capabilities.

### Broadcast Handling and Time Sync

The client subscribes to `hub/broadcast/time-sync` and sets the board's clock when a message arrives. Your application does not need any code for it. The payload is described in [PROTOCOL.md](PROTOCOL.md#time-synchronisation).

The library does not subscribe to the other broadcast topics, and there is no callback for broadcasts. To reach all devices, send the command to each one.

---

## Troubleshooting Guide

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| `mpremote` cannot find the device | USB cable is power-only, or another process is holding the serial port. | Use a known good data cable, run `lsof /dev/tty.usbmodem*`, and close conflicting terminals. |
| `connect()` raises `NetworkUnavailableError`, or the example stops with `Kunde inte ansluta till WiFi` | Incorrect SSID/password or 5 GHz network. | Double-check credentials, ensure the access point exposes a 2.4 GHz network. |
| No telemetry appears on the broker | MQTT credentials wrong or broker unreachable. | Re-run the broker connectivity checklist, verify firewall rules, confirm broker IP. |
| Command acknowledgement missing | Command handler raised an exception before `acknowledge_command`, or the `command_id` was missing. | Wrap handler logic in try/except, log errors, and send `failed` acknowledgements. |
| `MemoryError` during deployment | Files exceed Pico filesystem capacity. | Remove unused examples, compress assets, or use frozen modules. |
| `ValueError: Device has no controllable LED` | Pico variant lacks onboard LED alias. | Wire an external LED to a known GPIO and adjust `machine.Pin` configuration. |
| Broker receives malformed JSON | Manual publishes omitted quotes or used single quotes. | Use `mosquitto_pub -m '{"key":"value"}'` or `jq` to generate payloads safely. |

### Common Mistakes to Avoid

| Mistake | Impact | How to Avoid |
| --- | --- | --- |
| Acknowledging before the hardware state is confirmed | Hub reports success while device is still changing state | Update hardware first, then send acknowledgement |
| Running long operations inside command handlers | Blocks the event loop and delays other commands | Keep handlers quick; set flags and handle work in the main loop |
| A long `sleep()` in your own main loop | Commands are delayed | Handle incoming messages every round and sleep briefly, or use `start()` |
| Publishing telemetry only from inside command handlers | Data only updates when commands arrive | Keep telemetry publishing in your main loop |

When stuck, enable debug logging with `PicoSwarmClient(debug=True)`. This adds lines marked `[PicoSwarm]` in the serial output, making it easier to trace failures.

---

## File Structure Reference

The repository is organised to separate library code, examples, tests, and documentation:

```text
mqtt-pico-swarm/
├── docs/
│   ├── API.md
│   ├── ARCHITECTURE.md
│   ├── PROTOCOL.md
│   ├── SETUP.md
│   ├── integration_guide.md
│   └── schema/
├── examples/
│   ├── external-temp-sensor/
│   ├── internal-temp-sensor/
│   │   ├── config.json
│   │   ├── config.json.example
│   │   └── main.py
│   ├── seesaw-moist-sensor/
│   └── waveshare-oled-HAT/
├── scripts/
│   └── deploy_demo.py
├── src/
│   └── mqtt_pico_swarm/
│       ├── client.py
│       ├── commands.py
│       ├── config.py
│       ├── connection.py
│       ├── constants.py
│       ├── errors.py
│       ├── messages.py
│       ├── mqtt.py
│       ├── utils.py
│       └── __init__.py
└── tests/
    ├── test_client.py
    ├── test_commands.py
    └── ...
```

### Your Project Structure

When integrating the library into an existing project, keep a parallel structure:

```text
my_project/
├── main.py               # Wraps your existing logic with MQTT integration
├── config.json           # Your MQTT configuration
├── my_wifi.py            # Your WiFi connection code
├── my_sensor.py          # Your sensor module (unchanged)
├── my_leds.py            # Your actuator module (unchanged)
├── mqtt_pico_swarm/      # Copy of the library or installed as dependency
└── README.md
```

**Tip:** Keep your device-specific projects in `examples/` while developing. Once stable, extract them into a dedicated repository that pulls in the library as a Git submodule or package.

---

## Example Project Gallery

Use these real-world scenarios as inspiration. Each follows the same integration pattern—only the sensor/actuator modules change.

- **Soil Moisture Sensor with Auto-Pump:** Publishes soil moisture levels; hub sends "water now" command to trigger a relay.
- **Room Occupancy Indicator:** Motion sensor publishes events; hub toggles an LED strip for visual status.
- **Multi-Zone Climate Monitor:** Several Pico devices publish temperature and humidity; hub aggregates data and sends fan/heater commands.
- **Energy Monitor with LED Ring:** Measures current draw and updates a LED ring to visualise usage tiers.

---

## Glossary and Next Steps

- **Ack (Acknowledgement):** Response published by the device to confirm whether a command succeeded or failed.
- **Broadcast:** Message published by the hub under `hub/broadcast/`. The library handles `hub/broadcast/time-sync`.
- **Heartbeat:** Periodic message signalling liveness and resource usage.
- **QoS (Quality of Service):** MQTT delivery guarantee level (0 = at most once, 1 = at least once, 2 = exactly once).
- **Topic Template:** String pattern used to construct MQTT topics consistently (`hub/devices/{device_id}/...`).

### Where to Go Next

1. **Add Diagnostics:** Extend the example to publish battery voltage or RSSI if your hardware supports it.
2. **Implement Hub Automation:** Use the consistent acknowledgement payloads to trigger workflows (e.g., Home Assistant automations or a custom dashboard).
3. **Contribute Back:** If you discover a new pattern or fix, open a pull request so the wider community benefits.
4. **Connect with the Community:**
   - Found a bug? Open an [Issue](https://github.com/IT-HUSET/mqtt-pico-swarm/issues) with `BUG` in the title so maintainers can triage quickly.
   - Have a feature idea? Start a [Discussion](https://github.com/IT-HUSET/mqtt-pico-swarm/discussions) to gather feedback before implementation.
   - Need help? Search or post in Discussions—someone may already have solved it.
5. **Automate Deployments:** Integrate the deployment script into your CI tooling to provision devices with known-good firmware artifacts.

By following this guide you now understand not only how to operate the MQTT Pico Swarm library but also why each step exists. Keep iterating on the patterns, share improvements with your team, and treat this document as the canonical starting point for every new Pico W integration.
