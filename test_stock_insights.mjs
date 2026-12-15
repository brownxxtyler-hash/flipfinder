import assert from 'node:assert/strict';
import {stockInsights,holdingDays} from './static/stock-insights.mjs';
const now=new Date('2026-06-15T12:00:00Z'),ts=now.getTime()/1000,day=86400;
const base={category:'Gaming',actual_cost:10000,actual_fees:500,actual_shipping:500};
const rows=[
 {...base,id:'a',title:'Old',stage:'purchased',purchased_at:ts-40*day},
 {...base,id:'b',title:'New',stage:'purchased',purchased_at:ts-3*day},
 {...base,id:'c',title:'Unknown',stage:'purchased',purchased_at:null},
 {...base,id:'d',title:'Sold',stage:'sold',purchased_at:ts-20*day,sold_at:ts-10*day,actual_resale:16000},
 {...base,id:'e',title:'Loss',stage:'sold',purchased_at:ts-4*day,sold_at:ts-2*day,actual_resale:9000},
 {...base,id:'f',title:'Watch',stage:'watching'},
 {...base,id:'g',title:'Old sale',stage:'sold',purchased_at:ts-150*day,sold_at:ts-140*day,actual_resale:20000}
];
const d=stockInsights(rows,3,now,30);
assert.equal(d.stockCount,3);assert.equal(d.totalCost,33000);assert.equal(d.slowCount,1);assert.equal(d.slowCost,11000);assert.equal(d.undatedStock,1);
assert.deepEqual(d.buckets.map(b=>b.count),[1,0,1,0,0,1]);
assert.equal(d.sales,2);assert.equal(d.averageDays,6);assert.equal(d.medianDays,6);
assert.equal(d.categories[0].profit,3000);assert.equal(d.categories[0].cost,22000);
assert.equal(d.slow[0].id,'a');assert.equal(stockInsights(rows,3,now,60).slowCount,0);
assert.equal(holdingDays(ts+1,ts),null);assert.equal(holdingDays(ts-day/2,ts),0);
assert.equal(stockInsights([],3,now).medianDays,null);
console.log('Stock insight tests passed');
