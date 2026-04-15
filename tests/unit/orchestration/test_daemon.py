"""Unit tests for Daemon Poller."""

import pytest
import time

from nexus.orchestration.daemon import (
    DaemonPoller,
    DaemonJob,
    JobStatus,
)


class TestJobStatus:
    """Tests for JobStatus enum."""

    def test_all_statuses(self):
        """Test all statuses defined."""
        assert JobStatus.PENDING.value == "pending"
        assert JobStatus.RUNNING.value == "running"
        assert JobStatus.PAUSED.value == "paused"
        assert JobStatus.STOPPED.value == "stopped"
        assert JobStatus.COMPLETED.value == "completed"
        assert JobStatus.FAILED.value == "failed"


class TestDaemonJob:
    """Tests for DaemonJob."""

    def test_init(self):
        """Test DaemonJob initialization."""
        job = DaemonJob(
            id="job_1",
            name="Test Job",
            func=lambda: "result",
        )

        assert job.id == "job_1"
        assert job.name == "Test Job"
        assert job.status == JobStatus.PENDING
        assert job.interval == 60.0

    def test_to_dict(self):
        """Test DaemonJob to_dict."""
        job = DaemonJob(
            id="job_1",
            name="Test",
            func=lambda: None,
            interval=30.0,
        )

        data = job.to_dict()
        assert data["id"] == "job_1"
        assert data["interval"] == 30.0
        assert data["status"] == "pending"


