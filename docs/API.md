# API Documentation: MQTT Pico Swarm

**Date:** December 25, 2026

## Table of Contents

1. [Core Client Class](#core-client-class)
2. [Connection Management](#connection-management)
3. [Capabilities](#capabilities)
4. [Data Publishing](#data-publishing)
5. [Command Handling](#command-handling)
6. [Configuration Management](#configuration-management)
7. [Event Publishing](#event-publishing)
8. [Logging](#logging)
9. [Heartbeats](#heartbeats)
10. [Error Handling](#error-handling)
11. [Constants and Enums](#constants-and-enums)
12. [Complete Example: Temperature Sensor](#complete-example-temperature-sensor)

---

## Core Client Class

### `PicoSwarmClient`

The main class for MQTT communication with a central hub.

#### Constructor

```python
PicoSwarmClient(config_file="config.json", debug=False, mqtt_adapter=None, time_module=None)
```

**Parameters:**
- `config_file` (str): Path to JSON configuration file (default: "config.json")
- `debug` (bool): Print debug messages from the client (default: False)
- `mqtt_adapter`, `time_module`: Replacements for the MQTT adapter and the `time` module, mainly for tests

**Example:**
```python
client = PicoSwarmClient(config_file="config.json", debug=True)
```

The constructor does not read the file. `connect()` and `get_config()` do, and raise `ConfigurationError` if it is missing, is not valid JSON or has an invalid value.

---

## Connection Management

### `connect()`

Connect to the MQTT broker. The library never starts WiFi: connect it before the call.

```python
connect() -> bool
```

**Returns:** `True`. A failure raises an error, it never returns `False`.

**Behavior:**
- Reads and validates the configuration
- Sets the Last Will Testament (LWT), a retained `offline` status
- Connects to the MQTT broker, with up to `max_reconnect_attempts` attempts (0 means no limit) and a delay that doubles from `reconnect_delay` up to 60 seconds
- Subscribes to all command topics and to time sync
- Publishes the retained `online` status

**Raises:**
- `ConfigurationError` when the configuration is missing or invalid
- `NetworkUnavailableError` when WiFi is down
- `ConnectionError` when the last attempt fails

**Example:**
```python
client = PicoSwarmClient()
try:
    client.connect()
except PicoSwarmException as error:
    print("Connection failed:", error)
```

### `disconnect()`

Publish the `offline` status and close the MQTT connection. WiFi stays up.

```python
disconnect() -> None
```

**Example:**
```python
try:
    client.start()
finally:
    client.disconnect()
```

### `is_connected()`

```python
is_connected() -> bool
```

**Returns:** `True` if the MQTT connection is up as far as the client knows. A lost connection is noticed when the client next sends or checks for messages. WiFi is not checked.

**Example:**
```python
if client.is_connected():
    client.publish_data("sensor", {"value": 42})
```

### `start()`

Handle commands and send heartbeats until stopped (blocking call).

```python
start() -> None
```

**Behavior:**
- Sends a heartbeat at once and then every `heartbeat_interval` seconds
- Calls the registered callbacks for incoming commands
- Reconnects to the broker when the MQTT connection drops, with up to `max_reconnect_attempts` attempts
- Runs until `stop()` is called or an error below is raised

**Raises:**
- `NetworkUnavailableError` when WiFi is down. The library never starts WiFi, so the application has to restart it, or the board. It is not a subclass of `ConnectionError`; both are subclasses of `PicoSwarmException`.
- `ConnectionError` when the last reconnect attempt fails, or when a heartbeat cannot be sent.

**Must be called after** `connect()`

**Example:**
```python
client = PicoSwarmClient()
client.connect()

# Blocks until stop() is called or the connection is lost for good
try:
    client.start()
except PicoSwarmException as error:
    print("Restarting:", error)
    machine.reset()
```

### `stop()`

Make `start()` return, publish the `offline` status and disconnect from the broker. WiFi stays up. Call it from a command callback, because `start()` blocks.

```python
stop() -> None
```

**Example:**
```python
@client.on_command("restart")
def handle_restart(command):
    client.acknowledge_command(command["command_id"], "success")
    client.stop()

client.connect()
client.start()  # returns after stop()
machine.reset()
```

---

## Capabilities

### `publish_capabilities(capabilities)`

Publish a structured capabilities specification describing the device's
sensors and supported commands. This message is **retained** on the broker so
the hub can reconstruct the current capabilities even if the device is
offline.

```python
publish_capabilities(capabilities: dict) -> bool
```

**Parameters:**
- `capabilities` (dict): A JSON-serialisable dictionary that follows the
  capabilities schema described in `PROTOCOL.md` (section "Device
  Capabilities Message"). At minimum it SHOULD contain:
  - `sensors`: list of sensor descriptors
  - `commands`: list of command descriptors

The library will automatically inject:

- `device_id` – from the active configuration
- `device_type` – from the active configuration
- `firmware_version` – from configuration (if present)
- `schema_version` – currently `1` if not already set

**Returns:**
- `True` if published successfully. A failure raises `ConnectionError`.

**QoS:** 1 (At Least Once)

**Topic:** `hub/devices/{device_id}/capabilities` (retained)

**Example - Simple Capabilities:**

```python
CAPABILITIES = {
    "sensors": [
        {
            "id": "cpu_temp",
            "display_name": "CPU-temperatur",
            "sensor_type": "temperature",
            "data_source": {"sensor_type": "temperature", "path": "data"},
            "measures": [
                {
                    "key": "temperature_c",
                    "display_name": "Temperatur",
                    "unit": "°C",
                    "value_type": "number",
                    "precision": 2,
                }
            ],
        }
    ],
    "commands": [
        {
            "id": "trigger_data",
            "display_name": "Trigga mätning nu",
            "command_type": "trigger-data",
            "topic_suffix": "commands/trigger-data",
            "parameters": [],
        },
    ],
}

client.publish_capabilities(CAPABILITIES)
```

---

## Data Publishing

### `publish_data(sensor_type, data, unit=None, timestamp=None)`

Publish sensor data to the hub. Like the other publishing methods, it first reconnects if the connection is lost.

```python
publish_data(sensor_type: str, data: dict, unit: str = None, timestamp: str = None) -> bool
```

**Parameters:**
- `sensor_type` (str): Type of sensor (e.g., "DHT22", "DS18B20", "BME280")
- `data` (dict): Sensor readings as key-value pairs
- `unit` (str, optional): Unit of measurement (e.g., "celsius", "fahrenheit")
- `timestamp` (str, optional): ISO 8601 timestamp (auto-generated if not provided)

**Returns:**
- `True` if published successfully. A failure raises `ConnectionError`.

**QoS:** 1 (At Least Once)

**Topic:** `hub/devices/{device_id}/data`

**Example - Temperature and Humidity:**
```python
client.publish_data("DHT22", {
    "temperature": 22.5,
    "humidity": 65.3
}, unit="celsius")
```

**Example - Motion Detection:**
```python
client.publish_data("PIR", {
    "motion": True,
    "confidence": 0.95
})
```

---

## Command Handling

### `on_command(command_type, callback)`

Register callback function for specific command type. Without `callback`, it works as a decorator.

```python
on_command(command_type: str, callback: callable = None) -> callable
```

**Parameters:**
- `command_type` (str): Last segment of the command topic (`hub/devices/{device_id}/commands/{command_type}`): "config", "action", "restart", "trigger-data", "light", or custom type. The client subscribes to a custom type's topic when it is registered, or at the next connect if it is not connected
- `callback` (callable): Function to handle the command

**Callback Signature:**
```python
def callback(command: dict) -> None:
    # command is the received JSON, parsed and passed on unchanged (flat, no
    # nested "payload" object), for example on commands/action:
    # {
    #   "command_id": "cmd-12345",
    #   "type": "display_text",
    #   "text": "Hej",
    #   "line": 0
    # }
    pass
```

- `command_id` is the canonical id and is echoed in the acknowledgment. Senders use `command_id`; devices SHOULD also accept `commandId` from older senders: `command.get("command_id") or command.get("commandId")`.
- `type` equals the command's `id` in the device's capabilities. Commands that share a topic (`display_text` and `clear_display` both use `commands/action`) are told apart by it.
- The other top-level fields, apart from optional metadata such as `timestamp`, are command parameters, named as in capabilities; a dotted parameter name such as `mqtt.port` arrives nested, as `{"mqtt": {"port": 1883}}`. See [PROTOCOL.md §6 Command Message](PROTOCOL.md#6-command-message).

**Note:** The callback must call `acknowledge_command()`, because the library never does. Its return value is ignored. If it raises an error, the client counts it in `error_count` and carries on, but the hub gets no answer. Catch errors and acknowledge with `"failed"`.

**Example - Config Command:**
```python
@client.on_command("config")
def handle_config(command):
    print(f"Received config: {command}")

    # Apply your application's own settings here. For the library's settings,
    # see update_config().
    client.acknowledge_command(command['command_id'], "success")
```

**Example - Action Command:**
```python
@client.on_command("action")
def handle_action(command):
    command_id = command.get('command_id') or command.get('commandId')

    if command.get('type') == 'toggle_relay':
        relay.value(1 - relay.value())
        client.acknowledge_command(command_id, "success")
    else:
        client.acknowledge_command(command_id, "failed", "Unknown action")
```

### `acknowledge_command(command_id, status, message="", result="", timestamp=None)`

Send acknowledgment for received command.

```python
acknowledge_command(command_id: str, status: str, message: str = "",
                    result: dict | str = "", timestamp: str = None) -> bool
```

**Parameters:**
- `command_id` (str): ID of the command being acknowledged
- `status` (str): "success" or "failed"
- `message` (str, optional): Additional details about execution
- `result` (dict or str, optional): Result data, such as the new state
- `timestamp` (str, optional): ISO 8601 timestamp (auto-generated if not provided)

**Returns:**
- `True` if acknowledgment sent successfully. A failure raises `ConnectionError`.

**QoS:** 1 (At Least Once)

**Topic:** `hub/devices/{device_id}/commands/ack`

**Note:** Every command with a `command_id` needs one, also when it fails.

**Example:**
```python
@client.on_command("action")
def handle_command(command):
    try:
        # Execute command
        perform_action(command)
        
        # Acknowledge success
        client.acknowledge_command(
            command['command_id'],
            "success",
            "Action completed successfully"
        )
    except Exception as e:
        # Acknowledge failure
        client.acknowledge_command(
            command['command_id'],
            "failed",
            f"Error: {str(e)}"
        )
```

---

## Configuration Management

### `get_config()`

Get current device configuration.

```python
get_config() -> dict
```

**Returns:** Dictionary containing all configuration parameters

**Example:**
```python
config = client.get_config()
print(f"Device ID: {config['device_id']}")
print(f"Heartbeat interval: {config['heartbeat_interval']}")
```

### `update_config(updates, persist=True)`

Change the configuration and save it to the file. Only allowed while disconnected.

```python
update_config(updates: dict, persist: bool = True) -> dict
```

**Parameters:**
- `updates` (dict): New values. They are merged with the current configuration.
- `persist` (bool): Write the result to the configuration file (default: True)

**Returns:** Dictionary containing the new configuration

**Raises:** `ConfigurationError` when the client is connected, when a value is invalid, or when the file cannot be written

**When it takes effect:** At the next `connect()`. The `mqtt` section is the exception: a client keeps the broker, port, credentials and client id of its first `connect()`, so restart the board or create a new client.

**Example - Change settings by command:**
```python
new_settings = {}

@client.on_command("config")
def handle_config(command):
    if "heartbeat_interval" in command:
        new_settings["heartbeat_interval"] = command["heartbeat_interval"]
    client.acknowledge_command(command["command_id"], "success")
    client.stop()  # update_config() needs a closed connection

client.connect()
client.start()  # returns after stop()
if new_settings:
    client.update_config(new_settings)
machine.reset()
```

---

## Event Publishing

### `publish_event(event_type, event_code, message, severity="info", timestamp=None)`

Publish an event (error, warning, or info) to the hub.

```python
publish_event(event_type: str, event_code: str, message: str, 
              severity: str = "info", timestamp: str = None) -> bool
```

**Parameters:**
- `event_type` (str): "error", "warning", or "info"
- `event_code` (str): Machine-readable event code (e.g., "SENSOR_TIMEOUT")
- `message` (str): Human-readable description
- `severity` (str): "critical", "error", "warning", or "info" (default: "info")
- `timestamp` (str, optional): ISO 8601 timestamp (auto-generated if not provided)

**Returns:**
- `True` if published successfully. A failure raises `ConnectionError`.

**QoS:** 1 (At Least Once)

**Topic:** `hub/devices/{device_id}/events`

**Example - Sensor Timeout:**
```python
def read_sensor():
    try:
        sensor.measure()
        return sensor.temperature()
    except OSError:
        client.publish_event(
            event_type="error",
            event_code="SENSOR_TIMEOUT",
            message="DHT22 sensor did not respond",
            severity="warning"
        )
        return None
```

**Example - Memory Warning:**
```python
import gc

gc.collect()
free_mem = gc.mem_free()

if free_mem < 10000:  # Less than 10KB
    client.publish_event(
        event_type="warning",
        event_code="MEMORY_LOW",
        message=f"Only {free_mem} bytes free",
        severity="warning"
    )
```

---

## Logging

### `publish_log(level, logger, message, context=None, timestamp=None)`

Publish a structured log message from the device to the hub.

```python
publish_log(level: str, logger: str, message: str,
            context: dict | None = None, timestamp: str | None = None) -> bool
```

**Parameters:**
- `level` (str): Log level ("debug", "info", "warn", or "error").
- `logger` (str): Logical logger or class/source name (e.g. "soil_sensor.main").
- `message` (str): Human-readable log message.
- `context` (dict, optional): Additional structured metadata to include with the log.
- `timestamp` (str, optional): ISO 8601 timestamp (auto-generated if not provided).

**Returns:**
- `True` if published successfully. A failure raises `ConnectionError`.

**QoS:** 0 (At Most Once)

**Topic:** `hub/devices/{device_id}/logs`

**Example - Simple Info Log:**
```python
client.publish_log(
    level="info",
    logger="soil_sensor.main",
    message="Soil moisture sample collected"
)
```

**Example - Log with Context:**
```python
client.publish_log(
    level="debug",
    logger="soil_sensor.main",
    message="Raw moisture value",
    context={"moisture_raw": raw_value}
)
```

---

## Heartbeats

`start()` sends heartbeats by itself. An application with its own main loop calls `send_heartbeat()` instead.

### `send_heartbeat()`

Publish a heartbeat now, with `uptime_seconds` since `connect()`, `memory_free` and `error_count`.

```python
send_heartbeat() -> bool
```

**Returns:**
- `True` if published successfully. A failure raises `ConnectionError`.

**QoS:** 0 (At Most Once)

**Topic:** `hub/devices/{device_id}/heartbeat`

**Note:** Without `start()`, call it at least every six days, or `uptime_seconds` is wrong. The parameter `now` from older versions is accepted but ignored.

### `get_error_count()`

Get the number of errors raised by command callbacks. It is sent as `error_count` in each heartbeat.

```python
get_error_count() -> int
```

---

## Error Handling

### Exception Types

```
PicoSwarmException (base for all library exceptions)
  +-- ConfigurationError       invalid or missing configuration
  +-- ConnectionError          the broker cannot be reached, or the client is not connected
  +-- MessageError             a callback is not callable
  +-- NetworkUnavailableError  WiFi is down
  +-- TimeoutError             not raised by the library today
```

Import them from `mqtt_pico_swarm`. `ConnectionError` and `TimeoutError` are not Python's built-in errors with the same names, so `except ConnectionError` without the import does not catch the library's.

`start()` raises `RuntimeError` if `connect()` has not been called.

### Error Handling Best Practices

```python
import machine
from mqtt_pico_swarm import PicoSwarmClient, PicoSwarmException

client = PicoSwarmClient()

try:
    client.connect()
    client.start()
except PicoSwarmException as error:
    print("Restarting:", error)
    machine.reset()
```

The restart also reconnects WiFi, if your startup code does that.

---

## Constants and Enums

Import them from `mqtt_pico_swarm.constants`.

### Command Types

```python
COMMAND_TYPE_CONFIG = "config"
COMMAND_TYPE_ACTION = "action"
COMMAND_TYPE_RESTART = "restart"
COMMAND_TYPE_TRIGGER_DATA = "trigger-data"
COMMAND_TYPE_LIGHT = "light"
```

### Event Types

```python
EVENT_TYPE_ERROR = "error"
EVENT_TYPE_WARNING = "warning"
EVENT_TYPE_INFO = "info"
```

### Severity Levels

```python
SEVERITY_CRITICAL = "critical"
SEVERITY_ERROR = "error"
SEVERITY_WARNING = "warning"
SEVERITY_INFO = "info"
```

### Common Event Codes

The library has no constants for event codes. Use these strings when they fit:

`SENSOR_TIMEOUT`, `WIFI_DISCONNECT`, `MQTT_DISCONNECT`, `INVALID_CONFIG`, `MEMORY_LOW`, `COMMAND_FAILED`, `INVALID_MESSAGE_FORMAT`

---

## Complete Example: Temperature Sensor

The sensor is read when the hub sends the command `read_now`. To send readings at an interval, see [Timed Telemetry Publishing](integration_guide.md#timed-telemetry-publishing).

```python
import machine
from dht import DHT22
from mqtt_pico_swarm import PicoSwarmClient, PicoSwarmException

from my_wifi import connect_wifi  # your own code, see README.md

sensor = DHT22(machine.Pin(15))
client = PicoSwarmClient(config_file="config.json")

@client.on_command("action")
def handle_action(command):
    command_id = command.get("command_id")
    if command.get("type") != "read_now":
        client.acknowledge_command(command_id, "failed", "Unknown action")
        return
    try:
        sensor.measure()
    except OSError as error:
        client.publish_event("error", "SENSOR_READ_FAILED", str(error), "warning")
        client.acknowledge_command(command_id, "failed", str(error))
        return
    client.publish_data("DHT22", {
        "temperature": sensor.temperature(),
        "humidity": sensor.humidity()
    }, unit="celsius")
    client.acknowledge_command(command_id, "success")

def main():
    connect_wifi()
    try:
        client.connect()
        client.publish_event("info", "DEVICE_STARTED", "Sensor initialized")
        client.start()
    except PicoSwarmException as error:
        print("Restarting:", error)
        machine.reset()
    finally:
        client.disconnect()  # after Ctrl+C

if __name__ == "__main__":
    main()
```

---

## See Also

- [README.md](../README.md) - Project overview
- [integration_guide.md](integration_guide.md) - Step-by-step guide
- [PROTOCOL.md](PROTOCOL.md) - MQTT protocol specification
- [ARCHITECTURE.md](ARCHITECTURE.md) - System design
