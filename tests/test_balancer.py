from __future__ import annotations

import asyncio

import pytest

from grpc_lb.balancer import (
    LeastRequestBalancer,
    RoundRobinBalancer,
    create_balancer,
)

# ---------------------------------------------------------------------------
# Unit tests for Balancers
# ---------------------------------------------------------------------------


class TestRoundRobinBalancer:
    @pytest.mark.asyncio
    async def test_round_robin_cycling(self) -> None:
        backends = ["replica-1", "replica-2", "replica-3"]
        balancer = RoundRobinBalancer(backends)

        picks = [await balancer.pick() for _ in range(6)]
        assert picks == [
            "replica-1",
            "replica-2",
            "replica-3",
            "replica-1",
            "replica-2",
            "replica-3",
        ]

    @pytest.mark.asyncio
    async def test_round_robin_single_backend(self) -> None:
        balancer = RoundRobinBalancer(["replica-1"])
        picks = [await balancer.pick() for _ in range(3)]
        assert picks == ["replica-1", "replica-1", "replica-1"]

    @pytest.mark.asyncio
    async def test_round_robin_no_healthy_backend(self) -> None:
        balancer = RoundRobinBalancer(["replica-1", "replica-2"])
        balancer.set_backend_health("replica-1", False)
        balancer.set_backend_health("replica-2", False)

        assert await balancer.pick() is None

    @pytest.mark.asyncio
    async def test_round_robin_skips_unhealthy(self) -> None:
        backends = ["replica-1", "replica-2", "replica-3"]
        balancer = RoundRobinBalancer(backends)

        # Mark replica-2 as unhealthy
        balancer.set_backend_health("replica-2", False)
        picks = [await balancer.pick() for _ in range(4)]
        assert picks == ["replica-1", "replica-3", "replica-1", "replica-3"]

        # Restore replica-2
        balancer.set_backend_health("replica-2", True)
        picks_after = [await balancer.pick() for _ in range(3)]
        # Since last picked was replica-3, next should be replica-1 then replica-2
        assert "replica-2" in picks_after


class TestLeastRequestBalancer:
    @pytest.mark.asyncio
    async def test_least_request_tie_breaking(self) -> None:
        backends = ["replica-1", "replica-2", "replica-3"]
        balancer = LeastRequestBalancer(backends)

        # Initially all in-flight = 0. Picks should round-robin across all 3
        p1 = await balancer.pick()
        p2 = await balancer.pick()
        p3 = await balancer.pick()

        assert [p1, p2, p3] == ["replica-1", "replica-2", "replica-3"]
        assert balancer.get_in_flight("replica-1") == 1
        assert balancer.get_in_flight("replica-2") == 1
        assert balancer.get_in_flight("replica-3") == 1
        assert balancer.total_in_flight() == 3

    @pytest.mark.asyncio
    async def test_least_request_prefers_least_loaded(self) -> None:
        backends = ["replica-1", "replica-2", "replica-3"]
        balancer = LeastRequestBalancer(backends)

        # Pick 3 times -> in_flight for each is 1
        await balancer.pick()  # r1 -> 1
        await balancer.pick()  # r2 -> 1
        await balancer.pick()  # r3 -> 1

        # Complete r2's request -> r2 in_flight becomes 0
        await balancer.on_request_end("replica-2")
        assert balancer.get_in_flight("replica-2") == 0

        # Next pick must pick r2 because it has the minimum in-flight (0 vs 1, 1)
        next_pick = await balancer.pick()
        assert next_pick == "replica-2"
        assert balancer.get_in_flight("replica-2") == 1

    @pytest.mark.asyncio
    async def test_least_request_counter_returns_to_zero(self) -> None:
        backends = ["replica-1", "replica-2", "replica-3"]
        balancer = LeastRequestBalancer(backends)

        async def worker() -> None:
            chosen = await balancer.pick()
            assert chosen is not None
            # Simulate work
            await asyncio.sleep(0.01)
            await balancer.on_request_end(chosen)

        # Run 60 concurrent worker tasks
        await asyncio.gather(*(worker() for _ in range(60)))

        # Mandatory M1 condition: counters must return to 0
        assert balancer.total_in_flight() == 0
        for b in backends:
            assert balancer.get_in_flight(b) == 0

    @pytest.mark.asyncio
    async def test_least_request_skips_unhealthy(self) -> None:
        backends = ["replica-1", "replica-2"]
        balancer = LeastRequestBalancer(backends)

        # r1 is unhealthy with 0 in-flight; r2 is healthy with 5 in-flight
        balancer.set_backend_health("replica-1", False)
        for _ in range(5):
            await balancer.pick()

        # Next pick must still choose healthy r2, ignoring unhealthy r1
        assert await balancer.pick() == "replica-2"

    def test_factory_creation(self) -> None:
        rr = create_balancer("round_robin", ["r1"])
        assert isinstance(rr, RoundRobinBalancer)
        lr = create_balancer("least_request", ["r1"])
        assert isinstance(lr, LeastRequestBalancer)

        with pytest.raises(ValueError, match="Unknown load balancing policy"):
            create_balancer("unsupported_policy", ["r1"])
