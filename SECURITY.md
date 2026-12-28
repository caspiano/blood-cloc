# Security policy

Report vulnerabilities [privately on GitHub](https://github.com/caspiano/blood-cloc/security/advisories/new). Do not open a public issue.

Include the `bcloc --version` output, your platform, the command and a minimal input that reproduces the problem.

Security fixes go into the [latest release](https://github.com/caspiano/blood-cloc/releases/latest). Older versions do not receive them.

`--extract-with` and `--vcs=COMMAND` run the shell command you give them. This is expected behaviour. A file name or archive member that can inject a command is a vulnerability.
