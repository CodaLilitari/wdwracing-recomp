"""Tests for strict comparison accounting. No executable or generated C required."""

from contextlib import redirect_stdout
import io
from pathlib import Path
from subprocess import CompletedProcess
import sys
import tempfile
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import check_lift as check  # noqa: E402


class Comparison(unittest.TestCase):
    def reports(self, lines, rc=0):
        result = CompletedProcess([], rc, lines, 'worker stderr')
        with redirect_stdout(io.StringIO()):
            return check.check_reports(result, {1, 2}, 2)

    def test_requires_successful_exit_and_each_expected_address_once(self):
        one = 'RESULT 00000001 2 0 0\n'
        two = 'RESULT 00000002 2 0 0\n'
        self.assertTrue(self.reports(two + one))
        self.assertFalse(self.reports(one + two, 1))
        for bad in ('', one, two + two, one + one + two, one + two + 'RESULT 00000003 2 0 0\n',
                    one + 'RESULT 00000002 1 1 0', one + 'RESULT 00000002 1 0 1',
                    one + 'RESULT 00000002 2 0 1', one + two + 'RESULT invalid',
                    one + two + 'DIFF sub_00000002', 'ok sub_00000001 2/2 cases match\n'):
            with self.subTest(bad=bad):
                self.assertFalse(self.reports(bad))

    def test_skips_and_missing_inputs_cannot_be_credited(self):
        dt = Mock()
        dt.fn_diff.return_value = []
        cpu = [{'stop': 123}, {'stop': 'fault'}, {'stop': 'hang'}]
        got = {0: {'stop': 123}, 1: {'stop': 'skip'}, 2: {'stop': 'skip'}}
        self.assertEqual(check.audit_inputs(dt, cpu, got), (1, 2, []))
        dt.fn_diff.assert_called_once()
        del got[2]
        with self.assertRaises(ValueError):
            check.audit_inputs(dt, cpu, got)
        self.assertEqual(check.audit_inputs(dt, cpu[:1], {0: {'stop': 'skip'}}), (0, 0, [(0, 'stop')]))

    def test_field_difference(self):
        dt = Mock()
        dt.fn_diff.return_value = [('eax', '1', '2')]
        self.assertEqual(check.audit_inputs(dt, [{'stop': 1}], {0: {'stop': 1}}), (0, 0, [(0, 'eax')]))

    def test_recognize_only_explicit_alternate_entries(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / 'recomp_0.c').write_text(
                'void sub_00440000(void) { g_alias_entry = 0x00440000u; sub_0043FCA0(); }\n'
                'void sub_00440100(void) { g_alias_entry = 0x00440000u; sub_0043FCA0(); }\n'
                'void sub_00440200(void) {\n}\n')
            self.assertEqual(check.alias_entries(tmp), {0x440000: 0x43FCA0})


if __name__ == '__main__':
    unittest.main()
