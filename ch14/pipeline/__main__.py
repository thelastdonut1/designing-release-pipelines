"""The command line. Run it from the folder that holds larkspur/ and pipeline/.

    python -m pipeline keygen           once: make the key that signs releases
    python -m pipeline release 2.4.1    all eleven steps. If it was killed, run it again
    python -m pipeline promote 2.4.1    later: give stable customers what beta has
    python -m pipeline get stable       be a customer: fetch, check, install and run
"""
import argparse
import re
import sys
from importlib import import_module
from pathlib import Path

from pipeline.bucket import serve
from pipeline.client import Bucket
from pipeline.common import Stop

# Everything before publish is out of sight. Publish is the step that customers can see.
STEPS = ["check", "build", "test", "describe", "manifest", "sign", "upload", "verify",
         "publish", "look", "archive"]


def release(run, until: str) -> None:
    print(run.version_line(), flush=True)
    for name in STEPS[:STEPS.index(until) + 1]:
        finished = name in run.state["finished"]
        if finished and name != "check":
            print(f"  {name:9} finished earlier", flush=True)
            continue
        try:
            run.check_files()
            said = import_module(f"pipeline.{name}").perform(run)
        except Stop as reason:
            raise Stop(f"{name}: {reason}") from None
        if not finished:
            run.finish(name, said)
        print(f"  {name:9} {said}", flush=True)


def version(text: str) -> str:
    if not re.fullmatch(r"(0|[1-9]\d*)(\.(0|[1-9]\d*)){2}", text):
        raise argparse.ArgumentTypeError(f"'{text}' is not three numbers, like 2.4.1")
    return text


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m pipeline", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--work", type=Path, default=Path("work"),
                        help="the folder for runs, wheels, the key and the bucket")
    parser.add_argument("--bucket", type=Path, help="the bucket's folder, if elsewhere")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("keygen")
    command = commands.add_parser("release")
    command.add_argument("version", type=version)
    command.add_argument("--until", choices=STEPS, default=STEPS[-1],
                         help="stop after this step. `--until verify` is a rehearsal")
    command.add_argument("--build", default="", help="the build number, if it isn't to "
                         "be a new one: to make the same bytes again")
    command.add_argument("--patience", type=float, default=300, help="seconds that `look` "
                         "goes on asking. Your longest cache time, or a little more")
    commands.add_parser("promote").add_argument("version", type=version)
    command = commands.add_parser("get")
    command.add_argument("channel")
    command.add_argument("--into", type=Path, help="the customer's folder")
    command.add_argument("--key", type=Path, default=Path("release-key.pub"))
    command.add_argument("--seconds", type=float, default=60, help="time limit per file")
    options = parser.parse_args()
    repo, work = Path.cwd(), options.work

    try:
        if options.command == "keygen":
            from pipeline.sign import make_keys
            print(make_keys(repo, work))
            return 0
        with serve(options.bucket or work / "bucket") as (url, secret):
            if options.command == "release":
                from pipeline.run import Run
                owner = Bucket(url, secret)
                run = Run(repo, work, owner, options.version, options.build,
                          options.patience)
                release(run, options.until)
            elif options.command == "promote":
                from pipeline import promote
                print(promote.perform(Bucket(url, secret), options.version))
            else:                           # a customer has the address, not the secret
                from pipeline import get
                print(get.perform(url, options.channel, options.key.read_bytes(),
                                  options.into or work / "customer", options.seconds))
        return 0
    except Stop as reason:
        print(f"STOPPED  {reason}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
