"""Write Larkspur's statements about CVE-2023-4863 in the OpenVEX format, morning and evening.

Validate the result with: python make_vex.py path/to/openvex_json_schema.json
(needs `pip install jsonschema`).
"""
import json, sys
from pathlib import Path

HERE = Path(__file__).parent
FLAW = {"name": "CVE-2023-4863", "aliases": ["GHSA-j7hp-h8jx-5ppr"]}


def product(version):
    release = next(r for r in json.loads((HERE / "releases-evening.json").read_text())
                   if r["version"] == version)
    about = json.loads((HERE / release["sbom"]).read_text())
    pillow = next(c["purl"] for c in about["components"] if c["name"] == "pillow")
    me = about["metadata"]["component"]
    return {"@id": me["purl"], "hashes": {"sha-256": me["hashes"][0]["content"]},
            "subcomponents": [{"@id": pillow}]}


def say(when, status, versions, **more):
    return {"timestamp": when, "vulnerability": FLAW,
            "products": [product(v) for v in versions], "status": status, **more}


def document(number, when, statements):
    return {"@context": "https://openvex.dev/ns/v0.2.0",
            "@id": "https://larkspur.example/vex/CVE-2023-4863",
            "author": "security@larkspur.example", "timestamp": when, "version": number,
            "statements": statements}


UPDATE = ("Update to 2.4.2, or to 2.2.1 if you stay on 2.2. If you can't, delete "
          "WebPImagePlugin.py and TiffImagePlugin.py from larkspur/lib/PIL. "
          "PNG files will still open.")
morning = [say("2026-12-22T09:50:00Z", "under_investigation",
               ["1.8.0", "2.0.0", "2.2.0", "2.4.0", "2.4.1"])]
evening = morning + [
    *(say("2026-12-22T15:40:00Z", "not_affected", [version],
          justification="vulnerable_code_not_in_execute_path",
          impact_statement="Opened with formats=['PNG'] only. Test: open_picture.py.")
      for version in ("2.4.0", "2.4.1")),
    say("2026-12-22T16:30:00Z", "affected", ["1.8.0", "2.0.0", "2.2.0"],
        action_statement=UPDATE),
    say("2026-12-22T16:30:00Z", "not_affected", ["2.2.1", "2.4.0", "2.4.1"],
        justification="vulnerable_code_not_in_execute_path",
        impact_statement="Opened with formats=['PNG'] only. WebP files, and TIFF files "
                         "that hold WebP data, are refused. Tried on Windows with "
                         "these packages. Test: two_doors.py."),
    say("2026-12-22T16:30:00Z", "fixed", ["2.4.2"]),
]
(HERE / "vex").mkdir(exist_ok=True)
for name, number, when, statements in [
        ("morning.json", 1, "2026-12-22T09:50:00Z", morning),
        ("evening.json", 2, "2026-12-22T16:30:00Z", evening)]:
    text = json.dumps(document(number, when, statements), indent=2)
    (HERE / "vex" / name).write_text(text + "\n")
    if len(sys.argv) > 1:
        import jsonschema
        schema = json.loads(Path(sys.argv[1]).read_text())
        errors = list(jsonschema.Draft202012Validator(schema).iter_errors(json.loads(text)))
        print(name, len(statements), "statements,", len(errors), "schema errors")
        for e in errors:
            print("  ", e.json_path, e.message[:160])
