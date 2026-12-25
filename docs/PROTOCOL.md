# MQTT Communication Protocol: Hub and Pico W IoT System

<!-- cSpell:words Pico pico Mosquitto Synchronisation -->

**Version:** 1.1  
**Date:** December 16, 2026  
**Scope:** Communication protocol between Raspberry Pi 5 Hub (Java) and Raspberry Pi Pico W clients (Python)

---

## Table of Contents

1. [Overview](#overview)
2. [Topic Structure](#topic-structure)
3. [Message Formats](#message-formats)
4. [Quality of Service (QoS) Strategy](#quality-of-service-qos-strategy)
5. [Connection Lifecycle](#connection-lifecycle)
6. [Heartbeat and Device Monitoring](#heartbeat-and-device-monitoring)
7. [Commands and Responses](#commands-and-responses)
8. [Error Handling](#error-handling)
9. [Time Synchronisation](#time-synchronisation)
10. [Examples](#examples)
11. [Implementation Checklist](#implementation-checklist)
12. [Version History](#version-history)
13. [Document References](#document-references)

---

## Overview

This document defines the MQTT protocol for communication between a central Hub (Raspberry Pi 5) and multiple Pico W client devices (up to ~100 devices). The communication is **event-driven** with periodic heartbeats for device status monitoring.

### Key Characteristics

- **Broker:** [Mosquitto MQTT Broker](https://mosquitto.org/) on Raspberry Pi 5
- **Port:** 1883 (standard MQTT)
- **Protocol Version:** MQTT 5.0 compatible
- **Architecture:** Hub-and-Spoke with Last Will Testament support
- **Communication Pattern:** Bidirectional (Hub <-> Pico W)

---

## Topic Structure

### 1. General Topic Hierarchy

All topics follow a hierarchical structure to organize communication:

```text
hub/
  devices/
    {device_id}/
      status
      data
      heartbeat
      events
      logs
      capabilities
      state
      commands/
        {command_type}
    registry
    broadcast
  system/
    health
    metrics
```

### 2. Detailed Topic Definitions

Every topic below uses `{device_id}` as the routing key. This is the same value you configure in `config.json` under `device_id`. The MQTT session identifier (`mqtt.client_id`) is independent; by default it inherits `device_id`, but brokers will treat it purely as the client connection name. Always keep `device_id` unique to avoid topic clashes, and ensure `mqtt.client_id` is unique to avoid the broker disconnecting active sessions.

#### **Device Status Topics** (Hub <- Pico W)

| Topic | Purpose | QoS | Retained | Frequency |
|-------|---------|-----|----------|-----------|
| `hub/devices/{device_id}/status` | Current device status (online/offline) | 1 | Yes | On change |
| `hub/devices/{device_id}/heartbeat` | Periodic heartbeat signal | 0 | No | Every 60 seconds |
| `hub/devices/{device_id}/data` | Sensor/event data from device | 1 | No | Event-driven |
| `hub/devices/{device_id}/events` | Device events (errors, warnings) | 1 | No | Event-driven |
| `hub/devices/{device_id}/logs` | Application/device log messages | 0 | No | Event-driven |
| `hub/devices/{device_id}/capabilities` | Device capabilities (sensors, commands) | 1 | Yes | On connect / capability change |
| `hub/devices/{device_id}/state` | Current device state per command (not yet implemented in the library) | 1 | Yes | On connect / state change |

#### **Device Command Topics** (Hub -> Pico W)

| Topic | Purpose | QoS | Retained | Direction |
|-------|---------|-----|----------|-----------|
| `hub/devices/{device_id}/commands/config` | Configuration updates | 2 | No | Hub -> Pico |
| `hub/devices/{device_id}/commands/action` | Action commands (on/off, start/stop) | 1 | No | Hub -> Pico |
| `hub/devices/{device_id}/commands/restart` | Restart device | 2 | No | Hub -> Pico |

#### **Broadcast Topics** (Hub -> All Pico W)

| Topic | Purpose | QoS | Retained |
|-------|---------|-----|----------|
| `hub/broadcast/message` | Broadcast messages to all devices | 0 | No |
| `hub/broadcast/config-update` | System-wide configuration updates | 1 | No |
| `hub/broadcast/time-sync` | Current hub UTC time for device clocks | 1 | Yes |

#### **System Topics**

| Topic | Purpose | QoS | Retained |
|-------|---------|-----|----------|
| `hub/system/health` | Hub health status | 1 | Yes |
| `hub/devices/registry` | Active devices list | 1 | Yes |

### 3. Topic Naming Conventions

- Use **lowercase** with **hyphens** for multi-word topics.
- Use `{device_id}` as a placeholder for actual device identifiers.
- Example device IDs: `pico-001`, `pico-002`, etc.
- Example topic: `hub/devices/pico-001/status`.

---

## Message Formats

### 1. Device Status Message

**Topic:** `hub/devices/{device_id}/status`

**Payload (JSON):**

```json
{
  "device_id": "pico-001",
  "device_type": "temperature_sensor",
  "status": "online",
  "timestamp": "2025-11-05T10:37:00Z",
  "firmware_version": "1.2.0",
  "ip_address": "192.168.1.101",
  "signal_strength": -65
}
```

**Fields:**

- `device_id` (string): Unique device identifier
- `device_type` (string): Type of device (temperature_sensor, motion_detector, etc.)
- `status` (string): "online" or "offline"
- `timestamp` (ISO 8601): UTC timestamp
- `firmware_version` (string): Device firmware version
- `ip_address` (string): Device IP address
- `signal_strength` (int): WiFi signal strength in dBm

### 2. Heartbeat Message

**Topic:** `hub/devices/{device_id}/heartbeat`

**Payload (JSON):**

```json
{
  "device_id": "pico-001",
  "timestamp": "2025-11-05T10:37:00Z",
  "uptime_seconds": 3600,
  "memory_free": 45000,
  "error_count": 0
}
```

**Fields:**

- `device_id` (string): Unique device identifier
- `timestamp` (ISO 8601): UTC timestamp
- `uptime_seconds` (integer): Device uptime in seconds
- `memory_free` (integer): Free memory in bytes
- `error_count` (integer): Number of errors since last heartbeat

### 3. Sensor Data Message

**Topic:** `hub/devices/{device_id}/data`

**Payload (JSON) - Example for Temperature Sensor:**

```json
{
  "device_id": "pico-001",
  "sensor_type": "DHT22",
  "data": {
    "temperature": 22.5,
    "humidity": 65.3
  },
  "timestamp": "2025-11-05T10:37:15Z",
  "unit": "celsius"
}
```

**Generic Fields:**

- `device_id` (string): Unique device identifier
- `sensor_type` (string): Type of sensor
- `data` (object): Sensor-specific data (structure varies per sensor type)
- `timestamp` (ISO 8601): When measurement was taken
- `unit` (string): Unit of measurement (optional)

### 4. Event Message

**Topic:** `hub/devices/{device_id}/events`

**Payload (JSON):**

```json
{
  "device_id": "pico-001",
  "event_type": "error",
  "event_code": "SENSOR_TIMEOUT",
  "message": "Temperature sensor did not respond within timeout period",
  "severity": "warning",
  "timestamp": "2025-11-05T10:37:20Z"
}
```

**Fields:**

- `device_id` (string): Unique device identifier
- `event_type` (string): "error", "warning", "info"
- `event_code` (string): Machine-readable event identifier
- `message` (string): Human-readable description
- `severity` (string): "critical", "error", "warning", "info"
- `timestamp` (ISO 8601): When event occurred

### 5. Log Message

**Topic:** `hub/devices/{device_id}/logs`

**Payload (JSON):**

```json
{
  "device_id": "pico-001",
  "level": "info",
  "logger": "soil_sensor.main",
  "message": "Soil moisture sample collected",
  "timestamp": "2025-11-05T10:37:25Z",
  "context": {
    "moisture_raw": 1023,
    "retry_count": 0
  }
}
```

**Fields:**

- `device_id` (string): Unique device identifier
- `level` (string): Log level ("debug", "info", "warn", "error")
- `logger` (string): Logical logger or class/source name
- `message` (string): Human-readable log message
- `timestamp` (ISO 8601): When log entry was created
- `context` (object, optional): Additional structured metadata for the log entry

### 6. Command Message

**Topic:** `hub/devices/{device_id}/commands/{command_type}`

A command is one flat JSON object: the command's parameters are top-level fields beside `command_id` and `type`, never nested under a `payload` object. Devices receive the parsed JSON unchanged (see `on_command` in [API.md](API.md#on_commandcommand_type-callback)).

**Payload (JSON) - Example Config Command:**

```json
{
  "command_id": "cmd-12345",
  "type": "update_config",
  "heartbeat_interval": 120,
  "sensor_sample_rate": 10,
  "max_retries": 3,
  "timestamp": "2025-11-05T10:37:30Z"
}
```

**Fields:**

- `command_id` (string, required): Unique command identifier, echoed in the acknowledgment. This is the canonical spelling every sender uses. Devices SHOULD also accept `commandId` from older senders (`command.get("command_id") or command.get("commandId")`).
- `type` (string, required): For a command declared in the device's [capabilities](#8-device-capabilities-message), the command's `id`. Commands that share a `topic_suffix` are told apart by it: `display_text` and `clear_display` both go to `commands/action`.
- Parameter fields: one top-level field per command parameter, named as in capabilities. A dotted parameter name nests: `mqtt.broker` is sent as `{"mqtt": {"broker": ...}}`.
- `timestamp` (ISO 8601, optional): When the command was issued.
- `device_id` (string, optional): Target device; the topic already carries it.

**Payload (JSON) - Example Action Command** (the `display_text` command of `examples/waveshare-oled-HAT`):

```json
{
  "command_id": "cmd-12346",
  "type": "display_text",
  "text": "Hej",
  "line": 0
}
```

### 6. Command Acknowledgment

**Topic:** `hub/devices/{device_id}/commands/ack`

**Payload (JSON):**

```json
{
  "command_id": "cmd-12345",
  "device_id": "pico-001",
  "status": "acknowledged",
  "result": "success",
  "message": "Configuration updated successfully",
  "timestamp": "2025-11-05T10:37:45Z"
}
```

**Fields:**

- `command_id` (string): Reference to original command
- `device_id` (string): Device identifier
- `status` (string): "acknowledged", "processing", "success", "failed"
- `result` (string): "success" or "error"
- `message` (string): Optional details
- `timestamp` (ISO 8601): When acknowledgment was sent

### 7. Device Registry Message

**Topic:** `hub/devices/registry`

**Payload (JSON):**

```json
{
  "active_devices": [
    {
      "device_id": "pico-001",
      "device_type": "temperature_sensor",
      "status": "online",
      "last_seen": "2025-11-05T10:37:00Z",
      "firmware_version": "1.2.0"
    },
    {
      "device_id": "pico-002",
      "device_type": "motion_detector",
      "status": "online",
      "last_seen": "2025-11-05T10:36:55Z",
      "firmware_version": "1.1.5"
    }
  ],
  "total_devices": 2,
  "timestamp": "2025-11-05T10:37:00Z"
}
```

### 8. Device Capabilities Message

**Topic:** `hub/devices/{device_id}/capabilities`

**QoS:** 1 (At Least Once)  
**Retained:** Yes (latest capabilities are always available to the hub)

**Payload (JSON):**

```json
{
  "schema_version": 1,
  "device_id": "pico-001",
  "device_type": "soil_sensor",
  "friendly_name": "Soil sensor växthus A",
  "firmware_version": "1.2.0",
  "sensors": [
    {
      "id": "soil",
      "display_name": "Jordfuktighet",
      "sensor_type": "soil",
      "data_source": {
        "sensor_type": "soil",
        "path": "data"
      },
      "measures": [
        {
          "key": "moisture_percent",
          "display_name": "Jordfukt %",
          "unit": "%",
          "value_type": "number",
          "min": 0,
          "max": 100,
          "precision": 1
        },
        {
          "key": "temperature_c",
          "display_name": "Temperatur",
          "unit": "°C",
          "value_type": "number",
          "precision": 2
        }
      ]
    }
  ],
  "commands": [
    {
      "id": "trigger_data",
      "display_name": "Trigga mätning nu",
      "command_type": "trigger-data",
      "topic_suffix": "commands/trigger-data",
      "parameters": []
    },
    {
      "id": "light",
      "display_name": "Onboard LED",
      "command_type": "light",
      "topic_suffix": "commands/light",
      "parameters": [
        {
          "name": "state",
          "display_name": "Tillstånd",
          "type": "enum",
          "values": ["on", "off"],
          "required": true,
          "default": "on"
        }
      ]
    }
  ],
  "ui_hints": {
    "layout": [
      {
        "type": "sensor_panel",
        "sensor_id": "soil",
        "title": "Jordfuktighet",
        "primary_measure": "moisture_percent",
        "chart": { "enabled": true, "window_minutes": 60 }
      },
      {
        "type": "commands_panel",
        "title": "Styrning",
        "commands": ["light"]
      }
    ]
  },
  "extensions": {}
}
```

The payload is specified by the JSON Schema [`schema/capabilities.schema.json`](schema/capabilities.schema.json); the test suite validates every example in `examples/` against it. Known objects reject unknown keys, so a misspelt key fails validation instead of being ignored by a UI; vendor-specific fields go in `extensions`. The schema cannot check cross-references (that a `layout` entry names an existing sensor, measure or command) or that no parameter name is the prefix of another.

**Fields (top level):**

- `schema_version` (int): Capabilities schema version (currently `1`).
- `device_id` (string): Unique device identifier (added automatically by the library).
- `device_type` (string): Logical device type, mirroring `status` messages.
- `friendly_name` (string, optional): Human-friendly label for use in UI.
- `firmware_version` (string, optional): Firmware identifier.
- `sensors` (array): List of sensor capability descriptors.
- `commands` (array): List of supported command descriptors.
- `ui_hints` (object, optional): Hints for UI layout, see [UI layout](#ui-layout-ui_hintslayout).
- `extensions` (object, optional): Vendor/project-specific metadata; the only object that accepts arbitrary keys.

**Fields (sensor):** `id` (string, required), `display_name` (string, required), `sensor_type` (string), `data_source` (object: `sensor_type`, `path` – where the sensor's readings appear in `data` messages), `measures` (array, required).

**Fields (measure):** `key` (string, required, the field name in the sensor's data), `display_name` (string, required), `unit` (string), `value_type` (string), `min`, `max` (number), `precision` (integer, decimals to show).

**Fields (command):**

- `id` (string, required): Command identifier; sent as the command's `type` (see [Command Message](#6-command-message)).
- `display_name` (string, required): Button or form label.
- `command_type` (string): Informational command category.
- `topic_suffix` (string, required): Appended to `hub/devices/{device_id}/`, e.g. `commands/light`.
- `parameters` (array): Parameter descriptors, in form order.
- `confirm` (boolean, optional, default `false`): When `true`, the UI asks for a second confirmation before sending the command. Use it for commands that take the device offline or are hard to undo, such as opening a setup portal or moving to another broker.

**Fields (parameter):**

- `name` (string, required): Field name in the sent command. Segments of letters, digits, `_` and `-` joined by single dots; a dotted name nests: `mqtt.broker` is sent as `{"mqtt": {"broker": ...}}`, and `mqtt.broker` plus `mqtt.port` in one command are sent together as `{"mqtt": {"broker": ..., "port": ...}}`. A name must not also be the prefix of another (`mqtt` beside `mqtt.port`).
- `display_name` (string, required): Form label.
- `type` (string, required): One of the closed list below; any other value fails validation.
- `required` (boolean): Whether the form must have a value before sending.
- `default`: Initial value, of the type's JSON form.

| `type` | Sent as | Extra keys |
|--------|---------|------------|
| `string` | JSON string | – |
| `integer` | JSON integer | `min`, `max` (optional) |
| `number` | JSON number | `min`, `max` (optional) |
| `boolean` | `true` / `false` | – |
| `enum` | one of `values` (string) | `values` (required, non-empty array of strings) |
| `rgb` | `{"r": 0-255, "g": 0-255, "b": 0-255}` | – (`default` is an `{r, g, b}` object) |

`values` is allowed only on `enum`, and `min`/`max` only on `integer` and `number`.

**Labels and fallbacks:** `display_name` is required on every sensor, measure, command and parameter. For devices that predate this rule, a UI shows `name` (parameter), `id` (command, sensor) or `key` (measure) in its place, and shows `device_id` when `friendly_name` is absent.

#### UI layout (`ui_hints.layout`)

`layout` is an array of panels, rendered in order. Each panel has a `type`; any type other than these two fails validation:

- `sensor_panel`: `sensor_id` (required, a sensor `id`), `title` (optional; defaults to the sensor's `display_name`), `primary_measure` (optional, a measure `key` shown prominently), `chart` (optional object: `enabled` boolean, `window_minutes` integer ≥ 1).
- `commands_panel`: `title` (optional), `commands` (required, non-empty array of command `id`s, in display order).

**Fallbacks:**

- Commands named in no `commands_panel` render in one trailing panel after the layout, in declaration order. In the example above, `trigger_data` ends up there.
- Without `layout` (or without `ui_hints`), the UI shows all sensors, then all commands, in declaration order.

**Schema version:** These rules keep `schema_version` at `1`. They only add optional keys or tighten what the examples already did; a UI reading an older payload applies the fallbacks above.

**Notes:**

- The **hub** can use `sensors` and `commands` to dynamically generate dashboards
  and command forms without hardcoding individual device types.
- Devices SHOULD republish capabilities when a firmware upgrade changes the
  available sensors or commands.

### 9. State Message

**Topic:** `hub/devices/{device_id}/state`

**QoS:** 1 (At Least Once)  
**Retained:** Yes (a UI opened after a change still sees what the device does)

> **Status:** Specified only. The library does not publish state yet; support is planned for phase 4.

**Payload (JSON):**

```json
{
  "device_id": "pico-001",
  "timestamp": "2025-11-05T10:37:50Z",
  "state": {
    "light": {
      "state": "on"
    }
  }
}
```

**Fields:**

- `device_id` (string): Unique device identifier.
- `timestamp` (ISO 8601): When the state last changed.
- `state` (object): Keyed by command `id` from capabilities. Each value is the command's parameter object as it would be sent to reproduce the current state, nested per the dot notation of [§8](#8-device-capabilities-message), without `command_id` and `type`.

**Rules:**

- A device publishes its complete state on connect and after each command that changes it; the retained message is replaced each time, never merged.
- Values describe the result: a `light` command with `state: "toggle"` is stored as the resulting `"on"` or `"off"`.
- Commands with no lasting effect (such as `trigger_data`) are left out.

---

## Quality of Service (QoS) Strategy

### 1. QoS Levels Overview

According to MQTT 5.0 specification:

- **QoS 0 (At Most Once):** Message may be lost. No acknowledgment.
- **QoS 1 (At Least Once):** Message delivered at least once. Broker stores until acknowledged.
- **QoS 2 (Exactly Once):** Message delivered exactly once. Highest overhead.

### 2. QoS Assignment Strategy

| Message Type | QoS | Reasoning |
|--------------|-----|-----------|
| Heartbeat | 0 | Periodic; loss is acceptable (next heartbeat in 60s) |
| Status updates | 1 | Important for tracking device state |
| Sensor data | 1 | Data should be reliably delivered |
| Events | 1 | Error/warning events must be recorded |
| Configuration commands | 2 | Must be delivered exactly once, not duplicated |
| Restart commands | 2 | Critical; must not execute twice |
| Action commands | 1 | Important but not critical if missed by one heartbeat |
| Broadcast messages | 0 | Non-critical system messages |

### 3. Retained Messages

**Retained messages persist on the broker:**

| Topic | Retained | Reason |
|-------|----------|--------|
| `hub/devices/{device_id}/status` | Yes | Hub needs current status on connection |
| `hub/devices/{device_id}/capabilities` | Yes | A UI renders a device from its latest capabilities |
| `hub/devices/{device_id}/state` | Yes | A UI shows what a device does without waiting for the next command |
| `hub/devices/registry` | Yes | System needs current device registry |
| `hub/system/health` | Yes | Track last known hub health |
| Heartbeats | No | No value retaining old heartbeats |
| Sensor data | No | Old data not useful |
| Events | No | Historical events in database |
| Commands | No | Commands are transient |

**Use a broker that stores every retained message**, such as your own Mosquitto. A public broker may deliver a message to connected subscribers without storing it, so a UI opened later finds no status or capabilities, or an old status. `broker.emqx.io` did this in tests (#17).

---

## Connection Lifecycle

### 1. Device Registration Flow

```text
Pico W Starts Up
    |
    +-- Connect to WiFi
    |
    +-- Connect to MQTT Broker (port 1883)
    |
    +-- Subscribe to:
    |   - hub/devices/{device_id}/commands/config
    |   - hub/devices/{device_id}/commands/action
    |   - hub/devices/{device_id}/commands/{command_type} (restart, trigger-data, light, custom types)
    |   - hub/broadcast/#
    |
    +-- Publish Status Message (QoS 1, Retained)
         Topic: hub/devices/{device_id}/status
    |
    +-- Start Heartbeat Timer (60 second interval)
    |
    +-- Ready for Commands
```

### 2. Connection Parameters

**Last Will Testament (LWT):**

When a Pico W connects, it registers a Last Will message that the broker will publish if the connection is lost:

```text
Topic: hub/devices/{device_id}/status
Payload: {
  "device_id": "pico-001",
  "status": "offline",
  "timestamp": "2025-11-05T10:38:00Z"
}
QoS: 1
Retained: Yes
```

**Connection Settings (Pico W):**

- Clean Session: False (retain session state)
- Keep Alive: 60 seconds
- Connection Timeout: 30 seconds
- Auto-Reconnect: Yes (with exponential backoff)

### 3. Graceful Shutdown

```text
Pico W Shutdown Sequence:
  1. Stop publishing heartbeats
  2. Publish final status (status: "offline")
  3. Disconnect from MQTT
  4. Disconnect from WiFi
```

---

## Heartbeat and Device Monitoring

### 1. Heartbeat Strategy

Each Pico W device publishes a heartbeat message every **60 seconds**.

**Heartbeat Message:**

```json
{
  "device_id": "pico-001",
  "timestamp": "2025-11-05T10:37:00Z",
  "uptime_seconds": 3600,
  "memory_free": 45000,
  "error_count": 0
}
```

**Topic:** `hub/devices/{device_id}/heartbeat`  
**QoS:** 0 (fire and forget)  
**Retained:** No  
**Frequency:** Every 60 seconds

### 2. Hub Monitoring

The Hub tracks device status:

**Device Status Check Algorithm:**

```text
FOR EACH device:
  IF (current_time - last_heartbeat > 180 seconds):
    Mark device as "OFFLINE"
    Publish offline status to registry
    Trigger alert
  ELSE IF (current_time - last_heartbeat > 120 seconds):
    Mark device as "SUSPECT"
    Log warning
  ELSE:
    Mark device as "ONLINE"
```

**Timeout Values:**

- **Heartbeat Expected Every:** 60 seconds
- **Grace Period (SUSPECT):** 120 seconds (2 missed heartbeats)
- **Offline Threshold:** 180 seconds (3 missed heartbeats)
- **Stale status:** A hub or UI treats a device as online when a heartbeat arrives, even if the retained status it read says `offline` or is missing. An `offline` that arrives live, without the retain flag, still counts until the next heartbeat.

### 3. Device Registry Update

The Hub maintains an active device registry topic:

**Topic:** `hub/devices/registry`  
**Update Frequency:** Every device status change or every 60 seconds  
**QoS:** 1  
**Retained:** Yes

---

## Commands and Responses

### 1. Command Flow

```text
Hub Issues Command
    |
    +-- Publish to: [hub/devices/{device_id}/commands/{type}](#hub/devices/{device_id}/commands/{type})
    |                  (QoS 2, not retained)
    |
Pico W Receives Command
    |
    +-- Parse and validate
    |
    +-- Execute command
    |
    +-- Publish Acknowledgment
         Topic: [hub/devices/{device_id}/commands/ack](#hub/devices/{device_id}/commands/ack)
         (QoS 1, includes result status)
```

### 2. Command Types

#### **Config Command**

- **Topic:** `hub/devices/{device_id}/commands/config`
- **QoS:** 2
- **Purpose:** Update device configuration
- **Example Parameters:** heartbeat_interval, sensor_sample_rate, etc.

#### **Action Command**

- **Topic:** `hub/devices/{device_id}/commands/action`
- **QoS:** 1
- **Purpose:** Control device behavior
- **Example Parameters:** relay_state, led_control, etc.

#### **Restart Command**

- **Topic:** `hub/devices/{device_id}/commands/restart`
- **QoS:** 2
- **Purpose:** Restart the device
- **Payload:** Empty or timestamp

#### **Immediate Data Trigger**

- **Topic:** `hub/devices/{device_id}/commands/trigger-data`
- **QoS:** 1
- **Purpose:** Instruct a single device to publish its current sensor data immediately, outside the normal interval.
- **Payload:** `command_id` and `type`, plus optional metadata from the hub (e.g. `requested_at`).
  
  ```json
  {
    "command_id": "cmd-16273",
    "type": "trigger_data",
    "requested_at": "2024-11-15T15:23:10Z"
  }
  ```
  
- **Response:** Device publishes its standard `data` message to `hub/devices/{device_id}/data` and logs the trigger; no separate acknowledgment is required.

#### **Light Command**

- **Topic:** `hub/devices/{device_id}/commands/light`
  - The library subscribes to one topic per command type: the built-in ones, `light` included, and each type registered with `on_command`.
- **QoS:** 1 (at least once)
- **Retained:** No (transient state change)
- **Purpose:** Unified LED control for simple, PWM, and RGB-capable devices.
- **Design Principle:** Devices ignore unsupported parameters to enable graceful degradation across hardware variants.

**Payload Schema (JSON):**

```json
{
  "command_id": "unique-uuid-here",
  "type": "light",
  "timestamp": 1700000000,
  "action": "set",
  "state": "on",
  "brightness": 75,
  "color": {
    "r": 255,
    "g": 100,
    "b": 50
  }
}
```

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `command_id` | string (UUID) | Yes | Unique identifier echoed by acknowledgments. Devices SHOULD also accept `commandId` from older senders. |
| `type` | string | Yes | `light`, the command's `id` in capabilities. |
| `timestamp` | integer | Yes | Unix timestamp (seconds) when the command was issued. |
| `action` | string | Yes | `set` applies provided parameters; `toggle` flips the current state and ignores `state`, `brightness`, and `color`. |
| `state` | string | No | `on` or `off`. Ignored if `action` is `toggle`. |
| `brightness` | integer | No | 0–100 percent output. Ignored when the device lacks PWM support. |
| `color` | object | No | RGB tuple with `r`, `g`, `b` in range 0–255. Ignored when the device lacks RGB capability. |

**Example Payloads:**

- Basic on/off for all LED types:

  ```json
  {
    "command_id": "cmd-12345",
    "type": "light",
    "timestamp": 1700000000,
    "action": "set",
    "state": "on"
  }
  ```

- Dimmer-capable LED (color ignored by simpler devices):

  ```json
  {
    "command_id": "cmd-12346",
    "type": "light",
    "timestamp": 1700000001,
    "action": "set",
    "state": "on",
    "brightness": 75
  }
  ```

- RGB strip with brightness and color:

  ```json
  {
    "command_id": "cmd-12347",
    "type": "light",
    "timestamp": 1700000002,
    "action": "set",
    "state": "on",
    "brightness": 80,
    "color": {
      "r": 255,
      "g": 100,
      "b": 50
    }
  }
  ```

- Toggle regardless of current state:

  ```json
  {
    "command_id": "cmd-12348",
    "type": "light",
    "timestamp": 1700000003,
    "action": "toggle"
  }
  ```

Devices SHOULD respond on `hub/devices/{device_id}/commands/ack` with current state, brightness, and optional color details in the `result` object.

#### **Broadcast Commands**

- **Topic:** `hub/broadcast/config-update`
  - **QoS:** 1
  - **Purpose:** Update multiple devices at once (e.g. firmware rollout)
- **Topic:** `hub/broadcast/time-sync`
  - **QoS:** 1 (retained)
  - **Purpose:** Distribute the hub’s current UTC time to every Pico
  - **Example Payload:**

    ```json
    {
      "timestamp": "2025-11-15T15:21:30Z",
      "epoch_ms": 1731684090000,
      "source": "hub"
    }
    ```

## Time Synchronisation

Time synchronisation relies on the retained broadcast topic shown above. The hub publishes the latest UTC time in both ISO-8601 string form (`timestamp`) and epoch milliseconds (`epoch_ms`). Devices subscribe to this topic during connection and should:

1. Parse the payload defensively (handle retained messages, stale data, or missing fields).
2. Convert the timestamp to a struct_time and update the device RTC if the delta exceeds the device’s drift tolerance.
3. Log successes and failures so the hub can diagnose clock issues.
4. Honour the retained flag—new devices will receive the most recent time without waiting for a fresh broadcast.

Time broadcasts SHOULD be sent whenever the hub’s clock is corrected or at least once per hour to keep drift minimal.

### 3. Acknowledgment Protocol

All commands require acknowledgment. The acknowledgment echoes the command's id as `command_id`, whichever spelling (`command_id` or the accepted `commandId`) the command used:

**Pico W Acknowledgment:**

```json
{
  "command_id": "cmd-12345",
  "device_id": "pico-001",
  "status": "success",
  "timestamp": "2025-11-05T10:37:45Z"
}
```

**Possible Status Values:**

- `acknowledged`: Command received and being processed
- `processing`: Command in progress
- `success`: Command completed successfully
- `failed`: Command execution failed
- `timeout`: Command execution timed out

### 4. Hub Timeout for Acknowledgments

**Acknowledgment Timeout Algorithm:**

```text
FOR EACH command sent:
  Start timer for 30 seconds
  
  IF acknowledgment received:
    Log success
    Clear timer
  
  ELSE IF timer expires:
    Mark command as "NO_ACK"
    Log warning
    Optionally retry or escalate
```

---

## Error Handling

### 1. Connection Errors

**Pico W Behavior:**

```text
If connection lost:
  1. Stop all operations
  2. Attempt reconnect (every 5 seconds, max 10 times)
  3. If reconnect fails: Enter offline mode
  4. Resume operations when reconnected
  5. Last Will triggers on broker (marks offline)
```

**Hub Behavior:**

```text
If Pico W goes offline:
  1. Last Will message received (via LWT)
  2. Update device status to "offline"
  3. Update device registry
  4. Log disconnection event
  5. Trigger monitoring alert
```

### 2. Message Errors

**Pico W - Receive Error:**

```json
{
  "device_id": "pico-001",
  "event_type": "error",
  "event_code": "INVALID_MESSAGE_FORMAT",
  "message": "Received malformed JSON on commands topic",
  "severity": "warning",
  "timestamp": "2025-11-05T10:38:00Z"
}
```

**Hub - Receive Error:**

```json
{
  "hub_event": "malformed_message",
  "source_device": "pico-001",
  "topic": "hub/devices/pico-001/data",
  "error": "JSON parsing failed",
  "timestamp": "2025-11-05T10:38:00Z"
}
```

### 3. Timeout Errors

**Command Timeout:**

If Pico W doesn't acknowledge within 30 seconds:

```json
{
  "command_id": "cmd-12345",
  "device_id": "pico-001",
  "status": "no_acknowledgment",
  "error": "No ACK received within 30 seconds",
  "timestamp": "2025-11-05T10:38:15Z"
}
```

### 4. Error Event Codes

**Common Error Codes:**

| Code | Severity | Description |
|------|----------|-------------|
| `SENSOR_TIMEOUT` | WARNING | Sensor not responding |
| `WIFI_DISCONNECT` | ERROR | WiFi connection lost |
| `MQTT_DISCONNECT` | ERROR | MQTT connection lost |
| `INVALID_CONFIG` | ERROR | Configuration parameter rejected |
| `MEMORY_LOW` | WARNING | Available memory critically low |
| `COMMAND_FAILED` | ERROR | Command execution failed |
| `INVALID_MESSAGE_FORMAT` | WARNING | Malformed message received |

---

## Examples

### Example 1: Complete Device Connection Sequence

```text
Time: 10:30:00 - Pico W boots
  -> Connects to WiFi
  -> Connects to MQTT (client_id: pico-001, clean_session: false)
  -> Subscribes to: hub/devices/pico-001/commands/{command_type}, one per command type
  -> Subscribes to: hub/broadcast/#

Time: 10:30:02 - Pico W sends status
  -> Publishes (QoS 1, Retained):
    Topic: hub/devices/pico-001/status
    Payload: {"device_id": "pico-001", "status": "online", ...}
  -> Sets LWT for status: offline

Time: 10:30:05 - Hub receives status
  -> Updates database: pico-001 = ONLINE
  -> Updates registry topic

Time: 10:31:00 - Pico W sends heartbeat
  -> Publishes (QoS 0):
    Topic: hub/devices/pico-001/heartbeat
    Payload: {"device_id": "pico-001", "timestamp": "...", ...}

Time: 10:32:00 - Hub sends config command
  -> Publishes (QoS 2):
    Topic: hub/devices/pico-001/commands/config
    Payload: {"command_id": "cmd-001", "type": "update_config", ...}

Time: 10:32:01 - Pico W receives and processes command
  -> Updates configuration
  -> Publishes (QoS 1):
    Topic: hub/devices/pico-001/commands/ack
    Payload: {"command_id": "cmd-001", "status": "success", ...}

Time: 10:32:02 - Hub receives acknowledgment
  -> Logs command success
  -> Updates command history in database
```

### Example 2: Device Timeout and Offline Detection

```text
Time: 10:35:00 - Pico W last heartbeat
  -> Hub marks: ONLINE

Time: 10:36:30 - Pico W WiFi connection lost
  -> MQTT connection lost (Last Will triggered)
  -> Hub receives LWT message:
    Topic: hub/devices/pico-001/status
    Payload: {"device_id": "pico-001", "status": "offline", ...}

Time: 10:36:31 - Hub processes offline status
  -> Updates database: pico-001 = OFFLINE
  -> Updates registry topic
  -> Logs device disconnection
  -> Triggers monitoring alert

Time: 10:37:00 - Pico W reconnects
  -> Connects to WiFi
  -> Connects to MQTT
  -> Publishes new status (online)
  -> Hub detects reconnection
```

### Example 3: Sensor Data Collection (Event-Driven)

```text
Time: 10:40:15 - Temperature sensor reports new reading
  -> Pico W reads: temp=22.5C, humidity=65%
  -> Publishes (QoS 1):
    Topic: hub/devices/pico-001/data
    Payload: {
      "device_id": "pico-001",
      "sensor_type": "DHT22",
      "data": {"temperature": 22.5, "humidity": 65.0},
      "timestamp": "2025-11-05T10:40:15Z"
    }

Time: 10:40:16 - Hub receives sensor data
  -> Validates JSON
  -> Stores in database
  -> Updates UI/dashboard
  -> Checks thresholds (trigger alerts if needed)
```

---

## Implementation Checklist

### Pico W Client Requirements

- [ ] WiFi connection with auto-reconnect
- [ ] MQTT connection with Last Will Testament
- [ ] Topic subscriptions for all command types
- [ ] JSON serialization/deserialization
- [ ] Heartbeat timer (60 second interval)
- [ ] Command acknowledgment mechanism
- [ ] Error event publishing
- [ ] Graceful reconnection handling
- [ ] Configuration persistence (JSON file)

### Hub Server Requirements

- [ ] MQTT client connection to Mosquitto
- [ ] Topic subscriptions for all device topics
- [ ] Device registry database table
- [ ] Heartbeat monitoring with timeout detection
- [ ] Command sending and acknowledgment tracking
- [ ] Last Will Testament handling
- [ ] Error event logging
- [ ] Device status dashboard
- [ ] Command history tracking

---

## Version History

| Version | Date | Changes |
|---------|------|---------|
| 1.0 | 2025-11-05 | Initial protocol specification |
| 1.1 | 2026-12-16 | Capabilities contract for a generic admin UI: `ui_hints.layout` and its fallback, closed parameter types (incl. `number`, `rgb`), dot-notation parameters, required `display_name`, `confirm`, JSON Schema; flat command payload with canonical `command_id` and `type` = command `id`; retained State Message (spec only) |

---

## Document References

- [MQTT 5.0 Specification](https://docs.oasis-open.org/mqtt/mqtt/v5.0/mqtt-v5.0.html)
- [Raspberry Pi Pico W](https://www.raspberrypi.com/documentation/microcontrollers/raspberry-pi-pico.html)
- [MicroPython](https://micropython.org/)
- [Eclipse Mosquitto](https://mosquitto.org/)
