"""Pool coverage and file contents used by the routing simulator."""
from email import policy
from email.message import EmailMessage
from email.parser import BytesParser
import csv
import io
import json
import unittest

from fixtures import BY_ID, POOLS


class FixturePoolTest(unittest.TestCase):
    def test_each_mailbox_has_balanced_unique_versions(self):
        self.assertEqual(set(POOLS), {"billing", "orders", "technical", "review"})
        self.assertEqual(len(BY_ID), 320)
        self.assertEqual(len({case.body for case in BY_ID.values()}), 320)
        for variants in POOLS.values():
            self.assertEqual(len(variants[True]), 40)
            self.assertEqual(len(variants[False]), 40)
            self.assertTrue(all(case.filename is None for case in variants[False]))

    def test_attachments_survive_wire_format(self):
        for team, variants in POOLS.items():
            for case in variants[True]:
                email = EmailMessage()
                email.set_content(case.body)
                case.attach_to(email)
                encoded = BytesParser(policy=policy.default).parsebytes(email.as_bytes())
                part, = encoded.iter_attachments()
                self.assertEqual(part.get_filename(), case.filename)
                if team == "technical":
                    rows = list(csv.DictReader(io.StringIO(part.get_content())))
                    values = [float(row[case.field]) for row in rows]
                    self.assertEqual(len(values), 2048)
                    self.assertGreater(max(values) - min(values), 18)
                else:
                    record = json.loads(part.get_payload(decode=True))
                    self.assertEqual(record[case.field], case.value)
