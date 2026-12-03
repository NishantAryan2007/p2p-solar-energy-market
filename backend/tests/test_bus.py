import pytest

from app.bus import InMemoryBroker, InMemoryBus, topic_matches


@pytest.mark.parametrize(
    ("topic_filter", "topic", "expected"),
    [
        ("grid/clock", "grid/clock", True),
        ("grid/clock", "grid/other", False),
        ("grid/house/+/reading", "grid/house/A/reading", True),
        ("grid/house/+/reading", "grid/house/A/status", False),
        ("grid/house/+/reading", "grid/house/A/B/reading", False),
        ("grid/#", "grid/house/A/reading", True),
        ("grid/house/+", "grid/house", False),
    ],
)
def test_topic_matching(topic_filter, topic, expected):
    assert topic_matches(topic_filter, topic) is expected


def make_pair():
    broker = InMemoryBroker()
    return broker, InMemoryBus(broker), InMemoryBus(broker)


def test_message_reaches_matching_subscriber_only():
    _, pub, sub = make_pair()
    got = []
    sub.subscribe("grid/house/+/reading", lambda t, p: got.append((t, p)))
    pub.publish("grid/house/A/reading", "x")
    pub.publish("grid/house/A/status", "y")
    assert got == [("grid/house/A/reading", b"x")]


def test_retained_message_reaches_late_subscriber():
    _, pub, sub = make_pair()
    pub.publish("grid/house/A/status", "online", retain=True)
    got = []
    sub.subscribe("grid/house/+/status", lambda t, p: got.append(p))
    assert got == [b"online"]


def test_last_will_is_published_on_crash_but_not_on_clean_stop():
    broker = InMemoryBroker()
    watcher, got = InMemoryBus(broker), []
    watcher.subscribe("grid/house/+/status", lambda t, p: got.append(p))

    clean = InMemoryBus(broker, will=("grid/house/A/status", "offline"))
    clean.stop(clean=True)
    assert got == []

    crashed = InMemoryBus(broker, will=("grid/house/B/status", "offline"))
    crashed.stop(clean=False)
    assert got == [b"offline"]


def test_stopped_bus_receives_nothing():
    _, pub, sub = make_pair()
    got = []
    sub.subscribe("t", lambda t, p: got.append(p))
    sub.stop()
    pub.publish("t", "x")
    assert got == []
