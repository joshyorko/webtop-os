#!/usr/bin/env python3
"""Exercise image and session inheritance with two FUSE-less runtime fixtures."""
from pathlib import Path
import os
import shlex
import subprocess
import tempfile

repo = Path(__file__).resolve().parents[1]
containerfile = (repo / "Containerfile").read_text()
env_block = containerfile.split('ENV TITLE=', 1)[1].split('\n\n', 1)[0]
image_env = dict(item.split('=', 1) for item in shlex.split(
    'TITLE=' + env_block.replace('\\\n', ' ')))
startup = (repo / 'root/defaults/startwm_wayland.sh').read_text()
# Run the real environment initialization, stopping before desktop side effects.
session = startup.split('export OMARCHY_PATH=', 1)[1]
session = 'export OMARCHY_PATH=' + session.split('# Strip Selkies', 1)[0]

with tempfile.TemporaryDirectory(prefix='codex-appimage-') as directory:
    scratch = Path(directory)
    for profile in ('fresh', 'persisted'):
        home = scratch / profile
        upstream = home / 'omarchy'
        (upstream / 'default/bash').mkdir(parents=True)
        (upstream / 'default/uwsm').mkdir(parents=True)
        # Verify upstream setup cannot accidentally turn extraction mode off.
        (upstream / 'default/bash/env-bootstrap').write_text(
            'export APPIMAGE_EXTRACT_AND_RUN=0\n')
        (upstream / 'default/uwsm/default').write_text(
            'unset APPIMAGE_EXTRACT_AND_RUN\n')
        sentinel = home / 'personal.desktop'
        sentinel.write_text('Exec="/some app.AppImage" %U\n')
        for app in ('Editor Nightly.AppImage', 'Drawing.AppImage'):
            executable = home / app
            executable.write_text(
                '#!/usr/bin/env bash\nset -euo pipefail\n'
                '[[ ${APPIMAGE_EXTRACT_AND_RUN:-} == 1 ]] || exit 127\n'
                '[[ $# == 2 && $1 == "file with spaces" && $2 == "app://open" ]]\n')
            executable.chmod(0o755)
            env = {**os.environ, **image_env, 'HOME': str(home),
                   'OMARCHY_PATH': str(upstream)}
            negative_env = {**env, 'APPIMAGE_EXTRACT_AND_RUN': '0'}
            assert subprocess.run([str(executable)], env=negative_env).returncode == 127
            # Image-level environment covers direct exec and installer subprocesses.
            subprocess.run([str(executable), 'file with spaces', 'app://open'],
                           env=env, check=True)
            for install in ('fresh', 'reinstall', 'update'):
                # Installers replace binaries without changing their desktop entries.
                installed = home / 'installed.AppImage'
                installed.write_bytes(executable.read_bytes() +
                                      f'# {install}\n'.encode())
                installed.chmod(0o755)
                subprocess.run(['bash', '-c', session + '\nexec "$@"',
                                'session', str(installed),
                                'file with spaces', 'app://open'], env=env, check=True)
        assert sentinel.read_text() == 'Exec="/some app.AppImage" %U\n'
print('ok - image and session inheritance, two runtimes, fresh/persisted homes, reinstall/update, arguments')
