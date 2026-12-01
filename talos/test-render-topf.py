#!/usr/bin/env python3
"""Offline integration tests; generate and use only synthetic age/SOPS inputs."""
import contextlib
import importlib.util
import io
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import yaml

SRC = Path(__file__).resolve().parent
SOURCE = Path(os.environ.get('TOPF_TEST_SOURCE', SRC)).resolve()
HOSTS = {f'brainiac-0{i}' for i in range(3)}


def command(*args, env=None):
    result = subprocess.run(args, stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, env=env)
    if result.returncode:
        raise RuntimeError(f'{args[0]} exited {result.returncode}; output suppressed')
    return result.stdout


class Offline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.umask(0o077)
        tmp = Path(cls.enterClassContext(tempfile.TemporaryDirectory()))
        cls.tmp = tmp
        src = tmp / 'repo' / 'talos'
        src.mkdir(parents=True)
        for name in ('topf.yaml', 'schematic.yaml', 'render-topf.py'):
            shutil.copyfile(SOURCE / name, src / name)
        for name in ('control-plane', 'node'):
            shutil.copytree(SOURCE / name, src / name)
        age = tmp / 'age'
        command('age-keygen', '-o', str(age))
        recipient = command('age-keygen', '-y', str(age)).decode().strip()
        cls.env = dict(os.environ)
        for name in list(cls.env):
            if name.startswith(('SOPS_', 'AGE_')):
                del cls.env[name]
        cls.env.update(SOPS_AGE_KEY_FILE=str(age), XDG_CONFIG_HOME=str(tmp / 'xdg'))
        bundle = tmp / 'bundle.yaml'
        command('talosctl', 'gen', 'secrets', '-o', str(bundle))
        cls.key = yaml.safe_load(bundle.read_text())['secrets']['secretboxencryptionsecret']
        registry = tmp / 'registry.yaml'
        registry.write_text('DOCKER_USERNAME: fakeuser\nDOCKER_PASSWORD: fakepassword\n')
        cls.bundle = src / 'talsecret.sops.yaml'
        config = tmp / 'sops.yaml'
        config.write_text('creation_rules:\n- age: ' + recipient + '\n')
        for plain, encrypted in ((bundle, cls.bundle), (registry, src / 'talenv.sops.yaml')):
            encrypted.write_bytes(command('sops', '--config', str(config), 'encrypt',
                                          str(plain), env=cls.env))
        spec = importlib.util.spec_from_file_location('renderer', src / 'render-topf.py')
        cls.renderer = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.renderer)

    @classmethod
    def render(cls, env, *, expect_prompt=True):
        output = io.StringIO()
        with (patch.dict(os.environ, env, clear=True), patch.object(tempfile, 'tempdir', str(cls.tmp)),
              patch.object(sys.stdin, 'isatty', return_value=True),
              patch('getpass.getpass', return_value='synthetic-password') as prompt,
              contextlib.redirect_stdout(output)):
            try:
                cls.renderer.main()
            finally:
                if not expect_prompt:
                    prompt.assert_not_called()
        return Path(output.getvalue().split('validation: ', 1)[1].split(' (private;', 1)[0])

    @classmethod
    def docs(cls):
        if not hasattr(cls, '_docs'):
            result = cls.render(cls.env)
            cls.result = result
            if {p.name for p in result.iterdir()} != {f'{h}.yaml' for h in HOSTS}:
                raise RuntimeError('wrong output set')
            try:
                cls._docs = {h: list(yaml.safe_load_all((result / f'{h}.yaml').read_text())) for h in HOSTS}
            except yaml.YAMLError:
                raise RuntimeError('could not parse synthetic render') from None
        return cls._docs

    def check_nodes(self, predicate):
        for host, documents in sorted(self.docs().items()):
            with self.subTest(host=host):
                index = {(d.get('kind'), d.get('name')): d for d in documents}
                self.assertTrue(predicate(index), 'render does not match parity invariant')

    def test_encryption(self):
        self.check_nodes(lambda d: d['KubeEtcdEncryptionConfig', None]['config']['resources'] == [{
            'resources': ['secrets'], 'providers': [
                {'secretbox': {'keys': [{'name': 'key2', 'secret': self.key}]}}, {'identity': {}}]}])

    def test_workload_isolation(self):
        self.check_nodes(lambda d: not d.get(('SecurityProfileConfig', None), {}).get('workloadIsolation'))

    def test_ephemeral_mount(self):
        self.check_nodes(lambda d: not d.get(('VolumeConfig', 'EPHEMERAL'), {}).get('mount', {}).get('secure'))

    def test_trim(self):
        self.check_nodes(lambda d: ('FilesystemTrimConfig', None) not in d)

    def test_anonymous_api(self):
        self.check_nodes(lambda d: d.get(('KubeAuthenticationConfig', None), {}).get('configuration', {}).get(
            'anonymous', {}) == {'enabled': False} and
            d['KubeAPIServerConfig', None].get('startupProbes') is False)

    def test_proxy(self):
        self.check_nodes(lambda d: ('KubeProxyConfig', None) not in d and
                         d[None, None]['cluster']['proxy']['extraArgs'] == {'metrics-bind-address': '0.0.0.0'})

    def check_bundle_failure(self, env):
        before = set(self.tmp.iterdir())
        with self.assertRaises(subprocess.CalledProcessError) as err:
            self.render(env, expect_prompt=False)
        self.assertTrue(err.exception.cmd[0] == 'sops')
        self.assertTrue(set(self.tmp.iterdir()) == before)

    def test_missing_bundle(self):
        saved = self.bundle.with_suffix('.saved')
        self.bundle.rename(saved)
        try:
            self.check_bundle_failure(self.env)
        finally:
            saved.rename(self.bundle)

    def test_no_decryption_key(self):
        self.check_bundle_failure(dict(self.env, SOPS_AGE_KEY_FILE=str(self.tmp / 'missing-key')))

    @unittest.skipIf(SOURCE != SRC, 'comparison gate introduced in the candidate')
    def test_legacy_encryption_normalization(self):
        self.docs()
        raw = (self.result / 'brainiac-00.yaml').read_text()
        legacy = yaml.safe_dump({'cluster': {'secretboxEncryptionSecret': self.key}})
        candidate = self.renderer.parity_fields(raw)
        baseline = self.renderer.parity_fields(legacy)
        self.assertTrue(candidate['encryption'] == baseline['encryption'])
        self.assertTrue(candidate['anonymous-api'] == baseline['anonymous-api'])

    @unittest.skipIf(SOURCE != SRC, 'encryption normalization introduced in the candidate')
    def test_unexpected_encryption_does_not_write(self):
        self.docs()
        path = self.tmp / 'unexpected.yaml'
        candidate = (self.result / 'brainiac-00.yaml').read_text()
        self.addCleanup(path.unlink, missing_ok=True)
        # A provider already present is an upstream shape change, not a license to rewrite it.
        path.write_text(candidate)
        with self.assertRaises(ValueError):
            self.renderer.restore_identity(path, self.key)
        self.assertTrue(path.read_text() == candidate)

    @unittest.skipIf(SOURCE != SRC, 'comparison gate introduced in the candidate')
    def test_private_comparison(self):
        self.docs()
        address = '192.0.2.1'
        host = 'brainiac-00'
        raw = (self.result / f'{host}.yaml').read_text()
        before = set(self.tmp.iterdir())
        run = subprocess.run

        def compare(baseline):
            def fake_get(args, **kwargs):
                if 'get' in args:
                    self.assertTrue(args == ['talosctl', '--nodes', address, 'get', 'machineconfig', 'v1alpha1', '-o', 'yaml'])
                    return subprocess.CompletedProcess(args, 0, yaml.safe_dump({'spec': baseline}).encode())
                return run(args, **kwargs)

            output = io.StringIO()
            with (patch.object(subprocess, 'run', side_effect=fake_get),
                  patch.object(tempfile, 'tempdir', str(self.tmp)), contextlib.redirect_stdout(output)):
                equal = self.renderer.compare_live(self.result, {host: address}, dict.fromkeys(
                    ('stdin', 'stdout', 'stderr'), subprocess.DEVNULL))
            self.assertTrue(set(self.tmp.iterdir()) == before)
            self.assertTrue(self.key not in output.getvalue())
            return equal, output.getvalue()

        equal, report = compare(raw)
        self.assertFalse(equal, report)
        self.assertTrue('bundle-identity-ca-keys=equal' in report)
        self.assertTrue('proxy-metrics-config=equal' in report)
        self.assertTrue('proxy-metrics-runtime=unverified' in report)
        for change in ('metrics-port: "0"', 'config: /synthetic/proxy.yaml'):
            with self.subTest(change=change):
                equal, report = compare(raw.replace('metrics-bind-address: 0.0.0.0', change))
                self.assertFalse(equal)
                self.assertTrue('proxy-metrics-config=different' in report)
                self.assertTrue('proxy-metrics-runtime=unverified' in report)


if __name__ == '__main__':
    unittest.main(verbosity=2)
