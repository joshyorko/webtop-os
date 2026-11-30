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
caller_env = dict(os.environ)
caller_env.pop('APPIMAGE_EXTRACT_AND_RUN', None)
startup = (repo / 'root/defaults/startwm_wayland.sh').read_text()
# Run the real environment initialization, stopping before desktop side effects.
session = startup.split('export OMARCHY_PATH=', 1)[1]
session = 'export OMARCHY_PATH=' + session.split('# Strip Selkies', 1)[0]

with tempfile.TemporaryDirectory(prefix='codex-appimage-') as directory:
    scratch = Path(directory)
    for profile in ('fresh', 'persisted'):
        home = scratch / f'{profile} profile'
        upstream = home / 'omarchy'
        (upstream / 'default/bash').mkdir(parents=True)
        (upstream / 'default/uwsm').mkdir(parents=True)
        # Verify upstream setup cannot accidentally turn extraction mode off.
        (upstream / 'default/bash/env-bootstrap').write_text(
            'export APPIMAGE_EXTRACT_AND_RUN=0\n')
        (upstream / 'default/uwsm/default').write_text(
            'unset APPIMAGE_EXTRACT_AND_RUN\n')
        installed = home / 'installed.AppImage'
        launcher = home / 'personal.desktop'
        desktop_entry = (
            '[Desktop Entry]\nType=Application\nName=AppImage Fixture\n'
            f'Exec="{installed}" %U\n')
        launcher.write_text(desktop_entry)
        arguments = [str(home / 'file with spaces'), 'app://open']
        env = {**caller_env, **image_env, 'HOME': str(home),
               'OMARCHY_PATH': str(upstream)}
        negative_env = dict(env)
        negative_env.pop('APPIMAGE_EXTRACT_AND_RUN', None)
        for app in ('Editor Nightly.AppImage', 'Drawing.AppImage'):
            executable = home / app
            executable.write_text(
                '#!/usr/bin/env bash\nset -euo pipefail\n'
                '[[ ${APPIMAGE_EXTRACT_AND_RUN+x} ]] || exit 127\n'
                f'[[ $# == 2 && $1 == {shlex.quote(arguments[0])} '
                '&& $2 == "app://open" ]]\n')
            executable.chmod(0o755)
            command = [str(executable), *arguments]
            assert subprocess.run(command, env=negative_env).returncode == 127
            # Image-level environment covers direct exec and installer subprocesses.
            subprocess.run(command, env=env, check=True)
            subprocess.run(command, env={**env, 'APPIMAGE_EXTRACT_AND_RUN': '0'},
                           check=True)
            for install in ('fresh', 'reinstall', 'update'):
                version = f'{app}: {install}'
                installed.write_text(executable.read_text() +
                                     f'printf "%s\\n" {shlex.quote(version)}\n')
                installed.chmod(0o755)
                # The launched fixture inherits stdout. It reports its version only
                # after it sees extraction mode and both arguments from GIO.
                result = subprocess.run(
                    ['bash', '-c', session + '\nexec "$@"', 'session',
                     'gio', 'launch', str(launcher), *arguments],
                    env=env, check=True, capture_output=True, text=True, timeout=10)
                assert result.stdout == f'{version}\n', (version, result.stdout, result.stderr)
        assert launcher.read_text() == desktop_entry
print('ok - image environment and GIO launcher through reinstall/update in fresh/persisted homes')
