import dramatiq
from dramatiq.brokers.redis import RedisBroker

from recallgraph_api.settings import get_settings


def configure_broker() -> RedisBroker:
    settings = get_settings()
    broker = RedisBroker(url=settings.redis_url)
    dramatiq.set_broker(broker)
    return broker


redis_broker = configure_broker()


@dramatiq.actor
def platform_heartbeat() -> dict[str, str]:
    return {"status": "ok", "worker": "recallgraph"}
