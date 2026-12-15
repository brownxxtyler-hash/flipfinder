import assert from 'node:assert/strict';
import {purchasePlan,evidenceAge} from './static/research-tools.mjs';
const d=purchasePlan({offer:5000,low:8000,mid:10000,high:12000,fees:1000,shipping:500,reserve:500,goal:1000,budget:20000,quantity:2});
assert.equal(d.unitCost,7000);assert.equal(d.safeOffer,5000);assert.deepEqual(d.offers,[4000,4500,5000]);
assert.equal(d.affordable,2);assert.equal(d.capital,14000);assert.equal(d.budgetLeft,6000);assert.equal(d.batchLow,2000);assert.equal(d.batchMid,6000);assert.equal(d.batchHigh,10000);
assert.throws(()=>purchasePlan({offer:0,low:200,mid:100,high:300,fees:0,shipping:0,reserve:0,goal:0,budget:0,quantity:1}));
const r={comparables:[{date:'2026-01-01'},{date:'2026-04-01'}]};
assert.equal(evidenceAge(r,new Date('2026-05-01T00:00:00Z')).stale,true);
console.log('Research tools tests passed');
