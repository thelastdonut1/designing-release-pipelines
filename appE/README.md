# Appendix E. The same pipeline on GitLab, Azure DevOps and Jenkins

The programs in the order of the chapter's sections. If one needs more than Python 3.11 or later, its line says so.

**The smallest release job**

- `gitlab-ci.yml`: the smallest release job for GitLab.
- `azure-pipelines.yml`: the same for Azure DevOps.
- `Jenkinsfile`: the same for Jenkins.
- `latest-azure.sh`: the step that moves `latest.json` in Azure's storage, only to the newest version.
- `try_uploads.py`: runs the upload lines of the three files against stand-ins for Amazon's and Microsoft's storage. Needs bash, version 2 of `aws`, `az` and `azurite-blob`, see its first lines.
- `try_pointer.py`: puts the step that moves `latest.json` behind them: `python try_pointer.py ../ch12/after/larkspur.yml`. Needs the same.
- `check_files.py`, `jenkinsfile_to_json.groovy`: check the three files against the schemas that their makers publish. Need `jsonschema`, `pyyaml` and Groovy, see the first lines.
