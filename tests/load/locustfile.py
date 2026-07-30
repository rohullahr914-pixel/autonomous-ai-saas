from __future__ import annotations

from locust import HttpUser, between, task


class PlatformUser(HttpUser):
    wait_time = between(1, 3)

    @task
    def health(self) -> None:
        self.client.get("/health")

    @task
    def openapi(self) -> None:
        self.client.get("/openapi.json")

