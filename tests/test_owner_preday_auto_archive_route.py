"""Protected auto-only request guards exercised using synthetic WSGI settings."""
import unittest
import json
from unittest.mock import patch
from test_private_service import SETTINGS, call
from private_service import create_app


class AutoArchiveRouteTests(unittest.TestCase):
    def setUp(self):
        self.settings = dict(SETTINGS, KEIBA_RENDER_PRIVATE_ONLY='1')
        self.app = create_app(self.settings)

    def post(self, data, **kwargs):
        return call(self.app, '/api/owner-freeze-preday', method='POST', data=data, **kwargs)

    @patch('private_service._now_in_jst', return_value='2027-01-01T10:00:00+09:00')
    @patch('private_service.archive_enabled', return_value=False)
    def test_auto_requires_existing_archive(self, enabled, clock):
        with patch('private_service.issue_preview_receipts') as issue:
            self.assertEqual(self.post({'date':'2027-01-02','archiveRequired':True})['status'],'409 Conflict')
            self.assertEqual(self.post({'date':'2026-12-31','archiveRequired':True})['status'],'400 Bad Request')
            self.assertEqual(self.post({'date':'2027-01-04','archiveRequired':True})['status'],'400 Bad Request')
            self.assertEqual(self.post({'date':'2027-01-02','archiveRequired':False})['status'],'400 Bad Request')
            issue.assert_not_called()

    @patch('private_service._now_in_jst', return_value='2027-01-01T10:00:00+09:00')
    @patch('private_service.archive_enabled', return_value=True)
    @patch('private_service.archive_setup_status', return_value={'storageBackend':'google_sheets','requiresOwnerSetup':True})
    def test_configured_but_unready_never_signs(self, setup, enabled, clock):
        with patch('private_service.issue_preview_receipts') as issue:
            self.assertEqual(self.post({'date':'2027-01-02','archiveRequired':True})['status'],'503 Service Unavailable')
            issue.assert_not_called()

    @patch('private_service._now_in_jst', return_value='2027-01-01T10:00:00+09:00')
    @patch('private_service.archive_enabled', return_value=True)
    @patch('private_service.archive_setup_status', return_value={'storageBackend':'postgres','requiresOwnerSetup':False})
    def test_no_server_forecast_remains_unavailable(self, setup, enabled, clock):
        with patch('private_service.issue_preview_receipts') as issue:
            r=self.post({'date':'2027-01-02','archiveRequired':True})
            self.assertEqual(r['status'],'200 OK')
            self.assertFalse(json.loads(r["body"])["available"])
            issue.assert_not_called()

    @patch('private_service._now_in_jst', return_value='2027-01-01T10:00:00+09:00')
    @patch('private_service.archive_enabled', return_value=True)
    @patch('private_service.archive_setup_status', return_value={'storageBackend':'postgres','requiresOwnerSetup':False})
    def test_auto_uses_verified_first_write_archive(self, setup, enabled, clock):
        app=create_app(dict(self.settings,KEIBA_OWNER_FORECAST_JSON='synthetic'))
        forecast={'date':'2027-01-02'}
        receipt={'snapshot':{'track':'東京','race':1},'signature':'synthetic'}
        with patch('private_service.decode_plain_owner_snapshot', return_value=forecast), \
             patch('private_service.archive_signing_secret', return_value='synthetic-signing-secret'), \
             patch('private_service.issue_preview_receipts', return_value={'receipts':[receipt]}) as issue, \
             patch('private_service.save_first_and_read', return_value=[receipt]) as save:
            r=call(app,'/api/owner-freeze-preday',method='POST',
                   data={'date':'2027-01-02','archiveRequired':True})
            self.assertEqual(r['status'],'200 OK')
            issue.assert_called_once_with(forecast,'synthetic-signing-secret','2027-01-02')
            self.assertEqual(save.call_args.args[1:],('synthetic-signing-secret','2027-01-02',[receipt]))
            self.assertTrue(json.loads(r["body"])["archiveEnabled"])
            self.assertEqual(json.loads(r["body"])["archiveRecordCount"],1)

    def test_auth_required(self):
        r=self.post({'date':'2027-01-02','archiveRequired':True},auth='')
        self.assertEqual(r['status'],'401 Unauthorized')