class TestDaemonPoller:
    """Tests for DaemonPoller."""

    def test_init(self):
        """Test DaemonPoller initialization."""
        daemon = DaemonPoller()

        assert daemon.default_interval == 60.0
        assert daemon.poll_interval == 1.0
        assert not daemon.is_running()

    def test_init_custom_config(self):
        """Test DaemonPoller with custom config."""
        daemon = DaemonPoller(
            default_interval=30.0,
            poll_interval=0.5,
        )

        assert daemon.default_interval == 30.0
        assert daemon.poll_interval == 0.5

    def test_register_job(self):
        """Test registering a job."""
        daemon = DaemonPoller()

        job = daemon.register_job(
            job_id="job_1",
            func=lambda: "result",
            name="Test Job",
            interval=30.0,
        )

        assert job.id == "job_1"
        assert job.interval == 30.0
        assert daemon.get_job("job_1") is not None

    def test_register_job_start_immediately(self):
        """Test registering job to start immediately."""
        daemon = DaemonPoller()

        job = daemon.register_job(
            job_id="job_1",
            func=lambda: "result",
            start_immediately=True,
        )

        assert job.next_run is not None
        assert job.next_run <= time.time()

    def test_unregister_job(self):
        """Test unregistering a job."""
        daemon = DaemonPoller()
        daemon.register_job("job_1", func=lambda: None)

        result = daemon.unregister_job("job_1")
        assert result is True
        assert daemon.get_job("job_1") is None

    def test_start_stop(self):
        """Test starting and stopping daemon."""
        daemon = DaemonPoller()

        daemon.start()
        assert daemon.is_running()

        daemon.stop(timeout=2.0)
        assert not daemon.is_running()

    def test_pause_resume(self):
        """Test pausing and resuming daemon."""
        daemon = DaemonPoller()
        daemon.start()

        daemon.pause()
        assert daemon.is_paused()

        daemon.resume()
        assert not daemon.is_paused()

        daemon.stop()

    def test_run_job_now(self):
        """Test running a job immediately."""
        daemon = DaemonPoller()
        call_count = [0]

        def job_func():
            call_count[0] += 1
            return "result"

        daemon.register_job("job_1", func=job_func)

        result = daemon.run_job_now("job_1")
        assert result == "result"
        assert call_count[0] == 1

    def test_run_job_now_nonexistent(self):
        """Test running nonexistent job."""
        daemon = DaemonPoller()

        result = daemon.run_job_now("nonexistent")
        assert result is None

    def test_get_job_status(self):
        """Test getting job status."""
        daemon = DaemonPoller()
        daemon.register_job("job_1", func=lambda: None)

        status = daemon.get_job_status("job_1")
        assert status == JobStatus.PENDING

    def test_get_all_jobs(self):
        """Test getting all jobs."""
        daemon = DaemonPoller()
        daemon.register_job("job_1", func=lambda: None)
        daemon.register_job("job_2", func=lambda: None)

        jobs = daemon.get_all_jobs()
        assert len(jobs) == 2

    def test_get_active_jobs(self):
        """Test getting active jobs."""
        daemon = DaemonPoller()
        daemon.register_job("job_1", func=lambda: None)
        daemon.register_job("job_2", func=lambda: None)
        daemon.pause_job("job_2")

        active = daemon.get_active_jobs()
        assert len(active) == 1
        assert active[0].id == "job_1"

    def test_get_job_results(self):
        """Test getting job results."""
        daemon = DaemonPoller()

        def job_func():
            return "test_result"

        daemon.register_job("job_1", func=job_func)
        daemon.run_job_now("job_1")

        results = daemon.get_job_results("job_1")
        assert len(results) == 1
        assert results[0]["result"] == "test_result"

    def test_set_job_interval(self):
        """Test setting job interval."""
        daemon = DaemonPoller()
        daemon.register_job("job_1", func=lambda: None)

        result = daemon.set_job_interval("job_1", 120.0)
        assert result is True

        job = daemon.get_job("job_1")
        assert job.interval == 120.0

    def test_pause_job(self):
        """Test pausing a job."""
        daemon = DaemonPoller()
        daemon.register_job("job_1", func=lambda: None)

        result = daemon.pause_job("job_1")
        assert result is True

        job = daemon.get_job("job_1")
        assert job.status == JobStatus.PAUSED

    def test_resume_job(self):
        """Test resuming a job."""
        daemon = DaemonPoller()
        daemon.register_job("job_1", func=lambda: None)
        daemon.pause_job("job_1")

        result = daemon.resume_job("job_1")
        assert result is True

        job = daemon.get_job("job_1")
        assert job.status == JobStatus.PENDING

    def test_add_hooks(self):
        """Test adding pre/post run hooks."""
        daemon = DaemonPoller()
        pre_called = [False]
        post_called = [False]

        def pre_hook(job):
            pre_called[0] = True

        def post_hook(job, result):
            post_called[0] = True

        daemon.add_pre_run_hook(pre_hook)
        daemon.add_post_run_hook(post_hook)

        daemon.register_job("job_1", func=lambda: "result")
        daemon.run_job_now("job_1")

        assert pre_called[0]
        assert post_called[0]

    def test_max_runs(self):
        """Test max runs limit."""
        daemon = DaemonPoller()
        call_count = [0]

        def job_func():
            call_count[0] += 1
            return "result"

        daemon.register_job("job_1", func=job_func, max_runs=2)

        # Run twice
        daemon.run_job_now("job_1")
        daemon.run_job_now("job_1")

        job = daemon.get_job("job_1")
        assert job.run_count == 2
        assert job.status == JobStatus.COMPLETED

    def test_error_handling(self):
        """Test error handling in jobs."""
        daemon = DaemonPoller()

        def failing_job():
            raise ValueError("Test error")

        daemon.register_job("job_1", func=failing_job)

        with pytest.raises(ValueError):
            daemon.run_job_now("job_1")

        job = daemon.get_job("job_1")
        assert job.error_count == 1
        assert "Test error" in job.last_error

    def test_get_stats(self):
        """Test getting statistics."""
        daemon = DaemonPoller()

        daemon.register_job("job_1", func=lambda: "result")
        daemon.run_job_now("job_1")

        stats = daemon.get_stats()
        assert stats["total_runs"] == 1
        assert stats["jobs_registered"] == 1

    def test_reset_stats(self):
        """Test resetting statistics."""
        daemon = DaemonPoller()

        daemon.register_job("job_1", func=lambda: "result")
        daemon.run_job_now("job_1")

        daemon.reset_stats()

        stats = daemon.get_stats()
        assert stats["total_runs"] == 0

    def test_background_execution(self):
        """Test background job execution."""
        daemon = DaemonPoller(poll_interval=0.1)
        call_count = [0]

        def job_func():
            call_count[0] += 1
            return "result"

        daemon.register_job("job_1", func=job_func, interval=0.2, start_immediately=True)
        daemon.start()

        # Wait for execution
        time.sleep(0.5)

        daemon.stop()

        assert call_count[0] >= 1

    def test_thread_safety(self):
        """Test thread safety."""
        import threading

        daemon = DaemonPoller()
        errors = []

        def register_jobs():
            try:
                for i in range(10):
                    daemon.register_job(
                        f"job_{threading.current_thread().name}_{i}",
                        func=lambda: None,
                    )
            except Exception as e:
                errors.append(e)

        threads = [threading.Thread(target=register_jobs, name=f"t{i}") for i in range(3)]

        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert len(errors) == 0
        assert len(daemon.get_all_jobs()) == 30
