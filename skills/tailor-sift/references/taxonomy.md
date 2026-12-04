# Taxonomy: categories, tracks, ids and granularity

Consistent naming is what lets a catalog be compared across runs and matched against job ads. Use these defaults unless the person's career needs something else.

## Categories

Set `category` to one of these ids. `tailor.py render` shows them in this order. A custom category is allowed when a cluster of skills doesn't fit (for example `telephony` for a VoIP engineer); declare it in the top-level `categories` list to control its title and position.

| id | Title | Examples |
|---|---|---|
| `languages` | Programming languages | Java, TypeScript, C++, SQL, Bash |
| `backend` | Backend frameworks and libraries | Spring Boot, Django, Express.js, Hibernate |
| `frontend` | Frontend | Angular, React, RxJS, Tailwind CSS, i18n |
| `mobile` | Mobile | Native iOS (Swift), Android, Flutter |
| `architecture` | Architecture and design | Microservices, multi-tenant SaaS, event-driven design, legacy modernization |
| `data` | Data and persistence | PostgreSQL, Redis, schema migrations, analytics pipelines |
| `messaging` | Messaging and real time | Kafka, MQTT, WebSocket/STOMP, gRPC |
| `integrations` | Third-party integrations and APIs | Stripe, Salesforce APIs, OAuth provider integrations, webhooks |
| `ai-ml` | AI and machine learning | LLM integration, agent design, audio ML, PyTorch |
| `systems` | Embedded and systems programming | Firmware, homebrew, memory management, networking stacks |
| `graphics` | Graphics and games | OpenGL, shaders, game engines |
| `security` | Security and identity | JWT, OAuth 2, PKI, vulnerability scanning |
| `testing` | Testing and quality | JUnit, Playwright, coverage, fault injection |
| `tooling` | Build, tooling and developer experience | Maven, Gradle, linters, code generators, IDE extensions |
| `devops` | DevOps, cloud and operations | Docker, Kubernetes, CI/CD, AWS, monitoring |
| `domain` | Business domains | Payments, CRM, telephony contact centers, healthcare |
| `leadership` | Leadership, collaboration and communication | Code review, maintainership, mentoring, technical writing |

## Tracks

Tracks are role profiles used to filter the catalog for a specialized CV (`tailor.py query --track BE`). A skill can belong to several tracks. The defaults:

| id | Name |
|---|---|
| BE | Backend |
| FE | Frontend |
| FS | Full stack |
| MOB | Mobile |
| DATA | Data |
| AI | AI / ML |
| OPS | DevOps / platform |
| SEC | Security |
| EMB | Embedded / systems |
| INT | Integrations |
| QA | Quality / testing |
| LEAD | Leadership |

Add a custom track when the person has a distinct specialty they could apply for, such as `RTC` (VoIP, telephony, WebRTC), `GAME`, `PAY` (payments) or `GIS`. The `tracks` list in skills.json replaces the defaults, so copy the defaults you still want.

## Ids, names, versions, aliases

- **id**: lowercase kebab-case, derived from the canonical name and stable across runs, so downstream tools and `tailor.py diff` can follow a skill over time. Examples: `spring-boot`, `cpp` for C++, `csharp` for C#, `dotnet`, `nodejs`, `postgresql`, `github-actions`, `asterisk-agi`.
- **name**: the canonical display name, spelled the way job ads write it: "PostgreSQL", "Node.js", "GitHub Actions".
- **versions**: the range the evidence shows, such as "2.3 to 4.1" or "14 to 21". This is often the most convincing detail on a CV.
- **aliases**: the other spellings and abbreviations job ads use ("Postgres", "K8s", "Golang", "JS"). They drive `query --jd` matching, so add the obvious ones. Don't give the same alias to two skills. Avoid aliases that are common English words unless they are spelled distinctively.

## Granularity

- **Split** when a recruiter would search for the parts separately, or when proficiency differs: Spring Boot, Spring Security and Spring Cloud are separate skills; "Spring" alone is too coarse.
- **Group** minor libraries that aren't CV-worthy alone into one entry with a list-style name, such as "Caching: Caffeine, Ehcache, Guava" or "Document export: Apache POI, iText".
- **Capabilities are skills.** "Major framework migrations", "Legacy modernization", "Multi-tenant SaaS architecture", "Performance optimization on constrained hardware", "Release management" are often the most valuable lines on a senior CV. Give them evidence like any other skill.
- **Domains** go under `domain`, scored the same way: years in the domain, depth of domain logic built, impact.
- **Leadership and collaboration** need traces too: merged reviews, maintainer activity, release tags, docs, ADRs, shared repositories where juniors' work was reviewed. Without traces, use `self-reported`.
- **Size**: a 5-10 year career usually yields 60-200 skills. Fewer than 40 usually means things were lumped together; more than 250 usually means libraries were listed one by one.

## Typical canonical names

| Prefer | Not |
|---|---|
| JavaScript, TypeScript | JS, TS (keep these as aliases) |
| Node.js | Node, NodeJS |
| PostgreSQL | Postgres, PG |
| Kubernetes | K8s |
| Go | Golang (alias) |
| C++ (id `cpp`) | CPP |
| C# (id `csharp`) | CSharp |
| .NET (id `dotnet`) | dotnet |
| Spring Boot | SpringBoot, Spring-Boot |
| GitHub Actions | GH Actions |
| REST API design | REST, RESTful (aliases) |
