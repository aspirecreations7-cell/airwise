# AirWise

![CI](https://github.com/aspirecreations7-cell/airwise/actions/workflows/ci.yml/badge.svg)

Live air quality advice for Indian households. Built for PromptWars Virtual, Challenge 6: Urban Air Quality Assistant.

**Live app:** https://airwise-6jkz.onrender.com

The app runs on a free host that sleeps when idle, so the first load after a quiet period can take up to a minute.

## Chosen vertical

A GenAI assistant that helps families and communities cope with winter smog. A user picks a city (or shares their location) and describes their household and commute. AirWise shows today's real air quality and gives personalised advice in three areas: low-emission daily routines, indoor air quality, and sustainable alternatives, with the reason and the impact of each choice explained.

## What it does

- Fetches live air quality for any city or location in India and always shows the data source and timestamp.
- Adapts to the household: young children, older adults, breathing or heart conditions, pregnancy, outdoor workers, purifier ownership, commute mode and distance.
- Shows a day plan: which part of the day (morning, afternoon, evening) is cleanest, with the best hour.
- Explains why each action is advised, and estimates the weekly CO2e saved by switching a car commute to public transport.
- Works in English, Kannada and Hindi when the AI service is available.
- Keeps working with rule-based advice when the AI service is unavailable.

## How it works

~~~mermaid
flowchart LR
  U["Browser: city or location and household"] --> A["FastAPI /api/advice"]
  A --> G["Open-Meteo geocoding"]
  A --> P["Air data: OpenAQ stations, else Open-Meteo model"]
  A --> F["Open-Meteo hourly forecast"]
  P --> R["Rule engine: risk tier and hard rules"]
  F --> D["Day planner"]
  R --> M["Gemini model chain"]
  D --> M
  M --> C["Guardrails"]
  C -->|passes| O["Response"]
  C -->|fails or unavailable| B["Rule-based fallback"]
  B --> O
~~~

The central design rule: **the AI never produces or guesses an AQI.** Every number comes from an external API or from code. Gemini only writes the explanation around facts that are already decided.

## Approach and logic

1. **Real data.** AirWise looks for the nearest OpenAQ monitoring station within 25 km that has fresh PM2.5 or PM10 readings (older than 6 hours is ignored, so stale stations are never shown as live). If none exists, it uses the Open-Meteo air quality model and says so on screen.
2. **AQI calculation.** For station data, AQI is computed in code from PM2.5 and PM10 using US EPA breakpoints. The overall AQI is the higher of the two sub-indices.
3. **Rule engine.** The public AQI category is escalated one level for sensitive households (children, older adults, breathing or heart conditions, pregnancy) and one level for outdoor workers. The result sets hard rules: outdoor exercise (normal, light only, avoid), mask, ventilation, purifier and commute guidance.
4. **Day planner.** Hourly forecast values are grouped into morning, afternoon and evening, and each period is judged with the same household rules. The forecast is a model estimate and is labelled as one.
5. **GenAI layer.** The verified facts and rules go to a Gemini model with a strict JSON schema. The instruction text separates data from instructions, and no free text from the user reaches the model.
6. **Guardrails.** Each answer is checked against the rules before it is shown: it must not suggest outdoor exercise when the rules say avoid, open windows when they say keep closed, say a mask is not needed when one is required, overclaim safety, or use numbers that are not in the facts. These are keyword checks, not a guarantee.
7. **Model chain.** If a model is slow, overloaded or rejected, the next one is tried (12 seconds per model, 30 seconds total, 60 second cooldown for a failing model). If all fail, the rule-based fallback answers, personalised by household and commute.
8. **Impact.** Weekly CO2e savings come from a small factors file and a formula in code, never from the model.

## Tools used and why

| Tool | Where it is used | Why |
|---|---|---|
| Google Gemini API (gemini-3.1-flash-lite, gemini-3.5-flash-lite, gemini-3.5-flash) | Writes the personalised advice from verified facts | Supports JSON schema output. The lite model is first because it answered in about 4 seconds while the larger model took about 50 seconds in my test |
| OpenAQ API v3 | Live station measurements | Real monitor data for Indian cities |
| Open-Meteo APIs | Geocoding, fallback air quality, hourly forecast | Free, no key, covers places without stations |
| Claude (AI assistant, chat) | Generated and reviewed most of the code and tests, and drafted this README | Fast iteration, with every step run and verified on my own machine |
| FastAPI, httpx, Pydantic | Backend and validation | Typed, testable, async |
| pytest, respx, ruff, GitHub Actions | Tests, mocked network, linting, CI | Repeatable quality checks |
| Render (free) with Docker | Hosting | Free tier without a card |

## How the prompts evolved

1. **Version 1:** plain generic advice from the AQI. Every household got the same text.
2. **Version 2:** a strict JSON schema with four sections (routine, indoor air, sustainable alternatives, impact explanation) so the output maps to the problem statement.
3. **Version 3:** the rule engine's constraints are passed as hard facts, and the model may only use numbers present in the facts.
4. **Version 4:** guardrails reject answers that contradict the rules. Measured latency led to the model chain and per-model timeouts.
5. **Version 5:** the day plan is passed in, so advice can point to the cleanest period.
6. **Version 6:** the model is asked for at least one action written specifically for the household's members, after a live test showed the answer ignoring the children.

Most of the reliability comes from the code around the model, not from clever prompt wording.

## Division of work: GenAI versus human

- **Generated with AI assistance (Claude):** the architecture proposal, most of the code and tests, and drafts of the documentation.
- **Gemini inside the product:** only the wording of the advice, from facts decided by code.
- **Decided and done by me:** choosing the challenge approach and data sources; calling the live APIs myself and finding that Mysuru has no OpenAQ station and that some stations report very old data; testing the Gemini models and choosing the order from measured latency; running every test, commit and deployment; deciding to avoid paid billing and use free hosting; reviewing the interface and the advice.

## Sample inputs

The page has one-tap samples: a family with young children in Mysuru, older adults in Delhi, a commuting professional in Bengaluru, and an outdoor worker on a two-wheeler in Mumbai.

API example:

~~~
curl -X POST https://airwise-6jkz.onrender.com/api/advice -H "Content-Type: application/json" -d '{"city": "Delhi", "profile": {"has_elderly": true, "commute_mode": "public_transport", "commute_km": 5}, "language": "en"}'
~~~

## Run locally (Windows PowerShell)

~~~
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
copy .env.example .env
python -m uvicorn app.main:app --port 8000
~~~

Put your own keys in `.env` (GEMINI_API_KEY, OPENAQ_API_KEY). Without a Gemini key the app still works using the rule-based fallback. Without an OpenAQ key it uses the Open-Meteo estimate.

## Testing

Run `python -m pytest -q` and `python -m ruff check .`. The suite (over 200 tests) uses mocked network calls and covers:

- AQI breakpoints and boundary values
- Rule engine tiers for every household flag
- Station freshness, duplicate sensors and fallback between providers
- The API: validation, error codes, rate limits, the daily AI budget and security headers
- The Gemini chain: overload, slow models, empty or unsafe answers and cooldowns
- Guardrails, including a check that our own fallback passes every guardrail
- Accessibility basics of the page (labels, landmarks, no inline scripts, no unsafe HTML writes)

## Security

- Strict input validation: length and character limits on city names, coordinates limited to India, unknown fields rejected.
- Content Security Policy and other security headers, no inline scripts, and API data written to the page as text only.
- Per-client rate limit (20 requests a minute) and a daily cap on AI calls (300 by default).
- API keys only in environment variables, never in the repository. No user data is stored.
- API documentation pages are disabled.

## Accessibility

Skip link, landmarks, labelled form controls, visible focus indicators, keyboard operation, live regions for status and errors, results that do not rely on colour alone (the AQI category is also written as text), reduced-motion support and a responsive layout.

## Assumptions and limitations

- The AQI is a US EPA style AQI computed from instantaneous PM2.5 and PM10. It can differ from apps that use averages or India's CPCB scale.
- Open-Meteo values are model estimates and can differ from local station readings. The day plan always uses a model forecast.
- Many places, including Mysuru, have no monitoring station within 25 km, so they use the model estimate.
- Emission factors in `app/data/factors.json` are approximate planning values for illustration, not from a specific published dataset.
- Guardrails are keyword heuristics. They catch common mistakes but cannot guarantee a perfect answer.
- Kannada and Hindi are written by the AI model, and I have not had them reviewed by a fluent speaker. The fallback is English only.
- General guidance only, not medical advice.
- Free hosting sleeps when idle, and free AI quotas can run out. The fallback keeps the app useful in both cases.
