import threading
import unittest
from unittest.mock import patch

from services.camera_service import CameraService


class ControlledCameraService(CameraService):
    def __init__(self, simulate_initial_navigation=False):
        super().__init__()
        self.simulate_initial_navigation = simulate_initial_navigation
        self.started_workers = 0
        self.active_workers = 0
        self.maximum_active_workers = 0
        self._worker_lock = threading.Lock()
        self.first_worker_finished_navigation = threading.Event()
        self.release_first_worker = threading.Event()
        self.second_worker_ready = threading.Event()

    def _run(self):
        with self._worker_lock:
            self.started_workers += 1
            worker_number = self.started_workers
            self.active_workers += 1
            self.maximum_active_workers = max(
                self.maximum_active_workers,
                self.active_workers,
            )
        try:
            if worker_number == 1 and self.simulate_initial_navigation:
                self._update_status(
                    camera_status="Stopped",
                    scanner_status="Open Palm detected – Opening Learning Hub...",
                    navigate_to="/learning",
                )
                self.first_worker_finished_navigation.set()
                self.release_first_worker.wait(timeout=3)
                return

            self._update_status(
                camera_status="Ready",
                scanner_status="Scanner ready – Show a gesture.",
                navigate_to=None,
            )
            with self._lock:
                self._latest_frame = b"test-frame"
            self.second_worker_ready.set()
            self._stop_event.wait(timeout=3)
        finally:
            with self._worker_lock:
                self.active_workers -= 1


class CameraLifecycleTests(unittest.TestCase):
    def test_restart_waits_for_previous_navigation_worker(self):
        service = ControlledCameraService(simulate_initial_navigation=True)
        service.start()
        self.assertTrue(service.first_worker_finished_navigation.wait(timeout=1))

        old_worker = service._worker
        join_started = threading.Event()
        original_join = old_worker.join

        def observe_join(timeout=None):
            join_started.set()
            return original_join(timeout)

        old_worker.join = observe_join
        restart = threading.Thread(target=service.start)
        restart.start()
        self.assertTrue(join_started.wait(timeout=1))
        service.release_first_worker.set()
        restart.join(timeout=2)

        self.assertFalse(restart.is_alive())
        self.assertTrue(service.second_worker_ready.wait(timeout=1))
        self.assertEqual(service.started_workers, 2)
        self.assertEqual(service.maximum_active_workers, 1)
        self.assertFalse(service.stream_is_current(1))
        self.assertTrue(service.stop())

    def test_multiple_start_requests_share_one_camera_worker(self):
        service = ControlledCameraService()
        service.release_first_worker.set()
        sessions = []
        callers = [
            threading.Thread(target=lambda: sessions.append(service.start()))
            for _ in range(8)
        ]
        for caller in callers:
            caller.start()
        for caller in callers:
            caller.join(timeout=1)

        self.assertEqual(service.started_workers, 1)
        self.assertEqual(len(set(sessions)), 1)
        self.assertTrue(service.stop())

    def test_stream_disconnect_does_not_stop_camera_processing(self):
        service = ControlledCameraService()
        session_id = service.start()
        stream = service.stream(session_id)
        self.assertEqual(next(stream), b"--frame\r\nContent-Type: image/jpeg\r\n\r\ntest-frame\r\n")
        stream.close()

        self.assertTrue(service._worker.is_alive())
        self.assertEqual(service.active_stream_count, 0)
        self.assertTrue(service.stop())

    def test_stop_does_not_release_camera_used_by_another_stream(self):
        service = ControlledCameraService()
        session_id = service.start()
        first_stream = service.stream(session_id)
        second_stream = service.stream(session_id)
        next(first_stream)
        next(second_stream)
        first_stream.close()

        self.assertFalse(service.stop(timeout=0.01))
        self.assertTrue(service._worker.is_alive())
        self.assertEqual(service.active_stream_count, 1)
        second_stream.close()
        self.assertTrue(service.stop())

    def test_application_shutdown_stops_worker_with_open_streams(self):
        service = ControlledCameraService()
        session_id = service.start()
        stream = service.stream(session_id)
        next(stream)

        service.shutdown()

        self.assertFalse(service._worker.is_alive())
        stream.close()

    def test_expired_stream_cannot_restart_a_stopped_camera(self):
        service = ControlledCameraService()
        old_session = service.start()
        self.assertTrue(service.second_worker_ready.wait(timeout=1))
        stale_stream = service.stream(old_session)
        self.assertTrue(service.stop())

        with self.assertRaises(StopIteration):
            next(stale_stream)
        self.assertEqual(service.started_workers, 1)

    def test_camera_open_failure_releases_capture_and_can_be_retried(self):
        class FailedCapture:
            def __init__(self):
                self.released = False

            def isOpened(self):
                return False

            def release(self):
                self.released = True

        captures = []

        def create_capture(_camera_index):
            capture = FailedCapture()
            captures.append(capture)
            return capture

        service = CameraService()
        with patch("services.camera_service.cv2.VideoCapture", side_effect=create_capture):
            with self.assertLogs("services.camera_service", level="ERROR"):
                service.start()
                service._worker.join(timeout=1)
                self.assertEqual(service.status()["camera_status"], "Unavailable")

                service.start()
                service._worker.join(timeout=1)

        self.assertEqual(len(captures), 2)
        self.assertTrue(all(capture.released for capture in captures))
        self.assertEqual(service.status()["camera_status"], "Unavailable")
        service.shutdown()


if __name__ == "__main__":
    unittest.main()
