"""Strict YAML and PowerShell parse-only checks before private checkout."""
import copy
from pathlib import Path
import re
import sys
import unittest
import base64
import subprocess

import yaml
import admit


class Strict(yaml.BaseLoader):
    pass


def mapping(loader, node):
    out = {}
    for key, value in loader.construct_pairs(node, deep=True):
        if key in out:
            raise ValueError('duplicate YAML key: ' + key)
        out[key] = value
    return out


Strict.add_constructor('tag:yaml.org,2002:map', mapping)


def need(ok, code):
    if not ok:
        raise ValueError(code)


def validate(raw):
    base = admit.BASE
    data = yaml.load(raw, Loader=Strict)
    scope = 'agent0615-native-owner-qualification'
    need(admit.live_pin_valid(admit.PIN), 'APPOINTED_RECIPIENT')
    need(data['permissions'] == {'contents': 'read', 'actions': 'read'}, 'PERMISSIONS')
    need(data['on'] == {'push': {'branches': ['ci/once/' + scope + '/**'],
                                'paths': ['.github/ci-requests/' + scope + '.json']}}, 'TRIGGER')
    need(data['concurrency'] == {'group': 'agent0615-native-setup',
                                 'cancel-in-progress': 'false'}, 'CONCURRENCY')
    need(set(data['jobs']) == {'installed'}, 'JOB_SCOPE')
    job = data['jobs']['installed']
    guard = ("github.repository == 'Faust-S/Center' && "
             "github.event.repository.full_name == 'Faust-S/Center' && "
             "toJSON(github.event.repository.private) == 'false' && "
             "github.event.created == false && github.event.deleted == false && github.event.forced == false")
    need(job['if'] == guard and job['runs-on'] == 'windows-2022', 'PUBLIC_CENTER_GUARD')
    steps = job['steps']
    need(len(steps) == 20, 'STEP_COUNT')
    ids = [s['id'] for s in steps if 'id' in s]
    need(len(ids) == len(set(ids)) and set(ids) == {'admit', 'recipient', 'private_t3', 'build', 'seal',
                                                    'cleanup', 'admit_cipher'}, 'STEP_IDENTITIES')
    by = {s['id']: s for s in steps if 'id' in s}
    pos = {key: steps.index(step) for key, step in by.items()}
    checkouts = [s for s in steps if s.get('uses') == 'actions/checkout@v4']
    expected = {'private-agent': ('Faust-S/iwxa-personal-agent', 'agent'),
                'setup-owner': ('Faust-S/Center', 'setup'),
                'knowledge-owner': ('Faust-S/knowledge', 'knowledge'),
                'atlas-owner': ('Faust-S/Atlas', 'atlas'),
                'native-owner': ('Faust-S/T3', 'native')}
    need(len(checkouts) == 6 and checkouts[0]['with']['path'] == 'delivery-owner', 'CHECKOUT_COUNT')
    need(checkouts[0]['with']['ref'] == '${{ github.sha }}', 'REQUEST_CHECKOUT')
    need(all(s['with']['persist-credentials'] == 'false' for s in checkouts), 'CREDENTIAL_PERSISTENCE')
    need({s['with']['path'] for s in checkouts[1:]} == set(expected), 'OWNER_SET')
    for s in checkouts[1:]:
        path = s['with']['path']
        repo, key = expected[path]
        need(s['with']['repository'] == repo and s['with']['ref'] == base[key], 'OWNER_PIN')
        need(pos['admit'] < pos['recipient'] < steps.index(s) < pos['build'], 'ADMISSION_ORDER')
        token = s['with'].get('token')
        need(token == ('${{ secrets.IWXA_PRIVATE_SOURCE_READ_TOKEN }}' if path in ('private-agent', 'native-owner')
                       else None), 'READ_TOKEN_SCOPE')
        need(base[key] in by['build']['run'] and base[key + 'Tree'] in by['build']['run'], 'TREE_PIN')
    need(by['admit']['run'] == 'python .ci/' + scope + '/admit.py', 'ADMISSION_SCRIPT')
    need('python .ci/agent0614-native-installed/upgrade_witness.py --self-test' in steps[3]['run'], 'ORIGINAL_HELPER')
    public = steps[3]
    need(public.get('shell') == 'pwsh' and public.get('working-directory') == 'delivery-owner'
         and 'python -m pip install --disable-pip-version-check PyYAML==6.0.3' in public['run']
         and 'python .ci/' + scope + '/preflight.py --self-test' in public['run']
         and 'python .ci/' + scope + '/preflight.py --powershell' in public['run']
         and public['run'].count('if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }') == 5
         and steps.index(public) < pos['admit'], 'POWERSHELL_PREFLIGHT_GATE')
    recipient = by['recipient']['run']
    need(all(x in recipient for x in ('ImportSubjectPublicKeyInfo', '$rsa.KeySize -ne 3072',
                                       '$read -ne $public.Length', 'IWXA_NATIVE_RECIPIENT_SHA256')), 'RECIPIENT_CHECK')
    need('tools/build_setup_core_windows_candidate.ps1' in by['build']['run'], 'ORIGINAL_BUILDER')
    seal = by['seal']['run']
    need(by['seal']['if'] == "always() && steps.admit.outcome == 'success' && steps.recipient.outcome == 'success'", 'SEAL_GUARD')
    expected_run = str(base['sourceRun'])
    need(re.findall(r'^\s*source_regression_run=(\d+)\s*$', seal, re.M) == [expected_run], 'RECEIPT_REGRESSION')
    need('49323942893' not in raw, 'RETIRED_REGRESSION')
    need(all(x in seal for x in ("$result.source_tree -ceq '" + base['agentTree'] + "'",
                                 "$result.version -ceq '" + base['version'] + "'",
                                 "source_tree='" + base['agentTree'] + "'", "version='" + base['version'] + "'",
                                 "IWXA Personal Agent " + base['version'] + ';source=' + base['agent'] + ';setup_sha256=',
                                 'OaepSHA256', 'AesGcm', '$size+412')), 'SEALED_IDENTITY')
    cipher = by['admit_cipher']['run']
    need(all(x in cipher for x in ("$m.source_commit -cne '" + base['agent'] + "'",
                                   "$m.source_tree -cne '" + base['agentTree'] + "'",
                                   "$m.version -cne '" + base['version'] + "'",
                                   '$m.source_regression_run -ne ' + expected_run,
                                   '$m.native_run -ne [long]$env:GITHUB_RUN_ID', '$m.productAccepted -ne $false',
                                   '$m.independentAccepted -ne $false', '$m.protected_write_activation -ne $false',
                                   'OWNER_DELIVERY_UPLOAD_SCOPE', 'Get-FileHash')), 'CIPHERTEXT_IDENTITY')
    need(pos['build'] < pos['seal'] < pos['cleanup'] < pos['admit_cipher'], 'CLEANUP_ORDER')
    need(by['cleanup']['if'] == 'always()' and 'PRIVATE_CLEANUP_FAILED' in by['cleanup']['run'], 'CLEANUP_GUARD')
    need(by['admit_cipher']['if'] == "always() && steps.seal.outputs.sealed == 'true' && steps.cleanup.outcome == 'success'", 'CIPHER_GUARD')
    uploads = [s for s in steps if s.get('uses', '').startswith('actions/upload-artifact@')]
    need(len(uploads) == 1 and pos['admit_cipher'] < steps.index(uploads[0]), 'UPLOAD_ORDER')
    upload = uploads[0]
    need(upload['if'] == by['admit_cipher']['if'] + " && steps.admit_cipher.outcome == 'success'", 'UPLOAD_GUARD')
    need(upload['with']['path'].splitlines() == [
        '${{ runner.temp }}/iwxa0615-owner-delivery/iwxa0615-delivery.sealed',
        '${{ runner.temp }}/iwxa0615-owner-delivery/delivery-receipt.json'], 'UPLOAD_FILES')
    need(steps[-1]['if'] == 'always()' and steps[-1]['name'] == 'Remove temporary sealed files', 'FINAL_CLEANUP')
    return len(steps)


