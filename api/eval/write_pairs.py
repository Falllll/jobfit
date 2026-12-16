"""One-off writer for the eval pairs (kept so the fixtures can be regenerated and diffed)."""

from pathlib import Path

NOTE = "draft labels, not reviewed by owner"
PAIRS = {}

PAIRS["01_backend_python"] = dict(
    cv="""Ari Testwell
Backend Engineer
Experience
Backend Engineer, Bluefin Payments (fictional), Jan 2022 - Present
- Built REST APIs in Python with FastAPI and SQLAlchemy on Postgres.
- Ran Celery workers on Redis for settlement jobs.
- Wrote pytest suites and kept coverage above 85%.
Software Developer, Pinecrest Media (fictional), 06/2019 - 12/2021
- Maintained Django apps and Docker images; deployed with GitHub Actions.
Skills
Python, FastAPI, Django, PostgreSQL, Redis, Celery, Docker, Git, Linux
""",
    jd="""Python Backend Engineer - Quayside Ledger (fictional)
We run accounting APIs for small businesses.
Requirements
- 3+ years of professional Python
- FastAPI or Django
- PostgreSQL, including schema design and migrations
- Docker
- Writing automated tests with pytest
Nice to have
- Kafka
- AWS
- Experience with payments or accounting software
""",
    requirements=[
        ("Python", "must"),
        ("FastAPI or Django", "must"),
        ("PostgreSQL schema design and migrations", "must"),
        ("Docker", "must"),
        ("Automated tests with pytest", "must"),
        ("Kafka", "nice"),
        ("AWS", "nice"),
        ("Payments or accounting software experience", "nice"),
    ],
    required_years=3,
    cv_skills=[
        "Python",
        "FastAPI",
        "Django",
        "PostgreSQL",
        "Redis",
        "Celery",
        "Docker",
        "Git",
        "Linux",
        "SQLAlchemy",
        "REST",
        "pytest",
        "GitHub Actions",
    ],
)

PAIRS["02_frontend_react"] = dict(
    cv="""Bea Fixture
Frontend Developer
Experience
Frontend Developer, Lantern Health (fictional), March 2021 - Present
- Built a patient portal in React and TypeScript with Next.js.
- Styled components with Tailwind CSS; tested with Jest and Playwright.
- Improved Lighthouse performance from 61 to 94.
Junior Web Developer, Orchard Prints (fictional), 2019 - 2021
- Built pages with HTML, CSS and jQuery.
Skills
JavaScript, TypeScript, React, Next.js, Redux, Tailwind CSS, Jest, Figma
""",
    jd="""Senior Frontend Engineer (React) at Driftwood Travel (fictional)
What you will do: own the booking flow, work closely with design.
What we need:
* 4+ years building web front ends
* React with TypeScript
* State management (Redux or similar)
* Testing with Jest and an end-to-end tool such as Cypress or Playwright
* Accessibility (WCAG) knowledge
Bonus: Next.js, GraphQL, design tooling like Figma
""",
    requirements=[
        ("React with TypeScript", "must"),
        ("State management (Redux or similar)", "must"),
        ("Testing with Jest and Cypress or Playwright", "must"),
        ("Accessibility (WCAG)", "must"),
        ("Next.js", "nice"),
        ("GraphQL", "nice"),
        ("Figma", "nice"),
    ],
    required_years=4,
    cv_skills=[
        "JavaScript",
        "TypeScript",
        "React",
        "Next.js",
        "Redux",
        "Tailwind CSS",
        "Jest",
        "Figma",
        "Playwright",
        "HTML",
        "CSS",
        "jQuery",
        "Performance Optimization",
    ],
)

