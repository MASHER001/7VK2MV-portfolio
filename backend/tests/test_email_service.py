import json
import os
import unittest
from unittest.mock import patch

from app.services import email_service


class ContactNotificationTests(unittest.TestCase):
    def test_notification_uses_sender_as_reply_to(self):
        message = {
            "name": "Ari Example",
            "email": "sender@example.com",
            "subject": "Project inquiry",
            "message": "I would like to discuss a project.",
        }
        environment = {
            "RESEND_API_KEY": "re_test_key",
            "RESEND_FROM_EMAIL": "Portfolio <notifications@example.com>",
            "CONTACT_NOTIFICATION_EMAIL": "owner@example.com",
        }

        with patch.dict(os.environ, environment, clear=True):
            with patch("app.services.email_service.urllib.request.urlopen") as urlopen:
                urlopen.return_value.__enter__.return_value.status = 202

                self.assertTrue(email_service.send_contact_notification(message))

        request = urlopen.call_args.args[0]
        payload = json.loads(request.data.decode("utf-8"))
        self.assertEqual(payload["to"], ["owner@example.com"])
        self.assertEqual(payload["reply_to"], "sender@example.com")

    def test_missing_resend_key_does_not_send(self):
        with patch.dict(os.environ, {}, clear=True):
            with patch("app.services.email_service.urllib.request.urlopen") as urlopen:
                self.assertFalse(email_service.send_contact_notification({
                    "name": "Ari Example",
                    "email": "sender@example.com",
                    "subject": "Project inquiry",
                    "message": "I would like to discuss a project.",
                }))

        urlopen.assert_not_called()


if __name__ == "__main__":
    unittest.main()
