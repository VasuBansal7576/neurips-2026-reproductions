import {strict as assert} from 'node:assert';
import {createHash} from 'node:crypto';

export const gaps=['G','S','P'] as const;
export type Gap=typeof gaps[number];
export type Value='A'|'B'|'revoked'|'pending';
export type Edit=readonly [Gap,Value];
export const methods=['blind-early','blind-late','revision-early','revision-late','clear-first','poll-all'] as const;
export type Method=typeof methods[number];
export const conditions=['clean','stop'] as const;
export type Cell={id:string,h:number,edits:Edit[],method:Method,restart:typeof conditions[number]};
export type Token={job:string,seen:number};
export type Result={job:string,v:number,effect:string};
export const digest=(b:string|Buffer)=>createHash('sha256').update(b).digest('hex');
export const histories: Edit[][]=[[]];
for(const value of ['A','B','revoked'] as const)for(const g of gaps)histories.push([[g,value]]);
histories.push(
 [['G','A'],['S','revoked']],
 [['S','A'],['P','revoked']],
 [['G','revoked'],['S','B']],
 [['G','A'],['P','B']],
 [['G','A'],['S','B'],['P','A']],
 [['S','A'],['S','A']]
);
export const cases:Cell[]=[];
for(const [h,edits] of histories.entries())for(const method of methods)for(const restart of conditions){
  cases.push({id:'report-'+String(h).padStart(2,'0')+'-'+method+'-'+restart,h,edits,method,restart});
}
assert.equal(new Set(cases.map(x=>x.id)).size,192);
export const byId=new Map(cases.map(x=>[x.id,x]));
export function cell(id:string):Cell{const c=byId.get(id);assert(c);return c}
export function verifyToken(t:Token,id:string){
  assert.deepEqual(t,{job:id,seen:1});
}
