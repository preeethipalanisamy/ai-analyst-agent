# AI Business Analyst Agent

An AI-assisted business analytics application that helps small and mid-sized businesses turn operational spreadsheets into structured analysis and practical decision support. Users select a business type and analytical goal, provide relevant CSV or Excel data, and explore supported business questions through a guided workflow.

The application combines deterministic Python analysis with optional large language model (LLM) assistance. Analytical calculations are performed by pandas-based functions; the AI layer is used for question interpretation and plain-language explanations rather than as the source of numerical results.

## Project overview

Business data is often spread across inconsistent spreadsheets, with unclear column names, incomplete records, and no obvious path from a business question to a reliable analysis. This project addresses that problem with a guided analyst workflow that makes data readiness visible before presenting results.

The application supports 12 business types:

- Retail
- E-commerce
- Restaurants
- Wholesale
- Services
- Subscription businesses
- Manufacturing
- Clinics and salons
- Education
- Hospitality
- Agriculture
- Construction

Ten analytical goal areas organise the available questions: sales, customers, marketing, pricing and profit, inventory, cash flow, costs, staff, operations, and planning.

The question catalog contains 24 analysis types and six multi-analysis decision strategies. The available analysis depends on the selected business context and the fields present in the uploaded data.

## Core capabilities

### Guided business analysis

The interface structures the analysis around a selected business type, a business goal, the available data, and a specific analytical question. Questions are catalogued with their data requirements and corresponding analysis logic. Unsupported or unmatched questions are not treated as if they had been answered; the application can identify nearby supported questions instead.

### Data intake and column mapping

The application accepts tabular CSV and Excel files. Its data-intake layer profiles uploaded tables and maps varied business column names to analytical concepts using synonym matching and related recognition rules. The mapping interface makes the detected fields visible so that ambiguous mappings can be reviewed.

The project also includes support for paper-record intake. A user-selected photograph of a ledger or bill can be processed by a vision-capable AI provider into an editable table. Extracted values require human review and confirmation before they become analytical input.

### Data readiness and quality assessment

A readiness engine checks whether the available fields are sufficient for each catalogued question. When the data is incomplete, the application identifies missing information and presents a data collection plan rather than silently producing an unsupported result.

The profiling and quality logic checks for issues including missing values, unreadable numbers and dates, unusual values, inconsistent category spelling, future dates, and very small datasets.

### Two-layer analytical reporting

Results are presented through two complementary views:

- **Analysis report:** a plain-language answer, evidence-based findings, relevant next steps, confidence context, and supporting analytical detail.
- **Data quality and collection plan:** observations about data completeness and quality, missing information, and what additional data would strengthen future analysis.

Reports can be exported in Markdown and PDF formats.

### Interactive visual analysis and scenario exploration

Supported analyses can include tabular results and Plotly visualisations. The analysis catalog covers business questions such as sales performance, customer behaviour, marketing performance, product and pricing analysis, expenses, profitability, receivables, inventory, vendor spend, budget versus actuals, team productivity, capacity utilisation, break-even analysis, and short-horizon planning scenarios.

The scenario functionality is assumption-driven. Its outputs are illustrative calculations based on user-selected inputs, not measured outcomes or validated forecasts.

### Optional AI assistance

The application supports Google Gemini and Groq as optional AI providers. Without an API key, the core application remains usable with offline question matching and built-in explanatory text.

When configured, the AI layer supports:
- Matching free-text business questions to the supported question catalog.
- Converting calculated evidence into plain-language explanations.
- Reading user-selected images of paper records through a vision model.

The LLM does not calculate the underlying KPIs. Numerical analysis is performed by the application's Python analysis functions.

## Application workflow

1. **Business context:** selection of a business type and analytical goal.
2. **Data intake:** upload of relevant CSV or Excel tables, with optional paper-record capture.
3. **Data interpretation:** profiling and mapping of uploaded columns to recognised business fields.
4. **Readiness assessment:** evaluation of whether the selected question has the required data.
5. **Analysis execution:** routing to the corresponding catalog entry and deterministic pandas analysis.
6. **Decision support:** presentation of findings, visualisations, caveats, and relevant next steps.
7. **Data improvement:** a separate quality view highlights data limitations and additional collection needs.

## Technical architecture

