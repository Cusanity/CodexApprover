
const fs=require('fs'),path=require('path'),crypto=require('crypto');
const {pathToFileURL}=require('url'),{createRequire}=require('module');
function isUser(b){
  return b?.role==='user'||(b?.role==='session'&&b.content?.role==='user');
}
function questionIn(e){
  if(e?.role!=='agent'||e.ev?.t!=='text'||e.ev.thinking||typeof e.ev.text!=='string')return undefined;
  const block=e.ev.text.match(/<options>([\s\S]*?)<\/options>\s*$/i);
  if(!block)return undefined;
  const options=Array.from(block[1].matchAll(/<option>([\s\S]*?)<\/option>/gi),m=>m[1].replace(/\s+/g,' ').trim());
  const yes=options.find(o=>/^yes\b/i.test(o));
  return e.id&&yes?{id:e.id,text:yes}:null;
}
function choiceFor(rows){
  let pending=null,current=null;
  for(const row of rows){
    const b=row.body,e=b?.role==='session'?b.content:null;
    if(isUser(b)){pending=null;current=null;continue}
    if(e?.role!=='agent')continue;
    if(e.ev?.t==='turn-start')current=null;
    const question=questionIn(e);
    if(question!==undefined){pending=null;current=question}
    if(e.ev?.t==='turn-end'){
      if(e.ev.status==='completed'&&current)pending=current;
      current=null;
    }
  }
  return pending;
}
async function readQuestion(request,endpoint,seq,decode){
  let before=seq+1,rows=[],observed;
  while(before>0){
    const after=Math.max(0,before-101);
    const page=await request(endpoint+'?after_seq='+after+'&limit=100');
    const first=observed===undefined;
    if(first&&page.hasMore)return null;
    const messages=(page.messages||[]).filter(row=>first||row.seq<before);
    if(first)observed=messages.at(-1)?.seq;
    const earlier=messages.filter(row=>row.content?.t==='encrypted').map(row=>({body:decode(row)}));
    rows=earlier.concat(rows);
    if(after===0||earlier.some(({body})=>isUser(body)||questionIn(body?.role==='session'?body.content:null)!==undefined))break;
    before=after+1;
  }
  return {choice:choiceFor(rows),observed};
}
function encrypt(body,s,nacl){
 const key=Buffer.from(s.encryptionKey,'base64'),plain=Buffer.from(JSON.stringify(body));
 if(s.encryptionVariant==='dataKey'){const n=crypto.randomBytes(12),c=crypto.createCipheriv('aes-256-gcm',key,n);return Buffer.concat([Buffer.from([0]),n,c.update(plain),c.final(),c.getAuthTag()]).toString('base64')}
 if(s.encryptionVariant==='legacy'){const n=crypto.randomBytes(nacl.secretbox.nonceLength);return Buffer.concat([n,Buffer.from(nacl.secretbox(plain,n,key))]).toString('base64')}
 throw Error('unsupported encryption');
}
async function scan(){
 const inspect=process.argv[2]==='--inspect', target=inspect?process.argv[3]:null;
 if(inspect&&!target)throw Error('session id required');
 const home=path.join(process.env.USERPROFILE,'.happy'),root=path.join(process.env.APPDATA,'npm','node_modules','happy'),dist=path.join(root,'dist');
 const file=fs.readdirSync(dist).find(n=>/^types-.*\.mjs$/.test(n));if(!file)throw Error('Happy runtime missing');
 const happy=await import(pathToFileURL(path.join(dist,file)).href),nacl=createRequire(path.join(root,'package.json'))('tweetnacl');
 const auth=JSON.parse(fs.readFileSync(path.join(home,'access.key'),'utf8')),sessions=JSON.parse(fs.readFileSync(path.join(home,'sessions.json'),'utf8')).sessions||{};
 const headers={Authorization:'Bearer '+auth.token,'Content-Type':'application/json'};
 async function request(endpoint,options={}){const r=await fetch(happy.c.serverUrl+endpoint,{...options,headers,signal:AbortSignal.timeout(10000)});if(!r.ok)throw Error((options.method||'GET')+' '+endpoint+': HTTP '+r.status);return r.json()}
 const remote=await request('/v1/sessions'),statePath=path.join(__dirname,'happy-answered.json');
 let state=fs.existsSync(statePath)?JSON.parse(fs.readFileSync(statePath,'utf8')):{};
 let inspected=false;
 for(const item of remote.sessions||[]){
  if(target&&item.id!==target)continue;
  const s=sessions[item.id];if(!item.active||!s||!Number.isSafeInteger(s.metadata?.hostPid))continue;
  try{process.kill(s.metadata.hostPid,0)}catch{continue}
  const endpoint='/v3/sessions/'+encodeURIComponent(item.id)+'/messages';
  const result=await readQuestion(request,endpoint,item.seq||0,row=>{
   const body=happy.z(Buffer.from(s.encryptionKey,'base64'),s.encryptionVariant,Buffer.from(row.content.c,'base64'));
   if(!body)throw Error('decryption failed for session '+item.id);
   return body;
  });
  if(!result)continue;
  const {choice,observed}=result;if(inspect){inspected=true;console.log(JSON.stringify({session:item.id,active:true,unansweredQuestion:Boolean(choice)}));continue}if(!choice)continue;
  const id=crypto.createHash('sha256').update(item.id+':'+choice.id).digest('hex');if(state[id])continue;
  const latest=await request('/v1/sessions');
  const live=(latest.sessions||[]).find(x=>x.id===item.id);
  if(!live?.active||!Number.isSafeInteger(observed)||live.seq!==observed)continue;
  state[id]=Date.now();fs.writeFileSync(statePath+'.tmp',JSON.stringify(state),{mode:0o600});fs.renameSync(statePath+'.tmp',statePath);
  const localId='codex-approver-'+id,content=encrypt({role:'user',content:{type:'text',text:choice.text},localKey:localId,meta:{sentFrom:'codex-approver'}},s,nacl);
  await request(endpoint,{method:'POST',body:JSON.stringify({messages:[{content,localId}]})});
  console.log('Happy answer submitted: '+item.id);
 }
 if(inspect&&!inspected)console.log(JSON.stringify({session:target,active:false,unansweredQuestion:false}));
}
module.exports={choiceFor,encrypt,readQuestion};
if(require.main===module){
 const inspect=process.argv[2]==='--inspect', lockPath=path.join(__dirname,'happy-scan.lock');
 let lock=null;
 try {if(!inspect)lock=fs.openSync(lockPath,'wx')}catch{process.exit(0)}
 scan().catch(error=>{console.error('Happy scan failed:',error);process.exitCode=1}).finally(()=>{
  if(lock!==null){fs.closeSync(lock);fs.unlinkSync(lockPath)}
 });
}

