"""Step 4, describe: writes the parts list, an SBOM in CycloneDX format.

Takes in:       the finished zip, and the build record.
Leaves behind:  a .cdx.json that names every part, tied to this zip by its hash.
Run again:      it reads the same zip and writes the same list.

The list is made from the zip, and then compared with what the build says it put in. A part
that is on one side only stops the release: one of them is wrong, and nobody knows which.
"""
import email.parser
import json
import re
import uuid
import zipfile
from pathlib import Path

from pipeline.common import Stop, sha256, to_json


def parts_in(program: Path) -> tuple[list[dict], set[str]]:
    """The parts that the zip declares, and the files that belong to none of them."""
    parts = []
    with zipfile.ZipFile(program) as z:
        names = z.namelist()
        strays = {n for n in names if not n.startswith(("larkspur/", "__main__.py"))}
        for name in names:
            if name.endswith(".dist-info/METADATA"):
                facts = email.parser.BytesParser().parsebytes(z.read(name))
                parts.append({"name": re.sub(r"[-_.]+", "-", facts["Name"]).lower(),
                              "version": facts["Version"],
                              "license": facts["License-Expression"]})
                record = z.read(name.replace("METADATA", "RECORD")).decode()
                strays -= {line.split(",")[0] for line in record.splitlines()}
    return parts, strays


def perform(run) -> str:
    parts, strays = parts_in(run.program)
    if strays:
        raise Stop(f"files in the zip that belong to no known part: {sorted(strays)}")
    built = json.loads(run.read(f"{run.name}.build.json"))
    wheels = {(w["name"], w["version"]): w["sha256"] for w in built["inputs"]}
    if {(part["name"], part["version"]) for part in parts} != wheels.keys():
        raise Stop(f"the zip holds {parts}, but the build used {sorted(wheels)}")

    digest = sha256(run.program.read_bytes())
    components = [{
        "type": "library", "bom-ref": part["name"],
        "name": part["name"], "version": part["version"],
        "purl": f"pkg:pypi/{part['name']}@{part['version']}",
        "licenses": [{"expression": part["license"]}] if part["license"] else [],
        "hashes": [{"alg": "SHA-256", "content": wheels[part["name"], part["version"]]}],
    } for part in parts]
    components.append({     # needed but not in the zip: whoever runs Larkspur has Python
        "type": "platform", "bom-ref": "python", "name": "python",
        "isExternal": True, "versionRange": "vers:pypi/>=3.11"})
    run.write(f"{run.name}.cdx.json", to_json({
        "bomFormat": "CycloneDX", "specVersion": "1.7", "version": 1,
        "serialNumber": f"urn:uuid:{uuid.uuid5(uuid.NAMESPACE_URL, 'sha256:' + digest)}",
        "metadata": {"timestamp": run.state["started"], "component": {
            "type": "application", "bom-ref": "larkspur", "name": "larkspur",
            "version": run.version, "hashes": [{"alg": "SHA-256", "content": digest}]}},
        "components": components,
        "dependencies": [{"ref": "larkspur",
                          "dependsOn": [part["bom-ref"] for part in components]}]}))
    inside = ", ".join(f"{part['name']} {part['version']}" for part in parts)
    return f"inside the zip: {inside}. Needed from outside: Python"