| Component | Responsibility |
|---|---|
| `app.py` | Streamlit application interface and user workflow |
| `analyst/scope.yaml` | Business types, goals, and business-context scope |
| `analyst/catalog.yaml` | Supported analytical questions and decision strategies |
| `analyst/datasets.py` | File intake, data types, column recognition support, and templates |
| `analyst/mapping.py` | Mapping uploaded column names to analytical concepts |
| `analyst/profiling.py` | Dataset profiling and quality observations |
| `analyst/readiness.py` | Data sufficiency checks and collection requirements |
| `analyst/router.py` | Routing user questions to supported analyses |
| `analyst/engine.py` | Analysis orchestration, readiness integration, and confidence context |
| `analyst/analyses.py` | Core pandas analyses and Plotly chart generation |
| `analyst/extra.py` | Extended multi-file and operational analyses |
| `analyst/llm.py` | Optional Gemini and Groq integration |
| `analyst/intake.py` | Paper-record image intake and editable table conversion |
| `analyst/report.py` | Structured Markdown report generation |
| `analyst/pdf.py` | PDF report generation |
| `analyst/ui.py` | Shared visual styling and interface components |

The architecture separates business-question definitions, data-readiness rules, analytical calculations, optional AI assistance, and presentation. This separation helps keep numerical logic inspectable and makes the catalog and analysis capabilities independently extensible.

## Demonstration data

The repository includes two synthetic e-commerce datasets:

| Dataset | Records | Purpose |
|---|---:|---|
| `data/sample_ecommerce_full.csv` | 15,584 | A richer example with order dates, customers, products, categories, channels, regions, quantity, price, revenue, and cost fields |
| `data/sample_ecommerce_sparse.csv` | 489 | A deliberately limited example for demonstrating data-readiness and data-quality behaviour |

Both datasets are synthetic demonstration data. They do not represent real businesses, customers, transactions, or measured commercial outcomes.

## Quality assurance and testing

The project includes automated tests covering core analytical behaviour, data mapping, data quality, and release functionality. The current test suite completed with **31 tests passing** in the inspected project environment.

The project also contains a dedicated QA harness with synthetic business profiles, data mutations, and Streamlit/Plotly test doubles. The original package's recorded QA run reported 8,554 checks with zero reported failures. That run used a strict Plotly stand-in rather than a browser-rendered visual check.

These results provide evidence of tested logic and arithmetic; they do not establish that every possible real-world spreadsheet, provider response, or deployment environment will behave identically.

## Limitations and analytical safeguards

- The supported questions are defined by the catalog. The application is not an unrestricted natural-language analytics system and does not generate arbitrary analyses for every question.
- Column recognition depends on the vocabulary and mapping rules. Unfamiliar field names may require review.
- The analysis operates on uploaded tabular files; it does not currently provide live database connectivity.
- Forecasting and scenario outputs use relatively simple assumptions and should not be interpreted as validated predictive models.
- Profitability calculations depend on the availability and meaning of cost fields. Marketing ROI cannot be established without reliable advertising-spend data.
- Segment comparisons and observed relationships are descriptive. They do not by themselves establish causality.
- The unit of analysis and quality of conclusions depend on the structure and completeness of the uploaded data.
- The AI provider path and image-reading path were not live-validated as part of the inspected test run. Provider availability, model identifiers, quotas, and responses can change.
- The photo-reading feature sends the selected image to the configured AI provider. Images may contain sensitive business or personal information; the application cannot establish the user's authority to share that information.
- During AI narration, the implementation sends calculated evidence and may include a small preview of a non-customer result table. It should therefore not be interpreted as a guarantee that no row-level information can ever be transmitted to the provider. Customer-named result tables are excluded from that preview logic.

## Technology stack

- **Application:** Streamlit
- **Data processing and analysis:** Python, pandas, NumPy
- **Visualisation:** Plotly, Matplotlib
- **AI integration:** Google Gemini API, Groq API
- **Configuration and analytical catalog:** YAML
- **Report generation:** ReportLab and Markdown
- **Testing:** pytest and a custom QA harness

## Skills demonstrated

- Translating business questions into a structured analytical workflow.
- Designing a catalog-driven analytics application.
- Data ingestion, profiling, quality assessment, and column mapping.
- Building reusable pandas-based analytical functions.
- Implementing readiness checks and transparent handling of insufficient data.
- Integrating LLMs as an explanatory and routing layer around deterministic analysis.
- Generating interactive charts and structured PDF/Markdown reports.
- Designing scenario analysis with explicit assumptions and caveats.
- Testing analytical logic against synthetic datasets and deliberately corrupted inputs.
- Applying privacy-aware design considerations to AI-assisted data workflows.
