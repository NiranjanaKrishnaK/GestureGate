import unittest
from unittest.mock import patch

from app import app, camera_service


class FlaskRouteTests(unittest.TestCase):
    def setUp(self):
        app.config["TESTING"] = True
        self.client = app.test_client()

    def test_existing_pages_render_with_flask_routes(self):
        with patch.object(camera_service, "start") as start_camera:
            for route, expected_text in (
                ("/", "authentication"),
                ("/learning", "Explore courses"),
                ("/chatbot", "AI Chat Assistant"),
            ):
                with self.subTest(route=route):
                    response = self.client.get(route)
                    self.assertEqual(response.status_code, 200)
                    self.assertIn(expected_text.encode(), response.data)
            start_camera.assert_not_called()

    def test_camera_start_route_restarts_the_service(self):
        with patch.object(camera_service, "start", return_value=7) as start_camera:
            response = self.client.post("/api/camera/start")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["session"], 7)
        start_camera.assert_called_once_with()

    def test_video_feed_rejects_missing_or_expired_session(self):
        response = self.client.get("/video_feed")
        self.assertEqual(response.status_code, 400)

        with patch.object(camera_service, "stream_is_current", return_value=False):
            response = self.client.get("/video_feed?session=7")
        self.assertEqual(response.status_code, 409)

    def test_video_feed_uses_the_active_mjpeg_session(self):
        with (
            patch.object(camera_service, "stream_is_current", return_value=True),
            patch.object(camera_service, "stream", return_value=iter([b"jpeg-frame"])) as stream,
        ):
            response = self.client.get("/video_feed?session=7")

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.content_type.startswith("multipart/x-mixed-replace"))
        self.assertEqual(response.data, b"jpeg-frame")
        stream.assert_called_once_with(7)

    def test_static_assets_and_initial_status_are_served(self):
        css = self.client.get("/static/css/style.css")
        self.assertEqual(css.status_code, 200)
        self.assertIn(b"--violet", css.data)
        css.close()

        status = self.client.get("/api/status")
        self.assertEqual(status.status_code, 200)
        self.assertEqual(status.json["consecutive_count"], 0)
        self.assertEqual(status.json["required_frames"], 10)

    def tearDown(self):
        camera_service.shutdown()


if __name__ == "__main__":
    unittest.main()
