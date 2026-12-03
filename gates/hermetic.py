"""Imported first by every gate test module, before anything else is read.

The gates and the publisher read the kit's settings file when they run as commands (scripts/loopenv.py, since
2026-12-03): an unset setting is filled from `loop.env` in the kit root, or from the file `LOOP_CONFIG` names. The
gate tests start those scripts as commands, so a filled `loop.env` in the kit (the normal state of a kit someone has
set up, for example NO_FETCH=1 and PUBLISH=off for a dry run) changed what the scripts did under test: the dry run
R20261202-1 found 37 failures and 1 error in a set-up kit that passed in a clean clone.

Every command a gate test starts inherits this process's environment, so pointing LOOP_CONFIG at an empty file here
makes each of them read no settings from a file. Forced, not defaulted: a LOOP_CONFIG set by the person running the
tests must not reach the tests either. Each test still sets the settings it needs in the command's own environment.
"""
import os

os.environ['LOOP_CONFIG'] = os.devnull
