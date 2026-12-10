// Runs every tool once against a copy of the site (no API key needed):
//   python3 -m http.server 8765 &   then   node _chatbot/test-tools.mjs http://localhost:8765
import { toolImpl, makeData } from './carstats-bot.mjs';
const base = process.argv[2] || 'https://carstats.ie';
const t = toolImpl(makeData(base));
const cases = [
  ['market_summary', { segment: 'new' }], ['market_summary', { segment: 'used', year: 2025 }],
  ['make_info', { make: 'Tesla' }], ['make_info', { make: 'Mercedes-Benz', segment: 'used' }], ['make_info', { make: 'Lamborghini' }],
  ['county_info', { county: 'Cork' }], ['top_models', { year: 2026, fuel: 'Electric', limit: 5 }], ['top_models', { year: 2025, make: 'Toyota', limit: 3 }],
  ['electric', {}], ['commercial', { type: 'hcv', used: true }], ['all_vehicle_types', { type: 'motorcycles' }], ['new_vs_used', { year: 2025 }],
];
for (const [name, input] of cases) {
  const out = await t[name](input);
  console.log('\n' + name, JSON.stringify(input), '\n ', JSON.stringify(out).slice(0, 420));
}
