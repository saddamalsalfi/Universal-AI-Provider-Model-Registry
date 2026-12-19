// Only the signed-in host's endpoint, no registry or provider token.
export async function loadModels(select) {
 const reply=await fetch('/api/chat-models',{credentials:'same-origin',redirect:'error'});
 if(!reply.ok)throw Error('Unavailable');
 select.replaceChildren(...(await reply.json()).map(row=>new Option(row.model,row.target_id)));
}
