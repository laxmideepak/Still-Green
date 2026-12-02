"""Entry point for the single-file build (see build-onefile.sh).

A normal install runs ``python -m sg_local`` for commands and
``python -m sg_local.daemon`` for the background service. The single file has
no ``python -m``, so the daemon is started as ``stillgreen sg_local.daemon``
(see config.self_command) and everything else goes to the usual commands.
"""

import sys

from sg_local import state

if len(sys.argv) > 1 and sys.argv[1] == state.DAEMON_MARKER:
    del sys.argv[1]
    from sg_local import daemon

    raise SystemExit(daemon.main())

from sg_local.cli import main

raise SystemExit(main())
