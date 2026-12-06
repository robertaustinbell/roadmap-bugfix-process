"""session.py answers reads $STATE_DIR/answers.jsonl, one JSON object per line with a string "item" (the answer and
answer-used commands write it). Every line it cannot use ends the command with the one line
"session.py: <file>:<n> is damaged; repair it by hand", never a traceback: a line that is not JSON, that is not an
object, or that has no string "item" (self-run R20261205-4 D-8, the twin of loop.py's prs.jsonl reader).
Run from the repo root: python3 -I -m unittest discover -s tests -p test_session_answers_damaged_line.py"""
import json
import os
import unittest

import test_session as T


class AnswersDamagedLine(T.Base):
    def answers(self, *lines):
        path = os.path.join(self.tmp.name, 'answers.jsonl')
        with open(path, 'w') as f:
            f.write(''.join(ln + '\n' for ln in lines))
        return path, self.run_('answers')

    def test_a_json_line_it_cannot_use_ends_with_the_repair_line(self):
        good = '{"at": "x", "item": "HR-1", "by": "austin", "choice": "1", "words": "yes"}'
        for bad in ('{"at": "x"}', '[1]', '7', 'null', '"HR-1"', '{"item": 5}', '{"item": null}', '{"item": ["HR-1"]}'):
            with self.subTest(line=bad):
                path, r = self.answers(good, bad)
                self.assertEqual(r.returncode, 1, r.stdout)
                self.assertEqual(r.stderr, f'session.py: {path}:2 is damaged; repair it by hand\n')

    def test_control_lines_the_commands_write_are_read(self):
        path, r = self.answers('{"at": "x", "item": "HR-1", "by": "austin", "choice": "1", "words": "yes"}',
                               '{"at": "x", "item": "HR-2", "by": "austin", "choice": "", "words": "no"}',
                               '{"at": "x", "item": "HR-2", "used_in": "R2"}')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual([x['item'] for x in json.loads(r.stdout)], ['HR-1'])


for _name in [n for n in dir(T.Base) if n.startswith('test_')]:
    setattr(AnswersDamagedLine, _name, None)


if __name__ == '__main__':
    unittest.main()
