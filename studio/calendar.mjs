// Reads the contribution calendar into studio/cal.json, and says whether the island has to be rendered again.
import { readFile, writeFile, appendFile } from 'node:fs/promises';
const query = 'query($l:String!){user(login:$l){contributionsCollection{contributionCalendar{totalContributions weeks{contributionDays{contributionCount date}}}}}}';
const r = await fetch('https://api.github.com/graphql', { method: 'POST', headers: { authorization: `bearer ${process.env.GH_TOKEN}` }, body: JSON.stringify({ query, variables: { l: process.env.GH_LOGIN || 'vanniworks' } }) });
const cal = await r.json(); if (!cal.data?.user) throw new Error(JSON.stringify(cal).slice(0, 300));
await writeFile('studio/cal.json', JSON.stringify(cal));
const c = cal.data.user.contributionsCollection.contributionCalendar, days = c.weeks.flatMap((w) => w.contributionDays), key = `${c.totalContributions}/${days.filter((d) => d.contributionCount).length}`;
const old = await readFile('art/island.json', 'utf8').then(JSON.parse).catch(() => ({}));
await writeFile('art/island.json', JSON.stringify({ key, updated: days.at(-1).date }) + '\n');
const changed = old.key !== key || process.env.FORCE === 'true'; console.log(key, changed ? 'render' : 'nothing new');
if (process.env.GITHUB_OUTPUT) await appendFile(process.env.GITHUB_OUTPUT, `changed=${changed}\n`);
