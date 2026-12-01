#!/usr/bin/env python3
"""Render and validate BrainiacOps machine configs offline by default."""
import argparse
import getpass
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

import yaml


def secretbox_key(bundle):
    secrets = yaml.safe_load(bundle)['secrets']
    key = secrets.get('secretboxencryptionsecret')
    if not isinstance(key, str) or not key or secrets.get('aescbcencryptionsecret'):
        raise ValueError('expected a Secretbox-only bundle')
    return key


def encryption_resources(key):
    return [{'resources': ['secrets'], 'providers': [
        {'secretbox': {'keys': [{'name': 'key2', 'secret': key}]}}]}]


def restore_identity(path, key):
    # Change only the encryption document. Never put its key in a TOPF patch.
    parts = re.split(r'(?m)^---[ \t]*\n', path.read_text())
    matches = []
    for index, part in enumerate(parts):
        document = yaml.safe_load(part)
        if document and document.get('kind') == 'KubeEtcdEncryptionConfig':
            matches.append((index, document))
    if len(matches) != 1:
        raise ValueError('expected one generated encryption document')
    index, document = matches[0]
    resources = document['config']['resources']
    if resources != encryption_resources(key) or document['config'].keys() != {'resources'}:
        raise ValueError('unexpected generated encryption scope, provider order, ID or key')
    resources[0]['providers'].append({'identity': {}})
    parts[index] = yaml.safe_dump(document, sort_keys=False)
    path.write_text('---\n'.join(parts))


def parity_fields(text):
    documents = list(yaml.safe_load_all(text))
    docs = {(d.get('kind'), d.get('name')): d for d in documents}
    if len(docs) != len(documents):
        raise ValueError('duplicate baseline document')
    cluster = docs[None, None]['cluster']
    if ('KubeEtcdEncryptionConfig', None) in docs:
        encryption = docs['KubeEtcdEncryptionConfig', None]['config']['resources']
    elif cluster.get('secretboxEncryptionSecret') and not cluster.get('aescbcEncryptionSecret'):
        encryption = encryption_resources(cluster['secretboxEncryptionSecret'])
        encryption[0]['providers'].append({'identity': {}})
    else:
        raise ValueError('unsupported baseline encryption layout')

    auth = docs.get(('KubeAuthenticationConfig', None))
    api = docs.get(('KubeAPIServerConfig', None))
    if auth is not None:
        anonymous = auth['configuration']['anonymous']
    elif api is None:
        anonymous = {'enabled': cluster.get('apiServer', {}).get('extraArgs', {}).get('anonymous-auth') == 'true'}
    else:
        raise ValueError('unknown anonymous authentication')
    args = cluster.get('proxy', {}).get('extraArgs', {})
    return {
        'encryption': encryption,
        'workload-isolation': docs.get(('SecurityProfileConfig', None), {}).get('workloadIsolation', False),
        'ephemeral-secure': docs.get(('VolumeConfig', 'EPHEMERAL'), {}).get('mount', {}).get('secure', False),
        'trim-policy': docs.get(('FilesystemTrimConfig', None)),
        'anonymous-api': anonymous,
        'api-probes': api.get('startupProbes', True) if api is not None else False,
        'proxy-metrics-config': (docs.get(('KubeProxyConfig', None)),
                                 {k: args[k] for k in ('config', 'metrics-bind-address', 'metrics-port') if k in args}),
    }


def compare_live(result, nodes, quiet):
    """Read only the approved MachineConfig resource; report no values."""
    def identity(path):
        proc = subprocess.run(['talosctl', 'gen', 'secrets', '--from-controlplane-config', str(path),
                               '--output-file', '-'], check=True, **(quiet | {'stdout': subprocess.PIPE}))
        return yaml.safe_load(proc.stdout)

    equal = True
    for host, address in sorted(nodes.items()):
        stage = 'authenticated MachineConfig read'
        try:
            proc = subprocess.run(['talosctl', '--nodes', address, 'get', 'machineconfig', 'v1alpha1', '-o', 'yaml'],
                                  check=True, timeout=15, **(quiet | {'stdout': subprocess.PIPE}))
            baseline = yaml.safe_load(proc.stdout)['spec']
            candidate = result / f'{host}.yaml'
            stage = 'parity field normalization'
            fields = parity_fields(candidate.read_text())
            live_fields = parity_fields(baseline)
            stage = 'private identity extraction'
            with tempfile.TemporaryDirectory(prefix='brainiac-topf-baseline-') as tmp:
                path = Path(tmp) / 'machine.yaml'
                path.write_text(baseline)
                lhs, rhs = identity(path), identity(candidate)
            if not all(lhs.get(k) and rhs.get(k) for k in ('cluster', 'trustdinfo', 'certs', 'secrets')):
                raise ValueError('incomplete identity')
            checks = {'bundle-identity-ca-keys': 'equal' if lhs == rhs else 'different'}
            checks.update({k: 'equal' if v == live_fields[k] else 'different' for k, v in fields.items()})
            # MachineConfig cannot attest to running args, listeners or scrape behavior.
            checks['proxy-metrics-runtime'] = 'unverified'
            print(f'{host}: ' + ', '.join(f'{k}={v}' for k, v in checks.items()))
            equal &= all(v == 'equal' for v in checks.values())
        except Exception:
            print(f'{host}: blocked ({stage} failed)')
            equal = False
    return equal


def main(compare=False):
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
    key = secretbox_key(subprocess.check_output(['sops', 'decrypt', str(secrets)], stderr=subprocess.DEVNULL))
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
            # Verify the exact encrypted snapshot TOPF will use, not just the source path.
            if secretbox_key(subprocess.check_output(['sops', 'decrypt', str(work / secrets.name)],
                                                     stderr=subprocess.DEVNULL)) != key:
                raise ValueError('bundle changed during preflight')
            (work / 'topf.yaml').write_text(topf_config.rstrip() + '\ndata: ' + json.dumps(data) + '\n')
            quiet = dict.fromkeys(('stdin', 'stdout', 'stderr'), subprocess.DEVNULL)
            subprocess.run(['topf', '--topfconfig', 'topf.yaml', '--nodes-filter=', '--redact=true', '--confirm=true', '--submit-to-factory=false', 'render', '--online=false', '--output', str(result)], cwd=work, check=True, **quiet)
            if {p.name for p in result.iterdir()} != {f'{host}.yaml' for host in hosts}:
                raise ValueError('expected exactly three node configs')
            for host in sorted(hosts):
                path = result / f'{host}.yaml'
                path.chmod(0o600)
                restore_identity(path, key)
                subprocess.run(['talosctl', 'validate', '--strict', '--mode', 'metal', '--config', str(path)], check=True, **quiet)
        if compare:
            nodes = {node['host']: node['ip'] for node in yaml.safe_load(topf_config)['nodes']}
            try:
                print('Three configs passed strict validation; checking the approved live baseline.')
                return 0 if compare_live(result, nodes, quiet) else 1
            finally:
                shutil.rmtree(result)
    except BaseException:
        shutil.rmtree(result, ignore_errors=True)
        raise
    print(f'Three configs passed strict validation: {result} (private; delete after review)')
    return 0


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compare-live', action='store_true', help='Run the authorized read-only MachineConfig gate')
    try:
        sys.exit(main(parser.parse_args().compare_live))
    except subprocess.CalledProcessError as exc:
        sys.exit(f'Offline render stopped: {exc.cmd[0]} exited {exc.returncode}; sensitive output suppressed.')
    except Exception:
        sys.exit('Offline render stopped: input, filesystem or parity check failed; sensitive output suppressed.')
