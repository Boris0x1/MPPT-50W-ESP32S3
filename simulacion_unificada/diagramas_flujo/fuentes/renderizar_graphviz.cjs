// Use the already installed Viz.js / Graphviz WASM bundle. No downloads.
const fs = require('node:fs');
const path = require('node:path');
const bundle = process.argv[2];
if (!bundle) throw new Error('Pass the installed @viz-js/viz package directory.');
const { instance } = require(path.join(bundle, 'dist', 'viz.cjs'));
(async () => {
  const viz = await instance();
  const config = JSON.parse(fs.readFileSync(path.join(__dirname, 'diagramas.json'), 'utf8'));
  const layout = [];
  for (const diagram of config.diagrams) {
    const dot = fs.readFileSync(path.join(__dirname, diagram.stem + '.dot'), 'utf8');
    const result = viz.render(dot, { format: 'svg', engine: 'dot' });
    if (result.status !== 'success') throw new Error(JSON.stringify(result.errors));
    fs.writeFileSync(path.join(__dirname, diagram.stem + '.raw.svg'), result.output, 'utf8');
    const plain = viz.renderString(dot, { format: 'plain', engine: 'dot' });
    fs.writeFileSync(path.join(__dirname, diagram.stem + '.plain'), plain, 'utf8');
    layout.push({ stem: diagram.stem, warnings: result.errors, graphviz: viz.graphvizVersion });
    process.stdout.write(diagram.stem + ' rendered\n');
  }
  fs.writeFileSync(path.join(__dirname, 'layout.json'), JSON.stringify(layout, null, 2));
})();
