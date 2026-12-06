import test from 'node:test';
import assert from 'node:assert/strict';
import {historyRows,money} from '../web/mine-model.mjs';
test('an absent year stays unknown, a reported zero stays zero and annual rows remain intact',()=>{
 const sample={years:['a','b','c'],series:{G:{a:[10,20,0,0],c:[0,1,0,0]},F:{b:[0,0,0,0]}}};
 const running=historyRows(sample,true), annual=historyRows(sample,false);
 assert.equal(running[1].sites[0].total,null);
 assert.equal(running[1].sites[1].total,0);
 assert.equal(running[2].sites[0].total,31);
 assert.equal(annual[2].sites[0].total,1);
 assert.equal(money(10257),'$102.57');
});
