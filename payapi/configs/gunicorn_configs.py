import pydantic


class GunicornConfig(pydantic.BaseModel):
    workers: pydantic.PositiveInt = 1
    threads: pydantic.PositiveInt = 8  # Concurrent requests per worker
    timeout: pydantic.PositiveInt = 30  # Seconds a silent worker lives before the master restarts it
    graceful_timeout: pydantic.PositiveInt = 25  # Seconds to finish requests on SIGTERM, < k8s grace period (30s)
    keepalive: pydantic.PositiveInt = 5  # Seconds; behind a load balancer, set above its idle timeout
    forwarded_allow_ips: list[str] = ['127.0.0.1', '::1']  # Proxies trusted for `X-Forwarded-*` headers
