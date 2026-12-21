// Shared by the browser and the independent numerical checks in verify.mjs.
const DigitLab = (() => {
  const TRAIN = 3823, TEST = 1797, D = 64, C = 10, SEED = 20261221;
  const VERSION = 'fpp-optdigits-f64-v1', MAX_EPOCHS = 100, MAX_LESSONS = 100;
  const choices = {
    width: [8, 16, 32, 64], batch: [16, 32, 64, 128],
    sgd: [0.005, 0.01, 0.03, 0.05, 0.1, 0.2, 0.3],
    adamw: [0.0001, 0.0003, 0.001, 0.003, 0.005, 0.01, 0.02]
  };
  const defaults = {width: 32, batch: 32, sgd: 0.1, adamw: 0.003};
  const check = ok => { if (!ok) throw Error('Invalid digit lab data'); };
  const integer = (x, lo, hi) => Number.isInteger(x) && lo <= x && x <= hi;
  const bytes = b64 => Uint8Array.from(atob(b64), c => c.charCodeAt(0));
  const row = 8 * D; // bytes per padded FP64 row
  function rng(seed) {
    let s = seed >>> 0;
    return () => {
      s ^= s << 13; s ^= s >>> 17; s ^= s << 5;
      return (s >>> 0) / 4294967296;
    };
  }
  function order(epoch) {
    const next = rng(SEED ^ Math.imul(epoch + 1, 0x9e3779b9));
    const indices = Uint16Array.from({length: TRAIN}, (_, i) => i);
    for (let i = TRAIN - 1; i > 0; --i) {
      const j = Math.floor(next() * (i + 1));
      const swap = indices[i]; indices[i] = indices[j]; indices[j] = swap;
    }
    return indices;
  }
  function prepare(packed) {
    const raw = bytes(packed.records);
    check(raw.length === (TRAIN + TEST) * (D + 1));
    const x = new Float64Array((TRAIN + TEST) * D), y = new Uint8Array(TRAIN + TEST);
    for (let i = 0, k = 0; i < y.length; ++i) {
      for (let j = 0; j < D; ++j) x[i * D + j] = raw[k++] / 16;
      y[i] = raw[k++];
      check(y[i] < C);
    }
    const modules = {};
    for (const name of ['dot', 'accumulate', 'sgd', 'adamw']) {
      modules[name] = new WebAssembly.Module(bytes(packed.kernels[name]));
    }
    return { x, y, modules };
  }

  // Each session has private memory. The four F++ functions share its addressing.
  // Their output pointers are disjoint from every input, including during backprop.
  function storage(data) {
    const memory = new WebAssembly.Memory({initial: 56, maximum: 56});
    const f = {}, view = new Float64Array(memory.buffer);
    for (const [name, module] of Object.entries(data.modules)) {
      f[name] = new WebAssembly.Instance(module, {env:{__linear_memory: memory}}).exports.fplus;
    }
    let cursor = 0;
    function alloc(n = D) {
      const start = cursor;
      cursor += n;
      check(cursor <= view.length);
      return view.subarray(start, cursor);
    }
    alloc(data.x.length).set(data.x);
    return {f, view, alloc, y: data.y};
  }

  class Model {
    constructor(store, settings, adam) {
      const {alloc} = store;
      this.store = store;
      this.h = settings.width;
      this.adam = adam;
      this.lr = adam ? settings.adamw : settings.sgd;
      this.rows = this.h + C + 2;
      this.w = alloc(this.rows * D);
      this.g = alloc(this.w.length);
      if (adam) {
        this.m = alloc(this.w.length);
        this.v = alloc(this.w.length);
      }
      this.b1 = (this.h + C) * D;
      this.b2 = this.b1 + D;
      this.outputRow = this.w.byteOffset + this.h * row;
      this.hidden = alloc();
      this.dh = alloc();
      this.p = alloc();
      this.tmp = alloc();
      this.den = alloc();
      this.first = alloc();
      this.scalar = alloc();
      this.steps = 0;
      const next = rng(SEED);
      for (let r = 0; r < this.h + C; ++r) {
        const n = r < this.h ? D : this.h;
        const scale = Math.sqrt(6 / (r < this.h ? D : this.h + C));
        for (let j = 0; j < n; ++j) this.w[r*D+j] = (next()*2-1) * scale;
      }
    }

    forward(x) {
      const {f} = this.store;
      const out = this.tmp.byteOffset, a = this.hidden.byteOffset;
      for (let j = 0; j < this.h; ++j) {
        f.dot(x, this.w.byteOffset + j*row, out);
        this.hidden[j] = Math.max(0, this.tmp[0] + this.w[this.b1+j]);
      }
      let high = -Infinity, best = 0;
      for (let k = 0; k < C; ++k) {
        f.dot(a, this.outputRow + k*row, out);
        const score = this.tmp[0] + this.w[this.b2+k];
        this.p[k] = score;
        if (score > high) { high = score; best = k; }
      }
      this.best = best;
      let norm = 0;
      for (let k = 0; k < C; ++k) {
        this.p[k] = Math.exp(this.p[k] - high);
        norm += this.p[k];
      }
      check(norm >= 1 && Number.isFinite(norm));
      for (let k = 0; k < C; ++k) this.p[k] /= norm;
      return best;
    }

    // dL/dlogit = softmax(logit) - one_hot(label).
    // Each scaled addition is a complete F++ vector kernel.
    backward(x, label) {
      const {f, view} = this.store;
      const d = this.dh.byteOffset, out = this.tmp.byteOffset;
      const s = this.scalar.byteOffset, a = this.hidden.byteOffset;
      this.dh.fill(0);
      for (let k = 0; k < C; ++k) {
        const delta = this.p[k] - (k === label ? 1 : 0);
        this.scalar[0] = delta;
        this.g[this.b2+k] += delta;
        const g = this.g.byteOffset + (this.h+k)*row;
        f.accumulate(g, a, s, out);
        view.set(this.tmp, g/8);
        f.accumulate(d, this.outputRow + k*row, s, out);
        this.dh.set(this.tmp);
      }
      for (let j = 0; j < this.h; ++j) {
        if (this.hidden[j] <= 0) continue;
        this.scalar[0] = this.dh[j];
        this.g[this.b1+j] += this.dh[j];
        const g = this.g.byteOffset + j*row;
        f.accumulate(g, x, s, out);
        view.set(this.tmp, g/8);
      }
    }

    update(n) {
      const {f} = this.store;
      const out = this.tmp.byteOffset, s = this.scalar.byteOffset;
      ++this.steps;
      const fix1 = 1 - 0.9**this.steps, fix2 = 1 - 0.999**this.steps;
      this.scalar[0] = this.lr;
      for (let r = 0; r < this.rows; ++r) {
        const start = r*D, w = this.w.byteOffset + r*row;
        for (let j = 0; j < D; ++j) {
          const i = start+j;
          const grad = this.g[i] / n;
          if (this.adam) {
            this.m[i] = 0.9 * this.m[i] + 0.1 * grad;
            this.v[i] = 0.999 * this.v[i] + 0.001 * grad * grad;
            this.first[j] = this.m[i] / fix1;
            this.den[j] = Math.sqrt(this.v[i] / fix2) + 1e-8;
          } else this.first[j] = grad;
        }
        if (this.adam) {
          this.scalar[1] = start < this.b1 ? 1 - this.lr*0.01 : 1;
          f.adamw(w, this.first.byteOffset, this.den.byteOffset, s, s+8, out);
        } else f.sgd(w, this.first.byteOffset, s, out);
        this.w.set(this.tmp, start);
      }
    }

    batch(indices, start, end) {
      this.g.fill(0);
      for (let i = start; i < end; ++i) {
        const index = indices[i];
        this.forward(index*row);
        this.backward(index*row, this.store.y[index]);
      }
      this.update(end-start); // last minibatch can be shorter
    }

    measure() {
      let correct = 0, loss = 0;
      for (let i = TRAIN; i < TRAIN+TEST; ++i) {
        const label = this.store.y[i];
        if (this.forward(i*row) === label) ++correct;
        loss -= Math.log(Math.max(this.p[label], 1e-300));
      }
      return {correct, loss: loss / TEST};
    }

    // Omit zero-padded lanes from the portable representation.
    active(r) {
      return r < this.h ? D : (r === this.rows-1 ? C : this.h);
    }
    save() {
      const fields = {};
      for (const key of this.adam ? ['w','m','v'] : ['w']) {
        const values = [];
        for (let r = 0; r < this.rows; ++r) {
          values.push(...this[key].subarray(r*D, r*D+this.active(r)));
        }
        fields[key] = values;
      }
      return fields;
    }
    load(fields, steps) {
      this.steps = steps;
      for (const key of this.adam ? ['w','m','v'] : ['w']) {
        const a = fields[key];
        check(Array.isArray(a) && a.length === 75*this.h+C);
        let i = 0;
        this[key].fill(0);
        for (let r = 0; r < this.rows; ++r) {
          for (let j = 0; j < this.active(r); ++j) {
            const value = a[i++];
            check(Number.isFinite(value) && Math.abs(value) <= (key === 'v' ? 1e8 : 1e4));
            if (key === 'v') {
              check(value >= 0 && Math.abs(this.m[r*D+j]) <= 100*Math.sqrt(value)+1e-15);
            }
            this[key][r*D+j] = value;
          }
        }
      }
    }
  }

  class Lab {
    constructor(data, config = defaults, saved = null) {
      this.settings = {};
      for (const key of Object.keys(choices)) {
        check(choices[key].includes(config[key]));
        this.settings[key] = config[key];
      }
      const store = storage(data);
      this.scratch = store.alloc();
      this.models = [false, true].map(adam => new Model(store, this.settings, adam));
      this.batches = Math.ceil(TRAIN / this.settings.batch);
      this.epoch = this.batch = this.lessons = 0;
      this.history = [];
      if (saved) this.restore(saved);
      else this.record();
      this.indices = order(this.epoch);
    }
    get steps() { return this.epoch*this.batches + this.batch + this.lessons; }
    get latest() { return this.history[this.history.length-1]; }
    record() {
      this.history.push({
        epoch: this.epoch, batch: this.batch, lessons: this.lessons,
        scores: this.models.map(m => m.measure())
      });
    }
    next() {
      check(this.epoch < MAX_EPOCHS);
      const n = this.settings.batch, start = this.batch*n;
      for (const m of this.models) m.batch(this.indices, start, Math.min(TRAIN, start+n));
      if (++this.batch === this.batches) {
        ++this.epoch;
        this.batch = 0;
        this.record();
        this.indices = order(this.epoch);
        return true;
      }
      return false;
    }
    input(values) {
      check(values.length === D && values.every(v => v >= 0 && v <= 1 && Number.isFinite(v)));
      this.scratch.set(values);
      return this.scratch.byteOffset;
    }
    predict(values) {
      const x = this.input(values);
      return this.models.map(m => {
        const digit = m.forward(x);
        return {digit, probs:m.p.slice(0,C), hidden:m.hidden.slice(0,m.h)};
      });
    }
    teach(values, label) {
      check(integer(label,0,9) && values.some(v => v>0) && this.lessons < MAX_LESSONS);
      const x = this.input(values);
      for (const m of this.models) {
        m.g.fill(0);
        m.forward(x);
        m.backward(x,label);
        m.update(1);
      }
      ++this.lessons;
      this.record();
    }
    snapshot() {
      return {
        format: VERSION, seed: SEED, settings: {...this.settings},
        epoch: this.epoch, batch: this.batch, lessons:this.lessons,
        history: this.history.map(p => ({...p, scores:p.scores.map(s => ({...s}))})),
        models: this.models.map(m => m.save())
      };
    }
    restore(state) {
      check(state.format === VERSION && state.seed === SEED);
      const valid = p => integer(p.epoch,0,MAX_EPOCHS) && integer(p.batch,0,this.batches-1) &&
        (!p.batch || p.epoch<MAX_EPOCHS) && integer(p.lessons,0,MAX_LESSONS);
      check(valid(state) && Array.isArray(state.history) && state.history.length === state.epoch+state.lessons+1);
      check(Array.isArray(state.models) && state.models.length === 2);
      this.epoch = state.epoch;
      this.batch = state.batch;
      this.lessons = state.lessons;
      for (const p of state.history) {
        const prev = this.latest;
        check(valid(p) && Array.isArray(p.scores) && p.scores.length===2);
        if (!prev) check(!p.epoch && !p.batch && !p.lessons);
        else if (prev.lessons === p.lessons) check(p.epoch === prev.epoch+1 && p.batch === 0);
        else check(p.lessons === prev.lessons+1 && p.epoch === prev.epoch && p.batch >= prev.batch);
        const scores = p.scores.map(({correct,loss}) => {
          check(integer(correct,0,TEST) && Number.isFinite(loss) && loss >= 0 && loss < 700);
          return {correct,loss};
        });
        this.history.push({epoch:p.epoch, batch:p.batch, lessons:p.lessons, scores});
      }
      const last = this.latest;
      check(last.epoch===this.epoch && last.batch<=this.batch && last.lessons===this.lessons);
      this.models.forEach((m,i) => {
        m.load(state.models[i],this.steps);
        const score = m.measure();
        if (last.batch===this.batch) {
          const expected = last.scores[i];
          check(expected.correct===score.correct && Math.abs(expected.loss-score.loss) < 1e-9);
        }
      });
    }
    static from(data, state) {
      check(state && state.format === VERSION && state.settings);
      return new Lab(data, state.settings, state);
    }
  }

  return {prepare, Lab, TRAIN, TEST, SEED, defaults, choices, MAX_EPOCHS, MAX_LESSONS, VERSION};
})();
