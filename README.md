# Triagent

Triagent is a local AI agent for customer complaint emails. It reads messages from the Central inbox, chooses a team, and forwards the email with a summary. Complaints that need a person to decide go to Manual Review.

## Quick start

1. Install Git and start [Docker Desktop](https://docs.docker.com/desktop/).
2. Clone the repo and start the stack.

   ```bash
   git clone https://github.com/summonr/agentic-customer-complaint-handling.git
   cd agentic-customer-complaint-handling
   docker compose up -d --build --wait
   ```

   If you already have the repo, run the last command from its root. The first run downloads the images and local Qwen3 and TSPulse weights.

3. Send a sample complaint.

   ```bash
   docker compose exec app python -m utilities.send_email --sample
   ```

   The command prints the inbox it was routed to. Open [Central](http://localhost:8025) to see the original and the team inbox listed under How it works to see the forwarded copy. To try an email with an attachment, use `--sample attachment`. To see the run trace, open [MLflow](http://127.0.0.1:5000) and select **email-triage-starter → Traces**.

Stop the stack with `docker compose down`. If startup fails, check `docker compose logs model-init tspulse app`.

### Batch admin

Open the [Triagent simulator](http://localhost:8501) with the stack running.

1. Choose **Config batch**. Set the interval between sends, the email count for each expected mailbox, and the percentage with attachments. For a first run, try two Technical Support emails at 50% and zero for the other mailboxes. One email will have a sensor log.
2. Click **Apply**, then **Start**. Watch each email move from Central through Qwen to its actual destination. If Qwen inspects a sensor log, the diagram shows the request to TSPulse and the result returning to Qwen.
3. Click **Correct** or **Wrong**, then expand a subject to read the email, compare the expected and actual mailbox, or open the delivered copy in Mailpit. **Stop** pauses new sends, **Resume** continues the batch, and **Reset** clears the view. Emails already sent continue routing.

The simulator samples from 320 synthetic email versions across Billing, Orders & Delivery, Technical Support, and Manual Review. Each mailbox has 40 versions with a file and 40 without. A batch draws each version at most once. Each mailbox's attachment count rounds to the nearest whole email, with halves rounded up. The UI, scheduler, and samples live in [services/admin](services/admin).

To see all KPIs, choose **Config batch → Email set → Evaluation cases**. The simulator runs the 24 fixed cases once. It scores attachment evidence on TC03 and TC04, sensitive routing on TC06, and complete handoffs on TC08. The cost row shows the business case projection. Use the evaluation command below for the three-repetition MLflow runs.

## Develop locally

Start the stack using Quick start. Open the repo in your editor and run the sample once so you know what working looks like. Then repeat this loop while you develop.

1. **Make one small change.** Tell your coding assistant what you want to observe. For example, “Add a ‘Picked up’ log line with the message ID before forwarding.” Review the diff so you know which files changed.
2. **Run it.** From the repo root, restart the worker to load your Python edits, then send a fresh sample.

   ```bash
   docker compose restart app
   docker compose exec app python -m utilities.send_email --sample
   ```

3. **Look at what happened.** Check the forwarded email in the inbox the sample command printed. For the message ID example, run `docker compose logs --tail=30 app` and look for the new line. To inspect the workflow steps, open the latest `mail_triage` trace in [MLflow](http://127.0.0.1:5000) under **email-triage-starter → Traces**.
4. **Steer the next edit.** Give your coding assistant the result you saw and what you expected. For example, “The mail arrived, but I only see the ‘Routed’ line in the worker log. Find where the worker detects the message and show me what it logs there.” Then send another sample to check the next change.

Before opening a pull request, run `docker compose exec app pytest -q` with the stack running.

### Run the evaluations

With the Compose stack and worker running, run all eight framework scenarios
or select a single scenario.

```bash
docker compose exec app python -m evals.evals --revision "$(git rev-parse HEAD)"
docker compose exec app python -m evals.evals --tc TC03
```

Each [scenario module](src/evals/scenarios) defines its checks. Its matching
JSON file holds the inputs and expected outcomes. For example, add another
object with a unique `id` to [tc01.json](src/evals/scenarios/tc01.json) to
test another standard complaint. The runner repeats each JSON case three times
and sends real messages through the local Mailpit stack. MLflow shows one
experiment per TC and one run per case repetition. Filter by the printed
`batch_id` and `case_id` to find the runs. Each run records a
pass/fail result, individual checks, and the delivered message reference when
available. Timing measures observed arrival to delivery in the local stack.
Each TC has three distinct synthetic cases. With three repetitions per case,
a single TC sends nine emails and the full suite sends 72.

The [MVP evaluation framework](docs/MVP_Evaluation_Framework_revised.pdf)
provided the initial scenarios and KPI targets. The expanded suite uses the
same 24 cases to compare prompt versions. The [Findings](docs/index.html#findings)
show the original baseline, the few-shot revision, and the attachment-aware
revision.

## How it works

### Mailpit and the email flow

Mailpit captures test emails locally so you can inspect the original and the forwarded copy in your browser. The sample command sends an email to Central over SMTP. The worker checks Central every two seconds when idle, then delivers the stored email with its attachments to the chosen inbox over SMTP. It tags the Central original with the destination, so an email is routed only once.

| Inbox                                                                                                                    | Purpose                                   |
| ------------------------------------------------------------------------------------------------------------------------ | ----------------------------------------- |
| [Central](http://localhost:8025)                                                                                         | Receives incoming complaints.             |
| [Manual Review](http://localhost:8026)                                                                                   | Receives complaints the model can't place. |
| [Billing](http://localhost:8027), [Orders & Delivery](http://localhost:8028), [Technical Support](http://localhost:8029) | Receive the complaints routed to each team. |

[Mailpit API docs](https://mailpit.axllent.org/docs/api-v1/) · [Mailpit client code](src/utilities/mailpit.py)

### LangGraph and the local model

Export a fresh Mermaid diagram directly from the compiled graph. From the
repo root, run this with the Compose app running.

```bash
docker compose exec -T app python -m agent.graph > triage.mmd
```

Open `triage.mmd` in a Mermaid viewer or paste its contents into a
`mermaid` code block on GitHub. It shows the graph's nodes and edges.

The worker detects a pending Central email. Qwen reads its text and the first attachment’s filename. It can choose a destination immediately or ask to inspect the attachment. Inspection parses CSV or JSON time series and sends eligible numeric series to TSPulse for anomaly scoring. Qwen gets the observation and chooses a mailbox. Each email gets at most one inspection. An invalid model decision goes to Manual Review. The destination email opens with an agent summary showing the sender’s name, the problem, whether the customer attached a file, and why Qwen chose the mailbox. The customer’s message and attachments follow.

Ollama runs Qwen3 0.6B on your machine. Compose downloads the model on first use. For each complaint, Qwen3 picks Billing, Orders & Delivery, Technical Support, or Manual Review from the team descriptions in [teams.py](src/agent/teams.py).

[LangGraph overview](https://docs.langchain.com/oss/python/langgraph/overview) · [Graph code](src/agent/graph.py) · [Qwen3 on Ollama](https://ollama.com/library/qwen3) · [Local model API](http://localhost:11434/api/tags)

### Docker Compose

Compose builds the Python environment and starts the agent, Mailpit, Ollama, and MLflow together. The worker starts once the services are ready and the model is installed. CI runs the inference and routing tests separately. Docker volumes keep inboxes, model files, and traces between normal stops and starts.

[Compose configuration](compose.yaml) · [Docker Compose docs](https://docs.docker.com/compose/)

### MLflow

A trace shows the steps the agent took on one complaint, how long each step took, and where an error occurred. Send a sample, then open **email-triage-starter → Traces** and expand a `mail_triage` run to see `decide`, any `inspect_attachment` call, and `forward`.

[Local MLflow UI](http://127.0.0.1:5000) · [MLflow tracing docs](https://mlflow.org/docs/latest/genai/tracing/)

### TSPulse attachment analysis

Compose builds IBM’s public TSPulse weights into the CPU service. The first build needs internet access. Inference runs locally without a token. Qwen reads the email and can request inspection of the first attachment. TSPulse receives only numeric values and returns the highest-scoring sample. Qwen receives that observation before routing.

```bash
docker compose up -d --build --wait
docker compose exec app python -m utilities.send_email --sample health
```

The synthetic CSV has 2,048 readings with an injected spike at samples 1,600–1,631 (counting from 1). When Qwen chooses inspection, read the finding in the inline Problem and Routing reason fields of the delivered email. The service scores series of 1,536–16,384 readings; shorter or longer files return a size-limit observation to Qwen.

[IBM TSPulse model card](https://huggingface.co/ibm-granite/granite-timeseries-tspulse-r1)
