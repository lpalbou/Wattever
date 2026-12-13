const assert=require('node:assert/strict');
const M=require('../web/capability-metrics.js');
const O=require('../web/capability-overview.js');

// Pairing on per-question codes: only questions answered by both sides count.
const pair=M.pairCodes('1100x- 1','1010101 ');
assert.equal(pair.n,5);
assert.deepEqual([pair.both_correct,pair.gained,pair.lost,pair.both_incorrect],[1,1,2,1]);
assert.equal(pair.delta_pp,-20);
assert(pair.ci_pp[0]<-20 && pair.ci_pp[1]>-20);
assert.equal(pair.mcnemar_exact_p,1);
assert.equal(pair.significant,false);
const strong=M.pairCodes('1'.repeat(40),'0'.repeat(40));
assert.equal(strong.delta_pp,100);
assert(strong.significant && strong.mcnemar_exact_p<0.001);
assert.deepEqual(M.commonPositions(['11x- ','1011 ','11111']),[0,1,2]);
assert.equal(M.scoreOn('1101',[0,1,2]),2/3);

// Intersection pairing of full runs: different budgets and subsets, shared questions only.
function run(id,ids,correct,extra={}){
  return {id,evaluation_key:id,protocol:{version:'v1',scoring_version:'s2',suite_digest:'d',selected_item_ids:ids,repeats:1,
    sampling:{temperature:extra.temperature ?? 0,top_p:null,seed:0},max_tokens:extra.max_tokens ?? 16384},
    results:ids.filter(item=>correct[item]!==undefined).map(item=>({item_id:item,repeat:0,status:correct[item]===null?'error':'ok',
      scoring:correct[item]===null?undefined:{scored:true,correct:correct[item]}}))};
}
const small=run('reasoning-on',['a','b'],{a:true,b:true},{temperature:0.6,max_tokens:32768});
const large=run('reasoning-off',['a','b','c','d'],{a:false,b:true,c:true,d:null});
const plain=M.compareRuns(small,large);
assert.equal(plain.eligible,false,'the strict comparison still refuses different protocols');
const shared=M.compareRuns(small,large,{pairing:'intersection'});
assert.equal(shared.eligible,true);
assert.equal(shared.intersection_items,2);
assert.equal(shared.only_in_b,2);
assert.deepEqual([shared.n,shared.gained,shared.lost],[2,1,0]);
assert.equal(shared.delta_pp,50);
assert.equal(shared.warnings.length,1);
const otherSuite=M.compareRuns(small,{...large,protocol:{...large.protocol,suite_digest:'other'}},{pairing:'intersection'});
assert.equal(otherSuite.eligible,false);
assert.deepEqual(otherSuite.reasons,['Suite digests differ.']);

// Common-items means with nested quick/full subsets: the smaller subset is the intersection.
const suites=[{key:'s1',title:'S1'},{key:'s2',title:'S2'}];
const cell=(codes,extra={})=>({codes,accuracy:extra.accuracy ?? null,suite_id:extra.suite_id || 'x',duration_s:extra.duration_s ?? 600,run_id:extra.run_id || codes});
const card=(id,s1,s2,extra={})=>({id,label:id,model:extra.model || 'm',reasoning:extra.reasoning || 'none',machine:extra.machine || 'M5',engine:extra.engine || 'oMLX',cloud:!!extra.cloud,
  complete:s1!==null && s2!==null,suite_count:[s1,s2].filter(Boolean).length,mean:extra.mean ?? null,eval_time_s:extra.time ?? 1200,
  suites:Object.fromEntries([['s1',s1],['s2',s2]].filter(([,value])=>value)),speed:{match:'none'}});
const full=card('full',cell('1111'),cell('1100'),{mean:0.75});          // full profile: 4 questions
const quick=card('quick',cell('10  '),cell('01  '),{mean:0.5,reasoning:'high'}); // quick profile: 2 of them
const partial=card('partial',cell('0000'),null);
const common=O.commonMeans([full,quick,partial],suites);
assert.deepEqual(common.counts,{s1:2,s2:2});
assert.equal(common.means.get('full').mean,1);      // both shared questions right in both suites; its own mean is lower
assert.equal(common.means.get('quick').mean,0.5);
assert.equal(common.means.has('partial'),false);

// Sorting: cards with fewer than six suites sort last, whatever the direction.
assert.deepEqual(O.sortCards([partial,quick,full],{key:'mean_common',dir:'desc'},common).map(item=>item.id),['full','quick','partial']);
assert.deepEqual(O.sortCards([partial,quick,full],{key:'mean_common',dir:'asc'},common).map(item=>item.id),['quick','full','partial']);
assert.deepEqual(O.sortCards([full,quick],{key:'time',dir:'asc'},common).map(item=>item.id),['full','quick']);

// Filters and grouping.
const cloud=card('cloud',cell('1111'),cell('1111'),{cloud:true,machine:'Cloud API',engine:'API',model:'c'});
assert.deepEqual(O.filterCards([full,quick,cloud],{location:'local'}).map(item=>item.id),['full','quick']);
assert.deepEqual(O.filterCards([full,quick,cloud],{reasoning:'on'}).map(item=>item.id),['quick']);
assert.deepEqual(O.filterCards([full,quick,partial],{completeOnly:true}).map(item=>item.id),['full','quick']);
assert.deepEqual(O.groupByModel([full,cloud,quick]).map(group=>[group.model,group.members.length]),[['m',2],['c',1]]);

// Baseline: same model at reasoning none on the same machine and engine, else the first ticked card.
assert.equal(O.defaultBaseline([quick,cloud,full]).id,'full');
assert.equal(O.defaultBaseline([cloud,quick]).id,'cloud');
const elsewhere=card('elsewhere',cell('1111'),cell('1111'),{machine:'RTX'});
assert.equal(O.defaultBaseline([quick,elsewhere]).id,'quick');

// Comparison rows: paired deltas, and time ratios only on the same machine and engine.
const compared=O.compareCards(full,quick,suites);
assert.equal(compared.rows[0].pair.n,2);
assert.equal(compared.rows[0].pair.delta_pp,-50);
assert.equal(compared.total_time.ratio,1);
assert.equal(O.compareCards(full,cloud,suites).total_time,null);
assert.equal(O.compareCards(full,partial,suites).rows[1].missing,true);
const versions=O.compareCards(card('v3',cell('11',{suite_id:'lb-v3'}),cell('11')),card('v2',cell('10',{suite_id:'lb-v2'}),cell('11')),suites);
assert.equal(versions.rows[0].comparable,false);
assert.equal(versions.rows[0].pair,null);
assert.equal(O.duration(90*60),'1.5 h');
assert.equal(O.duration(1500),'25 min');
console.log('Capability overview: common-item means, sorting, baselines and intersection pairing tests passed');
