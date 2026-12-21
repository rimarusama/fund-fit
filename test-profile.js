// Self-check for the profile logic in index.html. Run: node test-profile.js
const fs=require('fs'),assert=require('assert');
const src=fs.readFileSync(__dirname+'/index.html','utf8');
const code=src.slice(src.indexOf('// PROFILE START'),src.indexOf('// PROFILE END'));
const {profile,Q}=new Function(code+';return {profile,Q}')();

const base={age:4,hz:4,inc:4,dep:4,ef:4,exp:4,fall:4,tax:0};
const sum=p=>p.parts.reduce((s,[,v])=>s+v,0);

// 1. Young, secure, experienced, long horizon: most risk, stocks allowed
let p=profile(base);
assert.equal(p.label,'Aggressive');
assert.deepEqual(p.parts,[['n50',34],['flexi',30],['mid',21],['short',10],['gold',5]]);
assert.match(p.stocks,/some of your equity/);

// 2. Same person, needs the money within a year: liquid only
p=profile({...base,hz:0});
assert.deepEqual(p.parts,[['liquid',100]]);

// 3. 3–5 year horizon caps them at Balanced, debt goes to short duration
p=profile({...base,hz:2});
assert.equal(p.label,'Balanced');
assert.deepEqual(p.parts,[['n50',30],['flexi',20],['short',40],['gold',10]]);

// 4. 1–3 years: Conservative, debt stays liquid
p=profile({...base,hz:1});
assert.equal(p.label,'Conservative');
assert.equal(p.parts.find(x=>x[0]==='liquid')[1],80);

// 5. The lower of capacity and comfort wins: secure young person who panics
p=profile({...base,fall:0,exp:1});            // tol 0.5 -> level 2
assert.equal(p.label,'Cautious');
assert(p.flags.some(f=>/more risk than you're comfortable/.test(f)));

// 6. Growth level splits unevenly (24.5 / 10.5) and must still add to 100
p=profile({...base,age:3,inc:3,dep:3,ef:4,exp:3,fall:3}); // cap 3.25, tol 3 -> level 4
assert.equal(p.label,'Growth');
assert.equal(sum(p),100);
assert(p.parts.every(([,v])=>Number.isInteger(v)));
assert.match(p.stocks,/skip them/);

// 7. Every possible answer combination gives whole parts adding to 100
const ids=Q.map(q=>q.id);let n=0;
(function walk(i,a){
  if(i===ids.length){const r=profile(a);assert.equal(sum(r),100,JSON.stringify(a));assert(r.parts.every(([,v])=>Number.isInteger(v)&&v>0));n++;return}
  for(const [,v] of Q[i].o)walk(i+1,{...a,[ids[i]]:v});
})(0,{});

// 8. ELSS only for old regime with room left and 3+ years; no emergency fund gets flagged first
assert.equal(profile({...base,tax:1}).elss,true);
assert.equal(profile({...base,tax:1,hz:1}).elss,false);
assert.equal(profile({...base,tax:0}).elss,false);
assert.match(profile({...base,ef:0}).flags[0],/First, build an emergency fund/);

console.log(`ok: profile checks passed (${n} answer combinations)`);
