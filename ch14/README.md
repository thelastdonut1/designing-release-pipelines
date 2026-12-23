# Larkspur: one complete release pipeline on one machine

Larkspur is a small command-line program that finds duplicate files. It was made up for this
book. `pipeline/` releases it: eleven steps from a commit to a signed release that a customer
can fetch and check. It runs on your machine, in a few seconds. There is no cloud account
and no container, and the storage server is a Python file that you can read.

The two short programs that open and close the chapter are in the folder `ch14b`, beside this
one.

## Run it in five minutes

You need Git and Python 3.11 or later. The network is used twice: when you install one
library with pip, and when the first build downloads one small package.

Open a terminal in this folder, the one that holds `larkspur/` and `pipeline/`.

**Linux and macOS**

```bash
python3 -m venv .venv
.venv/bin/python -m pip install --require-hashes -r pipeline/requirements.lock
.venv/bin/python -m pipeline keygen

git init
git add .
git commit -m "Larkspur 2.4.1"
git tag v2.4.1

.venv/bin/python -m pipeline release 2.4.1
.venv/bin/python -m pipeline promote 2.4.1
.venv/bin/python -m pipeline get stable
```

On Debian and Ubuntu, `venv` is a package of its own: `sudo apt install python3-venv`.

**Windows**, in PowerShell

```powershell
py -3 -m venv .venv
.venv\Scripts\python -m pip install --require-hashes -r pipeline\requirements.lock
.venv\Scripts\python -m pipeline keygen

git init
git add .
git commit -m "Larkspur 2.4.1"
git tag v2.4.1

.venv\Scripts\python -m pipeline release 2.4.1
.venv\Scripts\python -m pipeline promote 2.4.1
.venv\Scripts\python -m pipeline get stable
```

If Git asks who you are, tell it, and repeat the commit:

```bash
git config user.name "Your Name"
git config user.email "you@example.com"
```

The bucket needs a disk with hard links. The usual disks of all three systems have them, and
a USB stick often doesn't. In that case put `--work` and a folder on another disk after
`pipeline`.

## What to look at

| Where | What |
| --- | --- |
| `work/runs/2.4.1/files/` | the zip, its records, the manifest and the signature, and the test report, which customers don't get |
| `work/runs/2.4.1/progress.json` | what each step said, and when it finished |
| `work/bucket/index.json.versions/` | every version of the one file that decides what is public |
| `work/bucket/` | everything else that was uploaded, one folder for each name |
| `work/customer/` | what the customer has |

The code is meant to be read. Start with `pipeline/__main__.py`, then take the steps in the
order of its list. Each one begins with what it takes in, what it leaves behind, and why it is
harmless to run it again.

## Try to break it

- Press Ctrl+C in the middle of a release, and give the same command again.
- Run `release 2.4.1` once more when it has finished.
- Create an empty file somewhere in `larkspur/` and start a release.
- Release a second version: change the number in `larkspur/src/larkspur/__init__.py`, commit,
  tag it `v2.4.2`, and run `release 2.4.2`. Then `get beta` installs it, and `get stable`
  refuses to take you back to 2.4.1.
- Repair an old line. In the same way, commit and tag a 2.3.1, release it and promote it.
  `beta` and `stable` stay where they are. Customers who have stayed on 2.3 ask for it with
  `get 2.3`.
- Go on until just before the moment that customers can see: `release 2.4.3 --until verify`.
  That is a rehearsal. Without `--until` the same command does the rest.
- Put a cache in front of the bucket that shows strangers the old index. Then the step `look`
  can't find the new release. It asks again for as many seconds as `--patience` says (300 if
  you say nothing), and tells you what to do. `tests/trouble.py` runs the pipeline with such
  things going wrong:

  ```bash
  .venv/bin/python tests/trouble.py late:99 release 2.4.3 --patience 5
  ```

The tests do worse things. They kill the pipeline in every step, let two machines release one
version at the same moment, and attack the bucket:

```bash
.venv/bin/python -m unittest discover -s tests
.venv/bin/python tests/transcripts.py
```

The first takes a minute or two. The second prints what the pipeline says each time. More
kills take more time, so you have to ask for them, with a variable in the environment:

- `EVERY_MOMENT=1` kills a release at each of 122 moments, one release for each, and finishes it
  with the same command. That takes about four minutes.
- `EVERY_MOMENT=2` also kills the second run, at every moment of the repair and at up to two
  moments after it. Those are about two thousand releases. They took 44 minutes on a machine with
  two processors.

To begin again, delete `work/` and `release-key.pub`.

## The same pipeline on GitHub

