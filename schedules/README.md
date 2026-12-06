# Schedules

Examples for running the loop on a timer: the Coordinator tick, which runs only after the owner started a session,
and the Coach watch. The Open Code Review pipeline jobs that were here belonged to v0.3.1 and were removed with it
(tag `v0.3.1` keeps them; [CHANGELOG.md](../CHANGELOG.md)).

| File | For |
|---|---|
| [crontab-example.txt](crontab-example.txt) | plain cron on macOS or Linux: the gated Coordinator tick and the Coach watch tick |
| [hermes-cron-example.json](hermes-cron-example.json) | Hermes Agent cron: the Coach watch tick every 5 min |
| launchd (below) | macOS without cron |

All of them are sanitized from a working setup. Replace every `<...>` placeholder and review before use. None of them
starts the loop: the Coordinator tick runs only while `session.py gate` passes, which needs a session the owner
started.

## Before you schedule anything

1. Copy `loop.env.example` to `loop.env`, fill it in, and check that `python3 scripts/loopenv.py check` prints `ok`.
2. Run `python3 scripts/coach/watch.py status` once and check it answers.
3. For the Coordinator tick, pin the model, and make sure the agent can run shell commands, git, gh and edit files.

## launchd (macOS)

Save as `~/Library/LaunchAgents/org.example.coach-watch.plist`, replace the placeholders, then `launchctl load` it.
For the Coordinator tick, make a second plist that runs a small wrapper script (the gate, then your agent CLI, as in
the crontab example) with `StartInterval` 1800.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>org.example.coach-watch</string>
  <key>ProgramArguments</key>
  <array>
    <string>/usr/bin/python3</string>
    <string>-I</string>
    <string>REPO_PATH/scripts/coach/watch.py</string>
    <string>tick</string>
  </array>
  <key>EnvironmentVariables</key>
  <dict>
    <key>PATH</key><string>DIRS_WITH_GIT_GH_NODE:/usr/bin:/bin</string>
  </dict>
  <key>StartInterval</key><integer>300</integer>
  <key>StandardOutPath</key><string>LOG_DIR/coach-watch.out</string>
  <key>StandardErrorPath</key><string>LOG_DIR/coach-watch.err</string>
</dict>
</plist>
```

Other settings come from `loop.env` in the kit root, which every script reads; launchd only needs `PATH`.

launchd does not run a job while the Mac sleeps; it runs a missed interval once on wake.

## What not to do

- Do not add a schedule that starts the loop or opens a run on a timer. The owner starts a session; the tick only
  continues it.
- Do not put a merge step anywhere. The loop never merges.
