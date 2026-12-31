# Infrastructure rubric

Twelve criteria for what the repository declares about running the system: IaC, CI/CD, environments and
configuration. The Docker image itself is `IMG` in `rubric-code.md`. Files show what the team
**declared** and how it is released. They do not show what runs.

This rubric is used with `--infra`. Without it only `PIP` and `SCR` are answered, by the assessor of the
first part. The infrastructure assessor also answers `BLD`, `IMG`, `DEP` and `DOC` from `rubric-code.md`:
they concern the whole project and rest on the same files, so they are assessed once, here.

Read `verdict-rules.md` first: it says how signs become a level, when a finding counts, and how a verdict
is reached. The borders between the levels are a proposal and have not been validated.

`S` and `A` signs describe what is good, `N` and `M` signs what is bad.

## Before the criteria

**1. Say what each file is for.** Mark every infrastructure file `used by a pipeline`, `local
development` or `nobody refers to it`, with the line that shows it. Production signs apply to the first
group. A compose file for local work is not judged as production.

**2. Is anything there?** If the repository has no infrastructure files, write that and list the
searches. Do not infer a deployment. What may be written:

| What the files show | May be written | May not be written |
|---|---|---|
| CI publishes an image, no deploy step | "The deploy is outside this repository; the build was assessed" | "There is no deploy" |
| A job changes another repository | "There is a deployment repository; request it" | Any opinion on release or rollback |
| References to state or modules elsewhere | "Depends on the external stack X" | "The network is safe" or "unsafe" |
| Addresses or connection strings in configuration | "The application expects service Y" | Anything about how Y is set up |
| `vercel.json`, `fly.toml`, `Procfile` | An opinion on what the file declares | "No TLS", "no backup": the platform may provide them |
| A script that opens `ssh` to a server | "The deploy is manual or partly manual" | "The server has no backup" |
| Nothing at all | "No description of the infrastructure was found here", and questions | "There is no infrastructure", "redo everything" |

Without infrastructure files assess only `BLD`, `IMG`, `DEP`, `DOC`, `SCR`, `PIP`, and `MIG` if its files
exist. The other criteria are "not found in this repository".

**3. Stage.** Files cannot show whether the system is in production. Take the stage from the plan. If it
is unknown, state the assumption and give each finding a time: `now`, `before launch`, `cheaper now` (an
irreversible choice), `can wait`. "Not launched yet" never lowers a secret, excessive CI rights, or real
data in a development environment.

| Code | Criterion |
|---|---|
| `IAC` | Reproducibility and state |
| `ENV` | Separation of environments |
| `SCR` | Secrets |
| `IAM` | Access rights |
| `NET` | Network exposure |
| `PIP` | CI/CD pipeline |
| `REL` | Release and rollback |
| `AVL` | Availability |
| `BAK` | Data and backup |
| `OBS` | Monitoring and operation |
| `MIG` | Running database migrations |
| `EOL` | Supported versions |

`rubric-code.md` has the table of topics shared with the code rubric.

## IAC: Reproducibility and state

**Why.** Without code, lock files and shared state an environment cannot be rebuilt.

**Look at.** `*.tf`, `.terraform.lock.hcl`, `backend` blocks, `Chart.yaml`, `Chart.lock`,
`Pulumi.*.yaml`, `.gitignore`. **Check by.** Format linters and reading.

| Sign | Text |
|---|---|
| `IAC-S1` | Everything that documents and configuration name is described in code |
| `IAC-S2` | Providers are locked, remote modules have an exact version, images that the deploy names have a digest or a tag that never changes |
| `IAC-S3` | CI shows the plan or checks drift |
| `IAC-A1` | The main resources are in code |
| `IAC-A2` | State is remote and locked |
| `IAC-A3` | Images and providers used by the deploy have a stated version |
| `IAC-N1` | Part of the infrastructure exists only in instructions or scripts run by hand |
| `IAC-N2` | State is local or committed to git |
| `IAC-N3` | A file used by the deploy takes `:latest` or an open version range |
| `IAC-M1` | A document calls this repository the source of the infrastructure, or describes creating it by hand, and there is no code for it |

