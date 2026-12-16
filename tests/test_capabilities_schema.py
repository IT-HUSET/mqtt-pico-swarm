"""Validate capabilities payloads against docs/schema/capabilities.schema.json."""

import ast
import copy
import json
import re
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator

from mqtt_pico_swarm.messages import MessageBuilder

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = ROOT / "docs" / "schema" / "capabilities.schema.json"
PROTOCOL_PATH = ROOT / "docs" / "PROTOCOL.md"
EXAMPLES_DIR = ROOT / "examples"

# Examples that publish capabilities today; discovery must find at least these.
KNOWN_PUBLISHERS = {
    "internal-temp-sensor",
    "external-temp-sensor",
    "seesaw-moist-sensor",
    "waveshare-oled-HAT",
}


def _load_validator():
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


def _eval_literal(node, names):
    """Evaluate a literal expression, resolving names bound earlier in the module."""
    if isinstance(node, ast.Name):
        return copy.deepcopy(names[node.id])
    if isinstance(node, ast.Dict):
        return {_eval_literal(k, names): _eval_literal(v, names) for k, v in zip(node.keys, node.values)}
    if isinstance(node, (ast.List, ast.Tuple)):
        return [_eval_literal(item, names) for item in node.elts]
    return ast.literal_eval(node)


def _module_capabilities(path):
    """Return every module-level CAPABILITIES value in a file, without importing it.

    The examples import MicroPython-only modules, so they are parsed, not executed.
    """
    names = {}
    found = []
    for stmt in ast.parse(path.read_text(encoding="utf-8")).body:
        if not (isinstance(stmt, ast.Assign) and len(stmt.targets) == 1 and isinstance(stmt.targets[0], ast.Name)):
            continue
        target = stmt.targets[0].id
        try:
            value = _eval_literal(stmt.value, names)
        except (ValueError, KeyError, TypeError, SyntaxError):
            if target == "CAPABILITIES":
                raise AssertionError("{}: CAPABILITIES is not a literal".format(path))
            continue
        names[target] = value
        if target == "CAPABILITIES":
            found.append(value)
    return found


def _publishing_example_dirs():
    return sorted(
        d
        for d in EXAMPLES_DIR.iterdir()
        if d.is_dir() and any("publish_capabilities(" in f.read_text(encoding="utf-8") for f in d.glob("*.py"))
    )


def _example_capabilities(example_dir):
    found = []
    for path in sorted(example_dir.glob("*.py")):
        found.extend(_module_capabilities(path))
    return found


def _published_payload(spec):
    """Return the payload a device publishes: the spec after MessageBuilder injection."""
    builder = MessageBuilder(device_id="pico-test", device_type="example", firmware_version="1.0.0")
    return json.loads(builder.capabilities(spec)["payload"])


def _protocol_example_payload():
    text = PROTOCOL_PATH.read_text(encoding="utf-8")
    section = text.split("### 8. Device Capabilities Message", 1)[1]
    match = re.search(r"```json\n(.*?)```", section, re.S)
    return json.loads(match.group(1))


def _errors(validator, payload):
    return [e.message for e in validator.iter_errors(payload)]


class CapabilitiesSchemaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.validator = _load_validator()
        oled = _example_capabilities(EXAMPLES_DIR / "waveshare-oled-HAT")
        cls.base_payload = _published_payload(oled[0])

    def setUp(self):
        self.payload = copy.deepcopy(self.base_payload)

    def _command(self, command_id):
        return next(c for c in self.payload["commands"] if c["id"] == command_id)

    def assertValid(self, payload):
        self.assertEqual(_errors(self.validator, payload), [])

    def assertInvalid(self, payload):
        self.assertNotEqual(_errors(self.validator, payload), [], "payload unexpectedly valid")

    def test_base_payload_is_valid(self):
        self.assertValid(self.payload)

    def test_protocol_section_8_example_is_valid(self):
        self.assertValid(_protocol_example_payload())

    # SC01
    def test_schema_version_must_be_1(self):
        self.payload["schema_version"] = 2
        self.assertInvalid(self.payload)

    # S02
    def test_unknown_parameter_type_fails(self):
        self._command("display_text")["parameters"][0]["type"] = "color"
        self.assertInvalid(self.payload)

    def test_enum_without_values_fails(self):
        state = self._command("light")["parameters"][0]
        del state["values"]
        self.assertInvalid(self.payload)
        state["values"] = []
        self.assertInvalid(self.payload)

    def test_rgb_parameter_with_rgb_default_passes(self):
        self._command("light")["parameters"].append(
            {"name": "color", "display_name": "Färg", "type": "rgb", "default": {"r": 255, "g": 0, "b": 0}}
        )
        self.assertValid(self.payload)

    def test_rgb_default_must_be_rgb_object(self):
        self._command("light")["parameters"].append(
            {"name": "color", "display_name": "Färg", "type": "rgb", "default": {"r": 256, "g": 0}}
        )
        self.assertInvalid(self.payload)

    def test_number_parameter_with_min_max_passes(self):
        self._command("light")["parameters"].append(
            {"name": "brightness", "display_name": "Ljusstyrka", "type": "number", "min": 0, "max": 1.5}
        )
        self.assertValid(self.payload)

    # S03
    def test_dot_notation_parameters_pass(self):
        self.payload["commands"].append(
            {
                "id": "broker",
                "display_name": "Byt broker",
                "topic_suffix": "commands/broker",
                "parameters": [
                    {"name": "mqtt.broker", "display_name": "Broker", "type": "string"},
                    {"name": "mqtt.port", "display_name": "Port", "type": "integer"},
                ],
            }
        )
        self.assertValid(self.payload)

    def test_malformed_dot_notation_fails(self):
        for name in ("mqtt..port", ".port", "mqtt."):
            with self.subTest(name=name):
                payload = copy.deepcopy(self.base_payload)
                payload["commands"][1]["parameters"][0]["name"] = name
                self.assertInvalid(payload)

    # S04
    def test_display_name_is_required(self):
        paths = {
            "parameter": lambda p: p["commands"][1]["parameters"][0],
            "command": lambda p: p["commands"][0],
            "sensor": lambda p: p["sensors"][0],
            "measure": lambda p: p["sensors"][0]["measures"][0],
        }
        for kind, locate in paths.items():
            with self.subTest(kind=kind):
                payload = copy.deepcopy(self.base_payload)
                del locate(payload)["display_name"]
                self.assertInvalid(payload)

    # S05
    def test_layout_panels_pass(self):
        self.payload["ui_hints"]["layout"] = [
            {"type": "sensor_panel", "sensor_id": "cpu_temp"},
            {
                "type": "sensor_panel",
                "sensor_id": "cpu_temp",
                "title": "CPU",
                "primary_measure": "temperature_c",
                "chart": {"enabled": True, "window_minutes": 30},
            },
            {"type": "commands_panel", "commands": ["light"]},
            {"type": "commands_panel", "title": "Display", "commands": ["display_text"]},
        ]
        self.assertValid(self.payload)

    def test_unknown_layout_item_type_fails(self):
        self.payload["ui_hints"]["layout"].append({"type": "gauge", "sensor_id": "cpu_temp"})
        self.assertInvalid(self.payload)

    def test_misspelt_panel_key_fails(self):
        self.payload["ui_hints"]["layout"][0]["primary_meassure"] = "temperature_c"
        self.assertInvalid(self.payload)

    # S06
    def test_confirm_must_be_boolean(self):
        command = self._command("clear_display")
        command["confirm"] = True
        self.assertValid(self.payload)
        command["confirm"] = "yes"
        self.assertInvalid(self.payload)

    def test_vendor_fields_go_in_extensions(self):
        self.payload["extensions"] = {"vendor": {"anything": [1, 2]}}
        self.assertValid(self.payload)
        self.payload["vendor"] = {}
        self.assertInvalid(self.payload)


class ExampleCapabilitiesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.validator = _load_validator()

    def test_discovery_finds_known_publishers(self):
        found = {d.name for d in _publishing_example_dirs()}
        self.assertTrue(KNOWN_PUBLISHERS <= found, "missing: {}".format(KNOWN_PUBLISHERS - found))

    def test_every_published_example_validates(self):
        for example_dir in _publishing_example_dirs():
            with self.subTest(example=example_dir.name):
                specs = _example_capabilities(example_dir)
                self.assertEqual(len(specs), 1, "expected exactly one CAPABILITIES dict")
                self.assertIsInstance(specs[0], dict)
                self.assertEqual(_errors(self.validator, _published_payload(specs[0])), [])

    def test_example_with_unknown_parameter_type_fails(self):
        for example_dir in _publishing_example_dirs():
            with self.subTest(example=example_dir.name):
                payload = _published_payload(_example_capabilities(example_dir)[0])
                command = next(c for c in payload["commands"] if c.get("parameters"))
                command["parameters"][0]["type"] = "color"
                self.assertNotEqual(_errors(self.validator, payload), [])


if __name__ == "__main__":
    unittest.main()
