# Capabilities contract for a generic admin UI

**Plan**: docs/specs/capabilities-admin-ui-contract/plan.json
**Story-ID**: S01

## Feature Overview and Goal

**Intent**: A generic admin UI (phase 2, its own top-level folder outside the mip package) must render panels and command forms for any device from its retained `capabilities` alone, so the contract it reads has to be pinned down and machine-checked first.

**Expected Outcomes**:

- [OC01] PROTOCOL.md §8 specifies `ui_hints.layout` with a fallback for commands outside it, a closed list of parameter types (including `rgb` and `number`), dot-notation nested parameters, required `display_name`, and an optional `confirm` flag.
- [OC02] A JSON Schema at `docs/schema/capabilities.schema.json` describes the published capabilities payload, and the unittest suite fails when any example in `examples/` breaks it.
- [OC03] API.md and PROTOCOL.md describe the command payload devices actually receive: flat parsed JSON, `command_id` as the canonical id with `commandId` accepted, and `type` set to the command's `id`.
- [OC04] A retained state message (topic and payload) is specified so a UI opened after a change can show what a device does; the library change is phase 4.


## Required Context

- `https://github.com/IT-HUSET/mqtt-pico-swarm/issues/5` – the six gaps and the proposed scope this story closes; the open questions are settled in Architecture Decision.
- `docs/PROTOCOL.md#8-device-capabilities-message` – the section extended; its example payload must still validate.
- `src/mqtt_pico_swarm/messages.py#MessageBuilder.capabilities` – fields the library injects (`device_id`, `device_type`, `firmware_version`, `schema_version`); the schema describes the payload after injection.


## Acceptance Scenarios

- **S01 [OC02] Every example's published capabilities validate**
  - **Given** each example directory whose code calls `publish_capabilities` (internal-temp-sensor, external-temp-sensor, seesaw-moist-sensor, waveshare-oled-HAT)
  - **When** its module-level `CAPABILITIES` dict is passed through `MessageBuilder.capabilities` and the decoded payload is validated against `docs/schema/capabilities.schema.json`
  - **Then** validation passes for all of them, and the test fails if an example directory that calls `publish_capabilities` yields no `CAPABILITIES` dict

- **S02 [OC01,OC02] Parameter types are a closed list**
  - **Given** a valid capabilities payload
  - **When** one command parameter has `"type": "color"` (not in the list `string`, `integer`, `number`, `boolean`, `enum`, `rgb`), or an `enum` parameter lacks a non-empty `values`
  - **Then** validation fails; the same payload with `"type": "rgb"` and `"default": {"r": 255, "g": 0, "b": 0}`, or `"type": "number"` with `min`/`max`, passes

- **S03 [OC01,OC02] Nested parameters use dot notation**
  - **Given** a `broker` command with parameters named `mqtt.broker` (`string`) and `mqtt.port` (`integer`), as in kumlien/led-hack
  - **When** validated
  - **Then** it passes; a parameter named `mqtt..port` or `.port` fails; PROTOCOL.md §8 states that `mqtt.broker` is sent as `{"mqtt": {"broker": ...}}`

- **S04 [OC01,OC02] Labels are required, with a documented fallback**
  - **Given** a valid capabilities payload
  - **When** a command parameter, command, sensor or measure lacks `display_name`
  - **Then** validation fails, and PROTOCOL.md §8 states the UI shows `name` (parameter), `id` (command, sensor) or `key` (measure) for devices that predate the rule, and `device_id` when `friendly_name` is absent

- **S05 [OC01,OC02] Layout panels and the fallback for commands outside them**
  - **Given** a payload whose `ui_hints.layout` holds a `sensor_panel` (`sensor_id`, optional `title`, `primary_measure`, `chart.enabled`, `chart.window_minutes`) and a `commands_panel` (optional `title`, `commands`)
  - **When** validated, and when a layout item has an unknown `type` such as `"gauge"`
  - **Then** the first passes and the second fails; PROTOCOL.md §8 states that commands named in no `commands_panel` render in a trailing panel after the layout, and that without `layout` the UI shows all sensors, then all commands, in declaration order

- **S06 [OC01,OC02] Dangerous commands carry `confirm`**
  - **Given** a command with `"confirm": true`
  - **When** validated
  - **Then** it passes, `"confirm": "yes"` fails, and PROTOCOL.md §8 states the UI asks for a second confirmation before sending a command with `confirm: true` (default `false`)

