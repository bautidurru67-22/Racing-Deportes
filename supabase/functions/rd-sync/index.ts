import { createRemoteJWKSet, jwtVerify } from "npm:jose@5.10.0";
const issuer="https://token.actions.githubusercontent.com";
const jwks=createRemoteJWKSet(new URL(issuer+"/.well-known/jwks"));
const repo="bautidurru67-22/Racing-Deportes";
Deno.serve(async req=>{
  if(req.method!=="POST") return new Response(null,{status:405});
  let run="";
  try{
    const {payload:p}=await jwtVerify((req.headers.get("Authorization")||"").replace(/^Bearer /,""),jwks,{
      issuer,audience:"rd-sync-xxezhcermghldofqpnsx",algorithms:["RS256"],maxTokenAge:360,
      subject:"repo:"+repo+":ref:refs/heads/main",requiredClaims:["exp","iat","run_id","run_attempt"]
    });
    if(p.repository_id!=="1434821293"||p.repository_owner_id!=="274951333"||
       p.workflow_ref!==repo+"/.github/workflows/daily-update.yml@refs/heads/main"||
       !["push","schedule","workflow_dispatch"].includes(String(p.event_name))) throw Error();
    run="gh-"+p.run_id+"-"+p.run_attempt;
  }catch{return new Response("identity rejected",{status:401});}
  if(Number(req.headers.get("content-length")||0)>1500000)return new Response(null,{status:413});
  const data=await req.json();
  const key=Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!;
  const result=await fetch(Deno.env.get("SUPABASE_URL")+"/rest/v1/rpc/rd_reconcile",{
    method:"POST",headers:{apikey:key,Authorization:"Bearer "+key,"Content-Type":"application/json"},
    body:JSON.stringify({job:run,batches:data})
  });
  if(!result.ok)return new Response("database "+result.status,{status:502});
  return Response.json(await result.json());
});
