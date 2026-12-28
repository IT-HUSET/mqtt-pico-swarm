"""Unit tests for PicoSwarmClient."""

import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from mqtt_pico_swarm import constants
from mqtt_pico_swarm.client import PicoSwarmClient
from mqtt_pico_swarm.errors import ConfigurationError, ConnectionError


class FakeTime:
    def __init__(self):
        self._now = 0

    def time(self):
        return self._now

    def sleep(self, seconds):
        self._now += seconds


class FakeBoardTime(FakeTime):
    """A board's time module: a settable clock beside a tick counter that wraps."""

    TICKS_PERIOD = 2 ** 30

    def __init__(self):
        super().__init__()
        self._now = 2000000
        self._ticks = self.TICKS_PERIOD - 7000  # wraps after 7 s

    def sleep(self, seconds):
        self._now += seconds
        self._ticks = (self._ticks + int(seconds * 1000)) % self.TICKS_PERIOD

    def ticks_ms(self):
        return self._ticks

    def ticks_diff(self, end, start):
        half = self.TICKS_PERIOD // 2
        return (end - start + half) % self.TICKS_PERIOD - half

    def set_clock(self, seconds):
        self._now = seconds


class FakeAdapter:
    def __init__(self):
        self.connected = False
        self.callback = None
        self.connect_args = None
        self.published_messages = []
        self.subscriptions = []
        self.last_will = None

    def set_callback(self, callback):
        self.callback = callback

    def connect(
        self,
        broker,
        port,
        client_id,
        keepalive=60,
        username="",
        password="",
        ssl=False,
        ssl_params=None,
        clean_session=False,
        last_will=None,
    ):
        self.connected = True
        self.connect_args = {
            "broker": broker,
            "port": port,
            "client_id": client_id,
            "keepalive": keepalive,
            "username": username,
            "password": password,
            "ssl": ssl,
            "ssl_params": ssl_params,
            "clean_session": clean_session,
            "last_will": last_will,
        }
        if last_will:
            self.set_last_will(
                last_will.get("topic"),
                last_will.get("payload"),
                retain=last_will.get("retain", False),
                qos=last_will.get("qos", 0),
            )

    def disconnect(self):
        self.connected = False

    def publish(self, topic, payload, qos=0, retain=False):
        self.published_messages.append((topic, payload, qos, retain))

    def subscribe(self, topic, qos=0):
        self.subscriptions.append((topic, qos))

    def wait_msg(self):
        return None

    def check_msg(self):
        return None

    def set_last_will(self, topic, payload, retain=False, qos=0):
        self.last_will = (topic, payload, retain, qos)

    def is_connected(self):
        return self.connected

    def emit(self, topic, payload):
        if not self.callback:
            raise RuntimeError("No callback registered")
        self.callback(topic, payload)


class PicoSwarmClientTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.config_path = Path(self.temp_dir.name) / "config.json"
        with self.config_path.open("w") as handle:
            json.dump(
                {
                    "device_id": "pico-001",
                    "device_type": "temperature_sensor",
                    "mqtt": {
                        "broker": "test-broker",
                        "port": 1883,
                        "keepalive": 60,
                        "username": "",
                        "password": "",
                    },
                    "heartbeat_interval": 5,
                },
                handle,
            )

        self.adapter = FakeAdapter()
        self.clock = FakeTime()
        self.client = PicoSwarmClient(
            config_file=str(self.config_path),
            debug=True,
            mqtt_adapter=self.adapter,
            time_module=self.clock,
        )

    def tearDown(self):
        self.client.disconnect()
        self.temp_dir.cleanup()

    def test_connect_configures_adapter_and_publishes_online_status(self):
        self.client.connect()

        self.assertTrue(self.adapter.connected)
        subscriptions = [topic for topic, _ in self.adapter.subscriptions]
        self.assertIn(
            constants.device_command_topic("pico-001", constants.COMMAND_TYPE_CONFIG),
            subscriptions,
        )
        self.assertIn(
            constants.device_command_topic("pico-001", constants.COMMAND_TYPE_LIGHT),
            subscriptions,
        )
        last_topic, payload, qos, retain = self.adapter.published_messages[-1]
        self.assertEqual(last_topic, constants.status_topic("pico-001"))
        self.assertTrue(retain)
        self.assertEqual(qos, constants.QOS_STATUS)

        lw_topic, _, _, _ = self.adapter.last_will
        self.assertEqual(lw_topic, constants.status_topic("pico-001"))

    def test_publish_data_uses_message_builder(self):
        self.client.connect()
        self.client.publish_data("DHT22", {"temperature": 22.5})

        topic, payload, qos, retain = self.adapter.published_messages[-1]
        data = json.loads(payload)
        self.assertEqual(topic, constants.data_topic("pico-001"))
        self.assertEqual(data["data"]["temperature"], 22.5)
        self.assertEqual(qos, constants.QOS_DATA)
        self.assertFalse(retain)

    def test_acknowledge_command_publishes_ack(self):
        self.client.connect()
        self.client.acknowledge_command("cmd-1", "success", message="done")

        topic, payload, qos, retain = self.adapter.published_messages[-1]
        ack = json.loads(payload)
        self.assertEqual(topic, constants.device_ack_topic("pico-001"))
        self.assertEqual(ack["status"], "success")
        self.assertEqual(qos, constants.QOS_COMMAND_ACK)
        self.assertFalse(retain)

    def test_light_command_callback_publishes_ack_with_result(self):
        self.client.connect()

        @self.client.on_command(constants.COMMAND_TYPE_LIGHT)
        def handle_light(payload):
            command_id = payload.get("commandId") or payload.get("command_id")
            self.client.acknowledge_command(
                command_id,
                "success",
                result={"current_state": payload.get("state", "off")},
            )

        payload = json.dumps(
            {"commandId": "cmd-light", "action": "set", "state": "on"}
        )
        topic = constants.device_command_topic("pico-001", constants.COMMAND_TYPE_LIGHT)
        self.adapter.emit(topic, payload)

        topic, payload, qos, retain = self.adapter.published_messages[-1]
        ack = json.loads(payload)
        self.assertEqual(topic, constants.device_ack_topic("pico-001"))
        self.assertEqual(ack["command_id"], "cmd-light")
        self.assertEqual(ack["status"], "success")
        self.assertEqual(ack["result"]["current_state"], "on")
        self.assertEqual(qos, constants.QOS_COMMAND_ACK)
        self.assertFalse(retain)

    def test_on_command_invokes_registered_callback(self):
        self.client.connect()

        received = []

        def handler(payload):
            received.append(payload)

        self.client.on_command(constants.COMMAND_TYPE_CONFIG, handler)

        payload = json.dumps(
            {
                "command_id": "cmd-1",
                "device_id": "pico-001",
                "type": "update_config",
                "payload": {"heartbeat_interval": 120},
            }
        )
        topic = constants.device_command_topic("pico-001", constants.COMMAND_TYPE_CONFIG)
        self.adapter.emit(topic, payload)

        self.assertEqual(len(received), 1)
        self.assertEqual(received[0]["command_id"], "cmd-1")

    def test_on_command_error_increments_error_count(self):
        self.client.connect()

        @self.client.on_command(constants.COMMAND_TYPE_ACTION)
        def failing_handler(payload):
            raise ValueError("boom")

        payload = json.dumps({"command_id": "cmd-2", "payload": {}})
        topic = constants.device_command_topic("pico-001", constants.COMMAND_TYPE_ACTION)
        self.adapter.emit(topic, payload)

        self.assertEqual(self.client.get_error_count(), 1)

    def test_disconnect_publishes_offline_status(self):
        self.client.connect()
        self.client.disconnect()

        topic, payload, qos, retain = self.adapter.published_messages[-1]
        data = json.loads(payload)
        self.assertEqual(topic, constants.status_topic("pico-001"))
        self.assertEqual(data["status"], "offline")
        self.assertTrue(retain)
        self.assertFalse(self.adapter.connected)

    def test_reconnect_republishes_online_status(self):
        # The broker publishes the lost connection's retained "offline" will, so without a new
        # "online" the device looks offline until its next restart (kumlien/led-hack#49).
        self.client.connect()
        self.adapter.connected = False  # the broker dropped the connection
        self.adapter.published_messages.clear()

        with patch("mqtt_pico_swarm.connection.is_network_available", return_value=True):
            self.client._connection_manager.ensure_connected()

        topic, payload, _, retain = self.adapter.published_messages[-1]
        self.assertEqual(topic, constants.status_topic("pico-001"))
        self.assertEqual(json.loads(payload)["status"], "online")
        self.assertTrue(retain)

    def test_reconnect_sends_last_will_with_reconnect_time(self):
        # The will's timestamp should say when that connection started, not the first one.
        with patch("mqtt_pico_swarm.messages.current_timestamp", return_value="2026-12-25T13:27:50Z"):
            self.client.connect()
        self.adapter.connected = False

        with patch("mqtt_pico_swarm.messages.current_timestamp", return_value="2026-12-25T13:40:00Z"), \
                patch("mqtt_pico_swarm.connection.is_network_available", return_value=True):
            self.client._connection_manager.ensure_connected()

        _, will_payload, will_retain, _ = self.adapter.last_will
        self.assertEqual(json.loads(will_payload)["timestamp"], "2026-12-25T13:40:00Z")
        self.assertTrue(will_retain)

    def _command_subscriptions(self, command_type):
        topic = constants.device_command_topic("pico-001", command_type)
        return [t for t, _ in self.adapter.subscriptions if t == topic]

    def test_custom_command_registered_before_connect_is_subscribed(self):
        # Without a subscription the broker never delivers the command, and nothing reports it (#8).
        self.client.on_command("broker", lambda command: None)
        self.client.connect()

        self.assertEqual(len(self._command_subscriptions("broker")), 1)

    def test_custom_command_registered_while_connected_is_subscribed_and_survives_reconnect(self):
        self.client.connect()
        self.client.on_command("broker", lambda command: None)
        self.assertEqual(len(self._command_subscriptions("broker")), 1)

        self.adapter.connected = False
        self.adapter.subscriptions.clear()
        with patch("mqtt_pico_swarm.connection.is_network_available", return_value=True):
            self.client._connection_manager.ensure_connected()

        self.assertEqual(len(self._command_subscriptions("broker")), 1)

    def test_custom_command_registered_while_link_is_down_waits_for_reconnect(self):
        self.client.connect()
        self.adapter.connected = False
        self.client.on_command("broker", lambda command: None)
        self.assertEqual(self._command_subscriptions("broker"), [])

        with patch("mqtt_pico_swarm.connection.is_network_available", return_value=True):
            self.client._connection_manager.ensure_connected()

        self.assertEqual(len(self._command_subscriptions("broker")), 1)

    def test_failed_subscribe_in_on_command_is_retried_at_reconnect(self):
        # The link can drop unnoticed; registering a handler must not crash the device then.
        self.client.connect()

        def failing_subscribe(topic, qos=0):
            self.adapter.connected = False
            raise ConnectionError("link lost")

        with patch.object(self.adapter, "subscribe", failing_subscribe):
            self.client.on_command("broker", lambda command: None)
        with patch("mqtt_pico_swarm.connection.is_network_available", return_value=True):
            self.client._connection_manager.ensure_connected()

        self.assertEqual(len(self._command_subscriptions("broker")), 1)

    def test_start_raises_importable_error_when_wifi_drops(self):
        # Apps own WiFi and rely on this error to restart it or the board (#3).
        from mqtt_pico_swarm import NetworkUnavailableError

        self.client.connect()
        self.adapter.connected = False

        with patch("mqtt_pico_swarm.connection.is_network_available", return_value=False):
            with self.assertRaises(NetworkUnavailableError):
                self.client.start()

    def _time_sync(self, payload, port_epoch_offset=0):
        """Apply a time-sync on a port whose epoch is the offset after 1970; return the RTC tuple."""
        self.clock.gmtime = lambda seconds: time.gmtime(seconds + port_epoch_offset)
        self.client.connect()
        with patch("mqtt_pico_swarm.client.machine", MagicMock()) as machine:
            self.adapter.emit(constants.TOPIC_BROADCAST_TIME_SYNC, json.dumps(payload))
            return machine.RTC.return_value.datetime.call_args[0][0]

    def test_time_sync_epoch_ms_sets_same_date_on_1970_and_2000_epoch_ports(self):
        # rp2 counts time from 1970 and ESP32 from 2000; epoch_ms is always Unix time (#4).
        for name, offset in (("rp2", 0), ("esp32", 946684800)):
            for epoch_ms in (1796910852000, "1796910852000"):
                with self.subTest(port=name, epoch_ms=epoch_ms):
                    self.assertEqual(
                        self._time_sync({"epoch_ms": epoch_ms}, offset),
                        (2026, 12, 10, 4, 13, 54, 12, 0),
                    )

    def test_time_sync_epoch_ms_is_not_rounded_through_a_float(self):
        # Boards have 32-bit floats, where epoch_ms / 1000 is off by up to a minute. CPython's
        # 64-bit floats only show the rounding for a value this large.
        seen = []
        self.clock.gmtime = lambda seconds: seen.append(seconds) or time.gmtime(0)
        self.client.connect()
        with patch("mqtt_pico_swarm.client.machine", MagicMock()):
            self.adapter.emit(constants.TOPIC_BROADCAST_TIME_SYNC, '{"epoch_ms": 9007199254740993999}')
        self.assertIn(9007199254740993, seen)

    def test_get_config_returns_loaded_config(self):
        config = self.client.get_config()
        self.assertEqual(config["device_id"], "pico-001")

    def test_update_config_disallowed_when_connected(self):
        self.client.connect()
        with self.assertRaises(ConfigurationError):
            self.client.update_config({"device_id": "pico-002"})

    def test_send_heartbeat_uses_internal_metrics(self):
        self.client.connect()
        self.clock.sleep(10)
        self.client._send_heartbeat()

        topic, payload, qos, retain = self.adapter.published_messages[-1]
        data = json.loads(payload)
        self.assertEqual(topic, constants.heartbeat_topic("pico-001"))
        self.assertEqual(data["uptime_seconds"], 10)
        self.assertEqual(qos, constants.QOS_HEARTBEAT)

    def _heartbeat_uptimes(self, clock_jump):
        """Run start() for 20 s with a 5 s interval, moving the clock after 7 s; return uptimes sent."""
        clock = FakeBoardTime()
        client = PicoSwarmClient(str(self.config_path), mqtt_adapter=self.adapter, time_module=clock)
        rounds = [0]

        def check_message():
            rounds[0] += 1
            if rounds[0] == 70:
                clock.set_clock(clock.time() + clock_jump)
            if rounds[0] == 202:  # the round after the heartbeat at 20 s
                client._running = False

        self.adapter.check_message = check_message
        client.connect()
        client.start()
        topic = constants.heartbeat_topic("pico-001")
        return [json.loads(m[1])["uptime_seconds"] for m in self.adapter.published_messages if m[0] == topic]

    def test_heartbeats_and_uptime_ignore_clock_changes(self):
        # Time sync and NTP set the clock while the device runs. A hub that gets no heartbeat
        # takes the device for dead (#18).
        for jump in (0, -15 * 86400, 800000000):
            with self.subTest(jump=jump):
                self.adapter.published_messages.clear()
                self.assertEqual(self._heartbeat_uptimes(jump), [0, 5, 10, 15, 20])

    def test_stop_from_a_callback_leaves_the_device_offline(self):
        # A heartbeat is due in the first round. Sending it after stop() would reconnect, and the
        # hub would show a stopped device as online (#24).
        @self.client.on_command(constants.COMMAND_TYPE_RESTART)
        def handle(command):
            self.client.stop()

        topic = constants.device_command_topic("pico-001", constants.COMMAND_TYPE_RESTART)
        self.adapter.check_message = lambda: self.adapter.callback(topic, b"{}")
        self.client.connect()
        self.client.start()

        self.assertFalse(self.client.is_connected())
        last_topic, payload = self.adapter.published_messages[-1][:2]
        self.assertEqual(last_topic, constants.status_topic("pico-001"))
        self.assertEqual(json.loads(payload)["status"], "offline")

    def test_uptime_restarts_at_connect(self):
        self.client.connect()
        self.clock.sleep(10)
        self.client.disconnect()
        self.client.connect()
        self.clock.sleep(3)
        self.client.send_heartbeat()

        self.assertEqual(json.loads(self.adapter.published_messages[-1][1])["uptime_seconds"], 3)

    def test_publish_requires_connection(self):
        with self.assertRaises(ConnectionError):
            self.client.publish_data("DHT22", {"temperature": 25})

    def test_send_heartbeat_requires_connection(self):
        with self.assertRaises(ConnectionError):
            self.client.send_heartbeat()

    def test_connect_is_idempotent(self):
        self.client.connect()
        self.assertTrue(self.client.connect())
        # Säkerställ att vi inte får dubbelpublicering av status
        status_messages = [topic for topic, _, _, _ in self.adapter.published_messages if topic == constants.status_topic("pico-001")]
        self.assertEqual(len(status_messages), 1)