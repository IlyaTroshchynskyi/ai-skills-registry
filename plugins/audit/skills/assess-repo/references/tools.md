# Analyzers

`scripts/scan_repo.py` runs the tools below if they are installed (the list is in
`scripts/scan/tools.py`), and never installs anything. For whoever installs them or changes the script.
Checked on 2026-12-24: the licence and the latest release on GitHub, and each command by a run without
network on a small test repository.

| Tool | Finds | Release checked | Licence | Mind |
|---|---|---|---|---|
| [gitleaks](https://github.com/gitleaks/gitleaks) | Secrets in files | 8.30.1 | MIT | Feature complete, security patches only; its author moved to [betterleaks](https://github.com/betterleaks/betterleaks). A `.gitleaksignore` in the repository still applies |
| [trivy](https://github.com/aquasecurity/trivy) | Secrets, vulnerabilities, configuration, licences | 0.67.0 | Apache-2.0 | Releases 0.69.4 to 0.69.6 were [malicious](https://github.com/aquasecurity/trivy/security/advisories/GHSA-69fq-xp46-6x23). Update its database yourself: the script works offline and reports its age |
| [osv-scanner](https://github.com/google/osv-scanner) | Vulnerabilities by lock file | 2.8.1 | Apache-2.0 | Needs a [local database](https://google.github.io/osv-scanner/usage/offline-mode/). Skips packages without an exact version and still exits with success |
| [lizard](https://github.com/terryyin/lizard) | Size and branches of functions | 1.26.2 | MIT | A reading order, not a finding |
| [jscpd](https://github.com/kucherenko/jscpd) | Copied code | 5.4.4 | MIT | Finds copies of text, not one rule written twice |
| [ruff](https://github.com/astral-sh/ruff) | Swallowed errors, calls without a timeout, queries from text | 0.17.8 | MIT | Python; a short list of rules is used |
| [checkov](https://github.com/bridgecrewio/checkov) | Infrastructure code and CI | 3.4.16 | Apache-2.0 | No severity without a platform key |
| [hadolint](https://github.com/hadolint/hadolint) | Dockerfile | 2.17.0 | GPL-3.0 | Running it is free; shipping it inside an image has conditions |
| [actionlint](https://github.com/rhysd/actionlint) | Errors in GitHub workflows | 1.7.12 | MIT | |
| [zizmor](https://github.com/zizmorcore/zizmor) | Security of GitHub workflows | 1.33.1 | MIT | Some checks need the network and are left out |
| [shellcheck](https://github.com/koalaman/shellcheck) | Shell scripts | 0.12.0 | GPL-3.0 | As for hadolint |

## How they are run

- With their own empty configuration, home and working folder, so that a configuration file of the
  assessed repository cannot switch rules off or start a program. Two exceptions are recorded in the
  inventory: suppressing comments and `.gitleaksignore`.
- Without credentials in the environment. On Linux also without network, when user namespaces are
  allowed. `scan.json` says which of the two applied.
- Secrets: the tool masks the value, and the script keeps only rule, file and line. No scanner found the
  password inside a connection string in the test, so assessors also read configuration themselves.
- Git is asked only for the last commit and its files. It never sees the settings of the repository,
  because filters, hooks and others in `.git/config` start programs: it works in a temporary folder of
  its own and takes only the commits. Four harmless values, such as `core.autocrlf`, are copied. No tool
  looks at earlier commits.

## Coverage and tests

`analyze` also reads a report of test coverage that is already in the repository, ignored by git or not:
`coverage-summary.json`, `lcov.info`, Cobertura and JaCoCo XML. It takes covered and counted lines,
nothing else, with the date of the file: an old report describes old code. XML is searched as text and
not parsed, because a hostile file could exhaust the memory of a parser.

`scripts/run_tests.py` builds the project and runs its tests only after the person agreed to the exact
commands. It works in a fresh copy of the last commit with the installed packages, without anything that
git does not know, with an empty home and without the variables of the environment. On Linux it has no
network except to itself on `127.0.0.1`. Folders with installed packages, such as `~/.m2` and
`~/.nuget/packages`, are the real ones, so the build and the tests can also write there. That protects
the repository and the credentials. It is no sandbox: code of the project can read the files of the
user.

Only the check of dependencies and the download of the database get the settings of a proxy and of
certificates from the environment, because they need the network. A password in the address of a proxy is
hidden in what they print.

With `--services` it starts containers, such as a database, through Docker. Docker chooses a free port
for each, open only to this machine, and never downloads an image. The network is then not blocked,
because the tests have to reach the containers. The containers are removed after the run, also if it is
stopped.

## Known vulnerabilities

An old database misses what was found since. There are two ways to today's data, and both need a yes.
Every command and fact below is from the documentation of the tool, read on 2026-12-29. Where it does
not say what is sent, the table says so, and so does the question to the person.

**1. Download the public database, then check on this machine.** Nothing about the project is sent, and
one tool covers most languages, so offer it first. With trivy: `scan_repo.py analyze --update-database`,
which downloads into the usual folder of trivy, `~/.cache/trivy`. For osv-scanner the person [downloads
the databases](https://google.github.io/osv-scanner/usage/offline-mode/) before the run.

**2. Ask the service of the package manager.** `run_tests.py --audit "<command>"` runs it in the copy,
with the network. It is not among the analyzers, because such a tool reads the settings of the project,
and some of these can start a program. Install nothing for it.

| Language | Command | Reads | What leaves the machine |
|---|---|---|---|
| JavaScript, [npm](https://docs.npmjs.com/cli/v11/commands/npm-audit) | `npm audit --json` | The lock file | Names and versions of the packages, to the registry in the settings, by default npmjs.org. If that fails, the whole tree of the lock file |
| JavaScript, [pnpm](https://pnpm.io/cli/audit) | `pnpm audit --json` | "Installed packages" | A request to the same address of the registry; what it holds is not documented |
| JavaScript, [Yarn 2 and later](https://yarnpkg.com/cli/npm/audit) | `yarn npm audit --all --recursive --json` | The workspaces | A request to the registry; what it holds is not documented |
| Python, [pip-audit](https://github.com/pypa/pip-audit) | `pip-audit -r requirements.txt --no-deps --disable-pip -f json` | A list with exact versions | A request to PyPI. Never without `--no-deps`: that is the same as `pip install` of the list |
| .NET, [dotnet](https://learn.microsoft.com/en-us/dotnet/core/tools/dotnet-package-list) | `dotnet list package --include-transitive --vulnerable --format json` | A restored project | A request to the package sources; what it holds is not documented |
| Go, [govulncheck](https://pkg.go.dev/golang.org/x/vuln/cmd/govulncheck) | `govulncheck -json ./...` | The source | Only paths of modules that have known vulnerabilities, to vuln.go.dev |
| Rust, [cargo-audit](https://github.com/rustsec/rustsec/blob/main/cargo-audit/README.md) | `cargo audit --file Cargo.lock` | `Cargo.lock` | It uses the public RustSec database; what is sent is not documented |
| Ruby, [bundler-audit](https://github.com/rubysec/bundler-audit) | `bundle-audit check --update --format json` | `Gemfile.lock` | It downloads the public database from GitHub and checks here |
| PHP, [composer](https://getcomposer.org/doc/03-cli.md#audit) | `composer audit --locked --format=json` | `composer.lock` | A request to Packagist; what it holds is not documented |
| Another language, such as Java | The first way | | Nothing |

## Dates of end of support

`analyze` downloads the whole table of [endoflife.date](https://endoflife.date/docs/api/v1/) at each run
and keeps names and dates in `<out>/end-of-support.json`. The request is the same for every project, so
it tells the site nothing about the assessed one. Searching the web for each product would name the stack
of the project to a search engine and give a different answer each time. Without network, or with
`--offline`, the agents answer "cannot tell".

## Do not add

| Tool | Reason |
|---|---|
| Sonar analyzers | The [licence](https://www.sonarsource.com/license/ssal/) forbids using AI on the data they give |
| CodeQL | The [terms](https://github.com/github/codeql-cli-binaries/blob/main/LICENSE.md) allow analysis of open source code only, without a paid licence |
| Semgrep registry rules | [For internal business purposes only](https://semgrep.dev/legal/rules-license/) |
| Snyk, ggshield | They send data to a service |
| `eslint`, `rubocop` | They may run code or configuration of the assessed project |
| `npm audit`, `pip-audit`, `cargo audit` and the like, as analyzers | The same, and some send the names of the packages. Only on request, as described above |
| `terraform plan`, `helm dependency`, `npm install`, any build | They download or run what the repository names |

Reasons not linked here come from the research behind the skill and were not checked again. This is a
reading of licences, not legal advice.
