export const yearLabel=y=>y.slice(0,4)+'–'+y.slice(-2);
export const money=cents=>'$'+(cents/100).toLocaleString('en-CA',{minimumFractionDigits:cents%100?2:0,maximumFractionDigits:2});
export function historyRows({years,series},cumulative){
 const acc=Object.fromEntries(Object.keys(series).map(id=>[id,[0,0,0,0]]));
 return years.map(year=>({
  year,
  sites:Object.entries(series).map(([id,values])=>{
   const row=values[year];
   if(!row)return {id,total:null};
   acc[id]=acc[id].map((n,i)=>n+row[i]);
   const parts=cumulative?acc[id]:row;
   return {id,parts,total:parts.reduce((a,b)=>a+b,0)};
  })
 }));
}
