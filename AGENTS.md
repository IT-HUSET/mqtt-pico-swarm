# Guide for coding agents

MicroPython client library for MQTT devices, on Raspberry Pi Pico W and ESP32.

## Where to look

- `CHANGELOG.md` – what has changed. `[Unreleased]` is on `main` but not in the published package, and a `-SNAPSHOT` version does not say which of those changes a board has.
- `docs/API.md` – the public API.
- `docs/PROTOCOL.md` – topics, payloads and the capabilities contract; `docs/schema/capabilities.schema.json` is its machine-readable form.
- `README.md`, "Supported boards" – what differs on ESP32.

## Rules

- Add every change a library user can notice to `[Unreleased]` in `CHANGELOG.md`, and update `docs/API.md` or `docs/PROTOCOL.md` in the same pull request.
- A change to topics or payloads also gets a row in the version history of `docs/PROTOCOL.md`.
- Code in `src/` runs on MicroPython: use only modules and syntax it has, and nothing that exists on one board only.
- The MQTT dependency is `umqtt.simple2`, not `umqtt.robust2`.

## Tests

```bash
python -m pip install -r requirements.txt
python -m unittest discover
```

The tests use a fake adapter, so check changes to `mqtt.py`, `connection.py` or subscriptions on a real board too.
