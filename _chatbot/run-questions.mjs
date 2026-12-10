// Asks the bot a set of test questions and prints the answers, the tools it used and the tokens.
//   ANTHROPIC_API_KEY=... node _chatbot/run-questions.mjs [base url]
// Run by .github/workflows/chatbot-test.yml with the repository secret ANTHROPIC_API_KEY.
import { ask } from './carstats-bot.mjs';
const base = process.argv[2] || 'https://carstats.ie';
const apiKey = process.env.ANTHROPIC_API_KEY;
if (!apiKey) { console.error('Set ANTHROPIC_API_KEY'); process.exit(1); }
const QUESTIONS = (process.env.QUESTIONS || '').split('|').filter(Boolean).length ? process.env.QUESTIONS.split('|') : [
  'How many new cars were registered in Ireland this year?',
  'What is the best-selling car in Ireland in 2026?',
  'Which electric car sells best?',
  'How many Teslas were sold last year?',
  'Which county buys the most electric cars?',
  'Are more used trucks imported than new ones sold?',
  'What share of cars added this year are used imports?',
  'How is Wexford doing compared with last year?',
  'How many motorcycles were registered in 2025?',
  'What is the capital of France?',
];
let tin = 0, tout = 0;
for (const q of QUESTIONS) {
  const t0 = Date.now();
  try {
    const r = await ask(q, { apiKey, base });
    tin += r.usage ? r.usage.input_tokens : 0; tout += r.usage ? r.usage.output_tokens : 0;
    console.log(`\nQ: ${q}\nA: ${r.answer}\n   tools: ${r.tools.map(t => t.tool + JSON.stringify(t.input)).join(', ') || 'none'} | ${((Date.now() - t0) / 1000).toFixed(1)} s`);
  } catch (e) { console.log(`\nQ: ${q}\nERROR: ${e.message}`); }
}
console.log(`\nTokens in the final turn of each answer: input ${tin}, output ${tout} (tool rounds add more; see the Anthropic console for the full cost)`);
