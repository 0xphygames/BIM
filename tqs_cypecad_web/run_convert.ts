import fs from 'fs';
import path from 'path';
import { runTqsToCypecadPipeline } from './lib/ifc/pipeline';

const src = process.argv[2];
const outDir = process.argv[3];
const raw = fs.readFileSync(src, 'utf8');
const name = path.basename(src);
const result = runTqsToCypecadPipeline(raw, name);
fs.mkdirSync(outDir, { recursive: true });
const base = result.report.outputFileName.replace(/\.ifc$/i, '');
fs.writeFileSync(path.join(outDir, base + '.ifc'), result.ifcContent, 'utf8');
fs.writeFileSync(
  path.join(outDir, base + '_report.json'),
  JSON.stringify(result.report, null, 2),
  'utf8'
);
console.log('OK', base, 'bytes=', result.ifcContent.length, 'swept=', result.report.sweptSolidAfterCount, 'brepAfter=', result.report.brepAfterCount);
