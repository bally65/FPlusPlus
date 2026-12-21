// Node 20+, unzip and a public F++ checkout. Builds offline from a local UCI zip.
import assert from 'node:assert/strict';
import { readFileSync as read, writeFileSync, mkdtempSync, rmSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { tmpdir } from 'node:os';
import { join, resolve, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const sha = (s, encoding = 'hex') => createHash('sha256').update(s).digest(encoding);
const src = (s) => read(join(here, s), 'utf8');
const signatures = { dot: 3, accumulate: 4, sgd: 4, adamw: 6 };

// Each freestanding F++ object has one function and only an imported memory.
// Add an export for function 0. No linking or modification of the code section.
// Reject unsupported objects even when they happen to pass Wasm validation.
function expose(object, argc) {
  let i = 8;
  assert.equal(object.subarray(0, 8).toString('hex'), '0061736d01000000');
  const parts = [object.subarray(0, 8)], ids = [];
  function u32() {
    let v = 0;
    for (let shift = 0; shift <= 28; shift += 7) {
      const b = object[i++];
      assert(Number.isInteger(b));
      v += (b & 127) * 2 ** shift;
      if (b < 128) return v;
    }
    throw Error('Invalid section length');
  }
  while (i < object.length) {
    const start = i, id = object[i++], n = u32(), end = i + n;
    assert(end <= object.length);
    if (id === 0) {
      const size = u32();
      const name = object.subarray(i, i + size).toString();
      assert(['linking', 'target_features', 'producers', 'name'].includes(name), name);
    } else {
      ids.push(id);
      if (id === 1) assert.deepEqual([...object.subarray(i, end)],
        [1, 0x60, argc, ...Array(argc).fill(0x7f), 0]);
      if (id === 3) assert.deepEqual([...object.subarray(i, end)], [1, 0]);
      if (id === 10) {
        assert.equal(object[i], 1);
        parts.push(Buffer.from([7, 9, 1, 5, ...Buffer.from('fplus'), 0, 0]));
      }
      parts.push(object.subarray(start, end));
    }
    i = end;
  }
  assert.deepEqual(ids, [1, 2, 3, 10]);
  const bytes = Buffer.concat(parts), mod = new WebAssembly.Module(bytes);
  assert.deepEqual(WebAssembly.Module.imports(mod),
    [{ module: 'env', name: '__linear_memory', kind: 'memory' }]);
  assert.deepEqual(WebAssembly.Module.exports(mod), [{ name: 'fplus', kind: 'function' }]);
  return bytes.toString('base64');
}

function digits(zip, suffix, count, hash) {
  const data = execFileSync('unzip', ['-p', zip, 'optdigits.' + suffix], {maxBuffer: 1048576});
  assert.equal(sha(data), hash);
  const rows = data.toString().trim().split(/\r?\n/);
  assert.equal(rows.length, count);
  const bytes = Buffer.alloc(count * 65);
  rows.forEach((row, index) => {
    const fields = row.split(',').map(Number);
    assert.equal(fields.length, 65);
    fields.forEach((v, j) => assert(Number.isInteger(v) && v >= 0 && v <= (j === 64 ? 9 : 16)));
    bytes.set(fields, index * 65);
  });
  return bytes;
}

const [repo, archive, option] = process.argv.slice(2);
if (!repo || !archive || (option && option !== '--verify')) {
  throw Error('Usage: node build.mjs /path/to/FPlusPlus /path/to/uci.zip [--verify]');
}
const zip = resolve(archive);
const records = Buffer.concat([
  digits(zip, 'tra', 3823, 'e1b683cc211604fe8fd8c4417e6a69f31380e0c61d4af22e93cc21e9257ffedd'),
  digits(zip, 'tes', 1797, '6ebb3d2fee246a4e99363262ddf8a00a3c41bee6014c373ed9d9216ba7f651b8')
]);
const dir = mkdtempSync(join(tmpdir(), 'optdigits-'));
const kernels = {};
try {
  for (const [name, argc] of Object.entries(signatures)) {
    const file = join(dir, name + '.o');
    execFileSync(resolve(repo, 'fpp'), ['object', join(here, name + '.fplus'),
      '--direct', '--target', 'wasm32', '-o', file], {stdio: 'inherit'});
    kernels[name] = expose(read(file), argc);
  }
} finally { rmSync(dir, {recursive: true, force: true}); }
const payload = JSON.stringify({ kernels, records: records.toString('base64') });
const script = '\n"use strict";\n' + src('engine.js') + '\nconst packed=' + payload + ';\n' + src('ui.js') + '\n';
const html = src('page.template').replace('__HASH__', sha(script, 'base64'))
  .replace('__LICENSE__', () => src('../LICENSE').trim())
  .replace('__STYLE__', () => src('style.css')).replace('__JS__', () => script);
assert(html.includes(script) && html.includes(src('style.css')));
assert(!/<\/script/i.test(script));
if (option === '--verify') assert.equal(sha(src('index.html')), sha(html), 'rebuild differs');
else writeFileSync(join(here, 'index.html'), html);
console.log('WebAssembly', Object.keys(kernels).join(', '), '· optdigits bytes', records.length);
console.log('index.html', Buffer.byteLength(html), 'bytes', sha(html));
