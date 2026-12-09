import http from 'node:http';
const origin=process.env.ALLOWED_ORIGIN||'https://abdobadran11.github.io';
const key=process.env.GEMINI_API_KEY;
const token=process.env.ACCESS_TOKEN;
if(!key||!token)throw Error('GEMINI_API_KEY and ACCESS_TOKEN required');
http.createServer(async(req,res)=>{
res.setHeader('Access-Control-Allow-Origin',origin);
res.setHeader('Access-Control-Allow-Headers','Content-Type, Authorization');
res.setHeader('Access-Control-Allow-Methods','POST, OPTIONS');
res.setHeader('Content-Type','application/json');
const send=(code,data)=>{res.statusCode=code;res.end(JSON.stringify(data))};
if(req.method==='OPTIONS'){res.statusCode=204;return res.end()}
if(req.method!=='POST')return send(405,{error:'Method'});
if(req.headers.authorization!=='Bearer '+token)return send(401,{error:'Unauthorized'});
try{let body='';for await(const chunk of req){body+=chunk;if(body.length>16000)return send(413,{error:'Too large'})}
const {message}=JSON.parse(body);if(typeof message!=='string'||!message.trim()||message.length>4000)return send(400,{error:'Invalid message'});
const upstream=await fetch('https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-lite:generateContent',{method:'POST',headers:{'Content-Type':'application/json','x-goog-api-key':key},body:JSON.stringify({contents:[{parts:[{text:message}]}],generationConfig:{maxOutputTokens:512}}),signal:AbortSignal.timeout(30000)});
if(!upstream.ok)return send(502,{error:'Provider unavailable'});
const data=await upstream.json();const reply=data.candidates?.[0]?.content?.parts?.map(p=>p.text||'').join('');return reply?send(200,{reply}):send(502,{error:'Empty reply'});
}catch{return send(500,{error:'Request failed'})}
}).listen(process.env.PORT||8080,'0.0.0.0');
