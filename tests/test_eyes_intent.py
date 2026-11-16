import unittest
from unittest.mock import MagicMock
from hardware.eyes_controller import EyesController
from services.intent_router import IntentRouter

class TestEyesIntegration(unittest.TestCase):
    def test_eyes_controller_styles(self):
        eyes = EyesController()
        self.assertEqual(eyes.current_style, "cyber")
        s1 = eyes.cycle_style()
        self.assertEqual(s1, "pixar")
        s2 = eyes.cycle_style()
        self.assertEqual(s2, "human")
        s3 = eyes.cycle_style()
        self.assertEqual(s3, "cyber")

    def test_router_eye_triggers(self):
        mock_eyes = MagicMock()
        mock_tts = MagicMock()
        mock_esp32 = MagicMock()
        mock_llm = MagicMock()
        mock_camera = MagicMock()

        router = IntentRouter(
            tts=mock_tts,
            camera=mock_camera,
            esp32=mock_esp32,
            llm=mock_llm,
            eyes=mock_eyes,
        )

        # 1. Test Eye style query
        res = router.route_and_execute("ko'zingni multfilm ko'z qil")
        self.assertEqual(res["category"], "EYE_STYLE_QUERY")
        mock_eyes.set_style.assert_called_with("pixar")
        mock_eyes.set_emotion.assert_any_call("happy")
        mock_eyes.set_emotion.assert_any_call("idle")

        # 2. Test Vision query
        mock_eyes.reset_mock()
        mock_llm.analyze_image.return_value = {"description": "Koptok ko'rmoqdaman", "detected_objects": ["koptok"]}
        res_v = router.route_and_execute("oldingda nima bor?")
        self.assertEqual(res_v["category"], "VISION_QUERY")
        mock_eyes.set_emotion.assert_any_call("look_left")
        mock_eyes.set_emotion.assert_any_call("think")
        mock_eyes.set_emotion.assert_any_call("happy")
        mock_eyes.set_emotion.assert_any_call("idle")

        # 3. Test General Chat
        mock_eyes.reset_mock()
        mock_llm.ask_general_chat.return_value = "Assalomu alaykum, yaxshiman!"
        res_g = router.route_and_execute("bugun ob-havo qalay?") # note: ob-havo might be sensor if havo is matched
        # let's test pure general question:
        res_g2 = router.route_and_execute("Alisher Navoiy kim bo'lgan?")
        self.assertEqual(res_g2["category"], "GENERAL_CHAT")
        mock_eyes.set_emotion.assert_any_call("think")
        mock_eyes.set_emotion.assert_any_call("happy")
        mock_eyes.set_emotion.assert_any_call("idle")

if __name__ == "__main__":
    unittest.main()
