"""Daemon Poller - Background job execution with interval scheduling.

This module provides:
- Background polling
- Job registration
- Interval scheduling
- Stop/start control
"""

import time
import threading
import logging
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, field
from enum import Enum
from collections import defaultdict

logger = logging.getLogger(__name__)


class JobStatus(Enum):
    """Status of a daemon job."""

    PENDING = "pending"
    RUNNING = "running"
    PAUSED = "paused"
    STOPPED = "stopped"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass(slots=True)
class DaemonJob:
    """A job for the daemon poller."""

    id: str
    name: str
    func: Callable[[], Any]
    interval: float = 60.0  # Seconds between runs
    status: JobStatus = JobStatus.PENDING
    last_run: Optional[float] = None
    next_run: Optional[float] = None
    run_count: int = 0
    error_count: int = 0
    last_error: Optional[str] = None
    last_result: Optional[Any] = None
    created_at: float = field(default_factory=time.time)
    max_runs: Optional[int] = None  # Maximum runs (None = unlimited)
    timeout: float = 300.0  # Seconds before job times out
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "name": self.name,
            "interval": self.interval,
            "status": self.status.value,
            "last_run": self.last_run,
            "next_run": self.next_run,
            "run_count": self.run_count,
            "error_count": self.error_count,
            "last_error": self.last_error,
            "created_at": self.created_at,
            "max_runs": self.max_runs,
            "timeout": self.timeout,
            "metadata": self.metadata,
        }