- **S07 [OC03] The command payload is documented as devices receive it**
  - **Given** API.md `on_command` and PROTOCOL.md §6 Command Message, the Light Command section and the Acknowledgment Protocol
  - **When** a reader follows them to send a `display_text` command to the waveshare-oled-HAT example
  - **Then** they send flat JSON `{"command_id": "...", "type": "display_text", "text": "Hej", "line": 0}`: the callback receives the parsed JSON unchanged, `command_id` is canonical and devices SHOULD also accept `commandId`, and every command a UI sends carries `"type"` equal to the command's `id` in capabilities, which is how commands sharing a `topic_suffix` are told apart

- **S08 [OC04] Retained state message is specified**
  - **Given** PROTOCOL.md
  - **When** a reader looks up how a UI learns a device's current state
  - **Then** a State Message section defines topic `hub/devices/{device_id}/state`, QoS 1, retained, payload `{"device_id", "timestamp", "state": {<command id>: <parameter object as it would be sent, nested per dot notation, without command_id/type>}}`, with a `light` example; the Retained Messages table lists it, and the section states the library support is not yet implemented (phase 4)


## Structural Criteria

- **SC01** `schema_version` stays `1`: the schema accepts only `1`, and `MessageBuilder.capabilities` is unchanged.
- **SC02** `python -m unittest discover` in CI installs `jsonschema` through `requirements.txt` alone; `.github/workflows/tests.yml` is unchanged and the MicroPython-only line keeps its marker.
- **SC03** No file under `src/` or `examples/` changes: device and library changes are phases 3 and 4.


## Scope & Boundaries

### Work Areas
- `docs/PROTOCOL.md` – §6 Command Message, §8 Device Capabilities Message, a new State Message section, Light Command, Acknowledgment Protocol, Retained Messages table, Version History
- `docs/API.md` – `on_command` callback signature and examples
- `docs/integration_guide.md` – the `mosquitto_pub` light example
- `docs/schema/capabilities.schema.json` – new
- `tests/test_capabilities_schema.py` – new
- `requirements.txt`

