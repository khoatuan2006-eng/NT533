"""Replaceable local work executed within the request's admission and deadline.

A service simulates two kinds of cost, both set in the topology:

  delay_s     waiting that uses no CPU (I/O, a downstream store): asyncio.sleep
  work_units  CPU work: the n-th Fibonacci number modulo 10^9+7, computed in a loop. O(n)
              time and O(1) memory, so the cost grows linearly with n and with how little
              CPU the instance gets, which is what makes a CPU-starved replica slow.

CPU work runs in cpu_workers separate worker processes, like the worker processes of a
real Python service. A thread would not do: it would hold the GIL, the event loop would
stop taking requests off the wire, and requests would queue inside gRPC's C core where the
handler never sees them (measured: latency 0.7-2 s with a reported queue time of 0). With
processes the event loop stays free, requests wait for a worker here, and that wait is
reported as queue time, the signal the weight controller reads as load pressure.
"""

import asyncio
import concurrent.futures
import multiprocessing
import random
import time
from dataclasses import dataclass
from typing import Protocol

from .generated import processing_pb2 as pb
from .topology import ServiceConfig

FIBONACCI_MODULUS = 1_000_000_007


class WorkloadUnavailable(Exception):
    """The local workload cannot serve this request."""


@dataclass(frozen=True)
class WorkOutcome:
    queued_s: float = 0.0  # time spent waiting for a CPU worker
    value: int | None = None  # result of the CPU work, None when there was none


class Workload(Protocol):
    async def execute(self, request: pb.TaskRequest) -> WorkOutcome: ...


def fibonacci(n: int) -> int:
    """F(n) mod 10^9+7 by iteration. The modulus keeps every step O(1): without it F(n)
    grows to about 0.7·n bits and the loop becomes O(n²)."""
    a, b = 0, 1
    for _ in range(n):
        a, b = b, (a + b) % FIBONACCI_MODULUS
    return a


class SimulatedWorkload:
    def __init__(self, config: ServiceConfig, executor: concurrent.futures.Executor | None = None) -> None:
        self.config = config
        self.cpu = asyncio.Semaphore(config.cpu_workers)
        self.executor, self._owns_executor = executor, False
        if executor is None and config.work_units:
            # spawn, not fork: forking a process that runs gRPC threads can deadlock the child.
            self.executor = concurrent.futures.ProcessPoolExecutor(
                config.cpu_workers, mp_context=multiprocessing.get_context("spawn")
            )
            self._owns_executor = True
            for _ in range(config.cpu_workers):
                # Start the workers now, so the first requests do not pay for process startup.
                self.executor.submit(fibonacci, 1)

    def close(self) -> None:
        if self._owns_executor:
            self.executor.shutdown(wait=False, cancel_futures=True)

    def units(self, request: pb.TaskRequest) -> int:
        multiplier = self.config.heavy_multiplier if request.workload == "heavy" else 1
        return round(self.config.work_units * multiplier)

    async def execute(self, request: pb.TaskRequest) -> WorkOutcome:
        if self.config.delay_s:
            multiplier = self.config.heavy_multiplier if request.workload == "heavy" else 1
            await asyncio.sleep(self.config.delay_s * multiplier)
        outcome = WorkOutcome()
        if self.config.work_units:
            outcome = await self._compute(self.units(request))
        if random.random() < self.config.failure_rate:
            raise WorkloadUnavailable("Simulated workload failure")
        return outcome

    async def _compute(self, n: int) -> WorkOutcome:
        waiting = time.perf_counter()
        await self.cpu.acquire()
        queued_s = time.perf_counter() - waiting
        # A running computation cannot be interrupted. If the request's deadline cancels us,
        # it still finishes and only then frees its worker, so an overdue request never lets
        # more computations run at once than cpu_workers.
        job = asyncio.get_running_loop().run_in_executor(self.executor, fibonacci, n)
        job.add_done_callback(lambda _: self.cpu.release())
        value = await asyncio.shield(job)
        return WorkOutcome(queued_s, value)
