export async function models(session: string) {
 const r=await fetch('https://portal.example/api/chat-models',{headers:{Authorization:'Bearer '+session},redirect:'error'});
 if(!r.ok)throw Error('Unavailable');
 return await r.json() as Array<{model:string;target_id:string}>;
}
