# assess-repo

For the people who use or change the skill. Nothing reads this file during a run. How to start the skill
is described in the [README of the plugin](../../README.md#assess-a-repository).

## What each file does

| File | Question it answers | Who reads it during a run |
|---|---|---|
| [SKILL.md](SKILL.md) | In which order does everything happen? | the main session |
| [rubric-code.md](references/rubric-code.md) | What to check in the code? | code assessors; the infrastructure assessor for the build, Docker, dependencies and documents |
| [rubric-infra.md](references/rubric-infra.md) | What to check in the infrastructure? | the infrastructure assessor, only with `--infra`; otherwise the first code assessor, for CI/CD and secrets |
| [rubric-llm.md](references/rubric-llm.md) | What to check where a language model is used: calls, prompts, evaluation, agents, search? | the assessor of a part with `"language_model": true` in the plan, nobody else |
| [assessor-guide.md](references/assessor-guide.md) | How to read, and in which format to answer? | all assessors and the bug finder |
| [verdict-rules.md](references/verdict-rules.md) | What is a finding, how serious is it, how large is the rework, what is already done well, and which verdict follows? | all assessors, the bug finder and the main session |
| [bug-guide.md](references/bug-guide.md) | What is a bug and how to look for one? | the bug finder, only with `--bugs` |
| [tools.md](references/tools.md) | What does each analyzer find, and what stays unchecked without it? | the main session |
| [report-template.md](report-template.md) | What does the report look like? | the main session |
| [scripts/](scripts) | Three commands: `scan_repo.py` lists the files and runs the analyzers, `assessment.py` writes the tasks, checks the results and derives the verdicts, `run_tests.py` builds the project and runs its tests on request. Their code lies in `scan/`, `assess/` and `common/` | the main session, as commands |

A new row with a sign in a rubric is picked up by itself, and so is a new topic in the table under "What
is already done well" of `verdict-rules.md`. For the rest `verdict-rules.md` and the scripts in
`scripts/assess/` state the same rules, so change both together.

## How to read a sign

`TST-A1` is the criterion "Tests" (`TST`), the level Adequate (`A`) and a number (`1`) that only tells
the signs apart: it does not rank them. The text of each sign is in the table of its criterion.

| Letter | Level | What the sign describes | What the answer means |
|---|---|---|---|
| `S` | Strong | What a very good project has | `yes` is good. `no` only means that the level is not Strong |
| `A` | Adequate | The minimum that should be there | `no` is a problem: the level falls to Needs Improvement |
| `N` | Needs Improvement | A concrete weakness | `yes` is a problem: the level falls to Needs Improvement |
| `M` | Missing | The main thing is not there at all | `yes` gives the lowest level, Missing |

One bad answer is enough, and good answers do not make up for it. The exact order of the rules is in
[verdict-rules.md](references/verdict-rules.md#signs-and-levels).

## Where the rubrics come from

Three inputs: a research report on assessing code, a research report on assessing infrastructure, both of
2026-12-23, and an in-house set of criteria for a code verdict and for readiness to work with AI agents.
The reports were treated as material. The figures quoted below were looked up in the primary sources on
2026-12-24 and 2026-12-25. The criteria for language models came later and have
[sources of their own](#criteria-for-language-models).

### Origin of each code criterion

| Code | From the research | From the in-house criteria | Added here |
|---|---|---|---|
| `BLD` | Criterion 1, without the parts that need a build | Reproducible local setup | |
| `IMG` | Parts of the infrastructure criteria on reproducibility, rights and supported versions | none | `IMG-S3`, `IMG-A1`, `IMG-N3`, `IMG-M1` |
| `TST` | Criterion 2 | Test design; test speed and reliability | `TST-M2`: visible without a run |
| `ARC` | Criterion 3 | Architecture; module boundary clarity; hidden coupling | `ARC-S4` |
| `CHG` | Criterion 4 | Code quality; SOLID and smells | The part of `CHG-N4` on rules that only a handler can call |
| `ERR` | Criterion 5 | none | `ERR-N3`, `ERR-N4` |
| `SEC` | Criterion 6 | Health data in logs | `SEC-S4`, `SEC-N4`, `SEC-N5` |
| `DEP` | Criterion 7 | Dependency versions | |
| `DAT` | Criterion 8 | none | `DAT-N4` |
| `CFG` | The code half of criterion 9 | none | `CFG-N3` |
| `CMP` | Criterion 10 | none | `CMP-N3` |
| `DOC` | Criterion 11 | Implementation documentation | |
| Licence filter | The gate before the criteria | Licences | The rule for private code without a `LICENSE` file |

The infrastructure rubric follows the twelve criteria of the infrastructure research. The in-house
section used here says nothing about infrastructure. Added here: `IAM-N2`, `PIP-N4`, `OBS-N2`, and the
mark that says what each file is for.

Both reports propose that the assessor answers closed questions and a rule derives the level. The sign
IDs, the five rules in `verdict-rules.md` and the severity conditions are ours.

### How well each criterion is supported

This says how well it is shown that the topic matters at all. The rubrics leave it out, because it does
not help an agent to assess a file. No level and no verdict depends on it.

| Code | Support | What the source says |
|---|---|---|
| `BLD` | medium | Of 2,500 Java projects, 30 to 44% built on any one JDK from version 8 up ([Sulír 2026](https://conf.researchr.org/details/ease-2026/ease-2026-journal-first/6/Local-Software-Buildability-across-Java-Versions)). The link to takeover cost is our inference |
| `IMG` | medium | Of 5,298 images that could be built in 2023, 72% could still be built less than two years later ([Malka 2026](https://arxiv.org/abs/2601.12811), a preprint). The link to takeover cost is our inference |
| `TST` | medium, sources disagree on coverage | Coverage was not related to defects after release in 100 open-source Java projects ([Kochhar 2017](https://doi.org/10.1109/tr.2017.2727062)), and was in two industrial ones ([Mockus 2009](https://doi.org/10.1109/esem.2009.5315981)) |
| `ARC` | medium, correlation only | In 1,252 projects at Google, a more complex architecture went with more work on bug fixes and less on features ([2025](https://par.nsf.gov/servlets/purl/10590984)) |
| `CHG` | medium for size, weak for the rest | None of 12 code smells raised effort once size and number of changes were taken into account, with six developers ([Sjøberg 2013](https://doi.org/10.1109/TSE.2012.89)). In five systems at least 3 to 23% of the inconsistent copies were faults ([Juergens 2009](https://arxiv.org/abs/1701.05472)) |
| `ERR` | strong for distributed systems, weaker for ordinary code | In five distributed systems 92% of catastrophic failures came from wrong handling of signalled errors ([Yuan 2014](https://www.eecg.utoronto.ca/~stumm/Papers/Yuan-OSDI-14.pdf)). OWASP [added the topic](https://owasp.org/Top10/2025/A10_2025-Mishandling_of_Exceptional_Conditions/) in 2025 |
| `SEC` | strong that it matters, weak that it can be found automatically | Broken access control is first in the [OWASP Top 10:2025](https://owasp.org/Top10/2025/0x00_2025-Introduction/) |
| `DEP` | medium | Of 75 commercial systems, those with outdated dependencies were four times as likely to have security issues ([Cox 2015](https://ericbouwers.github.io/papers/icse15.pdf)). Only vendors publish data on the cost of upgrades |
| `DAT` | weak, one old study | In ten applications, one elementary schema change went with 10 to 100 changed lines of code ([Qiu 2013](https://www.cs.ucdavis.edu/~su/publications/fse13-db-study.pdf)) |
| `CFG` | medium, indirect | Configuration started 31% of outages in a sample of Google postmortems ([SRE Workbook 2018](https://sre.google/workbook/postmortem-analysis/)). That is about changing settings, not about how code reads them |
| `CMP` | weak for unused code, none found for completeness | In one industrial system a quarter of the code never ran in two years ([Eder 2012](https://wwwbroy.in.tum.de/publ/papers/ICSE12Hauptmann.pdf)) |
| `DOC` | medium, from surveys | A survey of practitioners ([Aghajani 2020](https://www.inf.usi.ch/faculty/lanza/PUBS/P/Agha2020a.pdf)) |
| Licence filter | medium, from a vendor | 68% of 947 commercial codebases audited in 2024 and 2025 had licence conflicts ([OSSRA 2026](https://assets.blackduck.com/image/upload/rep-ossra.pdf)) |
| `IAC` | medium | The Terraform lock file covers providers, not remote modules ([HashiCorp](https://developer.hashicorp.com/terraform/language/files/dependency-lock)) |
| `ENV` | weak statistics, costly mistakes | CLI workspaces are not meant for this isolation ([HashiCorp](https://developer.hashicorp.com/terraform/cli/workspaces)) |
| `SCR` | strong | 8.5% of public and private container images in one study held secrets ([Dahlmanns 2023](https://arxiv.org/abs/2307.03958)) |
| `IAM` | medium | None of ten Kubernetes scanners covered more than 40% of RBAC ([Krieger 2026](https://arxiv.org/abs/2606.24438)) |
| `NET` | medium | A `NetworkPolicy` needs a controller that implements it ([Kubernetes](https://kubernetes.io/docs/concepts/services-networking/network-policies/)) |
| `PIP` | strong | In March 2025 changed tags of one action hit more than 23,000 repositories ([advisory](https://github.com/advisories/GHSA-mrrh-fwg8-r2c3)). 16.2% of the repositories that use third-party actions pin them ([NDSS 2026](https://www.ndss-symposium.org/wp-content/uploads/2026-f483-paper.pdf)) |
| `REL` | strong | 37% of a sample of Google postmortems began with a new binary ([SRE Workbook 2018](https://sre.google/workbook/postmortem-analysis/)). 22.4% of 152 serious incidents of one Microsoft service were closed by rollback ([Ghosh 2022](https://www.microsoft.com/en-us/research/wp-content/uploads/2022/09/3542929.3563482.pdf)) |
| `AVL` | medium | A single point of failure contributed to 8% of 2,051 Azure incidents ([AutoARTS 2023](https://www.usenix.org/system/files/atc23-dogga.pdf)) |
| `BAK` | weak statistics, costliest mistake | In 2017 a hosting company had a backup job, and its bucket was empty when it was needed ([postmortem](https://about.gitlab.com/blog/postmortem-of-database-outage-of-january-31/)). Defaults: [`aws_db_instance`](https://github.com/hashicorp/terraform-provider-aws/blob/main/website/docs/r/db_instance.html.markdown), [Kubernetes volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/) |
| `OBS` | strong | A missing alert was the most common factor in 2,051 Azure incidents, 34% ([AutoARTS 2023](https://www.usenix.org/system/files/atc23-dogga.pdf)) |
| `MIG` | weak statistics | Schema changes are a major source of risk in a deploy ([DORA](https://dora.dev/capabilities/database-change-management/), a vendor study) |
| `EOL` | strong | 31% of breaches began with an exploited vulnerability ([DBIR 2026](https://www.verizon.com/business/resources/executivebriefs/2026-dbir-executive-summary.pdf), a vendor study) |

| `LLM` | medium for how common it is, none on the cost | Of 100 open-source applications with search for a model, 77% had more than three types of defects ([Shao 2024](https://arxiv.org/abs/2407.05138)). In 692 projects 44% took an answer without a fixed structure ([2026](https://arxiv.org/abs/2605.22976), a preprint) |
| `PRM` | weak | Of the commits that changed a prompt in 243 repositories, 21.9% said so, and 15 changes put a contradiction into it ([Tafreshipour 2025](https://arxiv.org/abs/2412.17298)) |
| `EVL` | medium for how rare it is, advice for the rest | Of 157 open-source agents, 78 had evaluations, benchmarks or attack tests ([2026](https://arxiv.org/abs/2609.17698), a preprint). In 439 applications about 1% of the tests concerned prompts ([Hasan 2025](https://arxiv.org/abs/2509.19185)) |
| `AGT` | weak statistics, sources agree | Known defences against injected instructions give no guarantee, so what an agent can do has to be limited ([Beurer-Kellner 2025](https://arxiv.org/abs/2506.08837)). OWASP lists it as [excessive agency](https://owasp.org/www-project-top-10-for-large-language-model-applications/) |
| `RAG` | medium for how common it is, none on the cost | Of the same 100 applications 45% searched imprecisely, and in 8% entries overwrote each other ([Shao 2024](https://arxiv.org/abs/2407.05138)) |

The evidence comes from large clouds and open-source code. That it carries over to small commercial
projects is not proven.

### Where the inputs disagree

| Topic | In-house criteria | Research | Decision |
|---|---|---|---|
| SOLID and smells | Scored | Drop: one experiment on SOLID, and no smell raised effort beyond size and number of changes | Not scored and not reported by name, because a principle is judged differently from run to run. Their consequences are signs of `CHG` and `ARC`. The one experiment speaks for SOLID: 100 data scientists understood ML code better with it ([Cabral 2024](https://arxiv.org/abs/2402.05337)). It did not measure defects or effort |
| Maintainability | Scored | A result of the other criteria; scoring it counts a problem twice | Not scored |
| Readiness for AI agents | Six criteria | No scale is validated, and nearly all signs belong to other criteria | A derived note without a level. All six questions are kept |
| File for agents (`CLAUDE.md` or similar) | Its presence is a criterion | Studies disagree on the benefit | A fact. Its absence lowers nothing |
| Test speed and reliability | A criterion | Visible only when tests are run several times | "Insufficient data". Risk signs are in `TST-S3` and `TST-N3` |
| Repository management | A criterion | Studies of hygiene scores disagree | Facts without a level |
| Licences | Together with versions | A separate gate | A separate filter with three outcomes |
| Failure handling, data, configuration, completeness | Absent | Needed | Added as `ERR`, `DAT`, `CFG`, `CMP` |
| Verdict | keep, rework, rewrite, each with evidence | The same, with rework as the default and proof for rewrite | The same words, the rules of the research |

The two reports also disagree with each other:

| Topic | Code report | Infrastructure report | Decision |
|---|---|---|---|
| Missing | The thing is needed and a recorded search did not find it | Absence must be proven by the files | The stricter rule, for both rubrics |
| Compromised Trivy releases | 0.69.4 | 0.69.4 to 0.69.6 | The [advisory](https://github.com/aquasecurity/trivy/security/advisories/GHSA-69fq-xp46-6x23) confirms the second |

### Criteria for language models

Neither report covered them. The sources were read on 2026-12-29, mostly the passages behind a sign and
not the whole text. Three kinds of support:

| Support | Signs |
|---|---|
| Found in projects by a study | `LLM-S1`, `LLM-A1`, `LLM-N2`, `PRM-S2`, `PRM-N3`, `EVL-M1`, `AGT-N1`, `RAG-S1`, `RAG-A3`, `RAG-N3` |
| Advice of AWS ([generative AI](https://docs.aws.amazon.com/wellarchitected/latest/generative-ai-lens/generative-ai-lens.html), [agents](https://docs.aws.amazon.com/wellarchitected/latest/agentic-ai-lens/agentic-ai-lens.html)), OWASP or Anthropic ([evaluation](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents), [retired models](https://docs.claude.com/en/docs/about-claude/model-deprecations)), without measurements | `LLM-S2`, `LLM-A2`, `LLM-N3`, `PRM-S3`, `PRM-A1`, `EVL-S1`, `EVL-S2`, `EVL-S3`, `EVL-A1`, `EVL-A2`, `EVL-N1`, `AGT-S1`, `AGT-S2`, `AGT-A1`, `AGT-A2`, `AGT-A3`, `AGT-N2`, `AGT-M1`, `RAG-N1` |
| Ours, by analogy with the other rubrics or from one real project | `LLM-S3`, `LLM-N1`, `LLM-M1`, `PRM-S1`, `PRM-N1`, `PRM-N2`, `PRM-M1`, `EVL-N2`, `RAG-S2`, `RAG-A1`, `RAG-A2`, `RAG-N2`, `RAG-M1` |

Where these sources disagree:

| Topic | Positions | Decision |
|---|---|---|
| `temperature` is not set | A study counts it as a bad practice; some newer models accept only the default | Not a defect |
| A model name without an exact version | The same study counts it as a bad practice; an exact version is retired one day too | A fact. What matters is whether `EVL` would notice a change |
| A filter against injected instructions | AWS: refine it until attacks fail. Beurer-Kellner: no filter gives a guarantee | Its absence is no defect if the tools can do no harm, and a filter alone is no protection |
| How to split documents | Shao names splitting by a number of characters as a cause of defects; another study, known only from a summary, finds it often as good | Not a defect |
| A catalogue of prompts | AWS: a service of its own | Git is enough |

- **An absent evaluation rules out `keep`**, by a decision of the architect. It works like `TST`, and
  only where a model answers in a critical scenario. An assessor could have avoided it with "not found in
  this repository", so `cannot tell` needs the file that names another place, and the script checks that.
- **The plan has to say which part uses a model.** The script looks for common libraries and addresses.
  That list is never complete, so it only asks the question: if the plan is silent about such files,
  `prepare` stops.
- **Not taken:** several regions, load, most advice on cost, private networks, guardrails as a duty. The
  files do not show them, or they do not hinder maintenance. The advice of AWS often leads to its own
  services; the signs do not.

### What was changed in the research and why

- **No build and no run without a yes.** The research lets "keep" rest on a passed build. The skill
  builds only after the person agreed, so `keep` carries the build and the tests as a condition until
  they passed, and never has high confidence.
- **Blocker "no named requirement"** applied to every rewrite. A platform without an upgrade path or lost
  sources need no such requirement, so B7 now applies to R1 only.
- **A proven cause with an open blocker** led to "insufficient data" in most cases. Consumers and
  behaviour are rarely known from files, so nearly every such component would end there. Now it is
  `rework` with the mark "rewrite candidate" and questions.
- **"Small with a clear contract"** was a cause by itself. Now findings must also touch nearly all of the
  component, as the infrastructure report requires.
- **"A ready product does the job"** was a cause in one place and a question to the owner in another. A
  library or a platform feature stays a cause (R5). Buying a product is a question.
- **Secrets** had one owner, the infrastructure agent. Now the place decides: application source belongs
  to `SEC`, everything else to `SCR`.
- **Delivery** moved from the code criterion to the infrastructure rubric.

Changed after the first check on the test repository (`evals/assess-repo/`):

- **One owner for a defect.** Up to four agents described the same defect, and 19 of 70 findings had to
  be merged. Now the part where it is fixed writes the finding, and the others refer to it.
- **Severity.** More than half of the findings were "high", so the order of work was lost. "High" now
  needs a failure in ordinary use. Absent tests are "medium", and `keep` requires `TST` at Adequate or
  better instead.
- **End of support.** The rubric asked for a dated source, and there was none, so two runs disagreed on
  `DEP` and `EOL`. Now the dates come from one table, downloaded for each run.

Changed after the second check:

- **A defect lowers the level only where it is fixed.** A clean library got `rework` in both runs,
  because the release ignores failing tests.
- **One defect does not refute another.** The reviewer rejected a true finding about payments, because a
  missing column hid its effect. Rejected findings that were critical or high are now named in the
  report.

Changed after the first run on a real system (one product, 60,000 lines of source, 19 agents), at the
request of its architect:

- **The question.** 27 of 67 findings were about single failures and only 6 about architecture, because
  severity followed the harm to a user. Now a finding is what a new team pays for or what cannot wait,
  and severity follows from that. A single wrong behaviour goes into `noticed`. Bugs are searched for
  only on request, by an agent of their own, and change no verdict. `ERR-N1` and `ERR-N2` now ask for a
  habit or a loss.
- **Parts.** Nine code assessors read by module and by layer. A third of what they read had been read by
  another one, and a separate agent was needed for the links. Now a part is a business function through
  all its layers, there are at most three, and the part `system` is gone. The build, dependencies and
  documents are assessed once for the project.
- **Infrastructure only on request** (`--infra`), because it is often a question of its own. The build,
  Docker, dependencies, documents, CI/CD and leaked secrets are looked at in every run: they belong to
  the repository itself, and a leak cannot wait. For that the signs on Docker left the infrastructure
  criteria and became `IMG` in the code rubric. Release and rollback stay with the infrastructure,
  because they depend on the environment that a version goes to.
- **One reviewer**, for the claims on which a verdict rests. The rest is marked "quote checked".
- **Reading by risk.** Critical scenarios and links are read in full, the rest is searched.
- **Size of the rework.** The names and borders of the three sizes are ours. They follow from what a fix
  touches, without a number that would need a source. The number of files is shown next to them.
- **Only the last commit.** The git history is not read, so no sign, scanner or fact depends on it any
  more.
- **Lines, not only files.** "15 files" says little about the work, so a fix names the lines that it
  changes, and the report opens with a bar of the code: what changes before new features, what can wait,
  what stays. The first bar leaves the tests out, because many tests make the share look small. The lines
  are an estimate of the agents; no source says how exact such estimates are.
- **Medium needs a named change.** In the run on a real project a retry without a pause, which a person
  undoes by pressing Retry, came out medium. Now medium needs an ordinary change that goes wrong or takes
  clearly longer, and a failure that loses nothing and is undone with one action stays low.
- **Unknown is never good.** A review of the scripts showed ways to a good verdict without evidence: a
  question without an answer, a file opened for one line, tests of another folder, a serious finding that
  no reviewer confirmed, a blocker nobody mentioned. Now each of them is unknown: it becomes a condition
  of `keep`, keeps the blocker open, or gives "insufficient data".
- **A merge never improves a verdict.** Two findings on one defect are merged so that it is counted once.
  A second review of the scripts found that a serious finding could disappear in a small one, in a bug,
  or in a part outside of the main scenario, and `keep` was left. The script now refuses such a merge and
  gives the reason.
- **A failure of ours is not a failure of the project.** The same review found builds and tests that
  failed because of the skill: a database that was not ready yet, packages or new files that were not
  copied, a mistake in the typed command. The result now names each of these.
- **Settings of the assessed repository are never given to git.** They can start programs, and a list of
  dangerous settings is never complete.
- **Coverage** is read if a report exists. The sources disagree on what it says about defects, so it
  chooses what to read first and lowers no level.

Changed after the first run of that version on a real system, at the request of its architect:

- **Copies that agree are no defect.** The hand-written copy of an API on the interface and the server
  came out as the first reason for a rework, though both sides agreed and everything worked. Now
  `ARC-N3` asks for a difference. Copies in two programs that agree are not mentioned at all: these are
  separate applications, often of different teams, and telling each other about a change is their
  matter, not a defect in the code.
- **An accepted limit is a fact.** Two tabs of the one person who may edit a draft can overwrite each
  other. The documents said so and why nobody guards against it, but the finding still came out medium.
  Now a limit with a reason that the code confirms is no defect, unless it is critical or high or
  concerns data of others, secrets or money.
- **A wrong sentence in a document is low.** One finding joined two contradictions: a harmless one about
  the first start, and one about a check that the code does not make. It came out medium because of the
  second and showed the place of the first. Now such a contradiction is medium only if following it
  loses data, breaks a release or stops the start, faults with different consequences are separate
  findings, and the place behind the severity comes first.
- **What is already done well.** Every assessor wrote down what came to mind, so nothing general was
  said about architecture or the validation of input. Now eight fixed topics follow from the answers,
  and up to three other strengths of a part need a place and a use. `ARC-S4` and `SEC-S4` were added for
  it.
- **The build and the tests are offered.** The person learned from the report that nothing had been run.
  Now the plan always asks, with the exact commands. The script starts a database of its own on a free
  port, as for a separate worktree, and leaves settings files out that are not committed.
- **The check of dependencies is offered.** The report asked the team what `npm audit` shows, although
  the machine could have answered. Now the plan asks for a permission, for each language with the
  command and with what leaves the machine. The way that sends nothing comes first.
- **Charts that can be read.** The bar of characters needed twelve lines of explanation, and the table
  of levels said neither what a topic asks nor where the weak places are. Now a script draws two charts,
  the lines of code and the problems by severity, and the grades are a coloured table with a question
  for each topic. The charts are files of their own, because a picture inside the text of a Markdown
  file is often removed. The second bar, with the tests, is gone: it said nearly the same.
- **Plain words.** The plan came before the list of defects and named them by ID, which nobody could
  read. Now each row of the plan says what goes wrong and what to do, and the ID stands in brackets. The
  report opens with a table of the codes, so that nobody has to guess what the letters of an ID mean,
  and a script checks that it stands before the first ID.

### Check of the figures

Confirmed in the text or abstract of the source: Sulír 2026, Malka 2026 (3,836 of 5,298), Kochhar 2017,
Mockus 2009, Sjøberg 2013, Juergens 2009, Yuan 2014, Cox 2015, Google 2025, Qiu 2013, Eder 2012, Aghajani
2020 (the survey, not a figure), OWASP 2025, OSSRA 2026, SRE Workbook, AutoARTS 2023, Ghosh 2022,
Dahlmanns 2023, Krieger 2026 (the 40% limit), DBIR 2026, the `tj-actions` advisory, and the HashiCorp,
Kubernetes and GitHub pages.

Corrected: the infrastructure report gives 16.2% of 338,812 repositories as pinning third-party actions.
In [the paper](https://www.ndss-symposium.org/wp-content/uploads/2026-f483-paper.pdf) the base is the
233,124 repositories that use such actions.

Keep in mind when quoting:

- Kochhar, Mockus and Sjøberg were checked by abstract only, or by abstract and one passage.
- Sjøberg had six developers, Eder one system, Juergens five systems, Qiu ten applications. Google 2025
  shows a correlation.
- OSSRA, DBIR and DORA come from vendors. OSSRA audits many companies before a sale, which is not an
  average sample.
- Figures of the research that are not quoted here were not checked.
- Old studies (2009 to 2015) support only the "why" of a criterion, never a level or a verdict. Where one
  old study stands alone (`DAT`, `CMP`), the evidence is called weak; for size (`CHG`), medium.

The figures on language models were found in the text or abstract of the source, except the shares for
`LLM-A1` and `LLM-N2`: the study describes these defects, but no share was found for them.

### Not proven

- The borders between levels, the choice of signs, the severity conditions, the sizes of rework and the
  verdict rules. No published scale was validated against the cost of a takeover.
- **The present version as a whole.** Two runs with agents were finished on one real system. The second
  had the criteria for language models, the search for bugs, and the build and the tests with a database
  in a container. Nobody compared its findings with a list of known defects, and the form of the report
  changed after it.
- That two runs give the same level on real projects. The version before that change agreed on 43 of 45
  levels and on every verdict in two runs on the small test repository. That says nothing about the
  present version, a large repository or another language.
- **The criteria for language models.** One run with agents answered them, on one real project without
  RAG. The part with the model gets 42 signs more. If it is the first part and there is no `--infra`, its
  assessor also has the setup of the project, as in that run, and nobody has measured whether the answers
  stay careful.
- That evidence from Java, large clouds and open-source code holds for other stacks and small teams.