@dataclass
class DaemonPoller:
    """Background job executor with interval scheduling.

    Features:
    - Background polling
    - Job registration
    - Interval scheduling
    - Stop/start control
    - Error handling
    """

    default_interval: float = 60.0
    poll_interval: float = 1.0  # How often to check for jobs

    _lock: threading.RLock = field(default_factory=threading.RLock)
    _jobs: Dict[str, DaemonJob] = field(default_factory=dict)
    _thread: Optional[threading.Thread] = field(default=None, repr=False)
    _running: bool = field(default=False, repr=False)
    _paused: bool = field(default=False, repr=False)
    _job_results: Dict[str, List[Any]] = field(default_factory=lambda: defaultdict(list))
    _pre_run_hooks: List[Callable[[DaemonJob], None]] = field(default_factory=list)
    _post_run_hooks: List[Callable[[DaemonJob, Any], None]] = field(default_factory=list)
    _stats: Dict[str, int] = field(
        default_factory=lambda: {
            "total_runs": 0,
            "total_errors": 0,
            "jobs_registered": 0,
            "jobs_completed": 0,
        }
    )

    def register_job(
        self,
        job_id: str,
        func: Callable[[], Any],
        name: str = "",
        interval: Optional[float] = None,
        max_runs: Optional[int] = None,
        timeout: float = 300.0,
        metadata: Optional[Dict[str, Any]] = None,
        start_immediately: bool = False,
    ) -> DaemonJob:
        """Register a job for periodic execution.

        Args:
            job_id: Unique job identifier
            func: Function to execute
            name: Job name
            interval: Seconds between runs
            max_runs: Maximum runs (None = unlimited)
            timeout: Seconds before job times out
            metadata: Additional metadata
            start_immediately: Run once immediately

        Returns:
            Created job
        """
        with self._lock:
            job = DaemonJob(
                id=job_id,
                name=name or job_id,
                func=func,
                interval=interval or self.default_interval,
                max_runs=max_runs,
                timeout=timeout,
                metadata=metadata or {},
            )

            # Schedule first run
            if start_immediately:
                job.next_run = time.time()
            else:
                job.next_run = time.time() + job.interval

            self._jobs[job_id] = job
            self._stats["jobs_registered"] += 1

            logger.debug(f"Registered job: {job_id} (interval={job.interval}s)")
            return job

    def unregister_job(self, job_id: str) -> bool:
        """Unregister a job.

        Args:
            job_id: Job identifier

        Returns:
            True if job was removed
        """
        with self._lock:
            if job_id in self._jobs:
                job = self._jobs[job_id]
                job.status = JobStatus.STOPPED
                del self._jobs[job_id]
                return True
            return False

    def start(self) -> None:
        """Start the daemon poller."""
        with self._lock:
            if self._running:
                return

            self._running = True
            self._paused = False
            self._thread = threading.Thread(target=self._poll_loop, daemon=True)
            self._thread.start()

            logger.info("Daemon poller started")

    def stop(self, timeout: float = 10.0) -> None:
        """Stop the daemon poller.

        Args:
            timeout: Seconds to wait for thread to stop
        """
        with self._lock:
            self._running = False
            self._paused = False

        if self._thread:
            self._thread.join(timeout=timeout)
            self._thread = None

        logger.info("Daemon poller stopped")

    def pause(self) -> None:
        """Pause job execution."""
        with self._lock:
            self._paused = True

        logger.info("Daemon poller paused")

    def resume(self) -> None:
        """Resume job execution."""
        with self._lock:
            self._paused = False

        logger.info("Daemon poller resumed")

    def run_job_now(self, job_id: str) -> Optional[Any]:
        """Run a job immediately.

        Args:
            job_id: Job identifier

        Returns:
            Job result or None
        """
        with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                return None

        return self._execute_job(job)

    def _execute_job(self, job: DaemonJob) -> Any:
        """Execute a single job.

        Args:
            job: Job to execute

        Returns:
            Job result
        """
        # Run pre-run hooks
        for hook in self._pre_run_hooks:
            try:
                hook(job)
            except Exception as e:
                logger.warning(f"Pre-run hook failed: {e}")

        job.status = JobStatus.RUNNING
        job.last_run = time.time()

        try:
            result = job.func()
            job.last_result = result
            job.run_count += 1
            job.error_count = 0  # Reset error count on success
            job.last_error = None

            # Store result
            self._job_results[job.id].append(
                {
                    "result": result,
                    "timestamp": time.time(),
                }
            )

            self._stats["total_runs"] += 1

            # Check if job is complete
            if job.max_runs and job.run_count >= job.max_runs:
                job.status = JobStatus.COMPLETED
                self._stats["jobs_completed"] += 1
            else:
                job.status = JobStatus.PENDING

            # Schedule next run
            if job.status == JobStatus.PENDING:
                job.next_run = time.time() + job.interval

            logger.debug(f"Job completed: {job.id}")

            # Run post-run hooks
            for hook in self._post_run_hooks:
                try:
                    hook(job, result)
                except Exception as e:
                    logger.warning(f"Post-run hook failed: {e}")

            return result

        except Exception as e:
            job.error_count += 1
            job.last_error = str(e)
            job.status = JobStatus.FAILED

            self._stats["total_errors"] += 1

            # Schedule retry
            job.next_run = time.time() + job.interval
            job.status = JobStatus.PENDING

            logger.error(f"Job failed: {job.id} - {e}")
            raise

    def _poll_loop(self) -> None:
        """Main polling loop."""
        while self._running:
            try:
                if not self._paused:
                    self._check_and_run_jobs()
            except Exception as e:
                logger.error(f"Poll error: {e}")

            # Sleep in small increments for responsive shutdown
            for _ in range(int(self.poll_interval * 10)):
                if not self._running:
                    return
                time.sleep(0.1)

    def _check_and_run_jobs(self) -> None:
        """Check for jobs that need to run."""
        now = time.time()

        with self._lock:
            jobs_to_run = []

            for job in self._jobs.values():
                if job.status not in [JobStatus.PENDING, JobStatus.PAUSED]:
                    continue

                if job.next_run and now >= job.next_run:
                    jobs_to_run.append(job)

        # Run jobs outside lock
        for job in jobs_to_run:
            try:
                self._execute_job(job)
            except Exception as e:
                logger.error(f"Job execution error: {e}")

    def get_job(self, job_id: str) -> Optional[DaemonJob]:
        """Get a job by ID.

        Args:
            job_id: Job identifier

        Returns:
            Job or None
        """
        with self._lock:
            return self._jobs.get(job_id)

    def get_job_status(self, job_id: str) -> Optional[JobStatus]:
        """Get status of a job.

        Args:
            job_id: Job identifier

        Returns:
            Job status or None
        """
        job = self.get_job(job_id)
        return job.status if job else None

    def get_all_jobs(self) -> List[DaemonJob]:
        """Get all registered jobs.

        Returns:
            List of all jobs
        """
        with self._lock:
            return list(self._jobs.values())

    def get_active_jobs(self) -> List[DaemonJob]:
        """Get all active jobs.

        Returns:
            List of active jobs
        """
        with self._lock:
            return [
                job
                for job in self._jobs.values()
                if job.status in [JobStatus.PENDING, JobStatus.RUNNING]
            ]

    def get_job_results(self, job_id: str, limit: int = 10) -> List[Dict[str, Any]]:
        """Get results for a job.

        Args:
            job_id: Job identifier
            limit: Maximum results to return

        Returns:
            List of results
        """
        with self._lock:
            results = self._job_results.get(job_id, [])
            return results[-limit:] if results else []

    def set_job_interval(self, job_id: str, interval: float) -> bool:
        """Set interval for a job.

        Args:
            job_id: Job identifier
            interval: New interval in seconds

        Returns:
            True if job was found
        """
        with self._lock:
            job = self._jobs.get(job_id)
            if job:
                job.interval = interval
                if job.next_run:
                    job.next_run = (
                        job.last_run + interval if job.last_run else time.time() + interval
                    )
                return True
            return False

    def pause_job(self, job_id: str) -> bool:
        """Pause a specific job.

        Args:
            job_id: Job identifier

        Returns:
            True if job was paused
        """
        with self._lock:
            job = self._jobs.get(job_id)
            if job and job.status == JobStatus.PENDING:
                job.status = JobStatus.PAUSED
                return True
            return False

    def resume_job(self, job_id: str) -> bool:
        """Resume a paused job.

        Args:
            job_id: Job identifier

        Returns:
            True if job was resumed
        """
        with self._lock:
            job = self._jobs.get(job_id)
            if job and job.status == JobStatus.PAUSED:
                job.status = JobStatus.PENDING
                return True
            return False

    def add_pre_run_hook(self, hook: Callable[[DaemonJob], None]) -> None:
        """Add a hook to run before each job.

        Args:
            hook: Function to call before job execution
        """
        self._pre_run_hooks.append(hook)

    def add_post_run_hook(self, hook: Callable[[DaemonJob, Any], None]) -> None:
        """Add a hook to run after each job.

        Args:
            hook: Function to call after job execution
        """
        self._post_run_hooks.append(hook)

    def is_running(self) -> bool:
        """Check if daemon is running.

        Returns:
            True if running
        """
        return self._running

    def is_paused(self) -> bool:
        """Check if daemon is paused.

        Returns:
            True if paused
        """
        return self._paused

    def get_stats(self) -> Dict[str, Any]:
        """Get daemon statistics.

        Returns:
            Statistics dictionary
        """
        with self._lock:
            return {
                **self._stats,
                "total_jobs": len(self._jobs),
                "active_jobs": len(self.get_active_jobs()),
                "is_running": self._running,
                "is_paused": self._paused,
            }

    def reset_stats(self) -> None:
        """Reset statistics."""
        with self._lock:
            self._stats = {
                "total_runs": 0,
                "total_errors": 0,
                "jobs_registered": 0,
                "jobs_completed": 0,
            }
            self._job_results.clear()
