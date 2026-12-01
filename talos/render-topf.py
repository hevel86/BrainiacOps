#!/usr/bin/env python3
"""Render and validate BrainiacOps machine configs without contacting nodes."""
import getpass
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile


def main():
    src = Path(__file__).resolve().parent
    os.umask(0o077)
    topf_config = (src / 'topf.yaml').read_text()
    if not re.search(r'^secretsPath: talsecret\.sops\.yaml$', topf_config, re.M):
        raise ValueError('expected existing Talos secret bundle')
    version, = re.findall(r'^kubernetesVersion: (v\d+\.\d+\.\d+)$', topf_config, re.M)
    hosts = set(re.findall(r'^- host: ([a-z0-9-]+)$', topf_config, re.M))
    if hosts != {'brainiac-00', 'brainiac-01', 'brainiac-02'}:
        raise ValueError('review expected hosts before rendering')
    secrets = src / 'talsecret.sops.yaml'
    subprocess.run(['sops', 'decrypt', str(secrets)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    registry = json.loads(subprocess.check_output(['sops', 'decrypt', '--output-type', 'json', str(src / 'talenv.sops.yaml')], stderr=subprocess.DEVNULL))
    data = {k: registry[k] for k in ('DOCKER_USERNAME', 'DOCKER_PASSWORD')}
    if not all(isinstance(v, str) and v for v in data.values()):
        raise ValueError('missing Docker credentials')
    if not sys.stdin.isatty():
        raise ValueError('run from a trusted interactive terminal')
    nut = getpass.getpass('NUT upsmon password (not echoed): ')
    if not re.fullmatch(r'[^\s#"\\]+', nut):
        raise ValueError('unsupported NUT credential format')
    data.update(NUT_PASSWORD=nut, KUBELET_IMAGE=f'ghcr.io/siderolabs/kubelet:{version}')
    # Use only a protected directory outside the checkout; only validated output is retained.
    tmp_root = Path(tempfile.gettempdir()).resolve()
    if tmp_root.is_relative_to(src.parent):
        raise ValueError('TMPDIR must be outside the repository')
    result = Path(tempfile.mkdtemp(prefix='brainiac-topf-render-'))
    try:
        with tempfile.TemporaryDirectory(prefix='brainiac-topf-input-') as tmp:
            work = Path(tmp)
            for name in ('control-plane', 'node'):
                shutil.copytree(src / name, work / name)
            for name in ('schematic.yaml', secrets.name):
                shutil.copyfile(src / name, work / name)
            (work / 'topf.yaml').write_text(topf_config.rstrip() + '\ndata: ' + json.dumps(data) + '\n')
            quiet = dict.fromkeys(('stdin', 'stdout', 'stderr'), subprocess.DEVNULL)
            subprocess.run(['topf', '--topfconfig', 'topf.yaml', '--nodes-filter=', '--redact=true', '--confirm=true', '--submit-to-factory=false', 'render', '--online=false', '--output', str(result)], cwd=work, check=True, **quiet)
            if {p.name for p in result.iterdir()} != {f'{host}.yaml' for host in hosts}:
                raise ValueError('expected exactly three node configs')
            for host in sorted(hosts):
                path = result / f'{host}.yaml'
                path.chmod(0o600)
                subprocess.run(['talosctl', 'validate', '--strict', '--mode', 'metal', '--config', str(path)], check=True, **quiet)
    except BaseException:
        shutil.rmtree(result)
        raise
    print(f'Three configs passed strict validation: {result} (private; delete after review)')


if __name__ == '__main__':
    try:
        main()
    except subprocess.CalledProcessError as exc:
        sys.exit(f'Offline render stopped: {exc.cmd[0]} exited {exc.returncode}; sensitive output suppressed.')
    except (ValueError, KeyError) as exc:
        sys.exit(f'Offline render stopped: {exc.args[0] if type(exc) is ValueError else "missing required data"}')