**Not a defect.** Ranges in a development setup, tags kept current by an update bot. The Terraform lock
file covers providers, not remote modules. **Insufficient data.** Drift, and which version is deployed:
always. The `backend` is configured outside the files.

## ENV: Separation of environments

**Why.** Shared state, a shared database or a shared key carries a mistake from development to
production.

**Look at.** Folders of environments, overlays, `values-*.yaml`, `*.tfvars`, `provider` and `backend`
blocks, `environment:` in CI. **Check by.** Reading, and comparing environments with each other.

| Sign | Text |
|---|---|
| `ENV-S1` | Production has its own account, project or subscription, its own state and its own deploy role |
| `ENV-S2` | All environments use the same modules and the same built artefact |
| `ENV-A1` | Each environment has its own state and its own configuration |
| `ENV-N1` | Environments are separated only by CLI workspaces or by conditions in the code |
| `ENV-N2` | Development and production share a database, a secret or state |
| `ENV-M1` | The jobs for development and production use one configuration, one state and one set of keys. Cite both jobs |

**Not a defect.** One account for several environments with a stated reason: cloud vendors disagree here.
CLI workspaces share one backend and are not meant for this isolation. **Insufficient data.** The account
ID comes from a variable. Only one environment is described.

## SCR: Secrets

**Why.** Whoever has the file has the key. The file itself is the proof.

**Look at.** `.env*`, `*.tfvars`, `kind: Secret`, `ARG` and `ENV` in a Dockerfile, CI variables, state
files. **Check by.** One run of a secret scanner that masks values, then reading the context of each hit.

| Sign | Text |
|---|---|
| `SCR-S1` | Nothing that looks like a real secret is in the files, also not in examples and tests |
| `SCR-S2` | A secret store or encryption is used, and CI gets short-lived credentials |
| `SCR-S3` | CI searches for secrets |
| `SCR-A1` | No current file holds a secret that looks real |
| `SCR-A2` | The files show where secrets come from: the CI store, a secret manager, variables set outside |
| `SCR-N1` | A shared configuration has a default password that works if nobody changes it |
| `SCR-N2` | `kind: Secret` holds values in base64, which is not encryption |
| `SCR-M1` | Files used by the deploy hold secrets that look real, and show no other way to pass them |

Record type, file and line. Never write the value or a part of it, and never test it. **Not a defect.**
Keys of local containers, examples, public keys, an encrypted file. **Insufficient data.** Whether a
secret works, whether it was changed, and whether an earlier commit held one: always.

## IAM: Access rights

**Why.** Excessive rights turn one mistake into the loss of the whole environment.

**Look at.** IAM policies, RBAC, `securityContext`, `permissions` in workflows, trust policies. **Check
by.** Configuration scanners as leads. Read RBAC yourself: scanners cover less than half of it.

| Sign | Text |
|---|---|
| `IAM-S1` | Each component has its own narrow role |
| `IAM-S2` | The deploy forbids root and extra capabilities for containers, and CI jobs state minimal `permissions` |
| `IAM-A1` | The main components have narrow roles; wildcards are isolated and limited to a resource |
| `IAM-N1` | Several components share one wide role, or a policy allows every action on every resource |
| `IAM-N2` | The deploy runs containers in privileged mode, with extra capabilities or with access to the host, without a reason |
| `IAM-N3` | A workflow that holds deploy rights does not limit its token |
| `IAM-M1` | Components or CI are given full administrative access, and no file limits it |

**Not a defect.** A wildcard on read-only actions of one resource. Root inside the image belongs to
`IMG-N2`. **Insufficient data.** Rights in force: always, because organisation policies and manual
changes are not in the files.

## NET: Network exposure

**Why.** It shows what the internet can reach.

**Look at.** Security groups, firewall rules, `Ingress`, `Service`, `NetworkPolicy`, `ports` in a compose
file used by the deploy. **Check by.** Configuration scanners and reading.

| Sign | Text |
|---|---|
| `NET-S1` | Stores are in a closed segment, and allowed traffic is listed |
| `NET-S2` | Internal segmentation is declared together with the mechanism that enforces it |
| `NET-A1` | Only intended entry points are open |
| `NET-A2` | Public entry points use TLS, or the files show that something in front does |
| `NET-N1` | A service port is open to a wider range than it needs |
| `NET-N2` | A public endpoint has no TLS and no explanation |
| `NET-M1` | A database or an administrative port is open to the whole internet, and no file limits it |

