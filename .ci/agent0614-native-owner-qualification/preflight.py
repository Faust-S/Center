"""Public static checks only: no source checkout, execution, key or delivery."""
import ast
import json
import os
from pathlib import Path
import re
import yaml

class Strict(yaml.BaseLoader):
    pass

def mapping(loader, node):
    pairs = loader.construct_pairs(node, deep=True)
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError("DUPLICATE_YAML_KEY:" + key)
        out[key] = value
    return out

Strict.add_constructor("tag:yaml.org,2002:map", mapping)
for bad in ("x: 1\\nx: 2", "a: {b: 1, b: 2}"):
    try:
        yaml.load(bad.replace("\\n", "\n"), Loader=Strict)
    except ValueError:
        pass
    else:
        raise AssertionError("DUPLICATE_FIXTURE_NOT_REJECTED")
root = Path(".")
workflow = root / ".github/workflows/agent0614-native-owner-qualification.yml"
data = yaml.load(workflow.read_text(encoding="utf-8"), Loader=Strict)
assert data["permissions"] == {"contents": "read", "actions": "read"}
assert data["on"]["push"]["branches"] == ["ci/once/agent0614-native-owner-qualification/**"]
assert data["on"]["push"]["paths"] == [".github/ci-requests/agent0614-native-owner-qualification.json"]
# Both workflows must reject private or foreign repositories before runner allocation.
public_center_guard = "github.repository == 'Faust-S/Center' && github.event.repository.full_name == 'Faust-S/Center' && toJSON(github.event.repository.private) == 'false'"
assert data["jobs"]["installed"]["if"] == public_center_guard + " && " + "github.event.created == false && github.event.deleted == false && github.event.forced == false"
preflight_workflow = root / ".github/workflows/agent0614-native-public-preflight.yml"
preflight_data = yaml.load(preflight_workflow.read_text(encoding="utf-8"), Loader=Strict)
assert preflight_data["permissions"] == {"contents": "read"}
assert preflight_data["jobs"]["public-preflight"]["if"] == public_center_guard
assert preflight_data["on"]["push"]["branches"] == ["prep/agent0614-native-owner-preflight-20261214"]
print("PUBLIC_CENTER_ONLY_JOB_GUARDS=PASS")
steps = data["jobs"]["installed"]["steps"]
assert len(steps) == 20
assert [step.get("name", step.get("uses")) for step in steps].count("Remove temporary sealed files") == 1
assert [step.get("name") for step in steps].count("Remove private source and plaintext build outputs") == 1
assert [step.get("name") for step in steps].count("Admit ciphertext only") == 1
ids = [step["id"] for step in steps if "id" in step]
assert len(ids) == len(set(ids))
by_id = {step["id"]: step for step in steps if "id" in step}
private = [step for step in steps if step.get("with", {}).get("repository") in ("Faust-S/iwxa-personal-agent", "Faust-S/T3")]
assert len(private) == 2
assert all(steps.index(by_id["admit"]) < steps.index(by_id["recipient"]) < steps.index(step) for step in private)
assert "steps.recipient.outcome == 'success'" in by_id["seal"]["if"]
seal = by_id["seal"]["run"]
assert seal.count("$nativeEngineering='PASS'") == 1
assert "OWNER_DELIVERY_INSTALLED_WITNESS_READBACK" in seal
assert "steps.private_t3.outcome" in steps[-1]["run"]
assert "PRIVATE_T3_CHECKOUT=true" not in steps[-1]["run"]
assert steps.index(by_id["cleanup"]) < steps.index(by_id["admit_cipher"])
uploads = [step for step in steps if step.get("uses", "").startswith("actions/upload-artifact@")]
assert len(uploads) == 1
assert "steps.cleanup.outcome == 'success'" in uploads[0]["if"]
assert "steps.admit_cipher.outcome == 'success'" in uploads[0]["if"]
assert uploads[0]["with"]["path"].splitlines() == [
    "${{ runner.temp }}/iwxa0614-owner-delivery/iwxa0614-delivery.sealed",
    "${{ runner.temp }}/iwxa0614-owner-delivery/delivery-receipt.json"]
for file, name, value in [
    (".ci/agent0614-native-owner-qualification/admit.py", "PIN", None),
    (".ci/agent0614-native-installed/upgrade_witness.py", "ARMED", False)]:
    module = ast.parse((root/file).read_text(encoding="utf-8"))
    values = [ast.literal_eval(node.value) for node in module.body if isinstance(node, ast.Assign)
              and any(isinstance(target, ast.Name) and target.id == name for target in node.targets)]
    assert values == [value]
assert not (root / ".github/ci-requests/agent0614-native-owner-qualification.json").exists()
blocks = []
for step in steps:
    if step.get("shell") == "pwsh" and "run" in step:
        script = re.sub(r"\$\{\{.*?\}\}", "STATIC_EXPRESSION", step["run"])
        blocks.append({"name": step.get("name", "unnamed"), "run": script})
assert blocks
(Path(os.environ["RUNNER_TEMP"]) / "agent0614-public-blocks.json").write_text(json.dumps(blocks), encoding="utf-8")
print("STRICT_YAML_PARSE=PASS")
print("WORKFLOW_STEP_COUNT=" + str(len(steps)))
print("FAIL_CLOSED_STATIC_CHECKS=PASS")
print("PINS_UNARMED=PASS")
