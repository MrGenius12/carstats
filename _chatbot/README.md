# CarStats.ie chatbot (prototype)

Answers questions about Irish vehicle statistics from the same JSON files the dashboards use.
Claude (Anthropic Messages API) picks one of eight tools (market summary, make, county, models,
electric, commercial, all vehicle types, new vs used), gets compact numbers back and writes a
short answer with a link to the matching dashboard. It never answers figures without a tool.

Files
- `carstats-bot.mjs`  tools, the question loop and a Cloudflare Worker entry point (export default)
- `test-tools.mjs`    runs every tool without an API key: `node _chatbot/test-tools.mjs https://carstats.ie`
- `run-questions.mjs` asks test questions with a key; the workflow `chatbot-test.yml` runs it

Status: prototype, not on the site. To try it, add the repository secret `ANTHROPIC_API_KEY`
(Settings → Secrets and variables → Actions) and run the workflow "Chatbot test (prototype)".

Going live later: deploy `carstats-bot.mjs` as a Cloudflare Worker with the secret
ANTHROPIC_API_KEY and an optional KV namespace RATE (20 questions per visitor per day),
set a monthly spend limit in the Anthropic console, then add a chat button to the pages.
Folders starting with "_" are not published by GitHub Pages.
