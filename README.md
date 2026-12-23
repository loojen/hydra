# HYDRA – Flood Risk Monitoring & Early Warning System
 
Student prototype for RoboCraft 2.0.0. HYDRA checks the rain forecast upstream of a wadi and at the user's location, rates the flood risk with a rule-based engine, and sends a report to a simulated Emergency Operations Center (EOC) **only after a named person approves it**.
 
> HYDRA is not an official warning system. Official warnings come only from the Jordan Meteorological Department, the Civil Defence and other authorised bodies.
 
- **Live system:** https://hydra-jordan.streamlit.app
- **Code:** https://github.com/loojen/hydra
 
---
 
## 1. Try it first (sample case for the judge)
 
1. Open https://hydra-jordan.streamlit.app and press the big button **Check flood risk in my area**.
2. The browser asks for your location (like a phone app). Press **Allow**: your point appears on a map, with its accuracy, and you can move it by hand. You can also pick an area from the list instead, e.g. **Wadi Zarqa Ma'in (pilot basin)** or **Irbid**.
3. Press **Check My Area** and read the result:
   - one of **Elevated Risk**, **No Elevated Indicators** or **Unable to Assess**;
   - **Why this result?** in plain words with icons, and a rain card for the site and for each upstream point (rain in the next 6 hours against the 15 mm limit);
   - safety guidance and a **Share on WhatsApp** button;
   - **Where HYDRA looked**: a terrain map with the site, the upstream points and an animated line showing the way water runs, a chart of how the ground slopes down to the site, and a **3D view** of the valley.
4. If the result is **Elevated Risk**, the agent stops and waits. Open **Staff login** in the sidebar and enter the staff password (given to the judges with the submission). On the **Operator** page each request shows the same plain explanation, the map, and **What the agent did**: its real plan and every tool call, with ✅/❌ for each point. It also shows the **alert message the agent wrote** (in Arabic and English; code checks every number in it against the risk engine). Type a name, tick the confirmation box and press **Approve and send to EOC** (or reject with a reason, which is required). After approval the alert is emailed to the test list, clearly marked as a TEST.
5. Open **EOC**: the report is on the map of all reports and in the table, with the approved alert message, the plain explanation, the audit log, the **🤖 Agent log** (every plan, tool call, assessment and decision, kept in the database) and a PDF download.
6. Go back to **Home**: a red banner shows the active test alert for 6 hours. The dots on the map of Jordan take the colour of the latest **automatic check** (the agent checks all areas by itself every 30 minutes).
 
**When there is no rain today:** open **Prototype settings** in the sidebar, choose **Demo**, pick the scenario **Storm upstream**, and repeat steps 2–6. In Demo mode **only the rain is simulated** (`data/scenarios.py`, labelled "test data, not a forecast"): the real agent plans, the real elevation tool runs, the real risk engine decides and a real approval request waits for a person. Demo results are clearly marked DEMO.
 
## What each page offers
 
| Page | For | Main features |
| --- | --- | --- |
| **Home** | Everyone | Map of Jordan with the monitored areas, one big button to check your area, "How does a flood reach you?" (animated), key numbers, "What to do in a flood" |
| **Check My Area** | Citizens | GPS location with permission and manual adjustment, plain-language result, rain cards, WhatsApp share, terrain map, ground profile, 3D valley |
| **Operator** | Staff (password) | Counters, auto-refresh, plain explanation, agent trace, map, 3-step decision (name, review, approve or reject with reason), today's decisions |
| **EOC** | Staff (password) | Map of all reports, report details in plain words, audit log, PDF download |
| **💧 Ask HYDRA** | Everyone | Assistant that explains the site and general flood safety; never gives a risk level |
 
All pages work in **Arabic and English**, in **light and dark** mode, on phone and laptop.
 
## 2. Sample inputs
 
| Input | What to expect |
| --- | --- |
| Area **Wadi Zarqa Ma'in**, **Dead Sea**, **Wadi Mujib**, **Petra** | Uses the rain at the site **and** at points upstream of it |
| Other coordinates in Jordan, e.g. `32.34, 36.21` (Mafraq) | Uses the rain at that point only |
| Coordinates outside Jordan, e.g. `30.04, 31.24` (Cairo) | **Unable to Assess** – outside the covered area |
| Wrong coordinates, e.g. `999, 999` | **Unable to Assess**, no crash |
 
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
- Email alerts (optional): `ALERT_EMAILS` (recipients, comma separated) plus `EMAIL_RELAY_URL` and `EMAIL_RELAY_SECRET` for the small Google Apps Script in `docs/email_relay.gs` that sends from the project's Gmail. Streamlit Cloud blocks normal email (SMTP), so the script sends it over HTTPS. Without these settings no email is sent and the agent notes it in its log.
 