# Only these known Actions substitutions occur in PowerShell run blocks.
# Parse both success and failure expansions; unknown expressions fail closed.
EXPRESSIONS = {
    "steps.build.outcome", "steps.private_t3.outcome",
}


def powershell_blocks(raw, outcome):
    need(outcome in ('success', 'failure'), 'OUTCOME')
    data = yaml.load(raw, Loader=Strict)
    scripts = []
    for step in data['jobs']['installed']['steps']:
        if step.get('shell') != 'pwsh':
            continue
        need(type(step.get('run')) is str, 'POWERSHELL_RUN')
        script = step['run']
        def substitute(match):
            need(match.group(1).strip() in EXPRESSIONS, 'UNKNOWN_ACTION_EXPRESSION')
            return outcome
        script = re.sub(r'\$\{\{\s*(.*?)\s*\}\}', substitute, script)
        need('\u0024{{' not in script, 'UNRESOLVED_ACTION_EXPRESSION')
        scripts.append((step.get('name', step.get('id', 'unnamed')), script))
    need(len(scripts) == 8, 'POWERSHELL_BLOCK_COUNT')
    return scripts


def parse_powershell(raw):
    # ParseInput does not invoke any statement in the checked script.
    # Pass each script as UTF-8 stdin, never interpolate it into executable code.
    parser = (
        "$ErrorActionPreference='Stop';"
        "$s=[Console]::In.ReadToEnd();$tokens=$null;$errors=$null;"
        "[System.Management.Automation.Language.Parser]::ParseInput("
        "$s,[ref]$tokens,[ref]$errors)|Out-Null;"
        "if(@($errors).Count -ne 0){exit 1};exit 0"
    )
    encoded = base64.b64encode(parser.encode('utf-16-le')).decode('ascii')
    count = 0
    for outcome in ('success', 'failure'):
        for name, script in powershell_blocks(raw, outcome):
            result = subprocess.run(
                ['pwsh', '-NoLogo', '-NoProfile', '-NonInteractive',
                 '-EncodedCommand', encoded],
                input=script.encode('utf-8'), capture_output=True, timeout=60)
            need(result.returncode == 0, 'POWERSHELL_PARSE:' + name + ':' + outcome)
            count += 1
    print('PUBLIC_POWERSHELL_PARSE=PASS:' + str(count))