**Not a defect.** Port 443 of a public load balancer open to everyone. A `NetworkPolicy` without a
controller that implements it has no effect, so it does not prove `NET-S2` alone. **Insufficient data.**
Whether an address is really reachable: always. The network is defined elsewhere.

## PIP: CI/CD pipeline

**Why.** The pipeline holds production keys and runs other people's code: one changed tag of a
third-party action can be enough to leak them.

**Look at.** `.github/workflows/`, `.github/workflows/actions.lock`, `.gitlab-ci.yml`, `Jenkinsfile`,
`azure-pipelines.yml`, deploy scripts. **Check by.** Workflow linters as leads, reading.

| Sign | Text |
|---|---|
| `PIP-S1` | Tests and checks of infrastructure code stop the deploy when they fail |
| `PIP-S2` | Third-party actions are locked by a lockfile or a full commit hash |
| `PIP-S3` | Two deploys to one environment cannot run at once |
| `PIP-A1` | Build, tests and deploy are automatic |
| `PIP-A2` | Third-party actions have at least a version tag |
| `PIP-N1` | A check before the deploy is ignored: `\|\| true`, `continue-on-error`, `allow_failure` |
| `PIP-N2` | A workflow with secrets or write access runs code from an outside pull request |
| `PIP-N3` | An action or script from a moving branch or address sees secrets |
| `PIP-N4` | The deploy goes on without the tests having passed |
| `PIP-M1` | A document describes building and releasing from a developer's machine, and there is no pipeline |

**Not a defect.** Actions fixed by a tag alone: most repositories do this. No manual approval.
**Insufficient data.** Branch protection, required reviewers, whether the pipeline passes: always.

## REL: Release and rollback

**Why.** Many outages start with a release, and rollback is the usual cure.

**Look at.** Deploy jobs and scripts, Helm flags, `strategy`, runbooks. **Check by.** Reading.

| Sign | Text |
|---|---|
| `REL-S1` | A new version is checked, and a failed one is rolled back automatically |
| `REL-S2` | There is a rollback test, or a dated record of one |
| `REL-A1` | The previous version is kept, and the way back to it is clear from the files |
| `REL-A2` | The new version is checked before or right after it gets traffic |
| `REL-N1` | Something prevents a rollback: a moving tag, one step for code and schema, no kept revisions |
| `REL-N2` | The release is a list of manual steps |
| `REL-M1` | A script overwrites the only version in place, and no earlier one is kept. Cite the lines |

**Not a defect.** No canary or blue/green in a small system. **Insufficient data.** Whether a rollback
was ever used and how long it takes. The deploy is in another repository.

## AVL: Availability

**Why.** A single point of failure stops the whole system.

**Look at.** Replicas, zones, probes, `resources`, disruption budgets, load balancers, `restart` and
`healthcheck`. **Check by.** Configuration scanners and reading.

| Sign | Text |
|---|---|
| `AVL-S1` | Every production component has a spare in another zone |
| `AVL-S2` | The declared values match a written availability target |
| `AVL-A1` | Stateless services have more than one copy, or the reason for one is stated |
| `AVL-A2` | Services have a health check and are restarted after a failure |
| `AVL-N1` | A component of a critical scenario has one copy and no stated reason |
| `AVL-N2` | A probe or disruption budget works against the service: it checks a dependency and restarts everything, or blocks every eviction |
| `AVL-M1` | A production service has no spare, no health check and no restart, by its full declaration |

**Not a defect.** One zone by itself, no CPU limit, no liveness probe, no `replicas` next to an
autoscaler. **Insufficient data.** There is no target: say which target these files would satisfy, and
ask. Load and quotas: always.

## BAK: Data and backup

**Why.** One question: will the data survive a mistake? A backup job that fails in silence is no backup.

**Look at.** Databases, buckets, volumes, retention, protection from deletion, dump scripts. **Check
by.** Configuration scanners, and reading with the defaults of the provider version in use.