`.github/workflows/release.yml` does the same work for Windows, macOS and Linux. To use it, put
the contents of this folder in a repository of its own. A pushed tag like `v2.4.1` starts it,
and it doesn't need `keygen`, because the identity of the workflow takes the place of a key.

As long as this folder is part of a larger repository, the file does nothing. GitHub looks for
workflows only in `.github/workflows` at the top of the commit that a tag names. If you'd rather
stay in one repository, give the folder a branch on which it is the top, and put the tag there:

```bash
git push origin "$(git commit-tree -m 'Larkspur 2.4.1' HEAD:ch14):refs/heads/larkspur"
```

Do this in the repository's settings **before** the first tag:

1. **Environments.** Create `beta` and `stable`. Give each of them required reviewers, and let
   only tags named `v*` use them. The names are in the workflow already, and that is not enough.
   If a job names an environment that nobody has set up, GitHub [creates it without any
   protection](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments).
   Nobody would be asked, and a new release would go to every customer within minutes. The
   first job looks for the reviewers and stops if there are none. If there are two of you, tick
   "Prevent self-review" as well, so that nobody approves a release of their own.
2. **Immutable releases.** Switch on [release
   immutability](https://docs.github.com/en/code-security/concepts/supply-chain-security/immutable-releases).
   Otherwise anyone who can write to the repository can replace the files of a published
   release.
3. **Tags.** Add a tag ruleset for `v*` that restricts updates and deletions, with nobody on its
   bypass list. Then a release tag stays where it is. If more people can push than may release,
   add another one that restricts creations, and put those who may release on its bypass list.
   A fix for an old line has a tag like `v2.3.1`, so it gets through all of this as well. A
   customer's check is worth as much as these rules, and it has to name the tag. Without
   `--source-ref` it accepts a file from any branch, merged or not:

   ```bash
   gh attestation verify manifest.json --repo OWNER/REPO \
     --signer-workflow OWNER/REPO/.github/workflows/release.yml \
     --source-ref refs/tags/v2.4.1 --deny-self-hosted-runners
   ```

   The notes of every release begin with this command, filled in. It fits every file there except
   the evidence and the approval, which are made after the signature.

**What an approval is worth.** It stops a mistake. It doesn't stop a thief, because whoever can
write to the repository can also publish a release by hand. What such a person can't make is a
file that passes the check above, unless they may create a `v*` tag too.

**Before you approve**, look at the run's summary page. It has the commit, a link to what changed
since the last release, and the hash of every file. Who approved the beta, and what they wrote
into the comment box, is in `larkspur-2.4.1-approval.json` on the release page. The test reports,
what each step said, the signature and the settings of the two environments are in
`larkspur-2.4.1-evidence.zip` beside it. That is right for a public project. If yours isn't one,
let the workflow send both to a private store that it can add to and not delete from.

**If a run stops**, its summary page says whether anything is public, and what to do.

- The button is "Re-run failed jobs". It goes on with the files that the run has built. "Re-run
  all jobs" deletes them first and builds again. Once the release is public, that ends in the
  first job for good, because the number is taken.
- If somebody has changed the draft, run the job "Upload out of sight, and check" again, with
  the round arrow beside its name. It makes a new draft from the files that were checked, and
  the jobs after it follow.
- If the job "Look from outside" fails, the release is public all the same. Don't delete it.
  Repair what is in the way, or release a newer version.
- An approval waits for 30 days at most, a whole run lasts 35, and a run can be started again
  until 30 days after its beginning. If `stable` takes longer than that, move the marks by hand:
  `gh release edit v2.4.1 --prerelease=false --latest`.

**Private repositories.** On GitHub's Free, Pro and Team plans, [artifact
attestations](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations)
and [required
reviewers](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments#required-reviewers)
exist for public repositories only. In a private one the workflow stops in its first job,
because it could neither sign nor ask anybody. With GitHub Enterprise Cloud, set the repository
variable `ENTERPRISE_CLOUD` to `true`. Without it, sign with a key of your own, as
`pipeline/sign.py` does, and take the attestation steps out. Strangers can't download from a
private repository, so there the job that looks from outside does nothing.

**Pinned actions.** Every action is pinned to a commit. GitHub also has [a lockfile for
actions](https://docs.github.com/en/actions/how-tos/secure-your-work/lock-workflow-dependencies),
`.github/workflows/actions.lock`, which covers the actions that an action uses as well. A tool
writes it, and it isn't meant to be edited by hand, so it isn't part of this folder:

```bash
gh extension install github/gh-actions-lock
gh actions-lock
```
