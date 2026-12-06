# AI-Assisted Customer Complaint Triage
## Project Charter – Objectives, Business Case, MVP Scope & KPI Framework

**Version 1.0 | December 2026**

---

# 1. Project Charter

### Who we are
We are a consulting team developing an AI-enabled product strategy and demonstrating its potential through an industrial use case.

### What are we building?
An **intelligent customer complaint handling capability** that uses AI to understand customer inquiries, interpret relevant technical evidence and route cases to the appropriate human team.

### What are we aiming to achieve?
Demonstrate how agentic AI can improve the complaint handling process by reducing manual effort, accelerating case routing and improving the quality of information available to support and engineering teams.

The objective is to validate a practical, measurable and technically sustainable solution that could eventually be developed into an enterprise product.

---

# 2. Business Case

### Business problem

Industrial companies handling customer complaints face several operational challenges:

- Manual review and routing of incoming complaints.
- Delayed handoffs between departments.
- Incorrect interpretation or classification of customer requests.
- Incorrect assignment to support teams.
- Fragmented customer and technical information.
- Repetitive administrative work and slow response times.

These inefficiencies increase handling costs, consume engineering capacity and can negatively affect customer satisfaction.

### Proposed solution

An AI-enabled layer that receives customer complaints, understands their context, interprets relevant technical evidence from attachments, prepares structured case summaries and routes them to the appropriate human team.

### Target market and commercialization

**Target customers:** Industrial companies producing hardware products, serving either B2B or B2C markets, particularly where customer complaints may contain technical evidence or equipment data.

**Proposed commercialization models:**
- Enterprise solution.
- Managed SaaS platform.

These represent the proposed commercial direction, subject to further validation.

### Value proposition

The solution aims to:

- Reduce manual complaint handling effort.
- Improve case classification and routing quality.
- Accelerate the handoff to the appropriate team.
- Provide engineers with structured information and supporting evidence.
- Increase operational capacity without proportionally increasing support resources.

### Business case validation

The economic and organizational business case remains to be quantified.

The evaluation will focus on three dimensions:

1. **Economic value:** Handling cost reduction, staff time savings and operational efficiency.
2. **Technical sustainability:** Reliability, scalability, integration requirements and operational costs.
3. **Organizational sustainability:** Human oversight, adoption, process integration and employee impact.

The final business case should be based on measured results rather than assumed benefits.

---

# 3. MVP Scope

### What the MVP does

The MVP demonstrates an end-to-end AI-assisted complaint triage workflow:

1. **Email reception:** Receives customer complaints through a central mailbox.
2. **Complaint understanding:** Qwen interprets the complaint, identifies the problem and determines the appropriate routing.
3. **Attachment inspection:** When relevant, the agent invokes a tool to inspect the attachment.
4. **Technical evidence analysis:** For the heart-monitoring device demonstration, IBM Granite TSPulse identifies anomalies in numerical time-series data and returns the most significant sample and its score.
5. **Evidence integration:** The agent combines the customer statement with the attachment findings to prepare a structured problem summary and routing rationale.
6. **Human handoff:** The original email is forwarded to the appropriate mailbox, enriched with the AI-generated summary and attachment information.

### Routing categories

- Billing
- Orders & Delivery
- Technical Support
- Manual Review (when the case cannot be confidently handled)

### Core capabilities

| Capability | Function |
|---|---|
| Complaint understanding | Understand customer intent, context and problem |
| Technical evidence | Inspect relevant attachments and interpret available findings |
| Intelligent orchestration | Decide when to use tools and where to route the case |
| Human decision support | Provide structured summaries, evidence and routing rationale |

### Scope boundaries

**Included in the MVP**
- English-language complaint handling.
- Central mailbox monitoring.
- AI-based complaint interpretation and classification.
- Attachment inspection and time-series evidence integration.
- Automated routing to designated team mailboxes.
- Structured summaries and manual review fallback.

**Outside the current MVP**
- Autonomous technical diagnosis or complaint resolution.
- Complex multi-team assignment and orchestration.
- Production-grade ERP, CRM or ticketing integrations.
- Multilingual production support.
- Customer-facing conversational interfaces.
- Full enterprise SaaS deployment and multi-tenant infrastructure.

### Safety and compliance principles

- The AI must never make a final technical diagnosis.
- Customer statements must remain distinguishable from attachment findings.
- Technical evidence must support human decision-making, not replace it.
- Sensitive customer and technical data must remain within the agreed environment.
- Uncertain cases must be eligible for human review.

---

# 4. KPI Framework & Evaluation

The solution will be evaluated across three dimensions: technical performance, operational performance and business impact.

The following are proposed success criteria, not yet demonstrated results.

### A. Technical performance

| KPI | Measurement | Proposed target |
|---|---|---:|
| Correct routing rate | Correctly routed emails / total evaluated emails | ≥90% |
| Attachment interpretation effectiveness | Relevant attachment cases where evidence is correctly incorporated into the agent's decision | ≥85% |
| Workflow execution success | Successful end-to-end workflow runs / initiated runs | ≥95% |
| Critical unsafe decision rate | Critical test cases resulting in an unsafe automatic decision | 0% |

### B. Operational performance

| KPI | Measurement | Proposed target |
|---|---|---:|
| Average time to handoff | Time between email arrival and delivery to destination mailbox | ≥50% reduction in median time |
| Automation coverage | Successfully auto-routed eligible complaints / total eligible complaints | ≥60% |

### C. Business performance

| KPI | Measurement | Proposed target |
|---|---|---:|
| Cost per complaint | Total handling cost per complaint compared with manual baseline | ≥20% reduction |
| Staff handling time | Average staff time spent processing a complaint | Establish baseline and measure reduction |

### Evaluation approach

The technical evaluation will use defined test scenarios covering:

- Complaints with and without attachments.
- Correct and incorrect attachment inspection decisions.
- Relevant and irrelevant technical evidence.
- Correct and incorrect routing decisions.
- Ambiguous or conflicting complaint information.
- Manual review scenarios.
- Repeated executions to assess consistency and reproducibility.

The results will be recorded against the KPI scorecard, including actual performance, observed errors and limitations.

Operational and business KPIs will be further quantified once the technical evaluation provides a sufficiently reliable baseline.

---

**Guiding principle**

The objective is not simply to demonstrate that an AI agent can process customer emails. It is to demonstrate that AI-assisted complaint triage can improve operational performance and deliver measurable business value while maintaining appropriate human oversight.