PAIRS["03_data_engineer"] = dict(
    cv="""Cal Placeholder
Data Engineer
Experience
Data Engineer, Meadow Grocers (fictional), Feb 2020 - Present
- Built batch pipelines in PySpark and scheduled them with Airflow.
- Modelled the warehouse in Snowflake with dbt.
- Wrote SQL for finance dashboards in Looker.
Analyst, Harbourline Insurance (fictional), 2017 - 2020
- Automated Excel reports with Python and pandas.
Skills
Python, SQL, Apache Spark, Apache Airflow, dbt, Snowflake, pandas, Git
""",
    jd="""Data Engineer, Analytics Platform - Kestrel Mobility (fictional)
Responsibilities: build and run our data pipelines, partner with analysts.
Must have
- Strong SQL
- Python for data processing
- Workflow orchestration with Airflow or Dagster
- Experience with a cloud data warehouse (Snowflake, BigQuery or Redshift)
- 3 years in data engineering
Preferred
- dbt
- Kafka or another streaming tool
- Terraform
""",
    requirements=[
        ("Strong SQL", "must"),
        ("Python for data processing", "must"),
        ("Airflow or Dagster orchestration", "must"),
        ("Cloud data warehouse (Snowflake, BigQuery or Redshift)", "must"),
        ("dbt", "nice"),
        ("Kafka or another streaming tool", "nice"),
        ("Terraform", "nice"),
    ],
    required_years=3,
    cv_skills=[
        "Python",
        "SQL",
        "Apache Spark",
        "Apache Airflow",
        "dbt",
        "Snowflake",
        "pandas",
        "Git",
        "Looker",
        "ETL",
        "Data Warehousing",
    ],
)

PAIRS["04_ml_engineer"] = dict(
    cv="""Dee Example
Machine Learning Engineer
Experience
ML Engineer, Thistle Search (fictional), 08/2021 - Present
- Trained ranking models in PyTorch and served them behind FastAPI.
- Built a RAG prototype with embeddings stored in pgvector.
- Tracked experiments with MLflow.
Data Scientist, Copperleaf Retail (fictional), 2018 - 2021
- Built demand forecasts with scikit-learn and XGBoost.
Skills
Python, PyTorch, scikit-learn, Hugging Face, NumPy, pandas, SQL, Docker
""",
    jd="""Machine Learning Engineer - Saltmarsh Books (fictional)
Requirements:
- Python and PyTorch
- Experience shipping NLP models (transformers, Hugging Face)
- Retrieval and ranking: embeddings, vector search
- Docker and model serving
Nice to have:
- MLflow or Weights & Biases
- Kubernetes
- Statistics and A/B testing
""",
    requirements=[
        ("Python and PyTorch", "must"),
        ("Shipping NLP models (transformers, Hugging Face)", "must"),
        ("Embeddings and vector search for retrieval and ranking", "must"),
        ("Docker and model serving", "must"),
        ("MLflow or Weights & Biases", "nice"),
        ("Kubernetes", "nice"),
        ("Statistics and A/B testing", "nice"),
    ],
    required_years=None,
    cv_skills=[
        "Python",
        "PyTorch",
        "scikit-learn",
        "Hugging Face",
        "NumPy",
        "pandas",
        "SQL",
        "Docker",
        "FastAPI",
        "RAG",
        "Embeddings",
        "pgvector",
        "MLflow",
        "XGBoost",
        "Machine Learning",
    ],
)

PAIRS["05_devops"] = dict(
    cv="""Eli Sampleton
Platform Engineer
Experience
Platform Engineer, Ironbark Logistics (fictional), May 2020 - Present
- Ran 40 services on Kubernetes (EKS) with Helm charts.
- Wrote Terraform for AWS networking, RDS and S3.
- Set up Prometheus and Grafana alerting; on-call rotation lead.
Systems Administrator, Fernhill College (fictional), 2016 - 2020
- Managed Ubuntu servers with Ansible and Bash scripts.
Skills
Kubernetes, Terraform, AWS, Docker, Helm, Prometheus, Grafana, Ansible, Bash, Linux
""",
    jd="""Senior DevOps Engineer at Cobblestone Energy (fictional)
About the role: keep our platform fast, safe and boring.
Requirements
- 5+ years in DevOps, SRE or platform roles
- Kubernetes in production
- Infrastructure as code with Terraform
- AWS or Google Cloud
- CI/CD pipelines (GitLab CI or GitHub Actions)
- Observability: Prometheus, Grafana or Datadog
Nice to have
- Go or Python scripting
- Security hardening (CIS benchmarks)
""",
    requirements=[
        ("Kubernetes in production", "must"),
        ("Terraform infrastructure as code", "must"),
        ("AWS or Google Cloud", "must"),
        ("CI/CD pipelines (GitLab CI or GitHub Actions)", "must"),
        ("Observability with Prometheus, Grafana or Datadog", "must"),
        ("Go or Python scripting", "nice"),
        ("Security hardening (CIS benchmarks)", "nice"),
    ],
    required_years=5,
    cv_skills=[
        "Kubernetes",
        "Terraform",
        "AWS",
        "Docker",
        "Helm",
        "Prometheus",
        "Grafana",
        "Ansible",
        "Bash",
        "Linux",
        "Amazon S3",
    ],
)