Never put a real key or password in the code or on GitHub.
 
**Start the website:**
 
```bash
streamlit run app.py
```
 
**Run the agent alone in the terminal:**
 
```bash
python agent/workflow.py
```
 
**Run the tests (41 tests, no internet needed): the risk engine, the whole agent from start to finish, the alert checks, monitoring and email; one of them fails loudly if the real agent cannot load:**
 
```bash
pytest -q
```
 
## 4. How it works
 
1. **Agent** (`agent/workflow.py`, LangGraph): receives the goal with the place and its upstream points, asks the language model for a plan of tool calls, and runs it (upstream points in parallel). A failed tool is retried once (not when the place is outside Jordan), and the model has a 25-second limit with a safe fallback plan. Paused runs are saved in SQLite (`SqliteSaver`), so a restart does not lose requests waiting for approval. Every step is written to the agent log in the database.
2. **Data tools** (`data/weather.py`, `data/elevation.py`): hourly rain from Open-Meteo (MET Norway as backup) and ground height from Open-Meteo Elevation. Results are cached.
3. **Risk engine** (`risk_engine/`): plain Python rules, no internet and no language model. It returns one of three results with its reasons.
4. **Human approval**: on **Elevated Risk** the agent pauses (LangGraph `interrupt`) until a named reviewer approves or rejects on the Operator page.
5. **EOC simulation** (`simulation/eoc.py`): SQLite database of approval requests, reports and the audit log. Each report can be downloaded as a PDF (`eoc_pdf.py`).
6. **HYDRA assistant** (`assistant.py`): a chat button that answers questions about the website and about rain and floods in general. It never gives the risk level of a place and never approves reports.
7. **Plain explanation** (`explain.py`): turns the engine's numbers into simple sentences and rain cards, using the same limits as the engine, so the words always match the decision. It never changes the decision.
8. **Maps** (`terrain.py`, `jordan_map.py`): terrain map, ground profile and 3D view for each check, the map of all EOC reports, and the outline of Jordan on the home page.
9. **Agent trace** (`agent_trace.py`): reads the paused run's real state (plan and tool results) to show the admin what the agent did. Read only.
10. **Alert writer** (`agent/alert_writer.py`): on Elevated Risk the language model drafts a short public alert in Arabic and English. Code checks every number against the engine (Arabic digits too), the length and the reference to the Civil Defence; a draft that fails is replaced by a fixed template. It never changes the decision.
11. **Automatic monitoring** (`monitor.py`): every 30 minutes the agent checks all monitored areas with live data. Routine scans use the fixed plan so they do not spend the model's credit; an area with a request already waiting is skipped. Each scan is saved and colours the map on the home page.
12. **Alerts to people** (`agent/notify.py`): after a person approves, the alert is emailed to the test list (SMS through Twilio is optional). Recipients live only in the app's Secrets.
13. **Test scenarios** (`data/scenarios.py`): the rain simulator used in Demo mode, so demos go through the real agent and engine.
 
## 5. Project structure
 
```
app.py                 Streamlit entry point (language, theme, navigation)
views/                 Pages: Home, Citizen, Staff login, Operator (approval), EOC
agent/                 LangGraph agent, its log, the alert writer and the email/SMS sender
agent_bridge.py        Connects the pages to the agent
assistant.py           HYDRA assistant chat button
eoc_pdf.py             PDF download of an EOC report
explain.py             Plain-language explanation, rain cards, WhatsApp link
terrain.py             Terrain map, ground profile, 3D valley, EOC overview map
jordan_map.py          Outline of Jordan for the home page
agent_trace.py         "What the agent did" for the Operator page
monitor.py             Automatic check of every area every 30 minutes
docs/email_relay.gs    Google Apps Script that sends the approved alert emails
data/                  Weather and elevation tools with cache, and the rain simulator for test scenarios
risk_engine/           Risk rules and the link to the data tools
simulation/eoc.py      EOC database (SQLite)
hydra_core/            Settings, areas, thresholds, translations
tests/                 Automated tests (pytest)
DATA_SOURCES.md        Data source statement
```
 
Data sources and licences: see [DATA_SOURCES.md](DATA_SOURCES.md).
 
## 6. Next steps
 
- **Reaching everyone:** in a real deployment HYDRA would hand the approved alert to the authorities, who can send it as a Cell Broadcast to every phone in the area, with no app and no phone numbers needed.
- **WhatsApp:** a button for the officer to post the approved alert to a neighbourhood group or a municipality channel.
- **Opt-in alerts:** citizens choose to leave an email for their area and receive alerts only when that area is at risk.
- **Better coverage:** upstream points for any place from river-basin data (HydroSHEDS), a dams layer, and thresholds calibrated on past floods.
 