RAW = (Path(__file__).resolve().parents[2] / admit.WORKFLOW).read_text(encoding='utf-8')


class Tests(unittest.TestCase):
    def reject(self, old, new, code):
        self.assertIn(old, RAW)
        with self.assertRaisesRegex(ValueError, code):
            validate(RAW.replace(old, new, 1))

    def test_exact_draft(self):
        self.assertEqual(validate(RAW), 20)

    def test_powershell_blocks(self):
        for value in ('success', 'failure'):
            scripts = powershell_blocks(RAW, value)
            self.assertEqual(len(scripts), 8)
            self.assertTrue(all('\u0024{{' not in text for _, text in scripts))
        self.assertNotEqual(powershell_blocks(RAW, 'success'), powershell_blocks(RAW, 'failure'))

    def test_missing_powershell_preflight(self):
        self.reject('python .ci/agent0615-native-owner-qualification/preflight.py --powershell',
                    'python .ci/agent0615-native-owner-qualification/preflight.py', 'POWERSHELL_PREFLIGHT_GATE')

    def test_unknown_action_expression(self):
        original = '\u0024{{ steps.build.outcome }}'
        self.assertIn(original, RAW)
        with self.assertRaisesRegex(ValueError, 'UNKNOWN_ACTION_EXPRESSION'):
            powershell_blocks(RAW.replace(original, '\u0024{{ secrets.UNKNOWN }}', 1), 'success')

    def test_duplicate_yaml_key(self):
        self.reject('  contents: read\n', '  contents: read\n  contents: write\n', 'duplicate YAML key')

    def test_old_regression_receipt(self):
        self.reject('source_regression_run=49573258978', 'source_regression_run=49323942893', 'RECEIPT_REGRESSION')

    def test_missing_regression_readback(self):
        self.reject(' -or $m.source_regression_run -ne 49573258978', '', 'CIPHERTEXT_IDENTITY')

    def test_missing_tree_readback(self):
        self.reject(" -or $m.source_tree -cne '" + admit.BASE['agentTree'] + "'", '', 'CIPHERTEXT_IDENTITY')

    def test_missing_seal_tree_check(self):
        self.reject(" -and $result.source_tree -ceq '" + admit.BASE['agentTree'] + "'", '', 'SEALED_IDENTITY')

    def test_wrong_product_checkout(self):
        self.reject("ref: '" + admit.BASE['agent'] + "'", "ref: '" + admit.BASE['sourceCheckout'] + "'", 'OWNER_PIN')

    def test_private_repository_guard(self):
        self.reject("toJSON(github.event.repository.private) == 'false'", 'true', 'PUBLIC_CENTER_GUARD')

    def test_persistent_credentials(self):
        self.reject('persist-credentials: false', 'persist-credentials: true', 'CREDENTIAL_PERSISTENCE')

    def test_plaintext_upload(self):
        self.reject('${{ runner.temp }}/iwxa0615-owner-delivery/iwxa0615-delivery.sealed',
                    '${{ runner.temp }}/iwxa0615-setup/native/IWXA-Private-SetupCore-Candidate.exe', 'UPLOAD_FILES')

    def test_upload_without_admission(self):
        self.reject(" && steps.admit_cipher.outcome == 'success'", '', 'UPLOAD_GUARD')

    def test_encryption_before_recipient(self):
        self.reject(" && steps.recipient.outcome == 'success'", '', 'SEAL_GUARD')

    def test_missing_independent_acceptance_guard(self):
        self.reject(' -or $m.independentAccepted -ne $false', '', 'CIPHERTEXT_IDENTITY')

    def test_missing_native_run_guard(self):
        self.reject(' -or $m.native_run -ne [long]$env:GITHUB_RUN_ID', '', 'CIPHERTEXT_IDENTITY')


if __name__ == '__main__':
    if sys.argv[1:] == ['--self-test']:
        unittest.main(argv=[sys.argv[0]])
    elif sys.argv[1:] == ['--powershell']:
        print('STRICT_YAML_STATIC_PREFLIGHT=PASS:' + str(validate(RAW)))
        parse_powershell(RAW)
    else:
        need(not sys.argv[1:], 'UNEXPECTED_ARGS')
        print('STRICT_YAML_STATIC_PREFLIGHT=PASS:' + str(validate(RAW)))