PAIRS["06_mobile"] = dict(
    cv="""Fen Mockwell
Mobile Developer
Experience
Mobile Developer, Brightwater Fitness (fictional), 2021 - Present
- Built the iOS and Android app in Flutter and Dart.
- Integrated Firebase auth, Firestore and push notifications.
Android Developer, Tollgate Parking (fictional), 2018 - 2021
- Wrote Kotlin apps; consumed REST APIs; published to Google Play.
Skills
Flutter, Dart, Kotlin, Firebase, REST, Git, Figma
""",
    jd="""Mobile Engineer (React Native) - Juniper Pets (fictional)
Requirements
- 3+ years building mobile apps
- React Native with TypeScript
- Publishing to the App Store and Google Play
- Consuming REST or GraphQL APIs
Nice to have
- Swift or Kotlin native modules
- Firebase
- Jest
""",
    requirements=[
        ("React Native with TypeScript", "must"),
        ("Publishing to the App Store and Google Play", "must"),
        ("Consuming REST or GraphQL APIs", "must"),
        ("Swift or Kotlin native modules", "nice"),
        ("Firebase", "nice"),
        ("Jest", "nice"),
    ],
    required_years=3,
    cv_skills=["Flutter", "Dart", "Kotlin", "Firebase", "REST", "Git", "Figma"],
)

PAIRS["07_java_spring"] = dict(
    cv="""Gus Dummyfield
Java Developer
Experience
Senior Java Developer, Marlpit Bank (fictional), 01/2018 - Present
- Designed microservices in Java 17 with Spring Boot and Hibernate.
- Ran messaging on Kafka and RabbitMQ; Oracle and PostgreSQL databases.
- Wrote JUnit tests; Jenkins pipelines; code reviews for 6 engineers.
Java Developer, Stonebridge Telecom (fictional), 2014 - 2017
- Maintained a Spring MVC billing system on Oracle.
Skills
Java, Spring Boot, Hibernate, Kafka, PostgreSQL, Oracle, JUnit, Jenkins, Docker
""",
    jd="""Lead Java Engineer, Payments Core - Gullwing Finance (fictional)
Must-haves:
1. 7+ years with Java
2. Spring Boot microservices
3. Event-driven systems with Kafka
4. Relational databases (PostgreSQL or Oracle)
5. Mentoring and code reviews
Pluses:
- Kubernetes
- Domain-driven design
- Experience in banking or payments
""",
    requirements=[
        ("Java", "must"),
        ("Spring Boot microservices", "must"),
        ("Event-driven systems with Kafka", "must"),
        ("Relational databases (PostgreSQL or Oracle)", "must"),
        ("Mentoring and code reviews", "must"),
        ("Kubernetes", "nice"),
        ("Domain-driven design", "nice"),
        ("Banking or payments experience", "nice"),
    ],
    required_years=7,
    cv_skills=[
        "Java",
        "Spring Boot",
        "Hibernate",
        "Kafka",
        "RabbitMQ",
        "PostgreSQL",
        "Oracle Database",
        "JUnit",
        "Jenkins",
        "Docker",
        "Microservices",
        "Code Review",
        "Spring",
    ],
)

PAIRS["08_go_sre"] = dict(
    cv="""Hal Notreal
Site Reliability Engineer
Experience
SRE, Quillon Streaming (fictional), Apr 2022 - Present
- Wrote Go services for traffic routing; gRPC between services.
- Ran PostgreSQL and Redis on GKE; incident commander for P1 outages.
Backend Developer, Marigold Games (fictional), 2019 - 2022
- Built Node.js game servers with WebSockets.
Skills
Go, gRPC, Kubernetes, Google Cloud, PostgreSQL, Redis, Node.js, OpenTelemetry
""",
    jd="""Site Reliability Engineer - Ravenscar Media (fictional)
Requirements
- Go or Rust for production services
- Kubernetes and Google Cloud
- Incident response and postmortems
- Distributed tracing (OpenTelemetry)
- 3+ years in SRE or backend roles
Nice to have
- Terraform
- Kafka
""",
    requirements=[
        ("Go or Rust for production services", "must"),
        ("Kubernetes and Google Cloud", "must"),
        ("Incident response and postmortems", "must"),
        ("Distributed tracing (OpenTelemetry)", "must"),
        ("Terraform", "nice"),
        ("Kafka", "nice"),
    ],
    required_years=3,
    cv_skills=[
        "Go",
        "gRPC",
        "Kubernetes",
        "Google Cloud",
        "PostgreSQL",
        "Redis",
        "Node.js",
        "OpenTelemetry",
        "WebSockets",
    ],
)

