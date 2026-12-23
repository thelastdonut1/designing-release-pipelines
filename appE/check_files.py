"""Check the three release files against the schemas that GitLab, Microsoft and the Jenkins
project publish, and check that each schema notices a misspelled key.

    pip install jsonschema pyyaml
    groovy jenkinsfile_to_json.groovy Jenkinsfile > pipeline.json
    python check_files.py ci.json service-schema.json ast-schema.json pipeline.json

The schemas, at the commits we used:
https://github.com/gitlabhq/gitlabhq/blob/d7b9a6176ab4e279465ba3ee09922cde2b74de47/app/assets/javascripts/editor/schema/ci.json
https://github.com/microsoft/azure-pipelines-vscode/blob/c350e0ef3dcc88e25d38a8c64b336fd6a2be2c60/service-schema.json
https://github.com/jenkinsci/pipeline-model-definition-plugin/blob/df475b647bd88666a4d58a6dbc1f6e51b469d243/pipeline-model-api/src/main/resources/ast-schema.json

A schema knows which keys exist and where they may stand. It doesn't know what they do.
"""
import json
import sys
from pathlib import Path

import yaml
from jsonschema import Draft7Validator

HERE = Path(__file__).parent


def strings(value):
    """Azure's schema wants strings where YAML reads numbers and booleans."""
    if isinstance(value, dict):
        return {str(k): strings(v) for k, v in value.items()}
    if isinstance(value, list):
        return [strings(v) for v in value]
    return str(value) if isinstance(value, (int, float)) else value


def keys(value, path=()):
    """Every key in the file, with the way to it."""
    if isinstance(value, dict):
        for key in value:
            yield (*path, key)
            yield from keys(value[key], (*path, key))
    elif isinstance(value, list):
        for number, item in enumerate(value):
            yield from keys(item, (*path, number))


def misspelled(data, path):
    copy = json.loads(json.dumps(data))
    place = copy
    for step in path[:-1]:
        place = place[step]
    renamed = {(k + "x" if k == path[-1] else k): v for k, v in place.items()}
    place.clear()
    place.update(renamed)
    return copy


def report(name, schema, data):
    check = Draft7Validator(json.loads(Path(schema).read_text(encoding="utf-8")))
    errors = [e.message[:200] for e in check.iter_errors(data)]
    every = list(keys(data))
    missed = [".".join(map(str, p)) for p in every if check.is_valid(misspelled(data, p))]
    print(f"{name}: {len(errors)} errors")
    for error in errors:
        print("  ERROR", error)
    print(f"  {len(every)} keys, {len(every) - len(missed)} noticed when misspelled")
    print("  not noticed:", ", ".join(missed) or "none")


gitlab, azure, jenkins, pipeline = sys.argv[1:]
report("gitlab-ci.yml", gitlab, yaml.safe_load((HERE / "gitlab-ci.yml").read_text()))
report("azure-pipelines.yml", azure,
       strings(yaml.safe_load((HERE / "azure-pipelines.yml").read_text())))
report("Jenkinsfile", jenkins, json.loads(Path(pipeline).read_text()))
