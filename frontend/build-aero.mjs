import { readFile } from 'node:fs/promises';
import { build } from 'esbuild';
import { prepareShader } from '@vgpu/wgsl/prepare';

// React Bits supplies inline WGSL. vgpu 0.6 expects ShaderSource v2 with
// reflection metadata. Prepare it offline so browsers never load the parser.
const source = await readFile('frontend/AeroShards.jsx', 'utf8');
const vertex = source.match(/const SCREEN_VERTEX = `([^`]+)`;/)?.[1];
if (!vertex) throw new Error('Missing Aero Shards vertex stage');
const stages = new Set();
const contents = source.replace(/const (\w+_SHADER) = `([^`]+)`;/g, (_, name, raw) => {
  const wgsl = raw.replaceAll('${SCREEN_VERTEX}', () => vertex);
  if (wgsl.includes('${')) throw new Error(`Unknown shader interpolation in ${name}`);
  stages.add(name);
  const prepared = prepareShader(wgsl, name);
  return `const ${name} = ${JSON.stringify(prepared)};`;
});
if (stages.size !== 9) throw new Error('Review shader declarations after updating Aero Shards');

await build({
  entryPoints: ['frontend/aero-webgpu.jsx'],
  outfile: 'core/static/core/aero-webgpu.min.js',
  bundle: true,
  minify: true,
  target: 'es2020',
  legalComments: 'linked',
  plugins: [{
    name: 'prepare-aero-shaders',
    setup(builder) {
      builder.onLoad({ filter: /\/AeroShards\.jsx$/ }, () => ({ contents, loader: 'jsx' }));
    },
  }],
});
