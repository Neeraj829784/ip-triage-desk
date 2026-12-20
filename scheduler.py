"""Bounded, process-local batch scheduling for the single analyst desk."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime
from ipaddress import IPv4Address
from threading import Event, Lock
from time import monotonic
from uuid import UUID, uuid4

from enrichment import find_evidence, lookup_parameters
from evidence_cache import EvidenceCache
from lookup_result import LookupResult, LookupStatus, Provider
from spamhaus_drop import PENDING as DROP_PENDING, UNAVAILABLE as DROP_UNAVAILABLE, DropFeed, DropResult
from validation import BatchInput

MAX_ACTIVE = 8
MAX_RETAINED = 32
SNAPSHOT_SECONDS = 900
QUEUE_SECONDS = 480
MAX_RETRY_DELAY = 30
PENDING = (LookupStatus.PENDING, LookupStatus.WAITING)


class QueueFull(Exception):
    """The local queue cannot accept another batch."""


@dataclass
class Job:
    result: LookupResult
    deadline: float


@dataclass
class Batch:
    submitted: BatchInput
    started: datetime
    jobs: dict[tuple[IPv4Address, Provider], Job]
    finished: float | None = None
    drop_results: dict[IPv4Address, DropResult] | None = None


class Scheduler:
    """One worker per provider keeps quota waits independent and bounds outbound work."""

    def __init__(self, cache: EvidenceCache, clock=monotonic, drop_feed: DropFeed | None = None):
        self.cache = cache
        self.clock = clock
        self.lock = Lock()
        self.stopping = Event()
        self.workers = {p: ThreadPoolExecutor(max_workers=1, thread_name_prefix=p.name) for p in Provider}
        self.drop_feed = drop_feed
        self.drop_worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="DROP") if drop_feed else None
        self.batches: dict[UUID, Batch] = {}
        self.inflight = {}

    def _prune(self):
        completed = sorted(
            (batch.finished, batch_id) for batch_id, batch in self.batches.items()
            if batch.finished is not None
        )
        for index, (finished, batch_id) in enumerate(completed):
            if index < len(completed) - MAX_RETAINED or self.clock() - finished >= SNAPSHOT_SECONDS:
                del self.batches[batch_id]

    def _schedule(self, address, source, key, deadline):
        # Cache hits and disabled providers must bypass a worker waiting on quota.
        if not key:
            return Job(find_evidence(address, source, key, self.cache), deadline)
        identity = (address, source, lookup_parameters(source))
        if identity in self.inflight:
            return self.inflight[identity]
        if stored := self.cache.get(*identity):
            return Job(stored, deadline)
        result = LookupResult(address, source, LookupStatus.PENDING, "Waiting for the provider result.")
        job = Job(result, deadline)
        self.inflight[identity] = job
        self.workers[source].submit(self._run, identity, job, key)
        return job

    def submit(self, submitted: BatchInput, keys: dict[Provider, str]) -> UUID:
        with self.lock:
            self._prune()
            if sum(batch.finished is None for batch in self.batches.values()) >= MAX_ACTIVE:
                raise QueueFull
            batch_id = uuid4()
            deadline = self.clock() + QUEUE_SECONDS
            started = datetime.now(UTC)
            jobs = {
                (address, source): self._schedule(address, source, keys[source], deadline)
                for address in submitted.addresses for source in Provider
            }
            batch = Batch(submitted, started, jobs)
            self.batches[batch_id] = batch
            if self.drop_worker:
                self.drop_worker.submit(self._run_drop, batch)
            self._mark_finished(batch)
            return batch_id

    def _mark_finished(self, batch):
        if self.drop_feed and batch.drop_results is None:
            return
        if batch.finished is None and all(job.result.status not in PENDING for job in batch.jobs.values()):
            batch.finished = self.clock()

    def _run_drop(self, batch):
        try:
            results = self.drop_feed.check(batch.submitted.addresses)
        except Exception:
            results = dict.fromkeys(batch.submitted.addresses, DROP_UNAVAILABLE)
        with self.lock:
            batch.drop_results = results
            self._mark_finished(batch)

    def _run(self, identity, job, key):
        address, source, _ = identity
        try:
            result = self._attempt(address, source, key, job)
        except Exception:
            # Never include an upstream exception, URL or request headers in the page.
            result = LookupResult(address, source, LookupStatus.UNAVAILABLE, "The provider check could not finish.")
        with self.lock:
            job.result = result
            del self.inflight[identity]
            for batch in self.batches.values():
                self._mark_finished(batch)

    def _attempt(self, address, source, key, job):
        retried = False
        while not self.stopping.is_set() and self.clock() < job.deadline:
            result = find_evidence(address, source, key, self.cache)
            delay = result.retry_after
            if result.status != LookupStatus.QUOTA_EXHAUSTED or delay <= 0:
                return result
            # A local reservation refusal spends no request. Only an actual 429 uses the retry budget.
            if result.retrieved_at:
                if retried or delay > MAX_RETRY_DELAY:
                    return result
                retried = True
            if delay > 60 or self.clock() + delay >= job.deadline:
                return result
            with self.lock:
                job.result = LookupResult(
                    address, source, LookupStatus.WAITING,
                    "Provider limit reached. The check will continue automatically.",
                )
            if self.stopping.wait(delay):
                break
        return LookupResult(address, source, LookupStatus.UNAVAILABLE, "Check interrupted or queue time limit reached.")

    def snapshot(self, batch_id: UUID) -> dict | None:
        """Copy immutable results under lock so a render sees one consistent state."""
        with self.lock:
            self._prune()
            batch = self.batches.get(batch_id)
            if batch is None:
                return None
            reports = {
                address: tuple(batch.jobs[address, source].result for source in Provider)
                for address in batch.submitted.addresses
            }
            statuses = [job.result.status for job in batch.jobs.values()]
            enabled = [status for status in statuses if status != LookupStatus.MISSING_CREDENTIALS]
            completed = sum(status not in PENDING for status in enabled)
            drop_results = batch.drop_results
            total = len(enabled)
            if self.drop_feed:
                total += len(reports)
                if drop_results is None:
                    drop_results = dict.fromkeys(reports, DROP_PENDING)
                else:
                    completed += len(drop_results)
            # Each job progresses from pending through optional waiting to a terminal result.
            revision = 2 * completed + enabled.count(LookupStatus.WAITING)
            return dict(
                reports=reports, notes=batch.submitted.notes, started=batch.started,
                completed=completed, total=total, revision=revision, drop_results=drop_results,
                finished=batch.finished is not None, batch_id=batch_id,
            )

    def close(self):
        self.stopping.set()
        for worker in self.workers.values():
            worker.shutdown(cancel_futures=True)
        if self.drop_worker:
            self.drop_worker.shutdown(cancel_futures=True)
        self.cache.close()
