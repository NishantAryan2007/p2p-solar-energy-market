"""Message bus: one interface, two implementations.

MqttBus       talks to a real broker (Mosquitto) through paho-mqtt.
InMemoryBus   a tiny fake broker for tests and CI (no network, synchronous delivery).
The rest of the app only knows the MessageBus interface.
"""

import logging
import threading
from collections.abc import Callable
from typing import Protocol

import paho.mqtt.client as mqtt

log = logging.getLogger(__name__)

Handler = Callable[[str, bytes], None]  # (topic, payload)
Will = tuple[str, str]  # (topic, payload)


class MessageBus(Protocol):
    def start(self) -> None: ...
    def stop(self, *, clean: bool = True) -> None: ...
    def publish(self, topic: str, payload: str, *, retain: bool = False) -> None: ...
    def subscribe(self, topic_filter: str, handler: Handler) -> None: ...


def topic_matches(topic_filter: str, topic: str) -> bool:
    """MQTT wildcards: '+' matches one level, '#' matches everything below."""
    f, t = topic_filter.split("/"), topic.split("/")
    for i, part in enumerate(f):
        if part == "#":
            return True
        if i >= len(t) or (part != "+" and part != t[i]):
            return False
    return len(f) == len(t)


# ---- in-memory implementation (tests) ------------------------------------
class InMemoryBroker:
    """Wildcards, retained messages and delivery, all in one process."""

    def __init__(self) -> None:
        self._subs: list[tuple[str, Handler]] = []
        self._retained: dict[str, bytes] = {}
        self._lock = threading.RLock()

    def subscribe(self, topic_filter: str, handler: Handler) -> tuple[str, Handler]:
        entry = (topic_filter, handler)
        with self._lock:
            self._subs.append(entry)
            replay = [(t, p) for t, p in self._retained.items() if topic_matches(topic_filter, t)]
        for topic, payload in replay:  # new subscribers get retained messages immediately
            handler(topic, payload)
        return entry

    def unsubscribe(self, entry: tuple[str, Handler]) -> None:
        with self._lock:
            if entry in self._subs:
                self._subs.remove(entry)

    def publish(self, topic: str, payload: bytes, retain: bool = False) -> None:
        with self._lock:
            if retain:
                self._retained[topic] = payload
            targets = [h for f, h in self._subs if topic_matches(f, topic)]
        for handler in targets:  # delivered outside the lock to avoid deadlocks
            handler(topic, payload)


class InMemoryBus:
    def __init__(self, broker: InMemoryBroker, will: Will | None = None) -> None:
        self._broker = broker
        self._will = will
        self._entries: list[tuple[str, Handler]] = []

    def start(self) -> None:
        pass

    def stop(self, *, clean: bool = True) -> None:
        if not clean and self._will:  # a crash: the "broker" publishes the Last Will
            self._broker.publish(self._will[0], self._will[1].encode(), retain=True)
        for entry in self._entries:
            self._broker.unsubscribe(entry)
        self._entries.clear()

    def publish(self, topic: str, payload: str, *, retain: bool = False) -> None:
        self._broker.publish(topic, payload.encode(), retain)

    def subscribe(self, topic_filter: str, handler: Handler) -> None:
        self._entries.append(self._broker.subscribe(topic_filter, handler))


# ---- real MQTT implementation --------------------------------------------
class MqttBus:
    def __init__(
        self,
        client_id: str,
        host: str = "127.0.0.1",
        port: int = 1883,
        will: Will | None = None,
    ) -> None:
        self._host, self._port = host, port
        self._client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=client_id)
        if will:
            self._client.will_set(will[0], will[1], qos=1, retain=True)
        self._client.on_connect = self._on_connect
        self._client.on_message = self._on_message
        self._handlers: list[tuple[str, Handler]] = []
        self._lock = threading.Lock()
        self._connected = threading.Event()

    def start(self) -> None:
        hint = f"Cannot reach the MQTT broker at {self._host}:{self._port}. Is Mosquitto running?"
        try:
            self._client.connect(self._host, self._port, keepalive=30)
        except OSError as exc:
            raise ConnectionError(hint) from exc
        self._client.loop_start()  # network loop runs in a background thread
        if not self._connected.wait(timeout=5):
            self._client.loop_stop()
            raise ConnectionError(hint)

    def stop(self, *, clean: bool = True) -> None:
        if clean:
            self._client.disconnect()  # polite goodbye: the broker does NOT send the Last Will
            self._client.loop_stop()
        else:  # simulate a crash: drop the connection without saying goodbye
            sock = self._client.socket()
            self._client.loop_stop()
            if sock:
                sock.close()

    def publish(self, topic: str, payload: str, *, retain: bool = False) -> None:
        self._client.publish(topic, payload, qos=1, retain=retain)

    def subscribe(self, topic_filter: str, handler: Handler) -> None:
        with self._lock:
            self._handlers.append((topic_filter, handler))
        if self._connected.is_set():
            self._client.subscribe(topic_filter, qos=1)

    # paho callbacks (VERSION2 signatures)
    def _on_connect(self, client, userdata, flags, reason_code, properties) -> None:
        if reason_code.is_failure:
            log.error("MQTT connection refused: %s", reason_code)
            return
        with self._lock:
            filters = {f for f, _ in self._handlers}
        for topic_filter in filters:  # also runs again after an automatic reconnect
            client.subscribe(topic_filter, qos=1)
        self._connected.set()

    def _on_message(self, client, userdata, msg) -> None:
        with self._lock:
            handlers = list(self._handlers)
        for topic_filter, handler in handlers:
            if topic_matches(topic_filter, msg.topic):
                try:
                    handler(msg.topic, msg.payload)
                except Exception:  # a bad message must never kill the network thread
                    log.exception("Handler failed for topic %s", msg.topic)
