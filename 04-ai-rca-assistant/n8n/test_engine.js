// Local harness: runs rca_engine.js the way n8n would, with $input and $() stubbed.
const fs = require('fs');
const facts = JSON.parse(fs.readFileSync(process.argv[2]));
const settings = JSON.parse(process.argv[3]);
const $input = { all: () => facts.map((json) => ({ json })) };
const $ = () => ({ first: () => ({ json: settings }) });
const fn = new Function('$input', '$', fs.readFileSync(__dirname + '/rca_engine.js', 'utf8'));
console.log(JSON.stringify(fn($input, $).map((x) => x.json)));