PAIRS["09_qa_automation"] = dict(
    cv="""Ivy Stubbs
QA Automation Engineer
Experience
QA Automation Engineer, Wrenfield Insurance (fictional), 2020 - Present
- Built UI test suites with Playwright and TypeScript.
- API tests with Postman and pytest; ran them in GitLab CI.
- Logged and triaged defects in Jira.
Manual Tester, Bramble Games (fictional), 2018 - 2020
- Wrote test plans and exploratory test charters.
Skills
Playwright, Selenium, TypeScript, Python, pytest, Postman, Jira, GitLab CI
""",
    jd="""QA Automation Engineer - Lindenvale Clinics (fictional)
You will own test automation for our patient apps.
Requirements
- 2+ years in test automation
- Playwright or Cypress
- API testing (Postman or similar)
- CI pipelines
- Clear bug reports
Nice to have
- Performance testing (k6 or JMeter)
- Healthcare or regulated industry experience
""",
    requirements=[
        ("Playwright or Cypress", "must"),
        ("API testing (Postman or similar)", "must"),
        ("CI pipelines", "must"),
        ("Clear bug reports", "must"),
        ("Performance testing (k6 or JMeter)", "nice"),
        ("Healthcare or regulated industry experience", "nice"),
    ],
    required_years=2,
    cv_skills=["Playwright", "Selenium", "TypeScript", "Python", "pytest", "Postman", "Jira", "GitLab CI"],
)

PAIRS["10_product_analyst"] = dict(
    cv="""Jo Synthetic
Product Analyst
Experience
Product Analyst, Ashgrove Learning (fictional), Sep 2021 - Present
- Ran A/B tests on onboarding; wrote SQL in BigQuery.
- Built Tableau dashboards for weekly product reviews.
Marketing Analyst, Tidepool Cosmetics (fictional), 2019 - 2021
- Analysed campaigns in Python with pandas; Excel modelling.
Skills
SQL, BigQuery, Python, pandas, Tableau, Statistics
""",
    jd="""Product Analyst - Fernbrook Bank (fictional)
Requirements
- SQL (advanced)
- Experimentation and A/B testing
- Dashboards in Tableau, Looker or Power BI
- 2+ years in product or marketing analytics
- Communicating findings to non-technical stakeholders
Nice to have
- Python or R
- dbt
""",
    requirements=[
        ("Advanced SQL", "must"),
        ("Experimentation and A/B testing", "must"),
        ("Dashboards in Tableau, Looker or Power BI", "must"),
        ("Communicating findings to non-technical stakeholders", "must"),
        ("Python or R", "nice"),
        ("dbt", "nice"),
    ],
    required_years=2,
    cv_skills=["SQL", "BigQuery", "Python", "pandas", "Tableau", "Statistics"],
)


def as_yaml(p: dict) -> str:
    out = [f'status: "{NOTE}"', "reviewed: false", "requirements:"]
    for text, kind in p["requirements"]:
        out.append(f'  - {{text: "{text}", kind: {kind}}}')
    out.append(f"required_years: {p['required_years'] if p['required_years'] is not None else 'null'}")
    out.append("cv_skills: [" + ", ".join(f'"{s}"' for s in p["cv_skills"]) + "]")
    return "# " + NOTE.upper() + ". Written by Claude, not hand-labelled.\n" + "\n".join(out) + "\n"


if __name__ == "__main__":
    root = Path(__file__).parent / "pairs"
    for name, pair in PAIRS.items():
        d = root / name
        d.mkdir(parents=True, exist_ok=True)
        (d / "cv.txt").write_text(pair["cv"], encoding="utf-8")
        (d / "jd.txt").write_text(pair["jd"], encoding="utf-8")
        (d / "labels.yaml").write_text(as_yaml(pair), encoding="utf-8")
    print(len(PAIRS), "pairs written")
