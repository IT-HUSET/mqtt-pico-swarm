# Changelog

<!-- cspell:ignore docstrings Pico -->

All notable changes to this project will be documented in this file.

## [Unreleased]

<!-- markdownlint-disable-next-line MD024 -->
### Changed

- `docs/PROTOCOL.md`: use a broker that stores every retained message, and let a heartbeat override a retained `offline` (#17).
- `docs/API.md` and `docs/integration_guide.md` match the code. They described methods that do not exist, such as `from_config_file()`, `process_incoming_commands()`, `set_heartbeat_callback()` and `on_connect()`, and wrong keys in `config.json`.

<!-- markdownlint-disable-next-line MD024 -->
### Fixed

- `stop()` called from a command callback no longer leaves the device connected with the status `online` when a heartbeat is due at the same time (#24).
- Examples: heartbeats and sensor readings keep their interval when the clock is set while the device runs, as in `start()` since 1.2.2 (#18). A device built from an example needs the same change in its own main loop.

## [1.2.2] - 2026-12-25

<!-- markdownlint-disable-next-line MD024 -->
### Fixed

- Heartbeats and `uptime_seconds` are no longer affected when the clock is set while the device runs. Before, heartbeats stopped if it was set back, and the uptime jumped if it was set forward (#18). `send_heartbeat(now=...)` ignores `now`.

## [1.2.1] - 2026-12-25

<!-- markdownlint-disable-next-line MD024 -->
### Added

- `NetworkUnavailableError` can be imported from `mqtt_pico_swarm`. API.md and README say that `start()` raises it when WiFi is down, and that the application restarts WiFi (#3). The behaviour is unchanged.

<!-- markdownlint-disable-next-line MD024 -->
### Fixed

- Time sync from `epoch_ms` sets the right date on ESP32, which counts time from 2000. Before, the clock ended up 30 years ahead (#4).
- Time sync from `epoch_ms` is exact to the second. Before, 32-bit floats on the board could make it wrong by up to two minutes, on Pico W too.

## [1.2.0] - 2026-12-25

<!-- markdownlint-disable-next-line MD024 -->
### Added

- `publish_log()` for structured device logs (`hub/devices/{device_id}/logs`) and `publish_capabilities()` for a retained description of a device's sensors and commands (`hub/devices/{device_id}/capabilities`).
- Installation with `mpremote mip install` from GitHub Pages.
- Examples `external-temp-sensor`, `seesaw-moist-sensor` and `waveshare-oled-HAT`; `deploy_demo.py` takes `--project`.
- JSON Schema for the capabilities payload (`docs/schema/capabilities.schema.json`) and a test that validates every example's published capabilities against it; `jsonschema` is installed on CPython through `requirements.txt`.
- PROTOCOL.md §8: `ui_hints.layout` panels and their fallback, closed parameter types (incl. `number`, `rgb`), dot-notation nested parameters, required `display_name`, and `confirm`.
- PROTOCOL.md §9: retained State Message (specification only; library support is phase 4).
- README: supported boards, including ESP32 and the import path it needs, and how to install unreleased changes. `AGENTS.md` guides coding agents.

<!-- markdownlint-disable-next-line MD024 -->
### Changed

- API.md and PROTOCOL.md describe commands as flat JSON with canonical `command_id` (`commandId` accepted) and `type` equal to the capabilities command `id`.

<!-- markdownlint-disable-next-line MD024 -->
### Fixed

- A reconnect inside the client republishes the retained `online` status. Before, the broker's `offline` last will for the lost connection stayed retained until the device restarted (kumlien/led-hack#49).
- The last will is built at each connect, so its timestamp is that connection's and not the first one's.
- SETUP.md, ARCHITECTURE.md and `requirements.txt` name the MQTT dependency the library imports, `umqtt.simple2`, and SETUP.md how to install it. They named `umqtt.robust2`. The unused `docs/mip/` manifest, which pointed to files that were never published, is removed.
- A custom command type registered with `on_command` is now subscribed to, at once when connected and otherwise at the next connect. Before, only the five built-in types were, so its commands never arrived (#8).

## [1.1.0] - 2025-11-16

### Added

- Light command support throughout the stack (`COMMAND_TYPE_LIGHT`, QoS settings, and command handler subscription).
- On-device LED control in `examples/internal-temp-sensor/main.py`, including set/toggle actions and command acknowledgements.
- Beginner-friendly docstrings and logging clarifications in the example to ease onboarding.

### Changed

- Updated protocol documentation with the light command schema, example payloads, and acknowledgement expectations.
- Refined the examples README with an English-only getting-started guide, scripted deployment workflow, and option descriptions.

### Fixed

- Clarified deployment instructions and package installation flags to prevent confusion when copying the demo to a Pico W.

## [1.0.0] - 2025-11-12

<!-- markdownlint-disable-next-line MD024 -->
### Added

- Initial release of `mqtt_pico_swarm` according to architecture and protocol docs
- Full implementation of the nine core modules (constants, errors, utils, config,
  messages, commands, mqtt adapter, connection manager, PicoSwarmClient)
- Unit tests covering configuration, messaging, commands, client orchestration,
  and connection backoff/network handling
- Basic example project demonstrating WiFi setup ahead of MQTT usage and
  publishing telemetry/heartbeats
- Documentation updates for examples and public API exports

<!-- markdownlint-disable-next-line MD024 -->
### Changed

- N/A

<!-- markdownlint-disable-next-line MD024 -->
### Fixed

- N/A