| Sign | Text |
|---|---|
| `BAK-S1` | Every production store can be restored to a point in time, with a stated retention |
| `BAK-S2` | A copy is isolated from the main account or region |
| `BAK-S3` | Restore is tested automatically, or there is a dated record |
| `BAK-A1` | Every production store has an automatic backup |
| `BAK-A2` | Stores are protected from deletion |
| `BAK-N1` | A dump script does not report its failure or keeps the only copy beside the data |
| `BAK-N2` | Deleting the stack or the claim deletes the data without a final copy |
| `BAK-M1` | A production store is declared without a backup, explicitly or by default. Cite the line and the source of the default |

**Defaults change the answer.** In Terraform `aws_db_instance` without `backup_retention_period` has 0
days, which means no backup. Volumes created dynamically in Kubernetes are deleted with their claim
unless the storage class says otherwise. **Not a defect.** Caches and queues that can be refilled; local
databases. No source gives a right number of days. **Insufficient data.** Whether a backup can be
restored: always. The store is created elsewhere.

## OBS: Monitoring and operation

**Why.** Without an alert the users learn of a failure before the team does.

**Look at.** Alert rules, dashboards, alert routes, log retention, runbooks. **Check by.** Reading.

| Sign | Text |
|---|---|
| `OBS-S1` | Alerts on symptoms that users see are in code and lead to a person and a runbook |
| `OBS-S2` | Log retention is set, and alert rules are tested |
| `OBS-A1` | The main services have alerts, and logs are collected in one place |
| `OBS-N1` | Monitoring is installed without rules, or an alert has no receiver |
| `OBS-N2` | A runbook names commands or resources that do not exist |
| `OBS-M1` | A file says plainly that it is absent: a "to do" note, alerts switched off in production settings |

**The most common honest answer is "not found in this repository"**: monitoring often lives in a hosted
service. In that case `OBS-A1` is `cannot tell`, not `no`. **Not a defect.** The number of alerts, since
no source gives a minimum. **Insufficient data.** Whether alerts fire and who answers: always.

## MIG: Running database migrations

**Why.** A change of the schema is one of the riskiest steps of a deploy.

**Look at.** Migration folders, the order of deploy steps, container entry points. **Check by.** An SQL
linter for PostgreSQL files; reading for the rest.

| Sign | Text |
|---|---|
| `MIG-S1` | Migrations run once per release, as their own step |
| `MIG-S2` | Removal and renaming are spread over several releases |
| `MIG-S3` | CI applies the migrations to an empty database |
| `MIG-A1` | Versioned migrations are applied automatically |
| `MIG-N1` | Migrations are started by hand, or by every copy of the application at once |
| `MIG-N2` | A column or table is dropped or renamed in the same release as the code that used it |
| `MIG-N3` | A statement locks a table that a critical scenario writes to |
| `MIG-M1` | The production schema is changed by automatic synchronisation of models or by manual SQL |

**Not a defect.** An index on a small table; migrations at start of a service with one copy; no reverse
script. **Insufficient data.** Table sizes and applied migrations: always, so `MIG-N3` has medium
confidence at most.

## EOL: Supported versions

**Why.** Holes in a version without support stay open.

**Look at.** Engine and cluster versions, providers, charts, configuration of an update bot. **Check
by.** Search for the product and the version in the file under `support_dates` in the task, downloaded
for this run. Reading.

| Sign | Text |
|---|---|
| `EOL-S1` | Every engine and cluster is supported, by the support dates |
| `EOL-S2` | A mechanism proposes updates |
| `EOL-A1` | Every key component has a stated version that is supported |
| `EOL-N1` | A component runs on paid extended support |
| `EOL-N2` | The version of a key component is not stated |
| `EOL-M1` | A key component is out of support. Cite the line with the version, and name the date |

**Not a defect.** A version that is old but supported. Give the date and let the architect decide what
"soon" is. **Insufficient data.** The product is not among the support dates, or they were not
downloaded: do not give dates from memory. The version in production: always.

## Without a level

Cost, style and module structure of infrastructure code get no level: no link with outages was found, and
an opinion on them is taste. List cost observations as questions, such as development machines of the
same size as production. Do not calculate a sum.
