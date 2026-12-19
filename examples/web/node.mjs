import {RegistryClient} from '../../sdk/typescript/dist/index.js';
const client=new RegistryClient(process.env.UAIREG_URL,process.env.UAIREG_TOKEN);
console.log(await client.models('portal','chat'));