### What We're NOT Doing
- Cross-reference checks (a `layout` `sensor_id`/`commands` entry naming an existing sensor or command) – JSON Schema cannot express them; validation inside `publish_capabilities` is phase 4.
- A JSON Schema for the state message – the issue asks for one only for capabilities.
- Fixing devices that break the new rules (led-hack's missing parameter `display_name`, its `commandId`; `examples/internal-temp-sensor/main.py`, whose handlers read only `command_id`) – phase 3.
- Reconciling the Light Command's `action`/`state` fields with the examples' `state` enum (`on`/`off`/`toggle`), and its integer `timestamp` with §6's ISO 8601 – not among the issue's gaps.


## Architecture Decision

**Approach**: Extend PROTOCOL.md §8 in place and encode it as one draft 2020-12 JSON Schema; the test extracts each example's `CAPABILITIES` statically and validates it after `MessageBuilder.capabilities` injection, so it proves the payload the device publishes. Settled with the user on 2026-12-16: dot notation over an `object` type; `type = id` over a `fixed_payload` field; state keyed by command id; optional `confirm`; `schema_version` stays 1; `command_id` canonical; unlisted commands go in a trailing panel; `jsonschema` in `requirements.txt` with a CPython marker.
**Why this over the floor**: the floor (§8 as prose only) cannot meet OC02, which requires the suite to fail on a non-conforming example.


## Constraints & Gotchas

- **Constraint**: The examples' `main.py` files import MicroPython modules (`machine`, `network`) at top level, and `waveshare-oled-HAT/oled_profile.py` builds `CAPABILITIES` from the module-level name `CAPPABILITIES_SENSORS` – Workaround: parse with `ast` and evaluate the `CAPABILITIES` assignment with `ast.literal_eval`-style evaluation, resolving `Name` nodes from earlier module-level literal assignments in the same file; never import the example modules.
- **Constraint**: Strictness is the point – known objects set `additionalProperties: false`, with `extensions` (top level) as the outlet for vendor fields, so a misspelt key fails instead of being silently ignored by a UI.
  - ASSUMPTION: each object allows the keys used in §8's example, the four examples and S02–S06, and `value_type`, `command_type` and `sensor_type` stay open strings – a UI need for a closed list or a new key would change it.


## Implementation Plan

### Implementation Tasks

- **TI01** `requirements.txt` installs `jsonschema` on CPython only, beside the unchanged MicroPython line.
  - **Verify**: `cmd: grep -q 'platform_python_implementation == "MicroPython"' requirements.txt && python -m pip install -r requirements.txt && python -c "import jsonschema"` – the MicroPython line keeps its marker and `jsonschema` imports on CPython
  - **SATISFIES**: SC02

- **TI02** `docs/schema/capabilities.schema.json` encodes §8 as decided in S02–S06 and SC01, and §8's own example payload validates against it.
  - **Verify**: `tests.test_capabilities_schema#CapabilitiesSchemaTests` – the negative and positive cases of S02–S06 each fail/pass as their Then states, and `schema_version: 2` fails
  - **SATISFIES**: S02, S03, S04, S05, S06, SC01

- **TI03** `tests/test_capabilities_schema.py` validates every example's published capabilities (depends on TI02).
  - Mutation cases build on a valid example payload rather than a hand-written one, so they test the rule and not an incomplete fixture.
  - **Verify**: `tests.test_capabilities_schema#ExampleCapabilitiesTests` – every example directory whose code calls `publish_capabilities` yields exactly one `CAPABILITIES` dict, each validates, and an in-memory copy with one parameter type set to `"color"` fails (example files are never edited)
  - **SATISFIES**: S01

- **TI04** PROTOCOL.md §8 states the rules S02–S06 name (types and their keys, dot notation, label fallbacks, layout and its fallback, `confirm`), links the schema file, and its example payload shows a `ui_hints.layout`.
  - **Verify**: `inspect: docs/PROTOCOL.md#8-device-capabilities-message` – each Then clause of S02–S06 that names PROTOCOL.md is stated there
  - **SATISFIES**: S02, S03, S04, S05, S06

- **TI05** API.md `on_command`, PROTOCOL.md §6 Command Message, Light Command and Acknowledgment Protocol, and the integration guide's `mosquitto_pub` example use flat payloads with `command_id` and `type`, per S07.
  - **Verify**: `cmd: test -z "$(git grep -n -F -e '"commandId":' -e '"payload": {' -e '| `commandId` |' -- docs/PROTOCOL.md docs/API.md docs/integration_guide.md)"` – no sent payload or field table uses `commandId` or a nested `payload`; device code reading `.get("commandId")` as the accepted fallback stays
  - **Verify**: `inspect: docs/API.md#on_commandcommand_type-callback` – the callback is documented as receiving the parsed JSON unchanged, and PROTOCOL.md §6 states that `type` equals the command's capabilities `id`
  - **SATISFIES**: S07

- **TI06** PROTOCOL.md has the State Message section, its Retained Messages table row, its topic in the topic structure list, and a Version History row dated by `date +%Y-%m-%d` summarising this story.
  - **Verify**: `inspect: docs/PROTOCOL.md#3-retained-messages` – the state row is present and the State Message section matches S08's Then
  - **SATISFIES**: S08

- **TI07** Nothing under `src/`, `examples/` or `.github/` changed, and the full suite passes.
  - **Verify**: `cmd: test -z "$(git diff --name-only 62302b8 -- src examples .github)" && python -m unittest discover` – exits 0
  - **SATISFIES**: SC01, SC02, SC03


## Implementation Observations

- ASSUMPTION: Only `schema_version`, `device_id`, `sensors` and `commands` are required at top level; `device_type` stays optional because `MessageBuilder.capabilities` adds it only when configured – a UI that needs `device_type` would make it required.
- ASSUMPTION: Commands require `topic_suffix` (a UI cannot send without it) and sensors require `measures`; `values` is allowed only on `enum` and `min`/`max` only on `integer`/`number`; each type's `default` must match its JSON form – a device needing looser parameter descriptors would change it.
- ASSUMPTION: `commands_panel.commands` is required and non-empty (S05's "optional `title`, `commands`" read as only `title` optional) – a wish for empty or command-less panels would change it.
- ASSUMPTION: The command message's `device_id` and `timestamp` are documented as optional metadata, since S07's example payload omits both – a hub that relies on them would make them required.
- NOTICED BUT NOT TOUCHING: `CommandHandler.subscribed_topics` (`src/mqtt_pico_swarm/commands.py`) subscribes only to config, action, restart, trigger-data and light, so a capabilities command with another `topic_suffix` (S03's `commands/broker`) never reaches a device – phase 3/4, SC03 forbids `src/` changes.
- NOTICED BUT NOT TOUCHING: PROTOCOL.md §8 does not say how a UI shows sensors named in no `sensor_panel` when `layout` is present – a phase 2 UI decision.
- NOTICED BUT NOT TOUCHING: PROTOCOL.md numbers two subsections "6." (Command Message and Command Acknowledgment); renumbering changes anchors other docs link to.
- Reviewed: fresh-subagent `andthen:review --quick --fix` over the six changed paths against this FIS; OC01–OC04 and SC02/SC03 held. Fixed 1 (API.md called `timestamp` a parameter). Noted 3: `commands_panel.commands` required (recorded as ASSUMPTION above), the parameter prefix rule not schema-checked (then fixed by naming it in §8's schema-limits sentence), and the pre-existing subscription gap (NOTICED above). Open: none gating.
