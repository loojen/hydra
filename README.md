# HYDRA – Flood Risk Monitoring & Early Warning System

Student prototype for RoboCraft 2.0.0. HYDRA checks the rain forecast upstream of a wadi and at the user's location, rates the flood risk with a rule-based engine, and sends a report to a simulated Emergency Operations Center (EOC) **only after a named person approves it**.

> HYDRA is not an official warning system. Official warnings come only from the Jordan Meteorological Department, the Civil Defence and other authorised bodies.

- **Live system:** https://hydra-jordan.streamlit.app
- **Code:** https://github.com/loojen/hydra

---

## 1. Try it first (sample case for the judge)

1. Open https://hydra-jordan.streamlit.app
2. Open **Check My Area**, choose **Wadi Zarqa Ma'in (pilot basin)** and press **Check My Area**.
3. Read the result: one of **Elevated Risk**, **No Elevated Indicators** or **Unable to Assess**, with the rain figures behind it, the data sources, and a map of the place and the upstream points that were checked.
4. If the result is **Elevated Risk**, the agent stops and waits. Open **Staff login** in the sidebar and enter the staff password (given to the judges with the submission). Then open **Operator**, type a name, tick the confirmation box and press **Approve and send to EOC** (or reject with a reason).
5. Open **EOC** and press **Refresh**: the report is there, with a log of the approval request, the decision and the sending, and a button to download the report as a PDF. The agent's own steps (plan, tools, assessment and its evidence trace) are written to `audit_log.jsonl` on the server.

**When there is no rain today:** open **Prototype settings** in the sidebar, choose **Demo**, pick the scenario **Storm upstream**, and repeat steps 2–5. Demo results are clearly marked DEMO.

## 2. Sample inputs

| Input | What to expect |
| --- | --- |
| Area **Wadi Zarqa Ma'in**, **Dead Sea**, **Wadi Mujib**, **Petra** | Uses the rain at the site **and** at points upstream of it |
| Other coordinates in Jordan, e.g. `32.34, 36.21` (Mafraq) | Uses the rain at that point only |
| Coordinates outside Jordan, e.g. `30.04, 31.24` (Cairo) | **Unable to Assess** – outside the covered area |
| Wrong coordinates, e.g. `999, 999` | **Unable to Assess**, no crash |
| No internet | The last saved data is used and marked **stale**; with nothing saved, **Unable to Assess** |

## 3. Run it on your own computer

**Requirements:** Python 3.12 and internet access (for the weather and elevation data).

```bash
git clone https://github.com/loojen/hydra.git
cd hydra
pip install -r requirements.txt
```

**Settings:** copy `.env.example` to `.env` and fill it in (on Streamlit Cloud, put the same names in the app's Secrets):

```
DEEPSEEK_API_KEY=your-key-here
MET_CONTACT=a contact email for MET Norway
STAFF_PASSWORD=choose-a-password
```

- `DEEPSEEK_API_KEY` (optional): the agent plans its steps with DeepSeek. Without it the agent still runs with its built-in safe plan.
- `MET_CONTACT` (optional): MET Norway, the backup weather source, asks apps to give a contact.
- `STAFF_PASSWORD`: opens the Operator and EOC pages. Without it these pages stay locked; citizens never see them.

Never put a real key or password in the code or on GitHub.

**Start the website:**

```bash
streamlit run app.py
```

**Run the agent alone in the terminal:**

```bash
python agent/workflow.py
```

**Run the tests (18 tests, no internet needed):**

```bash
pytest -q
```

## 4. How it works

1. **Agent** (`agent/workflow.py`, LangGraph): receives the goal, asks the language model for a plan of tool calls, and runs it. A failed tool is retried once, and every step is written to the audit log.
2. **Data tools** (`data/weather.py`, `data/elevation.py`): hourly rain from Open-Meteo (MET Norway as backup) and ground height from Open-Meteo Elevation. Results are cached; if the internet fails, the last saved data is used and marked stale.
3. **Risk engine** (`risk_engine/`): plain Python rules, no internet and no language model. It returns one of three results with its reasons.
4. **Human approval**: on **Elevated Risk** the agent pauses (LangGraph `interrupt`) until a named reviewer approves or rejects on the Operator page.
5. **EOC simulation** (`simulation/eoc.py`): SQLite database of approval requests, reports and the audit log. Each report can be downloaded as a PDF (`eoc_pdf.py`).
6. **HYDRA assistant** (`assistant.py`): a chat button that answers questions about the website and about rain and floods in general. It never gives the risk level of a place and never approves reports.

## 5. Project structure

```
app.py                 Streamlit entry point (language, theme, navigation)
views/                 Pages: Home, Citizen, Staff login, Operator (approval), EOC
agent/                 LangGraph agent and its audit log
agent_bridge.py        Connects the pages to the agent
assistant.py           HYDRA assistant chat button
eoc_pdf.py             PDF download of an EOC report
data/                  Weather and elevation tools with cache
risk_engine/           Risk rules and the link to the data tools
simulation/eoc.py      EOC database (SQLite)
hydra_core/            Settings, areas, thresholds, translations
tests/                 Automated tests (pytest)
DATA_SOURCES.md        Data source statement
```

Data sources and licences: see [DATA_SOURCES.md](DATA_SOURCES.md).
