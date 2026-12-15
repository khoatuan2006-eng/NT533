"""CPU work in a service: Fibonacci O(n), a bounded CPU queue and the queue time it reports."""

import asyncio
import concurrent.futures
import threading
import time

import grpc
import pytest

from grpc_lb import workload as workload_module
from grpc_lb.generated import processing_pb2 as pb
from grpc_lb.generated import processing_pb2_grpc as rpc
from grpc_lb.microservices import start_service
from grpc_lb.topology import ServiceConfig, validate
from grpc_lb.workload import FIBONACCI_MODULUS, SimulatedWorkload, fibonacci


def exact_fibonacci(n):
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a


def request(workload="light", target="worker"):
    return pb.TaskRequest(request_id="r-1", target_service=target, workload=workload, remaining_hops=8)


def worker(**settings):
    values = dict(delay_s=0, work_units=1000)
    values.update(settings)
    return ServiceConfig("worker", {"w-1": "worker:50051"}, **values)


def test_fibonacci_is_the_sequence_modulo_the_prime():
    assert [fibonacci(n) for n in range(11)] == [0, 1, 1, 2, 3, 5, 8, 13, 21, 34, 55]
    for n in (90, 1000, 5000):
        assert fibonacci(n) == exact_fibonacci(n) % FIBONACCI_MODULUS


def test_heavy_requests_do_heavy_multiplier_times_the_work():
    load = SimulatedWorkload(worker(work_units=30_000, heavy_multiplier=5))
    assert load.units(request("light")) == 30_000
    assert load.units(request("heavy")) == 150_000


@pytest.mark.parametrize(
    "settings",
    [
        {"work_units": -1},
        {"work_units": 1.5},
        {"work_units": 10**9},
        {"cpu_workers": 0},
        {"cpu_workers": 2.0},
    ],
)
def test_invalid_cpu_settings_are_rejected(settings):
    with pytest.raises(ValueError):
        validate({"worker": worker(**settings)})


async def test_sleep_only_service_does_no_cpu_work():
    outcome = await SimulatedWorkload(worker(work_units=0)).execute(request())
    assert outcome.value is None and outcome.queued_s == 0


async def test_requests_beyond_cpu_workers_wait_and_report_that_wait(monkeypatch):
    running, peak, lock = 0, 0, threading.Lock()

    def slow_fibonacci(n):
        nonlocal running, peak
        with lock:
            running += 1
            peak = max(peak, running)
        time.sleep(0.05)
        with lock:
            running -= 1
        return n

    monkeypatch.setattr(workload_module, "fibonacci", slow_fibonacci)
    # Threads stand in for the worker processes so the patched function is the one that runs.
    load = SimulatedWorkload(worker(cpu_workers=1), concurrent.futures.ThreadPoolExecutor(4))
    outcomes = await asyncio.gather(*(load.execute(request()) for _ in range(3)))
    assert peak == 1
    waits = sorted(outcome.queued_s for outcome in outcomes)
    # The first starts at once; the third waits for two computations of about 50 ms.
    assert waits[0] < 0.02 and waits[2] > 0.08


async def test_a_cancelled_request_keeps_its_worker_until_the_computation_ends(monkeypatch):
    started, release = threading.Event(), threading.Event()
    running, peak, lock = 0, 0, threading.Lock()

    def blocking_fibonacci(n):
        nonlocal running, peak
        with lock:
            running += 1
            peak = max(peak, running)
        started.set()
        release.wait(5)
        with lock:
            running -= 1
        return n

    monkeypatch.setattr(workload_module, "fibonacci", blocking_fibonacci)
    load = SimulatedWorkload(worker(cpu_workers=1), concurrent.futures.ThreadPoolExecutor(4))
    first = asyncio.create_task(load.execute(request()))
    await asyncio.to_thread(started.wait, 5)
    first.cancel()  # e.g. its deadline passed; the thread cannot be stopped
    second = asyncio.create_task(load.execute(request()))
    await asyncio.sleep(0.05)
    assert not second.done() and peak == 1
    release.set()
    outcome = await asyncio.wait_for(second, 5)
    assert peak == 1 and outcome.queued_s > 0.04
    with pytest.raises(asyncio.CancelledError):
        await first


async def test_service_returns_the_result_and_queue_time_in_trailers():
    config = worker(work_units=2000)
    runtime = await start_service(config, "w-1", {"worker": config}, "127.0.0.1:0", request_log="off")
    try:
        async with grpc.aio.insecure_channel(f"127.0.0.1:{runtime.port}") as channel:
            call = rpc.ProcessingServiceStub(channel).Execute(request(), timeout=5)
            result = await call
            trailers = dict(await call.trailing_metadata())
        assert result.instance_id == "w-1"
        assert trailers["x-work-result"] == str(fibonacci(2000))
        assert float(trailers["x-server-queue-ms"]) >= 0
    finally:
        await runtime.close()
