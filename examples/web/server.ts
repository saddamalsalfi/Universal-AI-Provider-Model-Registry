import {RegistryClient} from '@uaireg/client';
export function chatModels(client: RegistryClient, requireChat: (req: Request)=>Promise<void>){
 return async(req:Request)=>{
  await requireChat(req);
  return Response.json(await client.models('portal','chat'),{headers:{'Cache-Control':'no-store'}});
 }
}
