"""ちょこまな みまもり / Streamlit.
Run with streamlit run app.py. Backend: chokomana-watch.
"""
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile, gettempdir

import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(page_title="ちょこまな みまもり", page_icon="🍀",
                   layout="wide", initial_sidebar_state="collapsed")
st.markdown(
    '<style>[data-testid="stHeader"],#MainMenu,footer{display:none}'
    '.block-container{padding:0!important;max-width:none!important}'
    'iframe[title*="chokomana_manager_"]{display:block;width:100%;border:0}</style>',
    unsafe_allow_html=True,
)

FRONTEND = r'''<!doctype html>
<html lang="ja"><head><meta charset="utf-8"><script>(function(cfg){
'use strict';
let w=window,d=document;
if(cfg.parent){try{w=parent;d=w.document}catch{w=window;d=document}}
if(w.__cmUxDiagnosticsV2){w.__cmUxDiagnosticsV2.mount();return}
const LIMIT=1500,KEY='cm_ux_v2:'+cfg.source,BUILD='20261125.ux3';
let rows=[],dropped=0,storage='available',timer=null,pending=null,quiet=null;
const id=()=>w.crypto?.randomUUID?.()||Math.random().toString(36).slice(2)+Date.now();
const clean=v=>String(v||'').replace(/https?:\/\/[^\s<>"']+/g,'[url]').replace(/(?:Bearer\s+\S+|sb_(?:secret|publishable)_\S+|eyJ[\w.-]+)/gi,'[token]').replace(/\b[a-f0-9]{24,}\b/gi,'[id]').replace(/[\w.+-]+@[\w.-]+\.[a-z]{2,}/gi,'[email]').slice(0,140);
try{const old=JSON.parse(w.localStorage.getItem(KEY)||'null');if(Array.isArray(old?.records)){rows=old.records.slice(-LIMIT);dropped=old.dropped||0}}catch{storage='unavailable'}
function persist(){timer=null;try{w.localStorage.setItem(KEY,JSON.stringify({records:rows,dropped}))}catch{storage='unavailable'}}
function log(kind,action,details={}){
 const r={id:id(),at:new Date().toISOString(),origin:'browser',source_app:cfg.source,build:BUILD,kind,action:clean(action)};
 for(const k of ['status','duration_ms','action_id','trace_id','menu_id','stage','http_status','method','endpoint','width','height','overflow_px','error_type','line','response_count','metric'])if(details[k]!==undefined)r[k]=typeof details[k]==='string'?clean(details[k]):details[k];
 rows.push(r);if(rows.length>LIMIT){dropped+=rows.length-LIMIT;rows.splice(0,rows.length-LIMIT)}if(!timer)timer=w.setTimeout(persist,1000);return r;
}
function box(){return {width:w.innerWidth,height:w.innerHeight,overflow_px:Math.max(0,d.documentElement.scrollWidth-w.innerWidth)}}
function paint(fn){w.requestAnimationFrame(()=>w.requestAnimationFrame(fn))}
function response(stage,explicit=false){
 const p=pending;if(!p)return;
 if(!p.first){p.first=true;paint(()=>{if(pending===p)log('first_response',p.action,{action_id:p.id,duration_ms:Math.round(w.performance.now()-p.start),stage,metric:'first_visible_change_plus_two_frames'})})}
 w.clearTimeout(quiet);quiet=w.setTimeout(()=>{
  if(pending!==p||p.network||p.bridge)return;
  paint(()=>{if(pending!==p)return;log('response_settled',p.action,{action_id:p.id,duration_ms:Math.round(w.performance.now()-p.start),stage,status:explicit?'render_callback_observed':'dom_quiet_estimate',metric:'dom_quiet_180ms_plus_two_frames',response_count:p.changes,...box()});pending=null})
 },180);
}
function intent(e){const t=e.target?.closest?.('button,a,input[type=range],select');if(!t||t.disabled||t.closest('[data-cm-ux-control]'))return;
 if(t.matches('input[type=range],select')&&e.type==='click')return;
 if(pending)log('action_interrupted',pending.action,{action_id:pending.id,status:'superseded'});
 const action=t.id||t.getAttribute('aria-label')||t.textContent?.trim()||t.tagName;
 const p={id:id(),action:clean(action),start:w.performance.now(),first:false,changes:0,network:0,bridge:false};pending=p;
 const a=t.closest('a');let trace=null;try{if(a)trace=new URL(a.href,w.location.href).searchParams.get('cm_trace')}catch{}
 log('intent',action,{action_id:p.id,trace_id:/^[a-f0-9]{16}$/.test(trace||'')?trace:undefined,menu_id:t.dataset?.menu,...box()});
 if(a&&a.target==='_blank'){log('external_launch',cfg.source,{action_id:p.id,trace_id:trace,status:'destination_not_observed_in_this_tab'});pending=null;return}
 w.setTimeout(()=>{if(pending===p){log('response_timeout',p.action,{action_id:p.id,duration_ms:Math.round(w.performance.now()-p.start),status:p.first?'final_response_unconfirmed':'no_visible_response',...box()});pending=null}},20000);
}
d.addEventListener('click',intent,true);d.addEventListener('change',intent,true);
const obs=new w.MutationObserver(list=>{
 if(list.every(x=>x.target?.closest?.('[data-cm-ux-control]')))return;
 if(pending){pending.changes++;response('dom_change')}mount();
});
function attach(){if(d.body)obs.observe(d.body,{childList:true,subtree:true,characterData:true,attributes:true,attributeFilter:['hidden','class','disabled','aria-busy']});mount()}
function safePath(url){try{return new URL(url,w.location.href).pathname.replace(/[a-f0-9-]{24,}/gi,'[id]').slice(0,100)}catch{return '[unknown]'}}
const originalFetch=w.fetch;
if(originalFetch)w.fetch=async function(input,options){const p=pending,began=w.performance.now(),path=safePath(typeof input==='string'?input:input?.url);if(p)p.network++;
 try{const result=await originalFetch.apply(this,arguments);log('network',options?.cmAction||'fetch',{endpoint:path,method:options?.method||input?.method||'GET',http_status:result.status,duration_ms:Math.round(w.performance.now()-began),action_id:p?.id,status:result.ok?'ok':'error'});return result}
 catch(e){log('network',options?.cmAction||'fetch',{endpoint:path,duration_ms:Math.round(w.performance.now()-began),action_id:p?.id,status:'error',error_type:e?.name});throw e}
 finally{if(p&&pending===p){p.network--;response('network_finished')}}
};
w.addEventListener('error',e=>log('browser_error','uncaught',{error_type:e.error?.name||'resource_error',line:e.lineno,status:'error'}),true);
w.addEventListener('unhandledrejection',e=>log('browser_error','promise_rejection',{error_type:e.reason?.name||'Error',status:'error'}));
w.addEventListener('resize',()=>log('viewport','resize',box()));w.addEventListener('pagehide',persist);
try{new w.PerformanceObserver(l=>{for(const e of l.getEntries())log('long_task','main_thread',{duration_ms:Math.round(e.duration)})}).observe({type:'longtask',buffered:true})}catch{}
function receive(e){if(e.source!==parent||e.data?.type!=='streamlit:render')return;
 const a=e.data.args||{},r=a.response||a.result||a.ack||a.stamp_result;
 for(const row of a.ux_server_records||[])if(row?.id&&!rows.some(x=>x.id===row.id)){rows.push(row);if(rows.length>LIMIT){rows.shift();dropped++}}
 if(a.ux_launch)log('launch','server_stage',a.ux_launch);
 if(a.plan_launch)log('launch','assignment_received',{trace_id:a.plan_launch.nonce?.slice(0,16),menu_id:a.plan_launch.menu_id,status:'received'});
 if(pending){pending.bridge=false;response(r?.ok===false?'server_error':'server_render')}
}
window.addEventListener('message',receive);
function sent(value){if(pending){pending.bridge=true;log('bridge','request',{action_id:pending.id,stage:value?.action||value?.type||'state'})}}
function ready(stage){response(stage,true)}
function download(){log('export','ux_log');persist();const blob=new Blob([JSON.stringify({schema_version:2,log_type:'chokomana_ui_ux',source_app:cfg.source,build:BUILD,exported_at:new Date().toISOString(),retention:{max_records:LIMIT,dropped,storage},coverage:{intent:true,first_response:true,settled_dom_estimate:true,exact_paint_or_task_completion:false,server_records:rows.some(r=>r.origin==='server')},environment:box(),records:rows},null,2)],{type:'application/json'});const url=w.URL.createObjectURL(blob),a=d.createElement('a');a.href=url;a.download='chokomana_'+cfg.source+'_ux_'+Date.now()+'.json';a.dataset.cmUxControl='';d.body.append(a);a.click();a.remove();w.setTimeout(()=>w.URL.revokeObjectURL(url),1000)}
function mount(){if(cfg.mount===false||!d.body||d.getElementById('cmUxLogDownload'))return;const b=d.createElement('button');b.id='cmUxLogDownload';b.dataset.cmUxControl='';b.type='button';b.textContent='動作ログ';b.setAttribute('aria-label','UI・応答速度・エラーの動作ログを保存');b.style.cssText='font:12px system-ui;min-height:30px;padding:4px 9px;border:1px solid #becdca;border-radius:8px;background:#fff;color:#315f65;z-index:18000;flex:none';b.onclick=download;const nav=d.querySelector('.cm-hub-nav-inner,.top,.topbar,header');if(nav){nav.append(b)}else{b.style.position='fixed';b.style.right='8px';b.style.top='8px';d.body.append(b)}}
w.__cmUxDiagnosticsV2={log,ready,sent,mount,download,get records(){return rows},get dropped(){return dropped}};
if(d.readyState==='loading')d.addEventListener('DOMContentLoaded',attach,{once:true});else attach();log('lifecycle','module_ready',box());
})({"source": "manager"});
</script><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><meta name="theme-color" content="#247968"><meta name="apple-mobile-web-app-capable" content="yes"><meta name="description" content="ちょこまなの学習を見守り、スタンプで応援する保護者アプリ。"><link rel="apple-touch-icon" href="/icon-192.png"><style>@import url('https://fonts.googleapis.com/css2?family=Noto+Sans+JP:wght@400;500;600;700;800&display=swap');
:root{--ink:#263f3a;--green:#247968;--mint:#e9f3ee;--muted:#788a83;--line:#e7ece7;--paper:#f7f8f3;--orange:#de8d55}*{box-sizing:border-box}body{margin:0;font:14px/1.8 'Noto Sans JP',system-ui,sans-serif;color:var(--ink);background:var(--paper)}button,input,select{font:inherit}button,a,input,select{-webkit-tap-highlight-color:transparent}button{cursor:pointer;border:0;border-radius:12px;background:none;color:inherit;min-height:44px;padding:10px 18px;font-weight:600}button:disabled{opacity:.5;cursor:wait}button:hover:not(:disabled){filter:brightness(.96)}button:focus-visible,a:focus-visible,input:focus-visible,select:focus-visible{outline:3px solid #d69c55;outline-offset:3px}a{color:inherit;text-decoration:none}h1{font-size:25px;letter-spacing:.03em;line-height:1.6;margin:5px 0}h2{font-size:22px;line-height:1.7;margin:5px 0 12px;letter-spacing:.03em}h3{font-size:16px;margin:0 0 4px}p{margin:6px 0 15px}.layout{display:grid;grid-template-columns:236px minmax(0,1fr);min-height:100vh}aside{background:#fff;border-right:1px solid var(--line);padding:39px 25px;position:fixed;width:236px;height:100dvh;display:flex;flex-direction:column}.brand{display:flex;gap:12px;align-items:center;font-size:19px;font-weight:800;line-height:1.4}.brand small{font-size:11px;color:var(--green);letter-spacing:.35em;display:block;margin-top:4px}.brandmark{width:47px;height:47px;background:var(--green);border-radius:17px;display:grid;place-items:center;color:#fff;font-size:29px}.side-note{font-size:12px;color:var(--muted);margin:35px 0 30px;line-height:2}nav{display:grid;gap:9px}nav button{text-align:left;padding:13px 14px;display:flex;gap:12px;align-items:center;font-size:14px}nav button.active{color:var(--green);background:var(--mint)}nav i{width:7px;height:7px;background:var(--orange);border-radius:50%}.side-bottom{margin-top:auto;padding:15px 8px;color:#8b9b92;font-size:12px}.side-bottom small{font-size:8px;letter-spacing:.14em}.leaf{font-size:70px;line-height:1.2;color:#c7d9c7}main{grid-column:2;padding:38px 5.4vw 25px;max-width:1500px;width:100%}header{display:flex;justify-content:space-between;align-items:center;gap:15px;margin-bottom:31px}.eyebrow{font-size:10px;letter-spacing:.18em;font-weight:700;color:var(--green)}#date{color:var(--muted);font-size:11px;letter-spacing:.08em}.card{background:white;border:1px solid var(--line);border-radius:22px;padding:25px 29px;margin-bottom:22px;box-shadow:0 3px 15px #244b3512}.muted{color:var(--muted);font-size:13px}.fine{color:var(--muted);font-size:11px}.text{color:var(--green);font-size:12px;padding:8px 11px}.primary{background:var(--green);color:#fff}.secondary{background:var(--mint);color:var(--green)}.full{width:100%;display:flex;justify-content:space-between;margin-top:28px}.login-layout{display:grid;grid-template-columns:1fr 1fr;gap:7%;align-items:center;min-height:65vh}.welcome{padding:12px 0}.welcome h2{font-size:29px;font-weight:600}.welcome p{font-size:12px;color:var(--muted);line-height:2.2}.welcome-art{height:175px;position:relative;max-width:320px}.bigmark{position:absolute;left:65px;top:13px;width:125px;height:125px;border-radius:43px;background:#e1eee0;color:var(--green);font-size:76px;text-align:center;line-height:1.5;transform:rotate(-8deg)}.bigmark span{position:absolute;font-size:44px;right:-20px;top:-22px;color:#90ad80;transform:rotate(38deg)}.orbit{position:absolute;font-size:32px;color:#dcaa6d}.orbit.one{top:12px;left:30px}.orbit.two{top:57px;left:220px;transform:rotate(20deg)}.art-badge{position:absolute;bottom:15px;left:105px;background:#fff;border-radius:20px;padding:6px 16px;box-shadow:0 3px 15px #2e48320d;font-size:10px;color:var(--green)}.feature-pills{display:flex;gap:6px;flex-wrap:wrap}.feature-pills span{font-size:10px;color:var(--green);border:1px solid #cfddd0;border-radius:30px;padding:5px 9px}.login-card{padding:32px;max-width:420px}.login-card h2{margin-top:9px}label{display:block;font-size:12px;font-weight:500;margin:16px 0}input,select{width:100%;background:#fcfdfb;border:1px solid #dce5dc;border-radius:10px;padding:12px;color:var(--ink);min-height:45px;margin-top:7px}input::placeholder{color:#a2ada4;font-size:12px}.hero{background:#e7f0e6;position:relative;overflow:hidden;display:flex;justify-content:space-between;align-items:center;min-height:215px;border:0;padding:29px 33px}.hero h2{font-size:26px;font-weight:600}.hero p{font-size:12px;color:#65816b;margin-bottom:0}.hero-symbol{font-size:130px;line-height:.9;color:#a9c2a2;transform:rotate(-15deg);margin-right:25px}.hero-symbol span{display:block;font-size:9px;transform:rotate(15deg);color:#6b8c6b;margin-top:22px}.notice{display:flex;align-items:center;gap:18px;padding:21px 25px}.notice p{font-size:11px;color:var(--muted);margin:0}.notice h3{font-size:13px}.notice button{margin-left:auto;white-space:nowrap;font-size:12px}.notice-symbol{width:43px;height:43px;flex-shrink:0;background:#fff3dc;border-radius:15px;color:#b78b3f;display:grid;place-items:center;font-size:30px}.stats{display:grid;grid-template-columns:repeat(3,1fr);gap:17px}.stats .card{padding:21px 23px}.stats span{font-size:11px;color:var(--muted)}.stats b{font-size:35px;font-weight:500;display:block;color:var(--green);line-height:1.6}.stats small{font-size:11px;font-weight:400;margin-left:10px;color:var(--muted)}.section-head{display:flex;align-items:center;justify-content:space-between;gap:12px;margin:8px 0 15px}.section-head h2{font-size:17px;margin:0}.timeline{padding:6px 27px}.event{display:grid;grid-template-columns:58px 35px 1fr;gap:13px;padding:20px 0;border-bottom:1px solid var(--line);align-items:start}.event:last-child{border-bottom:0}.event time{font-size:11px;color:var(--muted);padding-top:4px}.event-icon{border-radius:12px;background:var(--mint);color:var(--green);width:35px;height:35px;text-align:center;line-height:35px}.event h3{font-size:13px}.event p{font-size:11px;color:var(--muted);margin:3px 0}.empty{padding:35px 12px;text-align:center;color:var(--muted);font-size:12px}.stamps{display:grid;grid-template-columns:repeat(5,1fr);gap:10px;margin:22px 0 3px}.stamp{background:#faf9f2;min-height:110px;border:1px solid #f0eadb;display:flex;flex-direction:column;align-items:center;justify-content:center;padding:10px 5px;gap:8px;font-size:11px}.stamp span{font-size:34px;line-height:1.3}.stamp:nth-child(2n){background:#eff6ed;border-color:#e0ebdf}.record-controls{display:flex;align-items:center;gap:14px;margin-top:16px}.record-btn{background:#fff0e7;color:#b56b40}.record-btn.recording{background:#b65c4e;color:white}audio{max-width:100%;height:42px;margin:14px 0;display:block}.messages{display:grid;gap:12px}.message{border:1px solid var(--line);background:#fff;border-radius:18px;padding:18px 22px;max-width:88%}.message.parent{justify-self:end;background:#edf4ec;border-color:#deeadc}.message.child{justify-self:start}.message p{margin:0}.message .stamp-body{font-size:19px;padding:10px 0}.message small{font-size:10px;color:var(--muted)}.inline{display:flex;align-items:center;gap:15px;flex-wrap:wrap}.inline label{max-width:140px;margin:6px 0}.filters{display:flex;gap:14px;align-items:end;flex-wrap:wrap}.filters label{min-width:110px}.filters .grow{flex:1;min-width:160px}.target{display:flex;align-items:center;gap:15px;border-bottom:1px solid var(--line);padding:13px 0}.target .grow{flex:1;font-size:12px}.target small{display:block;font-size:10px;color:var(--muted)}.target button{font-size:11px;min-width:90px}.target.done .grow:before{content:'🌸 ';}.pin-card form{display:flex;align-items:end;gap:14px;flex-wrap:wrap}.pin-card label{max-width:170px;margin:5px 0}.pin-card button{margin-bottom:0}.locked{opacity:.5}.audit-row{padding:10px 0;border-bottom:1px solid var(--line)}footer{display:flex;justify-content:space-between;font-size:9px;color:#99a69a;margin-top:45px;padding-top:15px;border-top:1px solid var(--line)}#alert{padding:12px 18px;background:#fff0e8;color:#995235;border-radius:12px;font-size:12px;margin-bottom:20px}.dialog-alert{padding:10px 14px;background:#fff0e8;color:#995235;border-radius:12px;font-size:13px;margin:0 0 12px}#toast{position:fixed;bottom:30px;left:50%;transform:translateX(-50%);background:var(--ink);color:#fff;border-radius:15px;padding:13px 22px;z-index:100;box-shadow:0 4px 30px #0002;max-width:90vw;font-size:13px}[hidden]{display:none!important}@media(min-width:1500px){main{padding-left:80px;padding-right:80px}}@media(max-width:1000px){.layout{grid-template-columns:190px minmax(0,1fr)}aside{width:190px;padding:30px 15px}main{padding:30px 4vw}.brand{font-size:16px}.brandmark{width:40px;height:40px}.login-layout{gap:25px}.login-card{padding:24px}.welcome h2{font-size:24px}.hero-symbol{font-size:95px;margin-right:0}.stamps{grid-template-columns:repeat(3,1fr)}.stats{gap:10px}.stats .card{padding:17px}.notice{flex-wrap:wrap}.notice button{margin-left:60px}}@media(max-width:700px){.layout{display:block}aside{position:relative;width:100%;height:auto;padding:17px 20px;background:var(--paper);border:0}.brandmark{width:36px;height:36px;border-radius:12px;font-size:23px}.brand{font-size:16px}.brand small{font-size:9px}.side-note,.side-bottom{display:none}nav{position:fixed;bottom:0;left:0;right:0;display:flex;background:#fff;border-top:1px solid var(--line);padding:6px 5px max(8px,env(safe-area-inset-bottom));z-index:30;justify-content:space-around}nav button{font-size:12px;display:flex;flex-direction:column;gap:0;padding:3px 10px;line-height:1.8;min-width:90px}nav button span{font-size:10px}nav i{position:absolute;top:8px;margin-left:40px}main{padding:12px 18px 90px}header{margin-bottom:20px}h1{font-size:20px}h2{font-size:19px}.login-layout{display:flex;flex-direction:column;min-height:0;gap:12px}.welcome{width:100%;padding:0 10px}.welcome-art{display:none}.welcome h2{font-size:23px}.welcome h2 br{display:none}.welcome p{font-size:11px;line-height:1.8}.feature-pills{display:none}.login-card{width:100%;max-width:none;margin-top:4px}.card{padding:21px 20px;border-radius:18px;margin-bottom:16px}.hero{padding:22px;min-height:190px}.hero h2{font-size:21px}.hero-symbol{font-size:75px;margin-right:-10px}.hero-symbol span{display:none}.hero p{font-size:10px}.notice{gap:10px;padding:17px}.notice-symbol{width:30px;height:35px;font-size:25px}.notice>div:nth-child(2){flex:1}.notice button{margin-left:40px;min-height:38px;padding:7px 15px}.stats{gap:8px}.stats .card{padding:13px 9px}.stats span{font-size:9px}.stats b{font-size:28px}.stats small{font-size:9px;margin-left:5px}.section-head h2{font-size:16px}.section-head .fine{display:none}.event{grid-template-columns:43px 29px 1fr;gap:9px;padding:17px 0}.event-icon{width:29px;height:29px;line-height:29px;font-size:12px}.timeline{padding:2px 17px}.event h3{font-size:12px}.event time{font-size:10px}.stamps{grid-template-columns:repeat(3,1fr)}.stamp{font-size:10px;min-height:95px}.stamp span{font-size:29px}.filters{gap:10px}.filters label{flex:1;min-width:100px}.filters .grow{flex-basis:100%;margin-top:0}.message{max-width:95%;padding:15px}.pin-card label{max-width:none;flex:1;min-width:120px}.pin-card button{width:100%}.target .grow{font-size:11px}footer{margin-top:25px}footer span{display:none}#toast{bottom:95px;width:max-content;text-align:center}}

.medal-compose{border-top:1px solid var(--line);margin:18px 0;padding-top:5px}.requirement-row{display:grid;grid-template-columns:minmax(160px,1fr) 140px 65px 20px 50px;gap:8px;align-items:center;margin:9px 0}.requirement-row select,.requirement-row input{margin:0;min-width:0;font-size:12px;padding:10px 8px}.requirement-row .text{padding:8px 2px}.medal-progress{margin:15px 0;padding:14px;background:#f8faf4;border-radius:13px;border:1px solid #e1eadb}.medal-progress strong{font-size:12px;display:block}.medal-progress>small{display:block;margin-top:4px}.medal-condition{display:grid;grid-template-columns:19px minmax(0,1fr);gap:3px 5px;margin-top:12px;border-top:1px solid #e4ebdf;padding-top:10px}.condition-check{grid-row:span 4;color:#9ca68e}.complete .condition-check{color:#247968;font-weight:800}.condition-label{font-size:12px}.condition-need{grid-column:2;font-size:12px}.condition-earned{grid-column:2;display:flex;gap:5px;flex-wrap:wrap}.earned-medal{padding:2px 7px;border-radius:12px;background:#fff;font-size:12px}.medal-condition>small{grid-column:2}.message h3{font-size:14px;margin-bottom:7px}.message .medal-progress{min-width:min(380px,100%)}@media(max-width:700px){.requirement-row{grid-template-columns:minmax(0,1fr) 65px 20px 45px;padding:12px;background:#f8faf5;border-radius:12px;gap:7px}.requirement-target{grid-column:1/-1}.requirement-grade{grid-column:1}.requirement-count{grid-column:2}.requirement-row select{font-size:12px}.message .medal-progress{min-width:0}.message{width:95%}}

.difficult-item{display:flex;align-items:flex-start;gap:16px;padding:16px 0;border-bottom:1px solid var(--line,#e9e4da)}.difficult-item:last-child{border-bottom:0}.difficult-body{flex:1;min-width:0}.difficult-body h3{margin:6px 0}.difficult-body p{white-space:pre-wrap;overflow-wrap:anywhere;margin:8px 0}.difficult-body pre{max-height:260px;overflow:auto;white-space:pre-wrap;overflow-wrap:anywhere;font-size:12px}.difficult-body summary{cursor:pointer;padding:8px 0;font-size:14px}.difficult-item>button{flex:none;min-height:44px}#difficultCount{font-size:14px;color:#786d5c}.difficult-pagination{justify-content:space-between;margin-top:12px}@media(max-width:600px){.difficult-item{flex-direction:column;gap:8px}.difficult-item>button{width:100%}#difficultTitle{font-size:20px}}
.event{grid-template-columns:70px 36px minmax(0,1fr) minmax(130px,auto)}.event-reward{display:flex;align-items:center;justify-content:flex-end;gap:8px;flex-wrap:wrap}.stamp-target-btn{min-height:38px;padding:6px 10px;background:#fff5df;border:1px solid #d7bc82;border-radius:10px;color:#735719;font-size:13px;white-space:nowrap}.support-badges{display:flex;gap:5px;flex-wrap:wrap;margin-top:6px}.support-badge{display:inline-flex;align-items:center;gap:4px;padding:3px 7px;background:white;border:2px solid var(--support-color,#43814d);border-radius:10px;font-size:12px;line-height:1.3}.support-badge b{font-size:21px}.support-badge small{font-size:10px;color:var(--support-color,#43814d)}.plan-support-row{display:flex;align-items:center;gap:12px;padding:10px 0;border-bottom:1px solid #ebe7df}.plan-support-row:last-child{border-bottom:0}.plan-support-row small{display:block;font-size:11px;color:#736c61}.low-rate{color:#b04d36;font-weight:700}.learning-bars{display:grid;gap:10px;margin-top:20px}.learning-bar-row{display:grid;grid-template-columns:minmax(140px,1fr) 2fr 50px;gap:10px;align-items:center;font-size:12px}.bar-track{height:20px;background:#eef0e9;border-radius:5px;overflow:hidden}.bar-fill{height:100%;background:#438979;border-radius:5px}.bar-label{overflow-wrap:anywhere}.learning-bar-row b{white-space:nowrap}#stampDialog{width:min(620px,calc(100% - 24px));max-height:90dvh;overflow:auto;border:1px solid #d4d9ce;border-radius:20px;padding:20px;color:inherit;background:#fffdf8}#stampDialog::backdrop{background:#162f2b80}#stampChoices{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:7px;margin:16px 0}.stamp-choice{min-height:60px;font-size:13px;border:2px solid #e5e0d5;background:white;border-radius:12px;padding:7px}.stamp-choice.selected{border-color:#258068;background:#eef7ef}.actor-preview{display:inline-block;border:2px solid;padding:3px 9px;border-radius:10px;font-size:13px;margin:8px}.difficult-item{display:grid;grid-template-columns:minmax(0,1fr) auto;padding:8px 0;gap:8px;align-items:center}.difficult-body h3{font-size:13px;margin:2px 0}.difficult-body>p{margin:3px 0;font-size:12px;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}.difficult-body small{font-size:10px}.difficult-body summary{font-size:11px;padding:3px 0}.difficult-item>button{min-height:34px;width:auto;padding:5px 8px;font-size:12px}.difficult-body details[open] p{display:block;font-size:12px;white-space:pre-wrap}.difficult-pagination{margin-top:4px}#difficultSection .card{padding:10px 16px}.difficult-actions{display:flex;flex-direction:column;gap:6px;align-items:stretch}.difficult-actions>*{min-height:34px;padding:5px 8px;font-size:12px;border-radius:12px;font-weight:600;text-align:center;white-space:nowrap;display:flex;align-items:center;justify-content:center}@media(max-width:600px){.event{grid-template-columns:44px 24px minmax(0,1fr);gap:8px}.event-reward{grid-column:3;justify-content:flex-start}.event-icon{width:24px;font-size:14px}.learning-bar-row{grid-template-columns:110px minmax(60px,1fr) 42px;font-size:11px;gap:6px}#stampChoices{grid-template-columns:repeat(2,minmax(0,1fr))}.difficult-item{grid-template-columns:minmax(0,1fr) auto}.difficult-item>button{width:auto}.plan-support-row{gap:7px}.plan-support-row strong{font-size:13px}}

/* Shared vector artwork: the same stamp is displayed on the learner hub. */
.cm-stamp-art{display:block;width:104px;max-width:100%;height:auto}.support-badge{padding:0!important;border:0!important;background:none!important;display:inline-block!important}.stamp,.stamp-choice{padding:5px!important;display:flex;align-items:center;justify-content:center;min-width:0}#stampChoices{grid-template-columns:repeat(auto-fill,minmax(108px,1fr))}.support-badges{gap:6px}.support-badges .cm-stamp-art{width:82px}

/* Stamps communicate through pictures only. */
.cm-stamp-icon{display:block;width:34px;height:34px;max-width:none}.support-badges{display:flex;flex-wrap:wrap;gap:5px}.support-badge{display:inline-flex!important;align-items:center;justify-content:center;width:42px!important;height:42px!important;min-height:42px!important;padding:3px!important;border:1.5px solid!important;border-radius:11px!important;background:#fff!important;flex:0 0 auto;cursor:pointer}.support-badge .cm-stamp-icon{width:32px;height:32px}.stamps,#stampChoices{display:grid!important;grid-template-columns:repeat(auto-fill,minmax(48px,1fr))!important;gap:7px!important}.stamp,.stamp-choice{width:100%!important;min-height:50px!important;height:50px!important;padding:5px!important}.stamp-choice.selected{border-width:2px}.supporter-editor{display:grid;grid-template-columns:minmax(0,1fr) minmax(90px,.6fr);gap:8px;margin:10px 0 16px}.supporter-editor .inline{grid-column:1/-1}.supporter-editor label{min-width:0}#stampWhoDialog{max-width:280px;text-align:center}#stampWhoName{font-size:18px;font-weight:700}#stampDialog{max-height:90dvh;overflow-y:auto}

.support-badge{border-color:var(--stamp-color,#43814d)!important}

#supporterManagement{margin-top:18px}#supporterManagement h3{margin-top:0}#supporterManagement>label{max-width:340px}.person-row{display:grid;grid-template-columns:minmax(0,1fr) 100px 66px;gap:8px;align-items:center;margin:10px 0}.person-row input,.person-row select{min-width:0;width:100%;margin:0}.person-row button{padding:9px 10px}#supporterAddForm{padding-top:10px;border-top:1px solid var(--line,#e3e9e6)}#difficultSection.has-difficulties>.card{border-color:#dfa762;background:#fff9ee;box-shadow:0 0 0 1px #dfa76240}#difficultSection.has-difficulties #difficultTitle{color:#8c571b}#difficultSection.has-difficulties #difficultCount{display:inline-block;background:#f7dfbd;color:#75440c;border-radius:14px;padding:3px 10px;font-size:16px;font-weight:800}@media(max-width:480px){.person-row{grid-template-columns:minmax(0,1fr) 84px 58px;gap:6px}.person-row button{padding:8px 5px}}

/* Compact, readable rows at phone width. */
.plan-support-row{padding:12px 0!important;gap:8px!important}.plan-support-row strong{font-size:16px!important;line-height:1.4}.plan-support-row small{font-size:12px!important;margin:3px 0!important}.plan-support-row.is-completed{background:#e8f4ec;border-left:4px solid #509475;border-radius:8px;padding:10px!important;margin:4px 0}.stamp-target-btn{font-size:13px!important;min-height:38px!important;padding:7px 10px!important;white-space:nowrap}.event{display:grid!important;grid-template-columns:44px minmax(0,1fr);gap:6px 10px!important;padding:12px 0!important}.event h3{font-size:15px!important;line-height:1.4!important;margin:0!important}.event time{font-size:11px!important}.event-reward{grid-column:2;display:flex!important;flex-wrap:wrap;align-items:center;gap:8px!important;margin:0!important}.event-reward .support-badge{width:40px!important;height:40px!important}.event-reward .support-badge svg{width:29px!important;height:29px!important}.recommendation{color:#835a14!important;font-weight:700}.graduation-recommended{background:#fff5d8}
@media(max-width:600px){.target{gap:10px!important;padding:12px 0!important}.target button{font-size:13px!important;min-width:90px;padding:8px!important}.person-row{grid-template-columns:minmax(0,1fr) 72px 56px!important;gap:6px!important}.person-row input,.person-row select{min-width:0;padding:8px!important}}

@media(max-width:600px){html,body{overflow-x:clip}.filters{gap:10px!important}.filters label{margin:4px 0!important;min-width:0!important}.filters .grow{min-width:0!important}.card{padding:16px!important}#nav{box-sizing:border-box;max-width:100%;left:0;right:0}#nav button{min-width:0!important;padding:8px 2px!important}.supporter-management label{margin:4px 0}}
.login-head{display:flex;align-items:center;gap:8px}.login-head h2{flex:1;min-width:0;margin:0!important}.login-head select{width:auto;min-width:76px;margin:0;padding:4px 8px;min-height:36px}.login-head button{min-height:36px;padding:0 8px;font-size:18px}#loginLogStatus:empty{display:none}.login-summary{display:flex;flex-direction:column;gap:2px;margin:8px 0 4px;font-size:13px}.login-summary div{display:flex;align-items:baseline;gap:8px;flex-wrap:wrap}.login-summary i{display:inline-block;width:9px;height:9px;border-radius:50%}.login-summary b{font-size:17px;color:var(--ink)}.login-summary small{color:var(--muted);font-size:12px}.login-dot-morning{fill:#247968}.login-dot-evening{fill:#de8d55}.login-chart svg{display:block;width:100%;height:auto}.login-chart text{font-size:10px;fill:#788a83}.login-slot{margin:6px 0 10px}.golden-box{margin:2px 0 6px;border-bottom:1px solid var(--line)}.golden-box>summary{cursor:pointer;font-size:13px;color:var(--muted);padding:4px 0}.golden-form{display:flex;flex-wrap:wrap;align-items:center;gap:6px 12px;margin:2px 0 8px;padding:4px 0;font-size:13px}#loginLogSummary:empty{display:none}.golden-form b{font-size:13px;color:var(--ink);flex-basis:100%}.golden-form label{display:flex;align-items:center;gap:4px;margin:0;font-size:13px}.golden-form label span{min-width:2.4em;font-weight:600}.golden-form select{min-height:34px;padding:2px 4px;width:auto;margin:0;font-size:13px}.golden-form button{min-height:34px;padding:4px 12px;font-size:13px;border-radius:999px}#planTimeForm select:disabled,#goldenForm select:disabled,#restForm select:disabled{opacity:.6}button.pin-lock{white-space:nowrap}.login-golden-tag{font-size:12px;color:var(--muted);margin-left:8px;font-weight:400}.login-summary div{display:grid!important;grid-template-columns:10px auto 1fr;column-gap:8px;row-gap:0;align-items:baseline;margin-bottom:6px}.login-summary div small{grid-column:2/-1;margin:0;font-size:12px;color:var(--muted);line-height:1.4}.login-slot h4{margin:0 0 2px;font-size:13px;color:var(--ink)}.login-chart text.login-time{font-size:8.5px;fill:#263f3a}.login-note{font-size:11px;color:var(--muted);margin:0}.login-recent-box summary{font-size:13px;color:var(--muted);cursor:pointer;margin-top:4px}.login-recent{width:100%;border-collapse:collapse;font-size:13px;margin-top:4px}.login-recent th,.login-recent td{border-bottom:1px solid var(--line);padding:3px 6px;text-align:left}.login-recent td.none{color:#b4beb9}
</style><title>ちょこまな みまもり</title><style>
.balance-fields{display:grid;gap:0}
.balance-group{padding:.5rem 0;border-bottom:1px solid #dce9e0}
.balance-head{display:flex;align-items:center;justify-content:space-between;gap:.5rem;margin:0}
.balance-head b{font-size:15px}
.balance-pct{display:flex;align-items:center;gap:.3rem;margin:0;max-width:none;font-size:14px}
.balance-pct input{width:4.2rem;min-height:36px;margin-top:0;padding:.25rem .5rem;text-align:right}
.balance-chips{display:flex;flex-wrap:wrap;gap:.35rem;margin-top:.35rem}
.balance-chip{min-height:32px;padding:.2rem .7rem;border-radius:999px;font-size:13px;border:1px solid #1f6f5c;background:#e6f2ec;color:#1f6f5c;font-weight:600}
.balance-chip[aria-pressed="false"]{background:#fff;color:#8a948f;border-color:#c9d3cd;border-style:dashed;font-weight:400}
.balance-foot{display:flex;align-items:center;justify-content:space-between;gap:.5rem;flex-wrap:wrap;margin-top:.6rem}
.balance-foot p{margin:0}
.balance-source,.show-row{display:flex;align-items:center;gap:.5rem;flex-wrap:wrap;padding:.45rem 0}
.balance-source{justify-content:space-between}.balance-source button,.show-row button{min-height:40px}
.show-row+.show-row{border-top:1px solid #dce9e0}.show-row small{display:block}
.show-unit{display:block;margin:.2rem 0;font-weight:700;color:#1f6f5c}
#showRequestsSection{margin-top:1rem}#planSummary{margin:.25rem 0 .75rem}
.stats button.card { text-align: left; font-weight: 400; }
.stats button.card:hover { border-color: var(--green); }
.stats { grid-template-columns: repeat(4, minmax(0, 1fr)) !important; }
@media (max-width: 520px) { .stats { gap: 6px !important; } .stats .card { padding: 12px 8px !important; } .stats span { font-size: 11px !important; white-space: nowrap; } .stats b { font-size: 28px !important; white-space: nowrap; } .stats small { margin-left: 3px !important; } }
#statsPage .card { min-width: 0; padding: 16px; }
#statsPage h2 { margin: 0 0 4px; font-size: 18px; }
#statsPage .analysis-filters {
  display: grid;
  grid-template-columns: minmax(0, 1.15fr) repeat(3, minmax(0, 1fr)) auto;
  align-items: end;
  gap: 10px;
  margin-bottom: 8px;
}
#statsPage .analysis-filters label, #statsPage .analysis-filters select { margin: 0; min-width: 0; }
#statsRefresh { white-space: nowrap; }
#statsStatus:empty { display: none; }
#statsTable { margin: 0 0 12px; padding: 0; list-style: none; }
#statsPage .analysis-filters .stats-search { grid-column: 1 / -1; }
#statsSearch { width: 100%; }
.unit-record { padding: 0 !important; }
.unit-summary { display: grid; grid-template-columns: minmax(0, 1fr) auto; align-items: center; gap: 4px 10px; width: 100%; min-height: 48px; padding: 8px 12px; border: 0; border-radius: 0; background: transparent !important; color: var(--ink) !important; text-align: left; font: inherit; cursor: pointer; }
.unit-summary:hover { background: #eef5f1 !important; }
.unit-summary:focus-visible { outline: 2px solid var(--green); outline-offset: -2px; }
.unit-summary-title { font-size: 14px; font-weight: 700; line-height: 1.5; overflow-wrap: anywhere; }
.unit-summary-meta { display: flex; flex-wrap: wrap; gap: 4px; grid-column: 1; }
.unit-chip { font-size: 11px; line-height: 1.6; padding: 0 7px; border-radius: 99px; background: #eef3f0; color: #445b53; white-space: nowrap; }
.unit-chip.low { background: #fbe9e4; color: #a0402a; }
.unit-chip.good { background: #e3f1ea; color: #1d6b55; }
.unit-chip.state { background: #fff4dc; color: #7a5a12; }
.unit-summary-arrow { grid-column: 2; grid-row: 1 / span 2; color: var(--muted); font-size: 13px; transition: transform .15s; }
.unit-summary[aria-expanded="true"] .unit-summary-arrow { transform: rotate(180deg); }
.unit-detail { padding: 0 12px 12px; }
.unit-detail[hidden] { display: none; }
.stats-more { width: 100%; margin: 0 0 12px; }
#statsTable:empty { display: none; }
.unit-record {
  padding: 10px 12px;
  border: 1px solid var(--line);
  border-bottom: 0;
  overflow-wrap: anywhere;
}
.unit-record:first-child { border-radius: 10px 10px 0 0; }
.unit-record:last-child { border-bottom: 1px solid var(--line); border-radius: 0 0 10px 10px; }
.unit-record:only-child { border-radius: 10px; }
.unit-record:nth-child(even) { background: #f8fbf9; }
.unit-record-header { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 12px; }
.unit-record-title { flex: 1 1 14rem; min-width: 0; margin: 0; font-size: 14px; }
.unit-record-actions { display: flex; flex-wrap: wrap; gap: 6px; }
.unit-record-actions button { min-height: 40px; padding: 4px 10px; font-size: 12px; }
.unit-record-metrics {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 5.5rem), 1fr));
  gap: 6px 10px;
  margin: 8px 0 0;
  font-size: 12px;
  line-height: 1.5;
}
.unit-record-metrics dt { color: #526a62; font-size: 11px; }
.unit-record-metrics dd { margin: 0; font-variant-numeric: tabular-nums; }
.timeline-medal {
  --medal-bg: #f4f5f5;
  --medal-border: #cad2cf;
  --medal-ink: #3c514a;
  display: inline-grid;
  grid-template-columns: auto minmax(0, 1fr);
  align-items: center;
  gap: 7px;
  padding: 4px 9px;
  border: 1px solid var(--medal-border);
  border-radius: 10px;
  background: var(--medal-bg);
  color: var(--medal-ink);
  line-height: 1.35;
}
.timeline-medal[data-grade="gold"] { --medal-bg: #fff4ce; --medal-border: #d9ae4c; --medal-ink: #674700; }
.timeline-medal[data-grade="silver"] { --medal-bg: #edf2f8; --medal-border: #a5b5c8; --medal-ink: #354c66; }
.timeline-medal[data-grade="bronze"] { --medal-bg: #fbeadf; --medal-border: #d5a185; --medal-ink: #773d22; }
.plan-medals { display:flex; flex-wrap:wrap; gap:5px; margin-top:6px; }
.timeline-medal-icon { font-size: 20px; }
.timeline-medal strong, .timeline-medal small { display: block; overflow-wrap: anywhere; }
.timeline-medal strong { font-size: 13px; }
.timeline-medal small { font-size: 11px; }
.timeline-bet { display: inline-block; margin: 2px 0; padding: 1px 8px; border-radius: 999px; background: #ffd966; color: #5a3d00; font-size: 12px; font-weight: 700; line-height: 1.6; }
.timeline-bet.is-lost { background: #f3dcd6; color: #8a2f1c; }
.medal-score { margin-left: 6px; font-weight: 400; white-space: nowrap; }
#analysisSuggest h3 { margin: 0 0 4px; }
.suggest-notice { display: block; width: 100%; margin: 0 0 14px; padding: 10px 14px; border: 1px solid #e3b4ab; border-radius: 12px; background: #fff4f1; color: #c0392b; font-weight: 700; font-size: 15px; text-align: left; cursor: pointer; }
.suggest-notice[hidden] { display: none; }
#analysisSuggest .plan-support-row { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; border-top: 1px solid #e3e9e6; }
#analysisSuggest .grow { flex: 1 1 260px; min-width: 0; }
#analysisSuggest small { display: block; }
#analysisSuggest .actions { display: flex; gap: 8px; flex-wrap: wrap; }
.medal-score[data-guess] { color: #a0402a; font-weight: 700; }
#analysisBalance > summary, #analysisReview > summary, #analysisRecommended > summary, #analysisSettings > summary, #analysisTable > summary, #sorobanErrorsCard > summary { cursor: pointer; font-weight: 700; }
#analysisBalance .section-head { margin-top: 10px; }
#analysisBalance h3 { margin: 0; }
#analysisBalance #dailyLimitForm { margin-bottom: 0; }
#limitRequest{border:2px solid #e0a94f;background:#fffaf0;margin-bottom:16px}#limitRequest h2{margin:0 0 4px;font-size:18px}#limitRequest .inline{gap:10px}
#planTimeNote + h3 { margin-top: 18px !important; }
.analysis-priority-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 8px 16px;
  align-items: center;
  padding: 11px 12px;
  margin-top: 8px;
  background: #f8fbfa;
  border: 1px solid #dce7e2;
  border-radius: 10px;
  overflow-wrap: anywhere;
}
.analysis-priority-row p { margin: 4px 0; }
.analysis-priority-actions { display: flex; flex-wrap: wrap; gap: 6px; }
.analysis-priority-actions button { min-height: 38px; padding: 5px 10px; }
.analysis-detail { grid-column: 1 / -1; border-top: 1px solid #dce7e2; padding-top: 9px; }
.analysis-detail ul { margin: 8px 0 12px; padding-inline-start: 22px; }
.analysis-advice { white-space: pre-wrap; }
.analysis-detail h4 { margin: 14px 0 4px; }
.analysis-detail li + li { margin-top: 6px; }
@media (max-width: 850px) {
  #statsPage .analysis-filters { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 520px) {
  .analysis-priority-row { grid-template-columns: minmax(0, 1fr); }
  .unit-record-actions button { min-height: 44px; }
}
#analysisSettings h3 { margin: 18px 0 0; }
#analysisSettings h3 + p { margin: 2px 0 0; }
#analysisSettings .analysis-priority-row { grid-template-columns: minmax(0, 1fr) auto; }
.layout {
  height: 100dvh;
  grid-template-rows: minmax(0, 1fr);
  min-height: 0;
  overflow: hidden;
}
#managerScroll {
  min-width: 0;
  min-height: 0;
  overflow-y: scroll;
  overscroll-behavior-y: contain;
  scrollbar-gutter: stable;
  padding-bottom: 72px;
}
#managerScroll:focus-visible { outline: 2px solid var(--green); outline-offset: -2px; }
@media (max-width: 700px) {
  .layout { display: flex; flex-direction: column; }
  .layout > aside { flex: 0 0 auto; }
  #nav button { flex: 1; min-width: 0; padding-inline: 2px; text-align: center; }
  #nav button span { overflow-wrap: anywhere; }
  #managerScroll { flex: 1 1 0; padding-bottom: 96px; }
  /* 2026-12-24：スマホではメニューを画面の上（ロゴの下）に置く。下に固定すると、右下に出るStreamlitのマークに「投稿」が隠れて押せなかった。 */
  .layout > aside { padding: 12px 12px 8px; }
  #nav { position: static; margin-top: 10px; padding: 4px; gap: 2px; border: 1px solid var(--line); border-radius: 16px; }
  #nav button { position: relative; align-items: center; justify-content: center; min-height: 48px; padding: 4px 2px !important; line-height: 1.5; white-space: nowrap; }
  #nav button span { overflow-wrap: normal; }
  /* 2027-01-03：「レポート」が増えて6つになったので、3つずつ2段にする（1段だと文字がはみ出す）。 */
  #nav:not([hidden]) { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); }
  /* 「学習の仕組み」で7つになった。3つずつ並べ、あまった最後の1つは横いっぱいにする。 */
  #nav button:last-child:nth-child(3n+1) { grid-column: 1 / -1; }
  #nav button { flex-direction: row; gap: 4px; min-height: 44px; }
  #nav i { top: 5px; left: 50%; margin-left: 12px; }
  #managerScroll { padding-bottom: 72px; }
  #toast { bottom: 24px; }
}

/* きょうの学習：毎日見る情報を上に、コンパクトに */
#homePage .hero{min-height:0;padding:14px 20px;margin-bottom:12px}
#homePage .hero h2{font-size:18px;margin:0 0 2px}
#homePage .hero .eyebrow,#homePage .hero-symbol{display:none}
#homePage .stats{gap:8px;margin-bottom:16px}
#homePage .stats .card{padding:10px 12px;margin-bottom:0;border-radius:16px;text-align:center}
#homePage .stats span{font-size:11px}
#homePage .stats b{font-size:24px;line-height:1.3}
#homePage .stats small{margin-left:3px}
#homePage #showRequestsSection{margin-top:0}
#homePage .section-head{margin:4px 0 10px}
#homePage .section-head h2{font-size:18px;margin:0}
#homePage .section-head .text{white-space:nowrap}
#settingsPage #supporterManagement,#settingsPage .notice{margin-top:0}
/* 2027-01-03：「学習の仕組み」（メニューの1つ。復習のしくみ・1日の進め方・レポート活用を図で残す）。
   色はほかの画面と同じものだけを使う：緑（--green）・うすい緑（--mint）・紙の色（--paper）・線（--line）と、スタンプのボタンと同じクリーム色。 */
.guide{--cream:#fff5df;--cream-line:#d7bc82;--cream-ink:#735719}
.guide-tabs{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:4px;padding:4px;margin-bottom:16px;background:#fff;border:1px solid var(--line);border-radius:16px}
.guide-tabs button{min-height:44px;padding:6px 2px;background:transparent;color:var(--muted);font-weight:600;line-height:1.4}
.guide-tabs button[aria-selected=true]{background:var(--mint);color:var(--green)}
.guide-card h3{margin:0 0 4px;font-size:16px}
.guide-lead{margin:0 0 16px;color:var(--muted)}
.guide small{display:block;font-size:13px;line-height:1.7;color:var(--muted);font-weight:400}
.guide b{font-weight:600}
.guide .who{display:inline-block;margin-bottom:4px;padding:0 10px;border:1px solid var(--line);border-radius:999px;font-size:12px;font-weight:600;line-height:1.8;color:var(--muted);background:var(--paper)}
.guide .child .who{background:var(--cream);border-color:var(--cream-line);color:var(--cream-ink)}
.guide .parent .who{background:var(--green);border-color:var(--green);color:#fff}
.guide .app .who{background:var(--mint);border-color:#c7d9c7;color:var(--green)}
.guide-steps{list-style:none;margin:0;padding:0;counter-reset:step}
.guide-steps li{position:relative;counter-increment:step;margin:0 0 24px 40px;padding:12px 14px;background:var(--paper);border-radius:14px}
.guide-steps li::before{content:counter(step);position:absolute;left:-40px;top:12px;width:30px;height:30px;border-radius:50%;background:var(--mint);color:var(--green);font-weight:600;display:grid;place-items:center}
.guide-steps li:not(:last-child)::after{content:'';position:absolute;left:-26px;top:46px;bottom:-32px;width:2px;background:var(--line)}
.guide-steps li:last-child{margin-bottom:4px}.guide-steps b,.guide-day b{display:block}
.guide-def{display:grid;grid-template-columns:auto minmax(0,1fr);gap:6px 10px;margin:8px 0 0;font-size:13px;line-height:1.7}
.guide-def dt{align-self:start;padding:0 10px;border-radius:999px;background:#fff;border:1px solid var(--line);color:var(--muted);font-weight:600;white-space:nowrap}
.guide-def dd{margin:0;color:var(--ink)}
.guide-ex{display:block;margin-top:4px;padding:4px 10px;border-radius:8px;background:#fff;color:var(--muted)}.guide-ex b{display:block;color:var(--ink)}
.guide-def.stack{grid-template-columns:minmax(0,1fr);gap:2px}.guide-def.stack dt{justify-self:start}.guide-def.stack dd{margin-bottom:8px}
.guide-notes{display:grid;gap:8px;margin-top:16px}
.guide-notes>div{padding:10px 14px;border-radius:12px;background:var(--paper);font-size:13px;line-height:1.7;color:var(--muted)}
.guide-notes b{display:block;font-size:14px;color:var(--ink)}
.guide-branch{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}
.guide-branch .top{grid-column:1/-1;justify-self:center;padding:4px 22px;border-radius:999px;background:var(--mint);color:var(--green);font-weight:600}
.guide-branch .col{display:flex;flex-direction:column;align-items:stretch;gap:4px;padding:12px 10px;border-radius:14px;background:var(--paper)}
.guide-branch .tag{align-self:center;margin-bottom:4px;padding:0 14px;border:1px solid #c7d9c7;border-radius:999px;background:var(--mint);color:var(--green);font-weight:600}
.guide-branch .low .tag{background:var(--cream);border-color:var(--cream-line);color:var(--cream-ink)}
.guide-branch .box{padding:10px 12px;background:#fff;border:1px solid var(--line);border-radius:12px}.guide-branch .box b{display:block;line-height:1.6}
.guide-branch .box.back{padding:8px 2px;background:var(--cream);border-color:var(--cream-line);color:var(--cream-ink);text-align:center;white-space:nowrap}
.guide-branch i{font-style:normal;text-align:center;color:var(--muted);font-size:12px}
.guide-day{list-style:none;margin:0;padding:0}
.guide-day li{display:grid;grid-template-columns:70px minmax(0,1fr);gap:10px;align-items:stretch;margin-bottom:8px}
.guide-day time{display:grid;place-items:center;text-align:center;border-radius:14px;background:var(--mint);color:var(--green);font-weight:600;font-size:13px;line-height:1.5}
.guide-day li.app time{background:var(--paper);color:var(--muted)}
.guide-day li>div{padding:12px 14px;border-radius:14px;background:var(--paper)}
.guide-three{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:8px}
.guide-three>div,.guide-cycle>div{padding:14px;border-radius:14px;background:var(--paper)}
.guide-three i{display:grid;place-items:center;width:28px;height:28px;margin-bottom:6px;border-radius:50%;background:var(--mint);color:var(--green);font-style:normal;font-weight:600}
.guide-three b,.guide-cycle b,.guide-read b{display:block}
.guide-week{display:grid;grid-template-columns:repeat(auto-fit,minmax(176px,1fr));gap:8px}
.guide-week>div{display:flex;align-items:center;gap:10px;padding:8px 12px;border-radius:12px;background:var(--paper)}
.guide-week em{display:grid;place-items:center;flex:none;width:32px;height:32px;border-radius:50%;background:var(--mint);color:var(--green);font-style:normal;font-weight:600}
.guide-week b{line-height:1.4}
.guide-cycle{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:20px}
.guide-cycle>div{position:relative}
.guide-cycle>div:not(:last-child)::after{content:'→';position:absolute;right:-17px;top:50%;transform:translateY(-50%);color:var(--muted)}
.guide-cycle i{display:inline-block;margin-bottom:6px;padding:0 12px;border-radius:999px;background:var(--mint);color:var(--green);font-style:normal;font-weight:600;font-size:12px;line-height:1.9}
.guide-loop{margin:12px 0 0;text-align:center;color:var(--muted);font-size:13px}
.guide-read{margin:0;padding-left:1.5em}.guide-read li{margin-bottom:10px;padding-left:4px}.guide-read li::marker{color:var(--green);font-weight:600}
.guide-foot{margin:4px 2px 0}
@media(max-width:640px){.guide-cycle{grid-template-columns:1fr;gap:24px}.guide-cycle>div:not(:last-child)::after{content:'↓';right:auto;left:50%;top:auto;bottom:-24px;transform:translateX(-50%)}.guide-branch{gap:6px}.guide-branch .col{padding:10px 6px}.guide-steps li{margin-left:36px}.guide-steps li::before{left:-36px}.guide-steps li:not(:last-child)::after{left:-22px}}
.report-folders{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:8px;margin-bottom:14px}
.report-folders button{display:flex;align-items:center;gap:8px;text-align:left;background:#fff;border:1px solid var(--line);padding:10px 12px;line-height:1.5}
.report-folders button[aria-pressed=true]{background:var(--mint);border-color:var(--green);color:var(--green)}
.report-folders small{display:block;font-weight:400;color:var(--muted)}
#reportList button{display:flex;justify-content:space-between;gap:8px;width:100%;text-align:left;padding:12px 4px;border-radius:0;border-bottom:1px solid var(--line)}#reportList button:last-child{border-bottom:0}#reportList button::after{content:'読む ›';color:var(--green);white-space:nowrap}
#reportStatus:empty,#reportViewStatus:empty{display:none}
.report-bar{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin-bottom:10px}.report-bar a{border-radius:12px;min-height:44px;padding:10px 18px;font-weight:600}.report-bar a:not([href]){display:none}
#reportPages{overflow-x:auto}#reportPages canvas{display:block;height:auto;max-width:none;background:#fff;border:1px solid var(--line);margin-bottom:10px}
.post-actions{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0}
#postText{display:block;box-sizing:border-box;width:100%;margin-top:6px;padding:12px;border:1px solid var(--line);border-radius:12px;background:#fff;color:inherit;font:inherit;font-size:16px;line-height:1.8;resize:vertical}
#postCount.over{color:#a0402a;font-weight:700}
#postHistory .post-item{display:flex;align-items:flex-start;gap:8px;border-bottom:1px solid var(--line)}#postHistory .post-item:last-child{border-bottom:0}#postHistory .post-item>.secondary{flex:none;margin-top:12px;padding:6px 12px}
#postHistory .post-day{display:block;flex:1;min-width:0;padding:12px 4px;border-radius:0;text-align:left;font-weight:400}
#postHistory .post-day[aria-pressed=true]{background:var(--mint)}
#postHistory .post-day strong{display:block}#postHistory .post-day span{white-space:pre-wrap;overflow-wrap:anywhere}

/* きょうやることに応援：1件ずつをコンパクトに */
#todayPlan.card{padding:6px 14px!important}
#todayPlan .plan-support-row{padding:7px 0!important;gap:8px!important;margin:0!important;border-radius:0!important;background:none!important;border-left:0!important;border-bottom:1px solid #ebe7df}
#todayPlan .plan-support-row:last-child{border-bottom:0}
#todayPlan .plan-support-row strong{font-size:14px!important;line-height:1.35}
.plan-nth{display:inline-block;margin-left:6px;padding:0 7px;border-radius:999px;background:#eef1f4;color:#445468;font-size:11px;font-weight:700;line-height:1.8;vertical-align:middle;white-space:nowrap}.plan-nth.first{background:#c8192c;color:#fff}
#todayPlan .plan-support-row small{font-size:11px!important;margin:1px 0 0!important;line-height:1.35}
#todayPlan .plan-support-row>.grow{flex:1;min-width:0}
#todayPlan .plan-support-row.is-completed>.grow>strong{color:#2f7a5c}
#todayPlan .plan-support-row.is-completed>.grow>strong::before{content:"✓ ";font-weight:700}
#todayPlan .plan-support-row.is-completed{background:#e3f3e8!important;margin:0 -14px!important;padding:7px 14px!important;border-bottom-color:#cfe6d6}
#todayPlan .plan-support-row.is-completed:first-child{border-radius:16px 16px 0 0!important}
#todayPlan .plan-support-row.is-completed:last-child{border-radius:0 0 16px 16px!important}
#todayPlan .plan-support-row.is-completed:only-child{border-radius:16px!important}
#todayPlan .plan-medals{gap:4px;margin-top:4px}
#todayPlan .timeline-medal{padding:1px 7px;gap:4px;border-radius:8px}
#todayPlan .timeline-medal-icon{font-size:14px}
#todayPlan .timeline-medal strong{font-size:11px!important}
#todayPlan .timeline-medal small{display:none}
#todayPlan .support-badges{gap:4px;margin-top:4px}
#todayPlan .support-badge{width:32px!important;height:32px!important;min-height:32px!important;border-radius:9px!important}
#todayPlan .support-badge .cm-stamp-icon,#todayPlan .support-badge svg{width:24px!important;height:24px!important}
#todayPlan .support-badges:empty{display:none}
#todayPlan .plan-medals:not(:empty),#todayPlan .support-badges:not(:empty){display:inline-flex!important;vertical-align:middle;margin-right:4px}
#todayPlan .support-badges:empty,#todayPlan .plan-medals:empty{display:none!important}
#todayPlan .stamp-target-btn{font-size:12px!important;min-height:30px!important;padding:3px 9px!important;border-radius:999px!important;align-self:center;flex:0 0 auto}
#planSummary{margin:0 0 6px}

/* 親と学習しようリスト */
#parentStudySection .card{padding:6px 14px!important}
.ps-item{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:8px;padding:10px 0;border-bottom:1px solid var(--line,#e9e4da)}.ps-item:last-child{border-bottom:0}
.ps-item.done{opacity:.55}
.ps-body small{display:block;font-size:11px;color:var(--muted)}
.ps-body h3{font-size:14px;margin:1px 0;line-height:1.4}
.ps-gap{display:inline-block;font-size:11px;font-weight:700;color:#8a4b12;background:#fff1dc;border-radius:999px;padding:1px 8px;margin:2px 0}
.ps-q{font-size:12px;margin:3px 0;line-height:1.5}.ps-q b{color:#b4472f}.ps-q em{font-style:normal;color:#247968;font-weight:700}
.ps-how{font-size:12px;margin:4px 0 0;padding:6px 8px;background:var(--mint,#e9f3ee);border-radius:8px;line-height:1.55}
.ps-tip{font-size:13px;margin:6px 0 0;padding:8px 10px;background:#fff6d6;border:1px solid #e6c65a;border-radius:8px;line-height:1.7;white-space:pre-line}
.ps-tip b{display:block;font-size:12px;color:#7a5600}
.ps-actions{display:flex;flex-direction:column;gap:5px;align-items:stretch}
.ps-actions a,.ps-actions button{font-size:12px!important;min-height:30px!important;padding:4px 10px!important;border-radius:999px!important;text-align:center;white-space:nowrap}
.ps-item{grid-template-columns:minmax(0,1fr)!important;padding:14px 0 18px!important}.ps-foot{display:flex;justify-content:space-between;align-items:center;gap:24px;margin-top:10px}.ps-foot a{font-size:12px;min-height:32px;padding:6px 14px;border-radius:999px;text-decoration:none;display:inline-flex;align-items:center}
.ps-foot button{font-size:12px!important;min-height:32px!important;padding:4px 14px!important;border-radius:999px!important}
.ps-foot{flex-wrap:wrap;gap:10px 14px!important}
/* 「一緒にやった」「戻す」は、折り返しても右はしに置く（「この問題を開く」の近くに来ないようにする）。 */
.ps-foot .ps-together{margin-left:auto}
#parentStudyStatus:empty{display:none}#parentStudySection details.card{margin-top:8px}.ps-about>summary{font-size:12px;color:var(--muted);padding:2px 0}.ps-about p{margin:4px 0}
.ps-item{padding:10px 0 12px!important}.ps-foot{flex-wrap:wrap;margin-top:8px!important}.ps-more>summary{font-size:12px;color:var(--muted);padding:6px 4px;white-space:nowrap}.ps-more[open]{order:9;flex-basis:100%}.ps-more-inner{display:flex;flex-wrap:wrap;gap:8px;padding:2px 0 4px}
.ps-stats{font-size:12px;color:var(--muted);margin:6px 0 0;line-height:1.6}
/* 趣旨（リストの説明）と単元（1問ずつのカード）の境目：点線と見出しで、いまどちらを読んでいるかを分かるようにする。 */
#parentStudyStatus.ps-intro::before,.ps-stats::before{display:block;width:max-content;font-size:11px;font-weight:700;color:#5d5747;background:#efebe2;border-radius:4px;padding:1px 8px;margin:0 0 3px}

.ps-stats::before{content:'これまでの記録'}
#parentStudyList{margin-top:12px;border-top:2px dotted #a79f8d}
.ps-item{border-bottom:2px dotted #a79f8d!important}.ps-item:last-child{border-bottom:0!important}
.ps-unit{display:flex;align-items:baseline;gap:6px;margin:0 0 2px}
.ps-unit span{flex:none;font-size:11px;font-weight:700;color:#fff;background:#247968;border-radius:4px;padding:1px 7px}
.ps-unit b{font-size:15px;line-height:1.4;color:var(--ink,#2b2a26)}
.ps-others{font-size:12px;margin:2px 0;color:var(--muted);line-height:1.5}
.ps-day{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px;margin:8px 0;padding:8px 10px;border-radius:10px;background:#fff8e6;border:1px solid #f0dca8}
.ps-day[hidden]{display:none}
.ps-day-label{font-size:13px;font-weight:700;color:#6b4a0c}.ps-day-label.done{color:#247968}
.ps-day button{font-size:12px!important;min-height:32px!important;padding:4px 14px!important;border-radius:999px!important}
.ps-foot a,.ps-foot button{white-space:nowrap}
@media(max-width:600px){.ps-foot{gap:10px}.ps-foot a{padding:6px 11px}.ps-foot button{padding:4px 11px!important}}
.ps-actions .ps-soon{font-size:10px;color:var(--muted);text-align:center;line-height:1.3;max-width:96px;white-space:normal}
/* 親への質問（旧：むずかしいボタンのリスト）：1件ずつをコンパクトに */
#difficultSection .card{padding:6px 14px!important}
#difficultList .difficult-item{display:grid!important;grid-template-columns:minmax(0,1fr) auto!important;gap:8px!important;padding:8px 0!important;align-items:start!important}
#difficultList .difficult-body small{font-size:11px;color:var(--muted)}
#difficultList .difficult-kind{display:inline-block;padding:1px 7px;border-radius:999px;background:#fff1c9;color:#6b4b00;font-weight:700}
#difficultList .difficult-kind.know{background:#e3f0fb;color:#1f5a8a}
#difficultList .difficult-body h3{font-size:14px!important;margin:1px 0!important;line-height:1.35}
#difficultList .difficult-body>p{font-size:12px!important;margin:2px 0!important;line-height:1.4}
#difficultList .difficult-body details{margin-top:2px}
#difficultList .difficult-body details>summary{font-size:11px!important;margin:0!important;padding:2px 0!important}
#difficultList .difficult-actions{display:flex!important;flex-direction:column;gap:5px!important;align-items:stretch}
#difficultList .difficult-actions a,#difficultList .difficult-actions button{font-size:12px!important;min-height:30px!important;padding:4px 10px!important;border-radius:999px!important;width:auto!important;text-align:center;white-space:nowrap;line-height:1.6}
#difficultSection .difficult-pagination{margin-top:2px!important}
#difficultSection .difficult-pagination .text{padding:4px 6px}
/* 学習のあしあと：1件ずつをコンパクトに */
#timeline.card{padding:4px 14px!important}
#timeline .event{grid-template-columns:40px minmax(0,1fr)!important;gap:2px 8px!important;padding:8px 0!important}
#timeline .event time{font-size:11px!important;padding-top:2px}
#timeline .event h3{font-size:14px!important;line-height:1.35!important}
#timeline .event-reward{grid-column:2!important;gap:4px!important;margin-top:2px!important}
#timeline .timeline-medal{padding:1px 7px;gap:4px;border-radius:8px}
#timeline .timeline-medal-icon{font-size:14px}
#timeline .timeline-medal strong{font-size:11px!important}
#timeline .timeline-medal small{display:none}
#timeline .support-badges:empty{display:none!important}
#timeline .support-badges:not(:empty){display:inline-flex!important;gap:4px;margin:0}
#timeline .support-badge{width:32px!important;height:32px!important;min-height:32px!important;border-radius:9px!important}
#timeline .support-badge .cm-stamp-icon,#timeline .support-badge svg{width:24px!important;height:24px!important}
#timeline .stamp-target-btn{font-size:12px!important;min-height:30px!important;padding:3px 9px!important;border-radius:999px!important}
#timeline .event-reward small.fine{font-size:11px}
#timeline .empty{padding:14px 8px}
</style></head>
<body><div class="layout"><aside><a class="brand" href="#home"><span class="brandmark">ち</span><span>ちょこまな<small>みまもり</small></span></a><div class="side-note">離れていても、<br>がんばりのそばに。</div><nav id="nav" hidden><button data-page="home">◉ <span>きょうの学習</span></button><button data-page="stats">▥ <span>分析・管理</span></button><button data-page="talk">♬ <span>スタンプ</span><i id="unread" hidden></i></button><button data-page="settings">⚙ <span>保護者の設定</span></button><button data-page="post">✎ <span>投稿</span></button><button data-page="reports">▤ <span>レポート</span></button><button data-page="guide">❖ <span>学習の仕組み</span></button></nav><div class="side-bottom"><span class="leaf">❧</span><p>小さな「できた！」を、<br>いっしょに。</p><small>CHOKOMANA MIMAMORI</small></div></aside>
<main id="managerScroll" tabindex="0" aria-label="メイン画面"><header><div><div class="eyebrow" id="date"></div><h1 id="pageTitle">お子さまの学びと、つながる。</h1></div><button class="text" id="logout" hidden>ログアウト</button></header>
<div id="alert" role="alert" hidden></div>
<section id="loginPage" class="login-layout"><div class="welcome"><div class="welcome-art"><span class="orbit one">✦</span><span class="orbit two">♡</span><div class="bigmark">ち<span>❧</span></div><span class="art-badge">ひとつずつ、できた！</span></div><h2>がんばる毎日に、<br>応援を。</h2><p>学習をやりとげた記録を。<br>ちょこまなの学習を、ここから見守れます。</p><div class="feature-pills"><span>学習のお知らせ</span><span>応援スタンプ</span></div></div><div class="card login-card"><span class="eyebrow">WELCOME</span><h2>ちょこまなと連携</h2><p class="muted">お子さまが使っているIDとパスワードを入力してください。</p><form id="loginForm"><label>ID<input name="username" autocomplete="username" required maxlength="32" autocapitalize="none" spellcheck="false" placeholder="ちょこまなのID"></label><label>パスワード<input name="password" autocomplete="current-password" type="password" required maxlength="128" placeholder="パスワードを入力"></label><button class="primary full" type="submit">連携してはじめる <span>→</span></button></form><p class="fine">新規のID作成は、ちょこまな本体で行ってください。</p></div></section>
<div id="app" hidden>
<section id="homePage"><section id="limitRequest" class="card" aria-labelledby="limitRequestTitle" hidden><h2 id="limitRequestTitle">回数を増やす申請が届いています</h2><p id="limitRequestText"></p><div class="inline"><button type="button" id="limitApprove" class="primary">解除する</button><button type="button" id="limitReject" class="secondary">解除しない</button></div><p class="fine">解除すると、お子さんの金メダルを1枚使います。解除しなければ、金メダルはお子さんに戻ります。返事をしないまま日付が変わったときも戻ります。</p></section><div class="hero card"><div><span class="eyebrow">TODAY’S LEARNING</span><h2><span id="learner"></span> のきょうの学習</h2><p id="lastActivity">学習記録を確認しています。</p><p id="activeLesson" hidden></p></div><div class="hero-symbol" aria-hidden="true">❧<span>小さな一歩を、大きな喜びに。</span></div></div><div class="stats"><article class="card"><span>単元完了</span><b id="completed">—<small>回</small></b></article><article class="card"><span>学習開始</span><b id="started">—<small>回</small></b></article><button type="button" id="openDifficult" class="card" aria-controls="difficultSection"><span>親への質問</span><b id="difficultyPresses">—<small>件</small></b></button><button type="button" id="openParentStudy" class="card" aria-controls="parentStudySection"><span>親と学習</span><b id="parentStudyLeft">—<small>件</small></b></button></div><button type="button" id="suggestNotice" class="suggest-notice" hidden>今週の提案があります</button><section id="showRequestsSection" class="card" aria-labelledby="showRequestsTitle">
<h3 id="showRequestsTitle">「これ、みて！」</h3><p id="showStatus" class="fine" role="status"></p>
<div id="showRequests"></div></section><section aria-labelledby="todayPlanTitle"><div class="section-head"><h2 id="todayPlanTitle">きょうやることに応援</h2><button type="button" id="planRefresh" class="text">更新 ↻</button></div><p id="planSummary" class="muted"></p><div id="todayPlan" class="card"></div></section><section id="difficultSection" aria-labelledby="difficultTitle"><div class="section-head"><h2 id="difficultTitle" tabindex="-1">親への質問 <small id="difficultCount">—</small></h2><button id="difficultRefresh" class="text" type="button">更新 ↻</button></div><div class="card"><p id="difficultStatus" class="fine" role="status">未解決の問題を確認しています。</p><div id="difficultList"></div><div class="inline difficult-pagination"><button id="difficultPrev" class="text" type="button" disabled>前の20件</button><span id="difficultPage" class="fine"></span><button id="difficultNext" class="text" type="button" disabled>次の20件</button></div></div></section><section id="parentStudySection" aria-labelledby="parentStudyTitle"><div class="section-head"><h2 id="parentStudyTitle">親と学習しようリスト <small id="parentStudyCount">—</small></h2><button id="parentStudyRefresh" class="text" type="button">更新 ↻</button></div><p id="parentStudyStatus" class="fine" role="status">一緒に学習する問題を確認しています。</p><details class="card" id="parentStudyBox"><summary id="parentStudySummary">一緒に学ぶ問題</summary><details class="ps-about" id="parentStudyAbout"><summary>このリストの趣旨・これまでの記録</summary><p class="fine">まちがえた問題と、週次レポートで分かった「頭の中で止まっている段階」を、1問ずつ一緒に学びます。その日のまちがいは単元ごとに1日3つまで出し、残りは翌日以降に出します。終わったら「一緒にやった」、まだ早い内容は「時期尚早」、やらなくてよい問題は「今は不要」を押してください。同じ解き方の問題は1つにまとめ、そのあと自分で正解できた問題は自動で外します。</p></details><div id="parentStudyList"></div><div class="inline difficult-pagination"><button id="parentStudyShowDone" class="text" type="button">終わったものも表示</button><span id="parentStudySource" class="fine"></span></div></details></section><div class="section-head"><h2>学習のあしあと</h2><div><span id="syncTime" class="fine"></span><button id="refresh" class="text">更新 ↻</button></div></div><div id="timeline" class="card timeline"></div></section>
<section id="statsPage" hidden aria-label="分析・管理">
  <div id="analysisSuggest" class="card" hidden aria-label="今週の提案"></div>
  <div id="analysisResults" hidden>
    <details id="analysisReview" class="card" aria-label="要確認"></details>
    <details id="analysisRecommended" class="card" aria-label="修了推奨"></details>
    <details id="analysisSettings" class="card" aria-label="重点・必須・次の級へ"></details>
  </div>
  <details class="card" id="analysisBalance">
    <summary>きょう やること</summary>
    <h3>1日の学習時間（年齢×掛け目）</h3>
    <form id="planTimeForm" class="inline"><label>年齢<select id="planAge"></select></label><label>掛け目（1歳あたり）<select id="planFactor"></select></label><button class="secondary" type="submit">保存</button></form><p id="planTimeNote" class="fine"></p>
    <h3>1日のチャレンジ回数の上限</h3>
    <form id="dailyLimitForm" class="inline"><label>1日の上限<select id="dailyLimit" disabled></select></label><label>申請で追加する回数<select id="dailyAdd" disabled></select></label><button class="secondary" type="submit">保存</button></form>
    <p id="dailyLimitNote" class="fine" role="status"></p>
    <p class="fine">上限に達すると、集約アプリの学習アプリへ移る部分に「今日の制限に達しました」と出ます。途中でやめた回も1回と数えます。お子さんがそこで「金メダル1枚で申請する」を押すと、このアプリのホームに申請が届き、「解除する」を押すと「申請で追加する回数」だけ増えます。申請中の金メダルは電車ルーレットに使えません。</p>
    <div class="section-head">
      <h3>教科配分</h3>
      <button type="button" id="reloadPlanSettings" class="text">更新 ↻</button>
    </div>
    <p class="fine">アプリ名を押すと、自動出題する／しないを切り替えます。出題できる単元がない教科も自動出題から外れます。</p>
    <p id="planSettingsStatus" class="fine" role="status"></p>
    <form id="planBalanceForm" hidden>
      <div id="planBalanceFields" class="balance-fields"></div>
      <div class="balance-foot"><p id="planBalanceTotal" role="status"></p><button id="savePlanBalance" class="primary">配分を保存</button></div>
    </form>
  </details>
  <details class="card" id="analysisTable" aria-labelledby="analysisTableTitle">
    <summary id="analysisTableTitle">単元別の学習記録</summary>
    <div class="analysis-filters">
      <label>学習アプリ<select id="statsSubject"><option value="">すべての学習アプリ</option></select></label>
      <label>並び順
        <select id="statsSort">
          <option value="weak">正答率が低い順</option><option value="high">正答率が高い順</option>
          <option value="avgLow">5回平均が低い順</option><option value="avgHigh">5回平均が高い順</option>
          <option value="attempts">学習回数が多い順</option><option value="last">最近の学習順</option><option value="name">名前順</option>
        </select>
      </label>
      <label>推移<select id="statsTrend"><option value="">すべて</option><option>×</option><option>〇</option></select></label>
      <button type="button" id="statsRefresh" class="secondary">記録を更新</button>
      <label class="stats-search">単元名で探す<input id="statsSearch" type="search" placeholder="例：九九、反対の言葉" autocomplete="off"></label>
    </div>
    <p id="statsStatus" class="fine" role="status"></p>
    <p id="statsCounts" class="fine" role="status"></p>
    <p id="statsEmpty" class="empty" hidden></p>
    <ul id="statsTable" aria-label="学習単元一覧"></ul>
    <button type="button" id="statsMore" class="secondary stats-more" hidden></button>
    <details>
      <summary>集計方法</summary>
      <p class="fine">5回平均・15回平均は、同じ単元で完了した学習の正答率を1回ずつ同じ重みで平均します。回数が足りないときは、集計した回数を表示します。</p>
      <p class="fine">×は累計正答率が50％以下の単元です。それ以外で5回平均が15回平均を上回る場合は〇、同率・低下・比較できない場合は「—」です。</p>
      <p class="fine">正答率は自動採点された最初の回答で集計します。過去の記録は、保存済みの正解数と出題数を使います。</p>
      <p class="fine">重点単元は「きょう やること」で優先します。修了認定すると重点を解除します。</p>
    </details>
  </details>
  <details class="card" id="sorobanErrorsCard" aria-labelledby="sorobanErrorsTitle">
    <summary id="sorobanErrorsTitle">そろばん：ミスの傾向（推定）</summary>
    <div class="section-head">
      <span></span>
      <button type="button" id="sorobanErrorsLoad" class="secondary">集計する</button>
    </div>
    <p class="muted">足し算・引き算で最初に間違えた答えを、正しい答えとのずれ方から分類します。単元ごとに、全期間と直近5回の件数を表示します。</p>
    <p id="sorobanErrorsStatus" class="muted" role="status"></p>
    <div id="sorobanErrors"></div>
    <details>
      <summary>推定方法</summary>
      <p class="muted">途中の珠の動きは記録していないため、答えのずれ方からの推定です。1つの間違いが複数の種類に当てはまるときは、すべて数えます。</p>
      <p class="muted">例：28＋34＋69＋75＝206 で176と答えた場合、34の「30」が抜けたと推定します（十の位を入れ忘れた）。答えがちょうど10・100ずれる場合は、くり上がり・くり下がりのミスとしても数えます。1つのミスで説明できないときは、答えの書きまちがい・途中の答え・2つのミスの重なりを順に調べます（2つの重なりは、説明が3通り以内のときだけ表示し、それぞれのミスの件数に1回ずつ数えます）。</p>
      <p class="muted">判定ルール：<span id="sorobanErrorsRule">soroban-error-v2</span></p>
    </details>
  </details>
  <section class="card" aria-labelledby="loginLogTitle">
    <div class="login-head">
      <h2 id="loginLogTitle">ログインボーナスの時刻</h2>
      <select id="loginLogDays" aria-label="期間"><option value="14">14日</option><option value="30" selected>30日</option><option value="90">90日</option></select>
      <button type="button" id="loginLogLoad" class="text" aria-label="更新">↻</button>
    </div>
    <details id="goldenBox" class="golden-box"><summary>ゴールデンタイムの設定</summary>
    <form id="goldenForm" class="golden-form" aria-label="ログインのゴールデンタイム">
      <label><span>朝</span><select id="goldenMs" aria-label="朝の開始"></select>〜<select id="goldenMe" aria-label="朝の終了"></select></label>
      <label><span>夕方</span><select id="goldenEs" aria-label="夕方の開始"></select>〜<select id="goldenEe" aria-label="夕方の終了"></select></label>
      <button type="submit" class="secondary">保存</button>
    </form>
    </details>
    <details id="restBox" class="golden-box"><summary>おやすみタイムの設定</summary>
    <form id="restForm" class="golden-form" aria-label="おやすみタイム">
      <label><span>朝</span><select id="restMs" aria-label="朝のおやすみの開始"></select><i id="restMeWrap" style="font-style:normal;display:contents">〜<select id="restMe" aria-label="朝のおやすみの終了"></select></i></label>
      <label><span>夜</span><select id="restNs" aria-label="夜のおやすみの開始"></select>〜<select id="restNe" aria-label="夜のおやすみの終了"></select></label>
      <button type="submit" class="secondary">保存</button>
    </form>
    <p class="login-note">おやすみタイムのあいだ、集約アプリは使えません（管理用PINで10分だけ解除できます）。変更は5分ほどで集約アプリに反映されます。</p>
    </details>
    <p id="loginLogStatus" class="fine" role="status"></p>
    <div id="loginLogSummary" class="login-summary"></div>
    <div id="loginLogChart" class="login-chart"></div>
    <details id="loginLogRecentBox" class="login-recent-box"><summary>直近7日の時刻</summary><div id="loginLogRecent"></div></details>
  </section>
  <section class="card" aria-labelledby="betStatsTitle">
    <div class="login-head">
      <h2 id="betStatsTitle">賭けたときの違い</h2>
      <select id="betStatsDays" aria-label="期間"><option value="14">14日</option><option value="30" selected>30日</option><option value="90">90日</option></select>
      <button type="button" id="betStatsLoad" class="text" aria-label="更新">↻</button>
    </div>
    <p id="betStatsStatus" class="fine" role="status"></p>
    <div id="betStatsTable" style="white-space:pre-line;line-height:1.5"></div>
    <p id="betStatsNote" class="fine"></p>
    <details id="betStatsLogBox" class="login-recent-box" hidden><summary>賭けた記録</summary><div id="betStatsLog"></div></details>
  </section>
  <section class="card" aria-labelledby="doutokuTitle">
    <div class="login-head">
      <h2 id="doutokuTitle">道徳の会話</h2>
      <select id="doutokuDays" aria-label="期間"><option value="14">14日</option><option value="30" selected>30日</option><option value="90">90日</option></select>
      <button type="button" id="doutokuLoad" class="text" aria-label="更新">↻</button>
    </div>
    <p id="doutokuStatus" class="fine" role="status"></p>
    <div id="doutokuList"></div>
  </section>
</section>
<section id="talkPage" hidden><div class="section-head"><div><span class="eyebrow">A LITTLE ENCOURAGEMENT</span><h2>気持ちを、ひとつ届けよう。</h2></div></div><div class="card"><h3>スタンプで応援</h3><p class="muted">学習中の画面にお届けします。</p><div id="stamps" class="stamps"></div></div><div class="section-head"><h2>スタンプの履歴</h2></div><div id="messages" class="messages"></div></section>
<section id="postPage" hidden><div class="card"><h3 id="postTitle">きょうの投稿文</h3>
<p class="muted">達成した回数・金メダルの数・朝と夕方に始めた時刻・挑戦中の内容を記録からまとめ、AIが一言を添えます。毎晩22:30に、その日の文がX（りんまるくん）へ自動で投稿されます（始めた時刻の行は除きます）。</p>
<label for="postText">投稿文（直すと自動で保存します）</label>
<textarea id="postText" rows="9"></textarea>
<p id="postCount" class="fine" role="status"></p><p id="postStatus" class="fine" role="status"></p>
<div class="post-actions"><button type="button" id="postCopy" class="primary">コピーする</button><button type="button" id="postAgain" class="secondary">別の案を考える</button></div>
<p class="fine">AI（OpenAI）に渡すのは、教科・単元名・正答数・やり切ったかどうかと、最近の投稿文です。登録した名前や学習した時刻は渡しません。直した文に名前などを書くと、次の案を考えるときに渡ります。</p></div>
<div class="section-head"><h2>これまでの投稿文</h2></div><p class="fine">過去7日の文は、記録が後から届くと自動で書き換わります。自分で直した文は、「書き換える」を押したときだけ変わります。</p><div id="postHistory" class="card"></div></section>
<section id="reportsPage" hidden>
<div id="reportFolders" class="report-folders" role="group" aria-label="レポートのフォルダ"></div>
<div id="reportListBox" class="card"><h3 id="reportListTitle"></h3><p id="reportStatus" class="fine" role="status"></p><div id="reportList"></div></div>
<div id="reportView" hidden><div class="report-bar"><button type="button" id="reportBack" class="secondary">← 一覧へ</button><strong id="reportViewTitle"></strong></div>
<div class="report-bar"><button type="button" id="reportSmaller" class="secondary" aria-label="小さくする">－</button><button type="button" id="reportBigger" class="secondary" aria-label="大きくする">＋</button><a id="reportFile" class="secondary" target="_blank" rel="noopener">PDFを開く・保存</a></div>
<p id="reportViewStatus" class="fine" role="status"></p><div id="reportPages"></div></div></section>
<section id="guidePage" hidden><div id="guideBody" class="guide">
<div class="guide-tabs" role="tablist" aria-label="学習の仕組みの内容"><button type="button" role="tab" data-guide="flow" aria-selected="true">復習のしくみ</button><button type="button" role="tab" data-guide="day" aria-selected="false">1日の進め方</button><button type="button" role="tab" data-guide="report" aria-selected="false">レポート活用</button></div>

<div data-guide-panel="flow">
<div class="card guide-card"><h3>まちがえた「問題」がもどってくる道</h3>
<p class="guide-lead">まちがえた問題は、その日のうちにリストに入り、親と学んだ次の日に、子どもが自分でもう一度解きます。</p>
<ol class="guide-steps">
<li class="child"><span class="who">子ども</span><b>問題をまちがえる</b><small>次の3つに当てはまる問題を「まちがえた問題」として数えます。</small><dl class="guide-def"><dt>教科</dt><dd>国語・算数・そろばん</dd><dt>数え方</dt><dd>問題が出て、子どもが最初に出した答えがまちがっていたら「まちがえた問題」です。そのあとすぐに解き直して正解しても、まちがえた問題のままです。前に正解したことがある問題でも同じです。<span class="guide-ex">例：「3＋4」に、まず「8」と答えた → 解き直して「7」と正解 → まちがえた問題に数える</span></dd><dt>時間</dt><dd>朝6:00から夜8:00になる前までに解いた分を数えます。それ以外の時間（夜8:00〜朝6:00）に解いた分は数えません。<span class="guide-ex"><b>この時刻は設定できません</b>アプリで決まっている時刻です。ゴールデンタイムやおやすみタイムの設定を変えても、変わりません。</span><span class="guide-ex"><b>おやすみタイム中に親が解除して解いた分</b>解いた時刻が朝6:00〜夜8:00の前なら数えます。夜8:00〜朝6:00なら数えません。</span><span class="guide-ex"><b>例外</b>国語で、同じ問題を2回つづけてまちがえたときは、解いた時刻に関係なくリストに入ります。</span></dd></dl></li>
<li class="app"><span class="who">アプリ</span><b>その日のうちに「親と学習しようリスト」へ</b><small>1時間ごとに自動で入ります。表示は1単元3問まで。残りは裏でストックし、次の日以降に補充します。</small></li>
<li class="parent"><span class="who">親</span><b>一緒に解いて「一緒にやった」を押す</b><small>「この問題を開く」で、記録に残らない確認モードでその1問を開けます。</small></li>
<li class="app"><span class="who">アプリ</span><b>次の日から「復習-国語／算数／そろばん」へ</b><small>「きょうやること」の先頭に出ます。教科ごとに1日6問まで。入りきらない分は次の日に回ります。</small></li>
<li class="child"><span class="who">子ども</span><b>自分の力でもう一度解く</b><small>国語：同じ問題　算数：同じ種類の別の問題　そろばん：同じ単元で数を変えた問題</small></li>
</ol>
<div class="guide-notes"><div><b>リストから自動で外れるとき</b>別の日に、最初の答えで正解したとき（算数・そろばんは1回、国語は別の日に2回）。</div>
<div><b>リストに入らないもの</b>そろばんは、計算チャレンジで同じ日に同じ単元を3問以上まちがえたときだけ入ります。修了・時期尚早の単元と、英語・社会などは入りません。</div>
<div><b>復習に出ないもの</b>「一緒にやった」から21日を過ぎた問題、そのあと子どもが自分で答えた問題、国語の読解・要約。</div></div></div>

<div class="card guide-card"><h3>できが悪かった「単元」がもどってくる道</h3>
<p class="guide-lead">1回（8問なら6問）の正答率で、次にいつ出すかが決まります。出るのは同じ単元の別の問題です。</p>
<div class="guide-branch"><div class="top">1回の正答率</div>
<div class="col low"><span class="tag">6/8 未満</span><div class="box"><b>次の学習日に「やり直し」</b><small>先に、前提の単元を復習の中で1問確かめます。残念なら、前提の単元に一段もどります。</small></div><i>▾</i><div class="box"><b>7日後にもう一度</b><small>できるようになった単元も、まだの単元も出ます。</small></div></div>
<div class="col high"><span class="tag">6/8 以上</span><div class="box"><b>7日後に1問だけ確かめ</b><small>復習の中に1問入ります。</small></div><i>▾ 残念なら</i><div class="box"><b>次の学習日に別の問題で確かめ</b><small>1問のまちがいだけでは決めません。</small></div><i>▾ それも残念なら</i><div class="box back"><b>←「やり直し」へ</b></div></div></div>
<div class="guide-notes"><div><b>はじめての単元</b>親と一緒にやる想定です。正答率に関係なく次の学習日に2回目を出し、2回目の正答率で上の判定をします。</div>
<div><b>そろばん「ざっくり名人」</b>まちがえた問題は3日後に同じ問題、正解したら7日後に似た問題が1問出ます。</div></div></div>
</div>

<div data-guide-panel="day" hidden>
<div class="card guide-card"><h3>1日の流れ</h3>
<p class="guide-lead">子どもは朝と夕方に、自分でやる分を進めます。夕方は親子で、「親と学習しようリスト」と、はじめての単元を一緒にやります。アプリを使える時間は、みまもりの「おやすみタイムの設定」で決まります。</p>
<ol class="guide-day">
<li class="child"><time>朝</time><div><span class="who">子ども（1人で）</span><b>「きょうやること」を上から進める</b><small>夜のおやすみタイムが終わってから、朝のおやすみタイムが始まるまでの時間です。復習が先頭です。はじめての単元は、開くと「親と一緒にやりましょう」と出るので、夕方に回します。朝のゴールデンタイムにログインすると、ログインのメダルが3倍になります。</small></div></li>
<li class="app"><time>日中</time><div><span class="who">アプリ</span><b>朝のおやすみタイム</b><small>設定しているあいだ、アプリは使えません。</small></div></li>
<li class="child"><time>夕方</time><div><span class="who">子ども（1人で）</span><b>自分でやる分の残りを終える</b><small>朝のおやすみタイムが終わってからの時間です。はじめての単元は残しておきます。予定の学習が1日の目安の時間に届いたら、その日は達成です。残りは次の学習日に回ります。</small></div></li>
<li class="parent"><time>夕方<br>30〜45分</time><div><span class="who">親子で</span><b>「親と学習しようリスト」と、はじめての単元を一緒にやる</b><dl class="guide-def stack"><dt>リスト</dt><dd>まちがえた問題を一緒に解きます。終わったら「一緒にやった」を押します。</dd><dt>はじめての単元</dt><dd>「きょうやること」に1日1〜2つ入ります。親と一緒に1回目をやり、次の学習日に子どもが1人で2回目をやります。</dd></dl></div></li>
<li class="app"><time>夜</time><div><span class="who">アプリ</span><b>夜のおやすみタイム</b><small>アプリは使えません。1日10時間の睡眠を優先します。</small></div></li>
</ol></div>
<div class="card guide-card"><h3>親が教えるときの3つ</h3>
<div class="guide-three"><div><i>1</i><b>まず聞く</b><small>答えを言う前に「どうしてそれを選んだの？」と聞き、どこで止まったかを見分けます。</small></div>
<div><i>2</i><b>一緒に確かめる</b><small>リストの「教え方」のとおりに、図や実物で一緒に確かめます。</small></div>
<div><i>3</i><b>次の日を見る</b><small>次の日の復習で、自分の力で解けたかを見ます。解けなければ、また一緒に。</small></div></div>
<div class="guide-notes"><div><b>リストが多いとき</b>全部やろうとせず、まだ早い内容は「時期尚早」（同じ内容を2週間出さない）、必要ないものは「今は不要」で整理します。</div>
<div><b>時刻の設定</b>ゴールデンタイム（朝・夕方）とおやすみタイム（朝・夜）は、「分析・管理」の「ログインボーナスの時刻」で変えられます。</div>
<div><b>毎日見るところ</b>「きょうの学習」で達成を確かめ、スタンプで応援し、リストの件数を見ます。</div></div></div>
</div>

<div data-guide-panel="report" hidden>
<div class="card guide-card"><h3>レポートが届く日</h3>
<p class="guide-lead">どれも20:00に作り始めます。この画面のフォルダのほか、SlackとDropboxにも入ります。</p>
<div class="guide-week"><div><em>火</em><b>算数</b></div><div><em>木</em><b>国語</b></div><div><em>金</em><b>そろばん</b></div><div><em>土</em><b>きょうやること</b></div><div><em>日</em><b>親と学習・復習</b></div></div></div>
<div class="card guide-card"><h3>1週間の回し方</h3>
<p class="guide-lead">レポートは、毎週の「確認」と「見直し」の材料です。読んだあと、次の1週間に何をするかを決めます。</p>
<div class="guide-cycle"><div><i>計画</i><b>レポートの対策</b><small>「おうちでできること」と、できたかの目安。</small></div>
<div><i>実行</i><b>親と学習</b><small>対策の問題は自動でリストに入ります。教えたら「一緒にやった」。</small></div>
<div><i>確認</i><b>次の週のレポート</b><small>誤答が減ったか、目安に届いたかを数字で見ます。</small></div>
<div><i>見直し</i><b>次の対策を決める</b><small>続ける・次の段階へ・やり方を変える・土台にもどる。</small></div></div>
<p class="guide-loop">↻ 毎週くり返す</p></div>
<div class="card guide-card"><h3>読む順番</h3>
<ol class="guide-read"><li><b>「今週の取り組みの判定」と「ひとことで」</b><small>まずここだけ読めば、今週の結果が分かります。</small></li>
<li><b>つまずきと「おうちでできること」</b><small>問題を書き写す必要はありません。対象の問題は、自動で「親と学習しようリスト」に入ります。</small></li>
<li><b>日曜の「今週の提案」</b><small>「分析・管理」に、重点・時期尚早・次の級へ などの提案が出ます。ボタンでそのまま設定できます。</small></li></ol>
<div class="guide-notes"><div><b>気をつけること</b>「一緒にやった」の記録がない課題は、レポートに「未実施」と出ます。実行していない対策の効果は判定されません。</div></div></div>
</div>
<p class="fine guide-foot">2027年1月3日時点の仕組みです。仕組みを変えたときは、この説明も直します。</p>
</div></section>
<section id="settingsPage" hidden>
<div class="card"><h3>スマホの管理アプリ</h3><p id="installNote" class="muted">他の学習アプリと同じ構成で起動する、独立した管理用Streamlitアプリです。</p><button type="button" id="installApp" class="secondary">ホーム画面に追加・インストール</button><p class="fine">このStreamlit版だけでは、閉じている間の自動通知はできません。</p></div><section id="supporterManagement" class="card" aria-labelledby="supporterManagementTitle"><h3 id="supporterManagementTitle">管理する人</h3><label>この端末でスタンプを押す人<select id="activeSupporter"></select></label><div id="supporterList"></div><form id="supporterAddForm" class="person-row"><input id="supporterAddName" maxlength="24" required placeholder="新しい人の名前" aria-label="追加する人の名前"><select id="supporterAddColor" aria-label="追加する人の枠色"><option value="blue">青</option><option value="rose">ピンク</option><option value="green">緑</option><option value="purple">紫</option><option value="orange">オレンジ</option><option value="teal">青緑</option></select><button id="supporterAddSave" type="submit" class="secondary">追加</button></form></section><div class="notice card"><div class="notice-symbol">♧</div><div><h3 id="pushTitle">スマホにお知らせを届ける</h3><p id="pushStatus">通知を有効にすると、画面を閉じていても学習の開始・完了が届きます。</p><p id="installHelp" class="fine" hidden></p></div><button id="enablePush" class="primary">通知を有効に</button></div><div class="card pin-card"><div><span class="eyebrow">PARENT CONTROL</span><h2>保護者の設定</h2><p class="muted" id="pinState"></p></div><form id="pinForm"><label id="pinLabel">管理用PIN（数字6桁）<input name="pin" type="password" inputmode="numeric" pattern="[0-9]{6}" maxlength="6" autocomplete="off" required></label><label id="pinConfirm" hidden>確認用PIN<input name="confirmation" type="password" inputmode="numeric" maxlength="6" autocomplete="off"></label><button class="primary" type="submit" id="pinSubmit">PINで解除</button></form></div><div class="card"><h3>学習者の年齢と学習時間</h3><p class="muted">「今日やること」の1日の目安時間（年齢×掛け目）に使います。</p><form id="ageForm" class="inline"><label>年齢<select name="age" id="age"></select></label><label>掛け目（1歳あたり）<select name="minutes_per_year" id="minutesPerYear"></select></label><button class="secondary" type="submit">変更を保存</button></form><p id="planMinutes" class="fine"></p></div><div class="card"><h3>修了認定</h3><p class="muted">単元・問題ごとに認定、解除できます。子ども側は次の同期時に反映します。</p><div class="filters"><label>教科<select id="subject"></select></label><label>表示<select id="targetType"><option value="unit:">単元</option><option value="question:">個別の問題</option></select></label><label class="grow">検索<input id="targetSearch" type="search" placeholder="単元・問題の名前"></label></div><div id="targets"></div><button id="loadMore" class="text" hidden>さらに読み込む</button><p class="fine">現在、修了認定を備えている国語・そろばん・算数に対応しています。</p></div><div class="card"><h3>通知</h3><p class="muted">この管理端末への通知を設定します。</p><div class="inline"><button id="testPush" class="secondary">テスト通知を送る</button><button id="disablePush" class="text">この端末の通知を停止</button></div><p id="pushFailures" class="fine"></p><p class="fine">通知を継続するため、30日ごと、またはパスワード変更後に再ログインしてください。</p></div><div class="card"><div class="section-head"><h3>設定の変更履歴</h3><button id="auditBtn" class="text">確認する</button></div><div id="audit" class="fine">変更した日時と内容を記録します。</div></div></section>
</div><footer>ちょこまな みまもり <span></span></footer></main></div><dialog id="stampDialog" aria-labelledby="stampDialogTitle"><div class="section-head"><h2 id="stampDialogTitle">スタンプで応援</h2><button type="button" id="stampClose" class="text">閉じる</button></div><p id="stampDestination"></p><label for="stampMessage">ひとことメッセージ（任意・160文字まで）</label><textarea id="stampMessage" maxlength="160" rows="2" style="width:100%;padding:10px;font:inherit;font-size:16px" placeholder="金メダル、がんばったね！"></textarea><label style="display:flex;gap:.5em;align-items:center"><input id="stampGold" type="checkbox" style="width:auto;margin:0">🥇 金メダルを1枚つける</label><div id="stampChoices"></div><button type="button" id="sendTargetStamp" class="primary full">このスタンプを送る</button></dialog>
<dialog id="stampWhoDialog"><p id="stampWhoName"></p><button type="button" id="stampWhoClose">閉じる</button></dialog><div id="toast" role="status" hidden></div><script>const CM_STAMP_ART={"heart":{"blue":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"だいすき\"><path d=\"M50 49C18 29 28 12 40 18L50 27 60 18C77 10 84 32 50 49Z\" fill=\"#ed6b8e\"/></svg>","rose":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"だいすき\"><path d=\"M50 49C18 29 28 12 40 18L50 27 60 18C77 10 84 32 50 49Z\" fill=\"#ed6b8e\"/></svg>","green":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"だいすき\"><path d=\"M50 49C18 29 28 12 40 18L50 27 60 18C77 10 84 32 50 49Z\" fill=\"#ed6b8e\"/></svg>","purple":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"だいすき\"><path d=\"M50 49C18 29 28 12 40 18L50 27 60 18C77 10 84 32 50 49Z\" fill=\"#ed6b8e\"/></svg>","orange":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"だいすき\"><path d=\"M50 49C18 29 28 12 40 18L50 27 60 18C77 10 84 32 50 49Z\" fill=\"#ed6b8e\"/></svg>","teal":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"だいすき\"><path d=\"M50 49C18 29 28 12 40 18L50 27 60 18C77 10 84 32 50 49Z\" fill=\"#ed6b8e\"/></svg>"},"clap":{"blue":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"がんばった！\"><path d=\"M36 44L28 29 32 26 40 35 33 18 38 16 46 32 41 12 46 12 53 32 52 17 57 17 61 38Q61 53 48 54Z\" fill=\"#f3bc70\"/><path d=\"M25 17L20 11M65 13L70 6M74 30L81 28\" stroke=\"#d99120\" stroke-width=\"3\"/></svg>","rose":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"がんばった！\"><path d=\"M36 44L28 29 32 26 40 35 33 18 38 16 46 32 41 12 46 12 53 32 52 17 57 17 61 38Q61 53 48 54Z\" fill=\"#f3bc70\"/><path d=\"M25 17L20 11M65 13L70 6M74 30L81 28\" stroke=\"#d99120\" stroke-width=\"3\"/></svg>","green":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"がんばった！\"><path d=\"M36 44L28 29 32 26 40 35 33 18 38 16 46 32 41 12 46 12 53 32 52 17 57 17 61 38Q61 53 48 54Z\" fill=\"#f3bc70\"/><path d=\"M25 17L20 11M65 13L70 6M74 30L81 28\" stroke=\"#d99120\" stroke-width=\"3\"/></svg>","purple":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"がんばった！\"><path d=\"M36 44L28 29 32 26 40 35 33 18 38 16 46 32 41 12 46 12 53 32 52 17 57 17 61 38Q61 53 48 54Z\" fill=\"#f3bc70\"/><path d=\"M25 17L20 11M65 13L70 6M74 30L81 28\" stroke=\"#d99120\" stroke-width=\"3\"/></svg>","orange":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"がんばった！\"><path d=\"M36 44L28 29 32 26 40 35 33 18 38 16 46 32 41 12 46 12 53 32 52 17 57 17 61 38Q61 53 48 54Z\" fill=\"#f3bc70\"/><path d=\"M25 17L20 11M65 13L70 6M74 30L81 28\" stroke=\"#d99120\" stroke-width=\"3\"/></svg>","teal":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"がんばった！\"><path d=\"M36 44L28 29 32 26 40 35 33 18 38 16 46 32 41 12 46 12 53 32 52 17 57 17 61 38Q61 53 48 54Z\" fill=\"#f3bc70\"/><path d=\"M25 17L20 11M65 13L70 6M74 30L81 28\" stroke=\"#d99120\" stroke-width=\"3\"/></svg>"},"sparkle":{"blue":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"すごい！\"><path d=\"M49 9L56 27 75 33 56 39 49 56 43 39 25 33 43 27Z\" fill=\"#e2ae26\"/><path d=\"M75 10L78 17 85 20 78 23 75 30 72 23 65 20 72 17Z\" fill=\"#8e72c2\"/></svg>","rose":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"すごい！\"><path d=\"M49 9L56 27 75 33 56 39 49 56 43 39 25 33 43 27Z\" fill=\"#e2ae26\"/><path d=\"M75 10L78 17 85 20 78 23 75 30 72 23 65 20 72 17Z\" fill=\"#8e72c2\"/></svg>","green":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"すごい！\"><path d=\"M49 9L56 27 75 33 56 39 49 56 43 39 25 33 43 27Z\" fill=\"#e2ae26\"/><path d=\"M75 10L78 17 85 20 78 23 75 30 72 23 65 20 72 17Z\" fill=\"#8e72c2\"/></svg>","purple":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"すごい！\"><path d=\"M49 9L56 27 75 33 56 39 49 56 43 39 25 33 43 27Z\" fill=\"#e2ae26\"/><path d=\"M75 10L78 17 85 20 78 23 75 30 72 23 65 20 72 17Z\" fill=\"#8e72c2\"/></svg>","orange":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"すごい！\"><path d=\"M49 9L56 27 75 33 56 39 49 56 43 39 25 33 43 27Z\" fill=\"#e2ae26\"/><path d=\"M75 10L78 17 85 20 78 23 75 30 72 23 65 20 72 17Z\" fill=\"#8e72c2\"/></svg>","teal":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"すごい！\"><path d=\"M49 9L56 27 75 33 56 39 49 56 43 39 25 33 43 27Z\" fill=\"#e2ae26\"/><path d=\"M75 10L78 17 85 20 78 23 75 30 72 23 65 20 72 17Z\" fill=\"#8e72c2\"/></svg>"},"flower":{"blue":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"はなまる\"><g fill=\"#ef87a7\"><circle cx=\"50\" cy=\"17\" r=\"12\"/><circle cx=\"66\" cy=\"29\" r=\"12\"/><circle cx=\"60\" cy=\"47\" r=\"12\"/><circle cx=\"40\" cy=\"47\" r=\"12\"/><circle cx=\"34\" cy=\"29\" r=\"12\"/></g><circle cx=\"50\" cy=\"32\" r=\"11\" fill=\"#ffdf66\"/></svg>","rose":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"はなまる\"><g fill=\"#ef87a7\"><circle cx=\"50\" cy=\"17\" r=\"12\"/><circle cx=\"66\" cy=\"29\" r=\"12\"/><circle cx=\"60\" cy=\"47\" r=\"12\"/><circle cx=\"40\" cy=\"47\" r=\"12\"/><circle cx=\"34\" cy=\"29\" r=\"12\"/></g><circle cx=\"50\" cy=\"32\" r=\"11\" fill=\"#ffdf66\"/></svg>","green":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"はなまる\"><g fill=\"#ef87a7\"><circle cx=\"50\" cy=\"17\" r=\"12\"/><circle cx=\"66\" cy=\"29\" r=\"12\"/><circle cx=\"60\" cy=\"47\" r=\"12\"/><circle cx=\"40\" cy=\"47\" r=\"12\"/><circle cx=\"34\" cy=\"29\" r=\"12\"/></g><circle cx=\"50\" cy=\"32\" r=\"11\" fill=\"#ffdf66\"/></svg>","purple":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"はなまる\"><g fill=\"#ef87a7\"><circle cx=\"50\" cy=\"17\" r=\"12\"/><circle cx=\"66\" cy=\"29\" r=\"12\"/><circle cx=\"60\" cy=\"47\" r=\"12\"/><circle cx=\"40\" cy=\"47\" r=\"12\"/><circle cx=\"34\" cy=\"29\" r=\"12\"/></g><circle cx=\"50\" cy=\"32\" r=\"11\" fill=\"#ffdf66\"/></svg>","orange":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"はなまる\"><g fill=\"#ef87a7\"><circle cx=\"50\" cy=\"17\" r=\"12\"/><circle cx=\"66\" cy=\"29\" r=\"12\"/><circle cx=\"60\" cy=\"47\" r=\"12\"/><circle cx=\"40\" cy=\"47\" r=\"12\"/><circle cx=\"34\" cy=\"29\" r=\"12\"/></g><circle cx=\"50\" cy=\"32\" r=\"11\" fill=\"#ffdf66\"/></svg>","teal":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"はなまる\"><g fill=\"#ef87a7\"><circle cx=\"50\" cy=\"17\" r=\"12\"/><circle cx=\"66\" cy=\"29\" r=\"12\"/><circle cx=\"60\" cy=\"47\" r=\"12\"/><circle cx=\"40\" cy=\"47\" r=\"12\"/><circle cx=\"34\" cy=\"29\" r=\"12\"/></g><circle cx=\"50\" cy=\"32\" r=\"11\" fill=\"#ffdf66\"/></svg>"},"thumb":{"blue":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"いいね！\"><path d=\"M31 30H39L48 12Q56 9 55 18L53 28H68Q74 28 72 36L66 51H40L35 47H31Z\" fill=\"#f5bf78\"/><path d=\"M23 29H34V52H23Z\" fill=\"#559bd1\"/></svg>","rose":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"いいね！\"><path d=\"M31 30H39L48 12Q56 9 55 18L53 28H68Q74 28 72 36L66 51H40L35 47H31Z\" fill=\"#f5bf78\"/><path d=\"M23 29H34V52H23Z\" fill=\"#559bd1\"/></svg>","green":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"いいね！\"><path d=\"M31 30H39L48 12Q56 9 55 18L53 28H68Q74 28 72 36L66 51H40L35 47H31Z\" fill=\"#f5bf78\"/><path d=\"M23 29H34V52H23Z\" fill=\"#559bd1\"/></svg>","purple":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"いいね！\"><path d=\"M31 30H39L48 12Q56 9 55 18L53 28H68Q74 28 72 36L66 51H40L35 47H31Z\" fill=\"#f5bf78\"/><path d=\"M23 29H34V52H23Z\" fill=\"#559bd1\"/></svg>","orange":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"いいね！\"><path d=\"M31 30H39L48 12Q56 9 55 18L53 28H68Q74 28 72 36L66 51H40L35 47H31Z\" fill=\"#f5bf78\"/><path d=\"M23 29H34V52H23Z\" fill=\"#559bd1\"/></svg>","teal":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"いいね！\"><path d=\"M31 30H39L48 12Q56 9 55 18L53 28H68Q74 28 72 36L66 51H40L35 47H31Z\" fill=\"#f5bf78\"/><path d=\"M23 29H34V52H23Z\" fill=\"#559bd1\"/></svg>"},"star":{"blue":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"きらり！\"><path d=\"M50 8L58 24 77 27 63 40 66 57 50 49 34 57 37 40 23 27 42 24Z\" fill=\"#f6ca39\" stroke=\"#d39a25\" stroke-width=\"2\"/></svg>","rose":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"きらり！\"><path d=\"M50 8L58 24 77 27 63 40 66 57 50 49 34 57 37 40 23 27 42 24Z\" fill=\"#f6ca39\" stroke=\"#d39a25\" stroke-width=\"2\"/></svg>","green":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"きらり！\"><path d=\"M50 8L58 24 77 27 63 40 66 57 50 49 34 57 37 40 23 27 42 24Z\" fill=\"#f6ca39\" stroke=\"#d39a25\" stroke-width=\"2\"/></svg>","purple":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"きらり！\"><path d=\"M50 8L58 24 77 27 63 40 66 57 50 49 34 57 37 40 23 27 42 24Z\" fill=\"#f6ca39\" stroke=\"#d39a25\" stroke-width=\"2\"/></svg>","orange":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"きらり！\"><path d=\"M50 8L58 24 77 27 63 40 66 57 50 49 34 57 37 40 23 27 42 24Z\" fill=\"#f6ca39\" stroke=\"#d39a25\" stroke-width=\"2\"/></svg>","teal":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"きらり！\"><path d=\"M50 8L58 24 77 27 63 40 66 57 50 49 34 57 37 40 23 27 42 24Z\" fill=\"#f6ca39\" stroke=\"#d39a25\" stroke-width=\"2\"/></svg>"},"hug":{"blue":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"おうえんしてるよ\"><path d=\"M50 43C28 31 34 18 42 22L50 29 58 22C68 16 76 32 50 43Z\" fill=\"#ed8eaa\"/><path d=\"M22 34Q19 52 41 55L43 48 30 39M78 34Q81 52 59 55L57 48 70 39\" fill=\"none\" stroke=\"#e7b47c\" stroke-width=\"9\" stroke-linecap=\"round\"/></svg>","rose":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"おうえんしてるよ\"><path d=\"M50 43C28 31 34 18 42 22L50 29 58 22C68 16 76 32 50 43Z\" fill=\"#ed8eaa\"/><path d=\"M22 34Q19 52 41 55L43 48 30 39M78 34Q81 52 59 55L57 48 70 39\" fill=\"none\" stroke=\"#e7b47c\" stroke-width=\"9\" stroke-linecap=\"round\"/></svg>","green":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"おうえんしてるよ\"><path d=\"M50 43C28 31 34 18 42 22L50 29 58 22C68 16 76 32 50 43Z\" fill=\"#ed8eaa\"/><path d=\"M22 34Q19 52 41 55L43 48 30 39M78 34Q81 52 59 55L57 48 70 39\" fill=\"none\" stroke=\"#e7b47c\" stroke-width=\"9\" stroke-linecap=\"round\"/></svg>","purple":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"おうえんしてるよ\"><path d=\"M50 43C28 31 34 18 42 22L50 29 58 22C68 16 76 32 50 43Z\" fill=\"#ed8eaa\"/><path d=\"M22 34Q19 52 41 55L43 48 30 39M78 34Q81 52 59 55L57 48 70 39\" fill=\"none\" stroke=\"#e7b47c\" stroke-width=\"9\" stroke-linecap=\"round\"/></svg>","orange":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"おうえんしてるよ\"><path d=\"M50 43C28 31 34 18 42 22L50 29 58 22C68 16 76 32 50 43Z\" fill=\"#ed8eaa\"/><path d=\"M22 34Q19 52 41 55L43 48 30 39M78 34Q81 52 59 55L57 48 70 39\" fill=\"none\" stroke=\"#e7b47c\" stroke-width=\"9\" stroke-linecap=\"round\"/></svg>","teal":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"おうえんしてるよ\"><path d=\"M50 43C28 31 34 18 42 22L50 29 58 22C68 16 76 32 50 43Z\" fill=\"#ed8eaa\"/><path d=\"M22 34Q19 52 41 55L43 48 30 39M78 34Q81 52 59 55L57 48 70 39\" fill=\"none\" stroke=\"#e7b47c\" stroke-width=\"9\" stroke-linecap=\"round\"/></svg>"},"trophy":{"blue":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"やったね！\"><path d=\"M33 12H67V27Q65 43 50 44 35 43 33 27Z\" fill=\"#edbf42\"/><path d=\"M33 17H23Q23 36 38 36M67 17H77Q77 36 62 36\" fill=\"none\" stroke=\"#d7a633\" stroke-width=\"5\"/><path d=\"M47 42H53V51H65V57H35V51H47Z\" fill=\"#ca9738\"/></svg>","rose":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"やったね！\"><path d=\"M33 12H67V27Q65 43 50 44 35 43 33 27Z\" fill=\"#edbf42\"/><path d=\"M33 17H23Q23 36 38 36M67 17H77Q77 36 62 36\" fill=\"none\" stroke=\"#d7a633\" stroke-width=\"5\"/><path d=\"M47 42H53V51H65V57H35V51H47Z\" fill=\"#ca9738\"/></svg>","green":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"やったね！\"><path d=\"M33 12H67V27Q65 43 50 44 35 43 33 27Z\" fill=\"#edbf42\"/><path d=\"M33 17H23Q23 36 38 36M67 17H77Q77 36 62 36\" fill=\"none\" stroke=\"#d7a633\" stroke-width=\"5\"/><path d=\"M47 42H53V51H65V57H35V51H47Z\" fill=\"#ca9738\"/></svg>","purple":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"やったね！\"><path d=\"M33 12H67V27Q65 43 50 44 35 43 33 27Z\" fill=\"#edbf42\"/><path d=\"M33 17H23Q23 36 38 36M67 17H77Q77 36 62 36\" fill=\"none\" stroke=\"#d7a633\" stroke-width=\"5\"/><path d=\"M47 42H53V51H65V57H35V51H47Z\" fill=\"#ca9738\"/></svg>","orange":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"やったね！\"><path d=\"M33 12H67V27Q65 43 50 44 35 43 33 27Z\" fill=\"#edbf42\"/><path d=\"M33 17H23Q23 36 38 36M67 17H77Q77 36 62 36\" fill=\"none\" stroke=\"#d7a633\" stroke-width=\"5\"/><path d=\"M47 42H53V51H65V57H35V51H47Z\" fill=\"#ca9738\"/></svg>","teal":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"やったね！\"><path d=\"M33 12H67V27Q65 43 50 44 35 43 33 27Z\" fill=\"#edbf42\"/><path d=\"M33 17H23Q23 36 38 36M67 17H77Q77 36 62 36\" fill=\"none\" stroke=\"#d7a633\" stroke-width=\"5\"/><path d=\"M47 42H53V51H65V57H35V51H47Z\" fill=\"#ca9738\"/></svg>"},"rocket":{"blue":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"いってみよう\"><path d=\"M42 38Q43 18 68 9 75 34 55 43Z\" fill=\"#70a6cf\"/><circle cx=\"59\" cy=\"24\" r=\"6\" fill=\"#dff4ff\"/><path d=\"M43 29L30 32 27 48 43 39M60 41L58 54 42 58 48 42\" fill=\"#ed8490\"/><path d=\"M39 44L27 59 45 51\" fill=\"#f5bb39\"/></svg>","rose":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"いってみよう\"><path d=\"M42 38Q43 18 68 9 75 34 55 43Z\" fill=\"#70a6cf\"/><circle cx=\"59\" cy=\"24\" r=\"6\" fill=\"#dff4ff\"/><path d=\"M43 29L30 32 27 48 43 39M60 41L58 54 42 58 48 42\" fill=\"#ed8490\"/><path d=\"M39 44L27 59 45 51\" fill=\"#f5bb39\"/></svg>","green":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"いってみよう\"><path d=\"M42 38Q43 18 68 9 75 34 55 43Z\" fill=\"#70a6cf\"/><circle cx=\"59\" cy=\"24\" r=\"6\" fill=\"#dff4ff\"/><path d=\"M43 29L30 32 27 48 43 39M60 41L58 54 42 58 48 42\" fill=\"#ed8490\"/><path d=\"M39 44L27 59 45 51\" fill=\"#f5bb39\"/></svg>","purple":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"いってみよう\"><path d=\"M42 38Q43 18 68 9 75 34 55 43Z\" fill=\"#70a6cf\"/><circle cx=\"59\" cy=\"24\" r=\"6\" fill=\"#dff4ff\"/><path d=\"M43 29L30 32 27 48 43 39M60 41L58 54 42 58 48 42\" fill=\"#ed8490\"/><path d=\"M39 44L27 59 45 51\" fill=\"#f5bb39\"/></svg>","orange":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"いってみよう\"><path d=\"M42 38Q43 18 68 9 75 34 55 43Z\" fill=\"#70a6cf\"/><circle cx=\"59\" cy=\"24\" r=\"6\" fill=\"#dff4ff\"/><path d=\"M43 29L30 32 27 48 43 39M60 41L58 54 42 58 48 42\" fill=\"#ed8490\"/><path d=\"M39 44L27 59 45 51\" fill=\"#f5bb39\"/></svg>","teal":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"いってみよう\"><path d=\"M42 38Q43 18 68 9 75 34 55 43Z\" fill=\"#70a6cf\"/><circle cx=\"59\" cy=\"24\" r=\"6\" fill=\"#dff4ff\"/><path d=\"M43 29L30 32 27 48 43 39M60 41L58 54 42 58 48 42\" fill=\"#ed8490\"/><path d=\"M39 44L27 59 45 51\" fill=\"#f5bb39\"/></svg>"},"sun":{"blue":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"にこにこ\"><g stroke=\"#e8af27\" stroke-width=\"3\"><path d=\"M50 3V11M50 53V61M21 32H29M71 32H79M29 11L35 18M65 47L71 54M29 54L35 47M65 18L71 11\"/></g><circle cx=\"50\" cy=\"32\" r=\"19\" fill=\"#f8cf4d\"/><path d=\"M41 36Q50 44 59 36\" fill=\"none\" stroke=\"#a8782a\" stroke-width=\"2\"/><g fill=\"#a8782a\"><circle cx=\"43\" cy=\"28\" r=\"2\"/><circle cx=\"57\" cy=\"28\" r=\"2\"/></g></svg>","rose":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"にこにこ\"><g stroke=\"#e8af27\" stroke-width=\"3\"><path d=\"M50 3V11M50 53V61M21 32H29M71 32H79M29 11L35 18M65 47L71 54M29 54L35 47M65 18L71 11\"/></g><circle cx=\"50\" cy=\"32\" r=\"19\" fill=\"#f8cf4d\"/><path d=\"M41 36Q50 44 59 36\" fill=\"none\" stroke=\"#a8782a\" stroke-width=\"2\"/><g fill=\"#a8782a\"><circle cx=\"43\" cy=\"28\" r=\"2\"/><circle cx=\"57\" cy=\"28\" r=\"2\"/></g></svg>","green":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"にこにこ\"><g stroke=\"#e8af27\" stroke-width=\"3\"><path d=\"M50 3V11M50 53V61M21 32H29M71 32H79M29 11L35 18M65 47L71 54M29 54L35 47M65 18L71 11\"/></g><circle cx=\"50\" cy=\"32\" r=\"19\" fill=\"#f8cf4d\"/><path d=\"M41 36Q50 44 59 36\" fill=\"none\" stroke=\"#a8782a\" stroke-width=\"2\"/><g fill=\"#a8782a\"><circle cx=\"43\" cy=\"28\" r=\"2\"/><circle cx=\"57\" cy=\"28\" r=\"2\"/></g></svg>","purple":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"にこにこ\"><g stroke=\"#e8af27\" stroke-width=\"3\"><path d=\"M50 3V11M50 53V61M21 32H29M71 32H79M29 11L35 18M65 47L71 54M29 54L35 47M65 18L71 11\"/></g><circle cx=\"50\" cy=\"32\" r=\"19\" fill=\"#f8cf4d\"/><path d=\"M41 36Q50 44 59 36\" fill=\"none\" stroke=\"#a8782a\" stroke-width=\"2\"/><g fill=\"#a8782a\"><circle cx=\"43\" cy=\"28\" r=\"2\"/><circle cx=\"57\" cy=\"28\" r=\"2\"/></g></svg>","orange":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"にこにこ\"><g stroke=\"#e8af27\" stroke-width=\"3\"><path d=\"M50 3V11M50 53V61M21 32H29M71 32H79M29 11L35 18M65 47L71 54M29 54L35 47M65 18L71 11\"/></g><circle cx=\"50\" cy=\"32\" r=\"19\" fill=\"#f8cf4d\"/><path d=\"M41 36Q50 44 59 36\" fill=\"none\" stroke=\"#a8782a\" stroke-width=\"2\"/><g fill=\"#a8782a\"><circle cx=\"43\" cy=\"28\" r=\"2\"/><circle cx=\"57\" cy=\"28\" r=\"2\"/></g></svg>","teal":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"にこにこ\"><g stroke=\"#e8af27\" stroke-width=\"3\"><path d=\"M50 3V11M50 53V61M21 32H29M71 32H79M29 11L35 18M65 47L71 54M29 54L35 47M65 18L71 11\"/></g><circle cx=\"50\" cy=\"32\" r=\"19\" fill=\"#f8cf4d\"/><path d=\"M41 36Q50 44 59 36\" fill=\"none\" stroke=\"#a8782a\" stroke-width=\"2\"/><g fill=\"#a8782a\"><circle cx=\"43\" cy=\"28\" r=\"2\"/><circle cx=\"57\" cy=\"28\" r=\"2\"/></g></svg>"},"train":{"blue":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"しゅっぱつ！\"><rect x=\"31\" y=\"9\" width=\"38\" height=\"42\" rx=\"8\" fill=\"#5796c3\"/><rect x=\"37\" y=\"17\" width=\"26\" height=\"15\" rx=\"3\" fill=\"#cceaf2\"/><path d=\"M39 50L33 59M61 50L67 59M36 56H64\" stroke=\"#526878\" stroke-width=\"3\"/><circle cx=\"40\" cy=\"41\" r=\"4\" fill=\"#ffe5a2\"/><circle cx=\"60\" cy=\"41\" r=\"4\" fill=\"#ffe5a2\"/></svg>","rose":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"しゅっぱつ！\"><rect x=\"31\" y=\"9\" width=\"38\" height=\"42\" rx=\"8\" fill=\"#5796c3\"/><rect x=\"37\" y=\"17\" width=\"26\" height=\"15\" rx=\"3\" fill=\"#cceaf2\"/><path d=\"M39 50L33 59M61 50L67 59M36 56H64\" stroke=\"#526878\" stroke-width=\"3\"/><circle cx=\"40\" cy=\"41\" r=\"4\" fill=\"#ffe5a2\"/><circle cx=\"60\" cy=\"41\" r=\"4\" fill=\"#ffe5a2\"/></svg>","green":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"しゅっぱつ！\"><rect x=\"31\" y=\"9\" width=\"38\" height=\"42\" rx=\"8\" fill=\"#5796c3\"/><rect x=\"37\" y=\"17\" width=\"26\" height=\"15\" rx=\"3\" fill=\"#cceaf2\"/><path d=\"M39 50L33 59M61 50L67 59M36 56H64\" stroke=\"#526878\" stroke-width=\"3\"/><circle cx=\"40\" cy=\"41\" r=\"4\" fill=\"#ffe5a2\"/><circle cx=\"60\" cy=\"41\" r=\"4\" fill=\"#ffe5a2\"/></svg>","purple":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"しゅっぱつ！\"><rect x=\"31\" y=\"9\" width=\"38\" height=\"42\" rx=\"8\" fill=\"#5796c3\"/><rect x=\"37\" y=\"17\" width=\"26\" height=\"15\" rx=\"3\" fill=\"#cceaf2\"/><path d=\"M39 50L33 59M61 50L67 59M36 56H64\" stroke=\"#526878\" stroke-width=\"3\"/><circle cx=\"40\" cy=\"41\" r=\"4\" fill=\"#ffe5a2\"/><circle cx=\"60\" cy=\"41\" r=\"4\" fill=\"#ffe5a2\"/></svg>","orange":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"しゅっぱつ！\"><rect x=\"31\" y=\"9\" width=\"38\" height=\"42\" rx=\"8\" fill=\"#5796c3\"/><rect x=\"37\" y=\"17\" width=\"26\" height=\"15\" rx=\"3\" fill=\"#cceaf2\"/><path d=\"M39 50L33 59M61 50L67 59M36 56H64\" stroke=\"#526878\" stroke-width=\"3\"/><circle cx=\"40\" cy=\"41\" r=\"4\" fill=\"#ffe5a2\"/><circle cx=\"60\" cy=\"41\" r=\"4\" fill=\"#ffe5a2\"/></svg>","teal":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"しゅっぱつ！\"><rect x=\"31\" y=\"9\" width=\"38\" height=\"42\" rx=\"8\" fill=\"#5796c3\"/><rect x=\"37\" y=\"17\" width=\"26\" height=\"15\" rx=\"3\" fill=\"#cceaf2\"/><path d=\"M39 50L33 59M61 50L67 59M36 56H64\" stroke=\"#526878\" stroke-width=\"3\"/><circle cx=\"40\" cy=\"41\" r=\"4\" fill=\"#ffe5a2\"/><circle cx=\"60\" cy=\"41\" r=\"4\" fill=\"#ffe5a2\"/></svg>"},"smile":{"blue":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"うれしいよ\"><circle cx=\"50\" cy=\"32\" r=\"25\" fill=\"#f7d461\"/><path d=\"M36 38Q50 53 64 38M36 27Q41 21 46 27M54 27Q59 21 64 27\" fill=\"none\" stroke=\"#91622b\" stroke-width=\"3\" stroke-linecap=\"round\"/></svg>","rose":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"うれしいよ\"><circle cx=\"50\" cy=\"32\" r=\"25\" fill=\"#f7d461\"/><path d=\"M36 38Q50 53 64 38M36 27Q41 21 46 27M54 27Q59 21 64 27\" fill=\"none\" stroke=\"#91622b\" stroke-width=\"3\" stroke-linecap=\"round\"/></svg>","green":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"うれしいよ\"><circle cx=\"50\" cy=\"32\" r=\"25\" fill=\"#f7d461\"/><path d=\"M36 38Q50 53 64 38M36 27Q41 21 46 27M54 27Q59 21 64 27\" fill=\"none\" stroke=\"#91622b\" stroke-width=\"3\" stroke-linecap=\"round\"/></svg>","purple":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"うれしいよ\"><circle cx=\"50\" cy=\"32\" r=\"25\" fill=\"#f7d461\"/><path d=\"M36 38Q50 53 64 38M36 27Q41 21 46 27M54 27Q59 21 64 27\" fill=\"none\" stroke=\"#91622b\" stroke-width=\"3\" stroke-linecap=\"round\"/></svg>","orange":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"うれしいよ\"><circle cx=\"50\" cy=\"32\" r=\"25\" fill=\"#f7d461\"/><path d=\"M36 38Q50 53 64 38M36 27Q41 21 46 27M54 27Q59 21 64 27\" fill=\"none\" stroke=\"#91622b\" stroke-width=\"3\" stroke-linecap=\"round\"/></svg>","teal":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"うれしいよ\"><circle cx=\"50\" cy=\"32\" r=\"25\" fill=\"#f7d461\"/><path d=\"M36 38Q50 53 64 38M36 27Q41 21 46 27M54 27Q59 21 64 27\" fill=\"none\" stroke=\"#91622b\" stroke-width=\"3\" stroke-linecap=\"round\"/></svg>"},"go":{"blue":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"これをがんばろう！\"><path d=\"M29 46L32 29 41 19 48 22 47 30 40 31 39 37Q54 27 67 37L72 47Q51 63 29 46Z\" fill=\"#f1ba75\" stroke=\"#cc9359\" stroke-width=\"2\"/><path d=\"M69 16L76 10M75 26L84 24\" stroke=\"#e8ad35\" stroke-width=\"3\"/></svg>","rose":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"これをがんばろう！\"><path d=\"M29 46L32 29 41 19 48 22 47 30 40 31 39 37Q54 27 67 37L72 47Q51 63 29 46Z\" fill=\"#f1ba75\" stroke=\"#cc9359\" stroke-width=\"2\"/><path d=\"M69 16L76 10M75 26L84 24\" stroke=\"#e8ad35\" stroke-width=\"3\"/></svg>","green":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"これをがんばろう！\"><path d=\"M29 46L32 29 41 19 48 22 47 30 40 31 39 37Q54 27 67 37L72 47Q51 63 29 46Z\" fill=\"#f1ba75\" stroke=\"#cc9359\" stroke-width=\"2\"/><path d=\"M69 16L76 10M75 26L84 24\" stroke=\"#e8ad35\" stroke-width=\"3\"/></svg>","purple":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"これをがんばろう！\"><path d=\"M29 46L32 29 41 19 48 22 47 30 40 31 39 37Q54 27 67 37L72 47Q51 63 29 46Z\" fill=\"#f1ba75\" stroke=\"#cc9359\" stroke-width=\"2\"/><path d=\"M69 16L76 10M75 26L84 24\" stroke=\"#e8ad35\" stroke-width=\"3\"/></svg>","orange":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"これをがんばろう！\"><path d=\"M29 46L32 29 41 19 48 22 47 30 40 31 39 37Q54 27 67 37L72 47Q51 63 29 46Z\" fill=\"#f1ba75\" stroke=\"#cc9359\" stroke-width=\"2\"/><path d=\"M69 16L76 10M75 26L84 24\" stroke=\"#e8ad35\" stroke-width=\"3\"/></svg>","teal":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"これをがんばろう！\"><path d=\"M29 46L32 29 41 19 48 22 47 30 40 31 39 37Q54 27 67 37L72 47Q51 63 29 46Z\" fill=\"#f1ba75\" stroke=\"#cc9359\" stroke-width=\"2\"/><path d=\"M69 16L76 10M75 26L84 24\" stroke=\"#e8ad35\" stroke-width=\"3\"/></svg>"},"well_done":{"blue":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"よくできた！\"><path d=\"M28 56L38 25 62 47Z\" fill=\"#e5a447\"/><path d=\"M42 27Q59 11 76 22M51 40Q66 32 80 40\" fill=\"none\" stroke=\"#e67b9e\" stroke-width=\"4\"/><path d=\"M31 15L34 20M60 8L64 13M78 14L81 9M72 51L78 56\" stroke=\"#62a9b3\" stroke-width=\"4\"/></svg>","rose":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"よくできた！\"><path d=\"M28 56L38 25 62 47Z\" fill=\"#e5a447\"/><path d=\"M42 27Q59 11 76 22M51 40Q66 32 80 40\" fill=\"none\" stroke=\"#e67b9e\" stroke-width=\"4\"/><path d=\"M31 15L34 20M60 8L64 13M78 14L81 9M72 51L78 56\" stroke=\"#62a9b3\" stroke-width=\"4\"/></svg>","green":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"よくできた！\"><path d=\"M28 56L38 25 62 47Z\" fill=\"#e5a447\"/><path d=\"M42 27Q59 11 76 22M51 40Q66 32 80 40\" fill=\"none\" stroke=\"#e67b9e\" stroke-width=\"4\"/><path d=\"M31 15L34 20M60 8L64 13M78 14L81 9M72 51L78 56\" stroke=\"#62a9b3\" stroke-width=\"4\"/></svg>","purple":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"よくできた！\"><path d=\"M28 56L38 25 62 47Z\" fill=\"#e5a447\"/><path d=\"M42 27Q59 11 76 22M51 40Q66 32 80 40\" fill=\"none\" stroke=\"#e67b9e\" stroke-width=\"4\"/><path d=\"M31 15L34 20M60 8L64 13M78 14L81 9M72 51L78 56\" stroke=\"#62a9b3\" stroke-width=\"4\"/></svg>","orange":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"よくできた！\"><path d=\"M28 56L38 25 62 47Z\" fill=\"#e5a447\"/><path d=\"M42 27Q59 11 76 22M51 40Q66 32 80 40\" fill=\"none\" stroke=\"#e67b9e\" stroke-width=\"4\"/><path d=\"M31 15L34 20M60 8L64 13M78 14L81 9M72 51L78 56\" stroke=\"#62a9b3\" stroke-width=\"4\"/></svg>","teal":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"よくできた！\"><path d=\"M28 56L38 25 62 47Z\" fill=\"#e5a447\"/><path d=\"M42 27Q59 11 76 22M51 40Q66 32 80 40\" fill=\"none\" stroke=\"#e67b9e\" stroke-width=\"4\"/><path d=\"M31 15L34 20M60 8L64 13M78 14L81 9M72 51L78 56\" stroke=\"#62a9b3\" stroke-width=\"4\"/></svg>"},"thankyou":{"blue":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"ありがとう！\"><path d=\"M32 30L50 59 68 30\" fill=\"#c9dfba\"/><g fill=\"#ed8ea5\"><circle cx=\"35\" cy=\"23\" r=\"10\"/><circle cx=\"50\" cy=\"16\" r=\"10\"/><circle cx=\"65\" cy=\"23\" r=\"10\"/></g><path d=\"M43 45L57 45\" stroke=\"#d1964a\" stroke-width=\"5\"/></svg>","rose":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"ありがとう！\"><path d=\"M32 30L50 59 68 30\" fill=\"#c9dfba\"/><g fill=\"#ed8ea5\"><circle cx=\"35\" cy=\"23\" r=\"10\"/><circle cx=\"50\" cy=\"16\" r=\"10\"/><circle cx=\"65\" cy=\"23\" r=\"10\"/></g><path d=\"M43 45L57 45\" stroke=\"#d1964a\" stroke-width=\"5\"/></svg>","green":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"ありがとう！\"><path d=\"M32 30L50 59 68 30\" fill=\"#c9dfba\"/><g fill=\"#ed8ea5\"><circle cx=\"35\" cy=\"23\" r=\"10\"/><circle cx=\"50\" cy=\"16\" r=\"10\"/><circle cx=\"65\" cy=\"23\" r=\"10\"/></g><path d=\"M43 45L57 45\" stroke=\"#d1964a\" stroke-width=\"5\"/></svg>","purple":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"ありがとう！\"><path d=\"M32 30L50 59 68 30\" fill=\"#c9dfba\"/><g fill=\"#ed8ea5\"><circle cx=\"35\" cy=\"23\" r=\"10\"/><circle cx=\"50\" cy=\"16\" r=\"10\"/><circle cx=\"65\" cy=\"23\" r=\"10\"/></g><path d=\"M43 45L57 45\" stroke=\"#d1964a\" stroke-width=\"5\"/></svg>","orange":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"ありがとう！\"><path d=\"M32 30L50 59 68 30\" fill=\"#c9dfba\"/><g fill=\"#ed8ea5\"><circle cx=\"35\" cy=\"23\" r=\"10\"/><circle cx=\"50\" cy=\"16\" r=\"10\"/><circle cx=\"65\" cy=\"23\" r=\"10\"/></g><path d=\"M43 45L57 45\" stroke=\"#d1964a\" stroke-width=\"5\"/></svg>","teal":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"ありがとう！\"><path d=\"M32 30L50 59 68 30\" fill=\"#c9dfba\"/><g fill=\"#ed8ea5\"><circle cx=\"35\" cy=\"23\" r=\"10\"/><circle cx=\"50\" cy=\"16\" r=\"10\"/><circle cx=\"65\" cy=\"23\" r=\"10\"/></g><path d=\"M43 45L57 45\" stroke=\"#d1964a\" stroke-width=\"5\"/></svg>"},"together":{"blue":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"いっしょにやろう\"><path d=\"M23 25L40 19 52 29 61 23 78 32 61 51 49 52 33 39Z\" fill=\"#e8b67c\"/><path d=\"M40 23L33 33 41 37 51 30 66 42\" fill=\"none\" stroke=\"#b98759\" stroke-width=\"3\"/><path d=\"M17 23L26 20 37 41 28 47M76 25L84 31 70 49 62 43\" fill=\"#86b2ce\"/></svg>","rose":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"いっしょにやろう\"><path d=\"M23 25L40 19 52 29 61 23 78 32 61 51 49 52 33 39Z\" fill=\"#e8b67c\"/><path d=\"M40 23L33 33 41 37 51 30 66 42\" fill=\"none\" stroke=\"#b98759\" stroke-width=\"3\"/><path d=\"M17 23L26 20 37 41 28 47M76 25L84 31 70 49 62 43\" fill=\"#86b2ce\"/></svg>","green":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"いっしょにやろう\"><path d=\"M23 25L40 19 52 29 61 23 78 32 61 51 49 52 33 39Z\" fill=\"#e8b67c\"/><path d=\"M40 23L33 33 41 37 51 30 66 42\" fill=\"none\" stroke=\"#b98759\" stroke-width=\"3\"/><path d=\"M17 23L26 20 37 41 28 47M76 25L84 31 70 49 62 43\" fill=\"#86b2ce\"/></svg>","purple":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"いっしょにやろう\"><path d=\"M23 25L40 19 52 29 61 23 78 32 61 51 49 52 33 39Z\" fill=\"#e8b67c\"/><path d=\"M40 23L33 33 41 37 51 30 66 42\" fill=\"none\" stroke=\"#b98759\" stroke-width=\"3\"/><path d=\"M17 23L26 20 37 41 28 47M76 25L84 31 70 49 62 43\" fill=\"#86b2ce\"/></svg>","orange":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"いっしょにやろう\"><path d=\"M23 25L40 19 52 29 61 23 78 32 61 51 49 52 33 39Z\" fill=\"#e8b67c\"/><path d=\"M40 23L33 33 41 37 51 30 66 42\" fill=\"none\" stroke=\"#b98759\" stroke-width=\"3\"/><path d=\"M17 23L26 20 37 41 28 47M76 25L84 31 70 49 62 43\" fill=\"#86b2ce\"/></svg>","teal":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"いっしょにやろう\"><path d=\"M23 25L40 19 52 29 61 23 78 32 61 51 49 52 33 39Z\" fill=\"#e8b67c\"/><path d=\"M40 23L33 33 41 37 51 30 66 42\" fill=\"none\" stroke=\"#b98759\" stroke-width=\"3\"/><path d=\"M17 23L26 20 37 41 28 47M76 25L84 31 70 49 62 43\" fill=\"#86b2ce\"/></svg>"},"tryagain":{"blue":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"またやってみよう\"><path d=\"M50 58V27\" stroke=\"#4d9363\" stroke-width=\"4\"/><path d=\"M50 34Q26 37 26 16 49 14 50 34\" fill=\"#82b884\"/><path d=\"M51 26Q72 29 76 7 54 7 51 26\" fill=\"#a2cc8c\"/><path d=\"M34 59H66\" stroke=\"#c49b65\" stroke-width=\"4\"/></svg>","rose":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"またやってみよう\"><path d=\"M50 58V27\" stroke=\"#4d9363\" stroke-width=\"4\"/><path d=\"M50 34Q26 37 26 16 49 14 50 34\" fill=\"#82b884\"/><path d=\"M51 26Q72 29 76 7 54 7 51 26\" fill=\"#a2cc8c\"/><path d=\"M34 59H66\" stroke=\"#c49b65\" stroke-width=\"4\"/></svg>","green":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"またやってみよう\"><path d=\"M50 58V27\" stroke=\"#4d9363\" stroke-width=\"4\"/><path d=\"M50 34Q26 37 26 16 49 14 50 34\" fill=\"#82b884\"/><path d=\"M51 26Q72 29 76 7 54 7 51 26\" fill=\"#a2cc8c\"/><path d=\"M34 59H66\" stroke=\"#c49b65\" stroke-width=\"4\"/></svg>","purple":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"またやってみよう\"><path d=\"M50 58V27\" stroke=\"#4d9363\" stroke-width=\"4\"/><path d=\"M50 34Q26 37 26 16 49 14 50 34\" fill=\"#82b884\"/><path d=\"M51 26Q72 29 76 7 54 7 51 26\" fill=\"#a2cc8c\"/><path d=\"M34 59H66\" stroke=\"#c49b65\" stroke-width=\"4\"/></svg>","orange":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"またやってみよう\"><path d=\"M50 58V27\" stroke=\"#4d9363\" stroke-width=\"4\"/><path d=\"M50 34Q26 37 26 16 49 14 50 34\" fill=\"#82b884\"/><path d=\"M51 26Q72 29 76 7 54 7 51 26\" fill=\"#a2cc8c\"/><path d=\"M34 59H66\" stroke=\"#c49b65\" stroke-width=\"4\"/></svg>","teal":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"またやってみよう\"><path d=\"M50 58V27\" stroke=\"#4d9363\" stroke-width=\"4\"/><path d=\"M50 34Q26 37 26 16 49 14 50 34\" fill=\"#82b884\"/><path d=\"M51 26Q72 29 76 7 54 7 51 26\" fill=\"#a2cc8c\"/><path d=\"M34 59H66\" stroke=\"#c49b65\" stroke-width=\"4\"/></svg>"},"great":{"blue":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"たいへんよくできました\"><circle cx=\"50\" cy=\"32\" r=\"22\" fill=\"none\" stroke=\"#dc718e\" stroke-width=\"5\"/><circle cx=\"50\" cy=\"32\" r=\"13\" fill=\"none\" stroke=\"#dc718e\" stroke-width=\"4\"/><path d=\"M29 11L23 17M71 11L77 17M29 53L23 47M71 53L77 47\" stroke=\"#dc718e\" stroke-width=\"4\"/></svg>","rose":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"たいへんよくできました\"><circle cx=\"50\" cy=\"32\" r=\"22\" fill=\"none\" stroke=\"#dc718e\" stroke-width=\"5\"/><circle cx=\"50\" cy=\"32\" r=\"13\" fill=\"none\" stroke=\"#dc718e\" stroke-width=\"4\"/><path d=\"M29 11L23 17M71 11L77 17M29 53L23 47M71 53L77 47\" stroke=\"#dc718e\" stroke-width=\"4\"/></svg>","green":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"たいへんよくできました\"><circle cx=\"50\" cy=\"32\" r=\"22\" fill=\"none\" stroke=\"#dc718e\" stroke-width=\"5\"/><circle cx=\"50\" cy=\"32\" r=\"13\" fill=\"none\" stroke=\"#dc718e\" stroke-width=\"4\"/><path d=\"M29 11L23 17M71 11L77 17M29 53L23 47M71 53L77 47\" stroke=\"#dc718e\" stroke-width=\"4\"/></svg>","purple":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"たいへんよくできました\"><circle cx=\"50\" cy=\"32\" r=\"22\" fill=\"none\" stroke=\"#dc718e\" stroke-width=\"5\"/><circle cx=\"50\" cy=\"32\" r=\"13\" fill=\"none\" stroke=\"#dc718e\" stroke-width=\"4\"/><path d=\"M29 11L23 17M71 11L77 17M29 53L23 47M71 53L77 47\" stroke=\"#dc718e\" stroke-width=\"4\"/></svg>","orange":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"たいへんよくできました\"><circle cx=\"50\" cy=\"32\" r=\"22\" fill=\"none\" stroke=\"#dc718e\" stroke-width=\"5\"/><circle cx=\"50\" cy=\"32\" r=\"13\" fill=\"none\" stroke=\"#dc718e\" stroke-width=\"4\"/><path d=\"M29 11L23 17M71 11L77 17M29 53L23 47M71 53L77 47\" stroke=\"#dc718e\" stroke-width=\"4\"/></svg>","teal":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"15 0 72 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"たいへんよくできました\"><circle cx=\"50\" cy=\"32\" r=\"22\" fill=\"none\" stroke=\"#dc718e\" stroke-width=\"5\"/><circle cx=\"50\" cy=\"32\" r=\"13\" fill=\"none\" stroke=\"#dc718e\" stroke-width=\"4\"/><path d=\"M29 11L23 17M71 11L77 17M29 53L23 47M71 53L77 47\" stroke=\"#dc718e\" stroke-width=\"4\"/></svg>"},"progress":{"blue":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 68 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"前よりできるようになったね\"><path d=\"M14 49h38M18 43V32h8v11m8 0V24h8v19m8 0V15h8v28\" fill=\"none\" stroke=\"#399678\" stroke-width=\"5\"/><path d=\"M15 26L49 9m-9 0h10v10\" fill=\"none\" stroke=\"#e5a52e\" stroke-width=\"4\"/></svg>","rose":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 68 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"前よりできるようになったね\"><path d=\"M14 49h38M18 43V32h8v11m8 0V24h8v19m8 0V15h8v28\" fill=\"none\" stroke=\"#399678\" stroke-width=\"5\"/><path d=\"M15 26L49 9m-9 0h10v10\" fill=\"none\" stroke=\"#e5a52e\" stroke-width=\"4\"/></svg>","green":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 68 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"前よりできるようになったね\"><path d=\"M14 49h38M18 43V32h8v11m8 0V24h8v19m8 0V15h8v28\" fill=\"none\" stroke=\"#399678\" stroke-width=\"5\"/><path d=\"M15 26L49 9m-9 0h10v10\" fill=\"none\" stroke=\"#e5a52e\" stroke-width=\"4\"/></svg>","purple":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 68 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"前よりできるようになったね\"><path d=\"M14 49h38M18 43V32h8v11m8 0V24h8v19m8 0V15h8v28\" fill=\"none\" stroke=\"#399678\" stroke-width=\"5\"/><path d=\"M15 26L49 9m-9 0h10v10\" fill=\"none\" stroke=\"#e5a52e\" stroke-width=\"4\"/></svg>","orange":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 68 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"前よりできるようになったね\"><path d=\"M14 49h38M18 43V32h8v11m8 0V24h8v19m8 0V15h8v28\" fill=\"none\" stroke=\"#399678\" stroke-width=\"5\"/><path d=\"M15 26L49 9m-9 0h10v10\" fill=\"none\" stroke=\"#e5a52e\" stroke-width=\"4\"/></svg>","teal":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 68 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"前よりできるようになったね\"><path d=\"M14 49h38M18 43V32h8v11m8 0V24h8v19m8 0V15h8v28\" fill=\"none\" stroke=\"#399678\" stroke-width=\"5\"/><path d=\"M15 26L49 9m-9 0h10v10\" fill=\"none\" stroke=\"#e5a52e\" stroke-width=\"4\"/></svg>"},"persevere":{"blue":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 68 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"あきらめずに考えたね\"><path d=\"M6 55L25 20l13 19 9-13 15 29Z\" fill=\"#a9cfba\"/><path d=\"M25 20V7m0 0h14l-5 6h-9\" fill=\"#f5b458\" stroke=\"#a66b21\" stroke-width=\"2\"/><circle cx=\"24\" cy=\"38\" r=\"4\" fill=\"#f4bc83\"/><path d=\"M24 42l6 6 7-9m-7 9-7 9m7-9 9 7\" fill=\"none\" stroke=\"#517baf\" stroke-width=\"4\"/></svg>","rose":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 68 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"あきらめずに考えたね\"><path d=\"M6 55L25 20l13 19 9-13 15 29Z\" fill=\"#a9cfba\"/><path d=\"M25 20V7m0 0h14l-5 6h-9\" fill=\"#f5b458\" stroke=\"#a66b21\" stroke-width=\"2\"/><circle cx=\"24\" cy=\"38\" r=\"4\" fill=\"#f4bc83\"/><path d=\"M24 42l6 6 7-9m-7 9-7 9m7-9 9 7\" fill=\"none\" stroke=\"#517baf\" stroke-width=\"4\"/></svg>","green":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 68 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"あきらめずに考えたね\"><path d=\"M6 55L25 20l13 19 9-13 15 29Z\" fill=\"#a9cfba\"/><path d=\"M25 20V7m0 0h14l-5 6h-9\" fill=\"#f5b458\" stroke=\"#a66b21\" stroke-width=\"2\"/><circle cx=\"24\" cy=\"38\" r=\"4\" fill=\"#f4bc83\"/><path d=\"M24 42l6 6 7-9m-7 9-7 9m7-9 9 7\" fill=\"none\" stroke=\"#517baf\" stroke-width=\"4\"/></svg>","purple":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 68 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"あきらめずに考えたね\"><path d=\"M6 55L25 20l13 19 9-13 15 29Z\" fill=\"#a9cfba\"/><path d=\"M25 20V7m0 0h14l-5 6h-9\" fill=\"#f5b458\" stroke=\"#a66b21\" stroke-width=\"2\"/><circle cx=\"24\" cy=\"38\" r=\"4\" fill=\"#f4bc83\"/><path d=\"M24 42l6 6 7-9m-7 9-7 9m7-9 9 7\" fill=\"none\" stroke=\"#517baf\" stroke-width=\"4\"/></svg>","orange":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 68 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"あきらめずに考えたね\"><path d=\"M6 55L25 20l13 19 9-13 15 29Z\" fill=\"#a9cfba\"/><path d=\"M25 20V7m0 0h14l-5 6h-9\" fill=\"#f5b458\" stroke=\"#a66b21\" stroke-width=\"2\"/><circle cx=\"24\" cy=\"38\" r=\"4\" fill=\"#f4bc83\"/><path d=\"M24 42l6 6 7-9m-7 9-7 9m7-9 9 7\" fill=\"none\" stroke=\"#517baf\" stroke-width=\"4\"/></svg>","teal":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 68 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"あきらめずに考えたね\"><path d=\"M6 55L25 20l13 19 9-13 15 29Z\" fill=\"#a9cfba\"/><path d=\"M25 20V7m0 0h14l-5 6h-9\" fill=\"#f5b458\" stroke=\"#a66b21\" stroke-width=\"2\"/><circle cx=\"24\" cy=\"38\" r=\"4\" fill=\"#f4bc83\"/><path d=\"M24 42l6 6 7-9m-7 9-7 9m7-9 9 7\" fill=\"none\" stroke=\"#517baf\" stroke-width=\"4\"/></svg>"},"retry":{"blue":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 68 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"もう一度やってみよう\"><path d=\"M13 23A23 23 0 1 1 12 43m1-20V10m0 13h13\" fill=\"none\" stroke=\"#5d9c7b\" stroke-width=\"4\"/><path d=\"M36 47V30m0 9Q22 39 23 27q13 0 13 12m0-6q15 0 15-13-15 0-15 13\" fill=\"#a5cb7b\" stroke=\"#669b55\" stroke-width=\"2\"/></svg>","rose":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 68 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"もう一度やってみよう\"><path d=\"M13 23A23 23 0 1 1 12 43m1-20V10m0 13h13\" fill=\"none\" stroke=\"#5d9c7b\" stroke-width=\"4\"/><path d=\"M36 47V30m0 9Q22 39 23 27q13 0 13 12m0-6q15 0 15-13-15 0-15 13\" fill=\"#a5cb7b\" stroke=\"#669b55\" stroke-width=\"2\"/></svg>","green":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 68 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"もう一度やってみよう\"><path d=\"M13 23A23 23 0 1 1 12 43m1-20V10m0 13h13\" fill=\"none\" stroke=\"#5d9c7b\" stroke-width=\"4\"/><path d=\"M36 47V30m0 9Q22 39 23 27q13 0 13 12m0-6q15 0 15-13-15 0-15 13\" fill=\"#a5cb7b\" stroke=\"#669b55\" stroke-width=\"2\"/></svg>","purple":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 68 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"もう一度やってみよう\"><path d=\"M13 23A23 23 0 1 1 12 43m1-20V10m0 13h13\" fill=\"none\" stroke=\"#5d9c7b\" stroke-width=\"4\"/><path d=\"M36 47V30m0 9Q22 39 23 27q13 0 13 12m0-6q15 0 15-13-15 0-15 13\" fill=\"#a5cb7b\" stroke=\"#669b55\" stroke-width=\"2\"/></svg>","orange":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 68 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"もう一度やってみよう\"><path d=\"M13 23A23 23 0 1 1 12 43m1-20V10m0 13h13\" fill=\"none\" stroke=\"#5d9c7b\" stroke-width=\"4\"/><path d=\"M36 47V30m0 9Q22 39 23 27q13 0 13 12m0-6q15 0 15-13-15 0-15 13\" fill=\"#a5cb7b\" stroke=\"#669b55\" stroke-width=\"2\"/></svg>","teal":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 68 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"もう一度やってみよう\"><path d=\"M13 23A23 23 0 1 1 12 43m1-20V10m0 13h13\" fill=\"none\" stroke=\"#5d9c7b\" stroke-width=\"4\"/><path d=\"M36 47V30m0 9Q22 39 23 27q13 0 13 12m0-6q15 0 15-13-15 0-15 13\" fill=\"#a5cb7b\" stroke=\"#669b55\" stroke-width=\"2\"/></svg>"},"careful":{"blue":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 68 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"よく見つけたね\"><circle cx=\"28\" cy=\"27\" r=\"18\" fill=\"#e8f7fa\" stroke=\"#4e94a5\" stroke-width=\"4\"/><path d=\"M41 41l16 16M19 27l6 6 13-15\" fill=\"none\" stroke=\"#5a9975\" stroke-width=\"5\" stroke-linecap=\"round\"/></svg>","rose":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 68 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"よく見つけたね\"><circle cx=\"28\" cy=\"27\" r=\"18\" fill=\"#e8f7fa\" stroke=\"#4e94a5\" stroke-width=\"4\"/><path d=\"M41 41l16 16M19 27l6 6 13-15\" fill=\"none\" stroke=\"#5a9975\" stroke-width=\"5\" stroke-linecap=\"round\"/></svg>","green":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 68 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"よく見つけたね\"><circle cx=\"28\" cy=\"27\" r=\"18\" fill=\"#e8f7fa\" stroke=\"#4e94a5\" stroke-width=\"4\"/><path d=\"M41 41l16 16M19 27l6 6 13-15\" fill=\"none\" stroke=\"#5a9975\" stroke-width=\"5\" stroke-linecap=\"round\"/></svg>","purple":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 68 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"よく見つけたね\"><circle cx=\"28\" cy=\"27\" r=\"18\" fill=\"#e8f7fa\" stroke=\"#4e94a5\" stroke-width=\"4\"/><path d=\"M41 41l16 16M19 27l6 6 13-15\" fill=\"none\" stroke=\"#5a9975\" stroke-width=\"5\" stroke-linecap=\"round\"/></svg>","orange":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 68 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"よく見つけたね\"><circle cx=\"28\" cy=\"27\" r=\"18\" fill=\"#e8f7fa\" stroke=\"#4e94a5\" stroke-width=\"4\"/><path d=\"M41 41l16 16M19 27l6 6 13-15\" fill=\"none\" stroke=\"#5a9975\" stroke-width=\"5\" stroke-linecap=\"round\"/></svg>","teal":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 68 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"よく見つけたね\"><circle cx=\"28\" cy=\"27\" r=\"18\" fill=\"#e8f7fa\" stroke=\"#4e94a5\" stroke-width=\"4\"/><path d=\"M41 41l16 16M19 27l6 6 13-15\" fill=\"none\" stroke=\"#5a9975\" stroke-width=\"5\" stroke-linecap=\"round\"/></svg>"},"rest":{"blue":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 68 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"ひと休みしよう\"><path d=\"M13 27h33v17q-16 17-33 0Zm33 2h7q13 8 0 16h-7\" fill=\"#fae7bb\" stroke=\"#b49050\" stroke-width=\"3\"/><path d=\"M21 20q-7-5 0-11m12 11q-7-5 0-11M8 55h48\" fill=\"none\" stroke=\"#aeaa9d\" stroke-width=\"3\" stroke-linecap=\"round\"/></svg>","rose":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 68 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"ひと休みしよう\"><path d=\"M13 27h33v17q-16 17-33 0Zm33 2h7q13 8 0 16h-7\" fill=\"#fae7bb\" stroke=\"#b49050\" stroke-width=\"3\"/><path d=\"M21 20q-7-5 0-11m12 11q-7-5 0-11M8 55h48\" fill=\"none\" stroke=\"#aeaa9d\" stroke-width=\"3\" stroke-linecap=\"round\"/></svg>","green":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 68 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"ひと休みしよう\"><path d=\"M13 27h33v17q-16 17-33 0Zm33 2h7q13 8 0 16h-7\" fill=\"#fae7bb\" stroke=\"#b49050\" stroke-width=\"3\"/><path d=\"M21 20q-7-5 0-11m12 11q-7-5 0-11M8 55h48\" fill=\"none\" stroke=\"#aeaa9d\" stroke-width=\"3\" stroke-linecap=\"round\"/></svg>","purple":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 68 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"ひと休みしよう\"><path d=\"M13 27h33v17q-16 17-33 0Zm33 2h7q13 8 0 16h-7\" fill=\"#fae7bb\" stroke=\"#b49050\" stroke-width=\"3\"/><path d=\"M21 20q-7-5 0-11m12 11q-7-5 0-11M8 55h48\" fill=\"none\" stroke=\"#aeaa9d\" stroke-width=\"3\" stroke-linecap=\"round\"/></svg>","orange":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 68 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"ひと休みしよう\"><path d=\"M13 27h33v17q-16 17-33 0Zm33 2h7q13 8 0 16h-7\" fill=\"#fae7bb\" stroke=\"#b49050\" stroke-width=\"3\"/><path d=\"M21 20q-7-5 0-11m12 11q-7-5 0-11M8 55h48\" fill=\"none\" stroke=\"#aeaa9d\" stroke-width=\"3\" stroke-linecap=\"round\"/></svg>","teal":"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 68 64\" class=\"cm-stamp-icon\" role=\"img\" aria-label=\"ひと休みしよう\"><path d=\"M13 27h33v17q-16 17-33 0Zm33 2h7q13 8 0 16h-7\" fill=\"#fae7bb\" stroke=\"#b49050\" stroke-width=\"3\"/><path d=\"M21 20q-7-5 0-11m12 11q-7-5 0-11M8 55h48\" fill=\"none\" stroke=\"#aeaa9d\" stroke-width=\"3\" stroke-linecap=\"round\"/></svg>"}};
function cmStampArt(key,color){return CM_STAMP_ART[key]?.[color]||CM_STAMP_ART.flower.green}
</script><script>'use strict';
const API='https://keewulninyoeylgflshb.supabase.co/functions/v1/chokomana-watch';
const $=s=>document.querySelector(s), STORE='chokomana_watch_session_v1';
let token=localStorage.getItem(STORE)||'',state=null,page='home',pollBusy=false,dashboardAt=0,homeExtrasAt=0,targets=[],targetState={},offset=0,messageSignature='',toastTimer;
$('#date').textContent=new Intl.DateTimeFormat('ja-JP',{dateStyle:'full',timeZone:'Asia/Tokyo'}).format(new Date());
for(let i=1;i<=100;i++){const o=document.createElement('option');o.value=i;o.textContent=i+'歳';$('#age').append(o)}
// 掛け目は1.0〜30.0を小数点1桁で選べる。値は「10」「7.5」の形（DBの数値と一致させる）。
const cmFmt1=v=>String(Math.round(Number(v)*10)/10);
for(let i=10;i<=300;i++){const o=document.createElement('option');o.value=cmFmt1(i/10);o.textContent='×'+cmFmt1(i/10)+'分';$('#minutesPerYear').append(o)}
$('#minutesPerYear').value=10;
// 「きょうやることに応援」の欄でも、年齢と掛け目を設定できる（設定タブの欄と同じ値を表示・保存する）。
for(const [src,dst] of [['#age','#planAge'],['#minutesPerYear','#planFactor']])$(dst).replaceChildren(...[...$(src).options].map(o=>o.cloneNode(true)));
function syncPlanTime(){if(!$('#planTimeForm').contains(document.activeElement)){$('#planAge').value=$('#age').value;$('#planFactor').value=$('#minutesPerYear').value}const a=Number($('#planAge').value),m=Number($('#planFactor').value);$('#planTimeNote').textContent='1日の目安：'+a+'歳 × '+cmFmt1(m)+'分 = '+cmFmt1(a*m)+'分'}
function renderPlanMinutes(){const a=Number($('#age').value),m=Number($('#minutesPerYear').value);$('#planMinutes').textContent='1日の目安：'+a+'歳 × '+cmFmt1(m)+'分 = '+cmFmt1(a*m)+'分';syncPlanTime()}
for(const id of ['#planAge','#planFactor'])$(id).addEventListener('change',syncPlanTime);
let timeSettingsRequest=null,timeSettingsFor='';
function loadTimeSettings(force=false){if(timeSettingsRequest||!token||(!force&&timeSettingsFor===token))return timeSettingsRequest;const who=token;
 timeSettingsRequest=api('time_settings',{},SETTINGS_API).then(r=>{if(token!==who||$('#ageForm').contains(document.activeElement)||$('#planTimeForm').contains(document.activeElement))return;if(r.age)$('#age').value=r.age;$('#minutesPerYear').value=cmFmt1(r.minutes_per_year||10);timeSettingsFor=who;renderPlanMinutes();applyGolden(r.golden);applyRest(r.rest)}).catch(()=>{if(token===who)$('#planMinutes').textContent='学習時間の設定を読み込めませんでした。'}).finally(()=>{timeSettingsRequest=null});return timeSettingsRequest}
$('#age').addEventListener('change',renderPlanMinutes);$('#minutesPerYear').addEventListener('change',renderPlanMinutes);
function toast(text){$('#toast').textContent=text;$('#toast').hidden=false;clearTimeout(toastTimer);toastTimer=setTimeout(()=>$('#toast').hidden=true,4500)}
function error(e){const m=e.message||String(e);$('#alert').textContent=m;$('#alert').hidden=false;const dl=document.querySelector('dialog[open]');if(dl){let a=dl.querySelector('.dialog-alert');if(!a){a=document.createElement('p');a.className='dialog-alert';a.setAttribute('role','alert');dl.prepend(a)}a.textContent=m;a.hidden=false}}
function clearError(){$('#alert').hidden=true;for(const a of document.querySelectorAll('.dialog-alert'))a.hidden=true}
const SETTINGS_API=API.replace('/chokomana-watch','/chokomana-watch-settings');
async function api(action,data={},endpoint=API){const requestToken=token;const r=await fetch(endpoint,{method:'POST',headers:{'Content-Type':'application/json','X-CM-Session':token},body:JSON.stringify({action,...data}),cmAction:action,signal:AbortSignal.timeout(30000)});const result=await r.json();if(!r.ok){if(r.status===401&&action!=='login'&&token===requestToken){token='';localStorage.removeItem(STORE);showLogin()}throw new Error(result.error||('通信に失敗しました（HTTP '+r.status+'）'))}return result}
async function perform(button,fn){if(button.disabled)return;clearError();button.disabled=true;try{await fn()}catch(e){error(e)}finally{button.disabled=false}}
function showLogin(){if(doutokuLog){doutokuLog.loaded=false;++doutokuLog.serial;$('#doutokuList').replaceChildren();$('#doutokuStatus').textContent=''}if(betStats){betStats.loaded=false;++betStats.serial;for(const id of ['#betStatsTable','#betStatsLog'])$(id).replaceChildren();$('#betStatsNote').textContent=''}if(loginLog){loginLog.loaded=false;++loginLog.serial;for(const id of ['#loginLogSummary','#loginLogChart','#loginLogRecent'])$(id).replaceChildren();$('#loginLogStatus').textContent=''}dashboardAt=0;homeExtrasAt=0;planLoaded=false;reportedShows=null;$('#planBalanceForm').hidden=true;$('#planBalanceFields').replaceChildren();$('#showRequests').replaceChildren();supporters=[];encouragements=[];stampDefinitions=[];resetAnalysis();planSettingsRequest=null;pendingGraduation=null;targets=[];targetState={};++targetRequestSerial;$('#targets').replaceChildren();todayPlan=null;activeLesson=null;renderActiveLesson();actorId='';if($('#stampDialog').open)$('#stampDialog').close();difficultOffset=0;difficultResolved.clear();$('#difficultSection').classList.remove('has-difficulties');$('#supporterList').replaceChildren();$('#activeSupporter').replaceChildren();++difficultSerial;$('#difficultList').replaceChildren();state=null;$('#loginPage').hidden=false;$('#app').hidden=true;$('#nav').hidden=true;$('#logout').hidden=true;$('#pageTitle').textContent='お子さまの学びと、つながる。'}
function showApp(){$('#loginPage').hidden=true;$('#app').hidden=false;$('#nav').hidden=false;$('#logout').hidden=false;switchPage(page)}
function switchPage(next) {
  if (!['home','stats','talk','settings','post','reports','guide'].includes(next)) next = 'home';
  const changed = page !== next;
  if (changed) {
    $('#managerScroll').scrollTop = 0;
    if (page === 'settings' && next !== 'stats') analysis.returnFromPin = false;
    if (page === 'settings') limitPinReturn = false;
  }
  page = next;
  for (const name of ['home','stats','talk','settings','post','reports','guide']) $('#' + name + 'Page').hidden = name !== next;
  document.querySelectorAll('[data-page]').forEach(button => button.classList.toggle('active', button.dataset.page === next));
  $('#pageTitle').textContent = ({home:'きょうの学習',stats:'分析・管理',talk:'スタンプ',settings:'保護者の設定',post:'投稿',reports:'レポート',guide:'学習の仕組み'})[next];
  if (!state) return;
  if (next === 'post') void renderPost();
  if (next === 'reports') void openReports();
  if (next === 'stats') {
    void loadStatistics();
    if ($('#analysisBalance').open) { void loadPlanSettings(); void loadDailyLimit(); }
    if (loginLog && !loginLog.loaded) loadLoginLog().catch(error);
    if (betStats && !betStats.loaded) loadBetStats().catch(error);
    if (doutokuLog && !doutokuLog.loaded) loadDoutoku().catch(error);
  }
  if (next === 'settings') {
    renderPin();
    renderMyName();
    if (!analysis.returnFromPin && !targets.length) loadTargets().catch(error);
  }
  if (next === 'talk') {
    renderMessages();

    if (!supporters.length) loadEncouragement().catch(error);
  }
  if (next === 'home' && changed) renderHome();
  if (changed && ((next === 'home' && !homeExtrasAt) ||
      ((next === 'home' || next === 'talk' || next === 'post') && Date.now() - dashboardAt >= 15000))) {
    refresh(false).catch(error);
  }
}
document.querySelectorAll('[data-page]').forEach(b=>b.onclick=()=>{clearError();switchPage(b.dataset.page)});
$('.brand').onclick = event => {
  event.preventDefault();
  if (state) switchPage('home');
};
const dayFormat = new Intl.DateTimeFormat('en-CA', { timeZone:'Asia/Tokyo', year:'numeric', month:'2-digit', day:'2-digit' });
const timeFormat = new Intl.DateTimeFormat('ja-JP', { timeZone:'Asia/Tokyo', hour:'2-digit', minute:'2-digit' });
const stampDateFormat = new Intl.DateTimeFormat('ja-JP', { timeZone:'Asia/Tokyo', month:'numeric', day:'numeric', hour:'2-digit', minute:'2-digit' });
const day = value => dayFormat.format(new Date(value));
const time = value => timeFormat.format(new Date(value));
const stampDate = value => stampDateFormat.format(new Date(value));
function textNode(tag,text,cls){const n=document.createElement(tag);n.textContent=text;if(cls)n.className=cls;return n}
// 上の「親への質問」は、下のリストと同じ未解決の件数を出す（2026-12-28。前は、きょう届いた数＝解決済みも含む数だったので、リストの件数と合わなかった）。
var difficultOpen=null;
function renderDifficultCount(){
 const open=difficultOpen&&difficultOpen.owner===token?difficultOpen.total:null;
 $('#difficultyPresses').replaceChildren(document.createTextNode(open??'—'),textNode('small','件'));
 const empty=$('#difficultList .empty'),n=state?.difficult_today||0;
 if(empty&&open===0)empty.textContent=n>0?'きょう届いた「親への質問」'+n+'件は、解決済みです。':'いま、未解決の「親への質問」はありません。';
}
let difficultOffset=0,difficultSerial=0,difficultBusy=false;
// 「この問題を開く」：各教科のアプリを確認モード（記録しない）で開き、その1問を解く。
// URLが分かっているアプリは直接、それ以外はちょこまな本体（アプリのURLを持っている）を経由する。
const DIFFICULT_PREVIEW_HUB='https://chokomana-hkgx4uyxxezjtr2sj35jwj.streamlit.app/';
const DIFFICULT_PREVIEW_DIRECT={english:'https://chokomanaeigojunior-wuyqysc66uknyiyvpdvaw2.streamlit.app/',soroban:'https://soroban-98xejlffwjgd2gpanwmcxy.streamlit.app/',geography:'https://chokomanasocialgeography-zcrrjkj2kznmos8j28zae5.streamlit.app/'};
function difficultPreviewUrl(row){const app=String(row.source_app||''),id=String(row.id||'').toLowerCase();
 if(!['kotoba','soroban','geometry','english','geography'].includes(app)||!/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/.test(id))return '';
 return DIFFICULT_PREVIEW_DIRECT[app]?DIFFICULT_PREVIEW_DIRECT[app]+'?cm_preview='+id:DIFFICULT_PREVIEW_HUB+'?cm_open='+app+'&cm_preview='+id}
const difficultResolved=new Set();
async function loadDifficult(){
 const serial=++difficultSerial,who=token;if(!who)return;
 const r=await api('difficult_list',{offset:difficultOffset});if(token!==who||serial!==difficultSerial)return;
 if(r.total&&difficultOffset>=r.total){difficultOffset=Math.max(0,Math.floor((r.total-1)/20)*20);return loadDifficult()}
 const host=$('#difficultList');host.replaceChildren();$('#difficultCount').textContent=r.total+'件';$('#difficultSection').classList.toggle('has-difficulties',r.total>0);$('#difficultCount').setAttribute('aria-label','未解決 '+r.total+'件');
 if(!r.rows.length)host.append(textNode('p','いま、未解決の「親への質問」はありません。','empty'));
 difficultOpen={owner:who,total:r.total};renderDifficultCount();
 const names={kotoba:'国語・ことば',geometry:'算数',soroban:'そろばん',english:'英語',moji:'ひらがな・カタカナ',reading:'読書',hub:'ちょこまな',geography:'社会・地理'};
 for(const row of r.rows){if(difficultResolved.has(row.id))continue;
  const card=textNode('article','','difficult-item'),body=textNode('div','','difficult-body');const know=(row.snapshot||{}).cm_kind==='know',kindTag=textNode('b',know?'これを知りたい':'これ難しい','difficult-kind'+(know?' know':''));const head=textNode('small','');head.append(kindTag,document.createTextNode(' '+names[row.source_app]+' · '+stampDate(row.reported_at)));body.append(head,textNode('h3',row.category_label),textNode('p',row.question_label));
  const snapshot=row.snapshot||{},q=snapshot.question||{},details=document.createElement('details'),summary=textNode('summary','問題・解説を確認');details.append(summary);
  const add=(title,value)=>{if(value==null||value==='')return;const p=textNode('p',title+'：'+plain(typeof value==='string'?value:JSON.stringify(value)));details.append(p)};
  add('問題ID',row.question_id);add('本文',q.passage);add('選択肢',q.options);add('答え',q.answer??q.correct_answer??q.correct_option_id);add('解説',q.explanation??q.reason??q.solution);add('ヒント',q.hint);add('ことば',snapshot.word);
  const raw=document.createElement('details');raw.append(textNode('summary','保存した問題情報'),textNode('pre',JSON.stringify(snapshot,null,2)));details.append(raw);body.append(details);
   const resolve = textNode('button', '解決', 'secondary');
  resolve.type = 'button';
  resolve.onclick = () => perform(resolve, async () => {
    const owner = token;
    difficultBusy = true;
    resolve.textContent = '更新中…';
    try {
      await api('difficult_resolve', { id: row.id });
      if (token !== owner) return;
      difficultResolved.add(row.id);
      ++difficultSerial;
      card.remove();
      toast('解決にしました。未解決の一覧から除きました。');
      await loadDifficult().catch(() => {
        if (token === owner) $('#difficultStatus').textContent = '最新の件数を取得できませんでした。';
      });
    } finally {
      difficultBusy = false;
      resolve.textContent = '解決';
    }
  });
  const actions=textNode('div','','difficult-actions'),openUrl=difficultPreviewUrl(row);
  if(openUrl){const open=textNode('a','この問題を開く','primary difficult-open');open.href=openUrl;open.target='_blank';open.rel='noopener';open.title='記録されない確認モードで、この1問を解けます';actions.append(open)}
  actions.append(resolve);
  card.append(body, actions);
  host.append(card);
 }
 $('#difficultPrev').disabled=difficultOffset===0;$('#difficultNext').disabled=difficultOffset+r.rows.length>=r.total;$('#difficultPage').textContent=r.total?((difficultOffset+1)+'〜'+Math.min(difficultOffset+r.rows.length,r.total)+' / '+r.total+'件'):'';
 $('#difficultStatus').textContent='解説したら「解決」を押してください。';
}
async function refreshDifficult(){if(!token||difficultBusy)return;try{await loadDifficult()}catch(e){$('#difficultStatus').textContent='一覧を取得できませんでした。更新して再試行してください。'}}
$('#openDifficult').onclick = () => {
  const title = $('#difficultTitle');
  title.focus({ preventScroll: true });
  title.scrollIntoView({ block: 'start' });
};
$('#difficultRefresh').onclick=()=>refreshDifficult();
// 親と学習しようリスト：週次レポート（国語・そろばん・図形）で分かった、子どもの頭の中の流れで
// 知識が足りない段階の問題を、1問ずつ・教え方つきで並べる。レポートの定期実行が public.cm_parent_study に取り込む。
// 「この問題を開く」は、親への質問のリストと同じ確認モード（記録しない）でその1問を開く。
const STUDY_API=API.replace('/chokomana-watch','/chokomana-watch-study');
let parentStudyShowDone=false,parentStudyData={open:[],done:[],later:[],dismissed:[],solved:[],stats:null},parentStudySerial=0,parentStudyBusy=false;
async function loadParentStudy(){
 const serial=++parentStudySerial,who=token;if(!who)return;
 const r=await api('parent_study_list',{},STUDY_API);if(token!==who||serial!==parentStudySerial)return;
 parentStudyData={open:Array.isArray(r.open)?r.open:[],done:Array.isArray(r.done)?r.done:[],later:Array.isArray(r.later)?r.later:[],dismissed:Array.isArray(r.dismissed)?r.dismissed:[],solved:Array.isArray(r.solved)?r.solved:[],stats:r.stats&&typeof r.stats==='object'?r.stats:null,day:r.day&&typeof r.day==='object'?r.day:null};renderParentStudy();
}
async function refreshParentStudy(){if(!token||parentStudyBusy)return;try{await loadParentStudy()}catch(e){$('#parentStudyStatus').classList.remove('ps-intro');$('#parentStudyStatus').textContent='一覧を取得できませんでした。更新して再試行してください。'}}
function renderParentStudy(){
 const host=$('#parentStudyList');if(!host)return;host.replaceChildren();
 const names={kotoba:'国語・ことば',geometry:'算数',soroban:'そろばん',english:'英語'};
 const open=parentStudyData.open,done=parentStudyData.done,later=parentStudyData.later||[],dismissed=parentStudyData.dismissed||[],solved=parentStudyData.solved||[];
 $('#parentStudyCount').textContent=open.length+'件';$('#parentStudyLeft').replaceChildren(document.createTextNode(open.length),textNode('small','件'));$('#parentStudyCount').setAttribute('aria-label','未完了 '+open.length+'件');
 const items=parentStudyShowDone?[...open,...later,...done,...dismissed,...solved]:open;
 if(!items.length)host.append(textNode('p',open.length||later.length||!done.length?'いま、一緒に学習する問題はありません。':'いまの問題は全部やりました。','empty'));
 for(const it of items){
  // isDismissed：「今は不要」で一覧から外した問題（「終わったもの…も表示」のときだけ出る）。
  // isSolved：そのあと子どもが自分で正解したので、保存先が自動で外した問題（ボタンは出さない）。
  const isDone=!!it.done_at,isDismissed=!isDone&&!!it.dismissed_at,isSolved=!isDone&&!isDismissed&&!!it.solved_at,card=textNode('article','','ps-item'+(isDone||isDismissed||isSolved||it.later_until?' done':'')),body=textNode('div','','ps-body');
  const when=it.report_date?it.report_date.slice(5).replace('-','/').replace(/^0/,'').replace('/0','/'):'';
  const q=document.createElement('p');q.className='ps-q';
  q.append(document.createTextNode((it.question_label||'')+'　選んだ答え：'),textNode('b',it.wrong_answer||'－'),
   document.createTextNode(' → 正しくは '),textNode('em',it.right_answer||'－'));
  // まだ何も押していない問題には、一覧に出てから何日たったかを出す（0日は出さない）。
  // 同じ解き方の問題は、いちばん新しい誤答だけを出す。ほかに何問あったかを「にた問題」として添える。
  const waiting=(isSolved?' · 自分で解けた':!isDone&&!isDismissed&&!it.later_until&&it.waiting_days>0?' · '+it.waiting_days+'日そのまま':isDismissed?' · 今は不要':'')+(it.similar>0?' · にた問題がほかに'+it.similar+'問':'');
  // まとめた問題の見出し（国語なら、同じ段階で止まっているほかの言葉）を「ほかの例」として出す。
  const others=Array.isArray(it.similar_labels)&&it.similar_labels.length?'ほかの例：'+it.similar_labels.join('　'):'';
  // 単元名は「単元」の札つきの見出しにする（趣旨の説明文と見分けられるように）。レポートの日付などは、その下の行に分ける。
  const unit=textNode('div','','ps-unit'),meta=((when?' · '+when+(it.report_key==='same_day'?'のまちがい':'のレポート'):'')+waiting).replace(/^ · /,'');
  unit.append(textNode('span','単元'),textNode('b',it.category_label||names[it.source_app]||it.source_app));
  body.append(unit);if(meta)body.append(textNode('small',meta));
  body.append(textNode('span',it.gap||'','ps-gap'),q);
  if(others)body.append(textNode('p',others,'ps-others'));
  // 伝え方：この種類のつまずきについて、ネットの教え方（日本語以外もふくむ）を集めて精査し、「親が子どもにどう伝えるか」だけにまとめたもの。
  // 定期実行（教え方の自動収集）が cm_parent_study.coach_tip に書き込む。まだ無い問題には出ない。
  if(it.coach_tip){const tip=textNode('p','','ps-tip');tip.append(textNode('b','子どもへの伝え方'),document.createTextNode(it.coach_tip));body.append(tip)}
  if(it.how_to_teach)body.append(textNode('p','教え方：'+it.how_to_teach,'ps-how'));
  const actions=textNode('div','','ps-actions'),openUrl=difficultPreviewUrl(it);
  if(openUrl){const a=textNode('a','この問題を開く','primary');a.href=openUrl;a.target='_blank';a.rel='noopener';a.title='記録されない確認モードで、この1問を解けます';actions.append(a)}
  const b=textNode('button',isDone?'戻す':'一緒にやった',isDone?'text':'secondary');b.type='button';
  b.onclick=()=>perform(b,async()=>{
   const owner=token;parentStudyBusy=true;
   try{await api('parent_study_done',{id:it.id,done:!isDone},STUDY_API);if(token!==owner)return;
    if(!isDone)toast('「一緒にやった」にしました。また間違えたら、リストに戻ります。');
    ++parentStudySerial;await loadParentStudy().catch(()=>{if(token===owner)$('#parentStudyStatus').textContent='最新の一覧を取得できませんでした。'})}
   finally{parentStudyBusy=false}
  });
  // 「一緒にやった」は「この問題を開く」から離し、カードのいちばん下（教え方の下）の右に置く（誤タップ防止）。
  // 2つのボタンはカードの下にまとめ、「この問題を開く」は左、「一緒にやった」は右に離して置く。
  // カードの上側にはボタンを置かないので、次のカードの「この問題を開く」とも近くならない。
  // 並び（2026-12-29）：「この問題を開く」｜「ほか」（時期尚早・今は不要）｜「一緒にやった」。1行に収める。
  const foot=textNode('div','','ps-foot');foot.append(...actions.childNodes);
  if(isSolved);
  else if(isDismissed)foot.append(parentStudyDismissButton(it,true));
  else{if(!isDone&&it.later_until&&it.category_label)foot.append(parentStudyLaterButton(it));
   else if(!isDone){const more=document.createElement('details');more.className='ps-more';more.append(textNode('summary','ほか'));
    const inner=textNode('div','','ps-more-inner');if(it.category_label)inner.append(parentStudyLaterButton(it));inner.append(parentStudyDismissButton(it,false));more.append(inner);foot.append(more)}
   if(!it.later_until){b.classList.add('ps-together');foot.append(b)}}
  card.append(body,foot);host.append(card);
 }
 const hiddenCount=done.length+later.length+dismissed.length+solved.length,hiddenName='終わったもの'+(later.length?'・時期尚早':'')+(dismissed.length?'・不要':'')+(solved.length?'・自分で解けた':'');
 $('#parentStudyShowDone').textContent=parentStudyShowDone?hiddenName+'を隠す':hiddenName+'も表示（'+hiddenCount+'件）';
 const reports=[...new Set(open.filter(x=>x.report_key!=='same_day').map(x=>(names[x.source_app]||x.source_app)+' '+(x.report_date||'').slice(5).replace('-','/')))];
 $('#parentStudySource').textContent=reports.length?'もとにしたレポート：'+reports.join('・'):'';
 $('#parentStudyStatus').classList.add('ps-intro');$('#parentStudyStatus').textContent='';
 $('#parentStudySummary').textContent='一緒に学ぶ問題（'+open.length+'件）';
 renderParentStudyStats();renderParentStudyDay();
}
// きょうの「親と学習」：本体の「きょう やること」に出る1項目（15分）。ここで達成済みにする（「一緒にやった」を押したときも達成済みになる）。
function renderParentStudyDay(){
 const day=parentStudyData.day,status=$('#parentStudyStatus');if(!status)return;
 let box=$('#parentStudyDay');if(!box){box=textNode('div','','ps-day');box.id='parentStudyDay';status.before(box)}
 box.replaceChildren();
 if(!day||(!day.planned&&!day.open)){box.hidden=true;return}
 box.hidden=false;
 box.append(textNode('span',day.done?'きょうの「親と学習」（'+(day.minutes||15)+'分）は達成済みです':'きょうの「親と学習」（'+(day.minutes||15)+'分）'+(day.planned?'':'：予定なし'),'ps-day-label'+(day.done?' done':'')));
 const b=textNode('button',day.done?'取り消す':'達成済みにする',day.done?'text':'primary');b.type='button';
 b.setAttribute('aria-label',day.done?'きょうの親と学習の達成を取り消す':'きょうの親と学習を達成済みにする');
 b.onclick=()=>perform(b,async()=>{
  const owner=token;parentStudyBusy=true;
  try{const r=await api('parent_study_day',{done:!day.done},STUDY_API);if(token!==owner)return;
   parentStudyData.day=r.day||{...day,done:!day.done};renderParentStudyDay();
   toast(day.done?'きょうの「親と学習」の達成を取り消しました。':'きょうの「親と学習」を達成済みにしました。本体の「きょう やること」に反映されます。')}
  finally{parentStudyBusy=false}
 });
 box.append(b);
}
// 保護者の対応の記録：これまで一覧に出た問題を、どう扱ったか（割合）と、まだ押していない問題の放置日数。
// 数字は保存先（cm_parent_study と cm_parent_study_actions）から計算したものを、そのまま出す。
function renderParentStudyStats(){
 const st=parentStudyData.stats,status=$('#parentStudyStatus');if(!status)return;
 let box=$('#parentStudyStats');if(!box){box=textNode('p','','ps-stats');box.id='parentStudyStats';$('#parentStudyAbout').append(box)}
 if(!st||!(st.total||st.solved)){box.hidden=true;return}
 const pct=n=>st.total?Math.round(n/st.total*100)+'%':'－';box.hidden=false;
 box.textContent='これまでの'+st.total+'件：一緒にやった '+pct(st.done)+'（'+st.done+'件）・時期尚早 '+pct(st.later)+'（'+st.later+'件）・今は不要 '+pct(st.dismissed)+'（'+st.dismissed+'件）・まだ '+pct(st.untouched)+'（'+st.untouched+'件）。'
  +(st.untouched?'まだの問題は、平均'+st.untouched_days_avg+'日・いちばん長いもので'+st.untouched_days_max+'日そのままです。':'')
  +(st.done&&st.done_days_avg!=null?'「一緒にやった」までは平均'+st.done_days_avg+'日。':'')
  +(st.solved?'このほかに、自分で解けて外れた問題が'+st.solved+'件あります。':'');
}
// 今は不要：この1問を一覧から外す。あとでまた間違えたら、次のレポートで一覧に戻る。外したものは「…も表示」から戻せる。
function parentStudyDismissButton(it,dismissed){
 const b=textNode('button',dismissed?'戻す':'今は不要',dismissed?'text':'secondary');b.type='button';
 b.title=dismissed?'一覧に戻します':'この問題を一覧から外します';
 b.setAttribute('aria-label',(it.question_label||'この問題')+(dismissed?'を一覧に戻す':'を今は不要にして一覧から外す'));
 b.onclick=()=>perform(b,async()=>{
  const owner=token;parentStudyBusy=true;
  try{await api('parent_study_dismiss',{id:it.id,dismissed:!dismissed},STUDY_API);if(token!==owner)return;
   toast(dismissed?'一覧に戻しました。':'「今は不要」にして、一覧から外しました。また間違えたら、一覧に戻ります。');
   ++parentStudySerial;await loadParentStudy().catch(()=>{if(token===owner)$('#parentStudyStatus').textContent='最新の一覧を取得できませんでした。'})}
  finally{parentStudyBusy=false}
 });
 return b;
}
// 時期尚早：同じ内容（三角形の面積 など）の問題をまとめて2週間この一覧に出さない。期限は保存先が決め、その日になると自動で戻る。
function parentStudyLaterButton(it){
 const last=laterLastDay(it),b=textNode('button',last?'時期尚早（'+last+'まで）':'時期尚早',last?'primary':'secondary');b.type='button';
 b.title=last?'押すと解除します':'2週間、この一覧に出しません';
 b.setAttribute('aria-label',it.category_label+(last?'の時期尚早を解除':'を時期尚早にする（2週間、この一覧に出さない）'));
 b.onclick=()=>perform(b,async()=>{
  const owner=token;parentStudyBusy=true;
  try{const r=await api('parent_study_later',{id:it.id,enabled:!last},STUDY_API);if(token!==owner)return;
   toast(last?it.category_label+'の時期尚早を解除しました。':it.category_label+'を時期尚早にしました。同じ内容の問題は'+laterLastDay({later_until:r.until})+'まで、この一覧に出しません。');
   ++parentStudySerial;await loadParentStudy().catch(()=>{if(token===owner)$('#parentStudyStatus').textContent='最新の一覧を取得できませんでした。'})}
  finally{parentStudyBusy=false}
 });
 return b;
}
$('#openParentStudy').onclick=()=>{$('#parentStudyBox').open=true;const t=$('#parentStudyTitle');t.setAttribute('tabindex','-1');t.focus({preventScroll:true});t.scrollIntoView({block:'start'})};
$('#parentStudyShowDone').onclick=()=>{parentStudyShowDone=!parentStudyShowDone;renderParentStudy()};
$('#parentStudyRefresh').onclick=()=>refreshParentStudy();

$('#difficultPrev').onclick=()=>{difficultOffset=Math.max(0,difficultOffset-20);refreshDifficult()};
$('#difficultNext').onclick=()=>{difficultOffset+=20;refreshDifficult()};

const SUBJECTS={geography:'社会・地理',kotoba:'国語・ことば',soroban:'そろばん',geometry:'算数',english:'英語',moji:'ひらがな・カタカナ',reading:'読書'};
const SUPPORT_COLORS={blue:'#3c6fab',rose:'#b65079',green:'#43814d',purple:'#8255ad',orange:'#bc6f20',teal:'#25898c'};
let supporters=[],encouragements=[],stampDefinitions=[],actorId='',stampTarget=null,selectedStamp=null,stampRequest=null,todayPlan=null;
const plain=x=>String(x??'').replace(/\[\[([^|\]]+)\|[^\]]+\]\]/g,'$1');
function badge(stamp){const d=stampDefinitions.find(x=>x.key===stamp.stamp_key)||{key:'flower',label:'スタンプ'},actor=stamp.supporter||{name:'おうちの人',color:'green'},n=textNode('button','','support-badge');n.type='button';n.innerHTML=cmStampArt(d.key,actor.color);n.style.setProperty('--stamp-color',SUPPORT_COLORS[actor.color]||SUPPORT_COLORS.green);n.setAttribute('aria-label',d.label+'、送信者を確認');if(stamp.gift_gold)n.append(document.createTextNode('🥇'));n.onclick=()=>showStampSender([actor.name,stamp.gift_gold?'🥇 金メダル1枚':'',stamp.message_text].filter(Boolean).join('　'));return n}
function stampBadges(type,key,source){const host=textNode('div','','support-badges');for(const r of encouragements.filter(x=>x.target_type===type&&x.target_key===key&&x.source_app===source).slice(0,8))host.append(badge(r));return host}
function stampButton(type,key,source,label){const b=textNode('button','＋ スタンプ','stamp-target-btn');b.type='button';b.onclick=()=>openStamp({type,key,source,label});return b}
async function loadEncouragement(){const who=token;const [p,r]=await Promise.all([api('supporters'),api('encouragements')]);if(who!==token)return;supporters=p.rows;encouragements=r.rows;stampDefinitions=r.definitions||state?.stamp_definitions||[];if(!supporters.length){const q=await api('supporter_save',{name:'おうちの人',color:'green'});if(who!==token)return;supporters=[q.row]}const person=readMyName(),saved=localStorage.getItem('cm_supporter:'+state.username);let mine=supporters.find(x=>x.id===saved)||supporters.find(x=>person.name&&x.name===person.name);if(!mine&&person.name){const created=await api('supporter_save',person);if(who!==token)return;mine=created.row;supporters.push(mine)}actorId=(mine||supporters.find(x=>x.id===actorId)||supporters[0])?.id;if(mine)rememberActor(mine);renderActors();renderGeneralStamps();renderMyName()}
function renderGeneralStamps(){const h=$('#stamps');h.replaceChildren();const actor=supporters.find(x=>x.id===actorId)||readMyName();for(const d of stampDefinitions.filter(x=>!x.legacy)){const b=textNode('button','','stamp');b.type='button';b.innerHTML=cmStampArt(d.key,actor.color);b.setAttribute('aria-label',d.label);b.title=d.label;b.onclick=()=>openStamp({type:'general',key:'general',source:'hub',label:'お子さまへの応援'},d.key);h.append(b)}}
async function openStamp(target,preselect=null){try{clearError();if(!supporters.length)await loadEncouragement();stampTarget=target;$('#stampMessage').value='';$('#stampGold').checked=false;selectedStamp=preselect||stampDefinitions.find(x=>!x.legacy)?.key;stampRequest=crypto.randomUUID();$('#stampDestination').textContent=target.label;renderActors();renderStampChoices();if(!$('#stampDialog').open)$('#stampDialog').showModal()}catch(e){error(e)}}
function renderActors(){const s=$('#activeSupporter');if(!s)return;s.replaceChildren();for(const a of supporters){const o=document.createElement('option');o.value=a.id;o.textContent=a.name;s.append(o)}s.value=actorId;s.style.borderColor=SUPPORT_COLORS[supporters.find(x=>x.id===actorId)?.color]||SUPPORT_COLORS.green}
function renderStampChoices(){const h=$('#stampChoices');h.replaceChildren();const actor=supporters.find(x=>x.id===actorId)||readMyName();for(const d of stampDefinitions.filter(x=>!x.legacy)){const b=textNode('button','','stamp-choice'+(selectedStamp===d.key?' selected':''));b.type='button';b.innerHTML=cmStampArt(d.key,actor.color);b.setAttribute('aria-label',d.label);b.title=d.label;b.setAttribute('aria-pressed',selectedStamp===d.key?'true':'false');b.onclick=()=>{selectedStamp=d.key;stampRequest=crypto.randomUUID();renderStampChoices()};h.append(b)}}
$('#activeSupporter').onchange=e=>{actorId=e.target.value;const a=supporters.find(x=>x.id===actorId);if(a)rememberActor(a);renderActors();renderStampChoices();renderGeneralStamps()};$('#stampClose').onclick=()=>$('#stampDialog').close();

$('#sendTargetStamp').onclick=()=>perform($('#sendTargetStamp'),async()=>{if(!stampTarget||!actorId||!selectedStamp)throw Error('送信者とスタンプを選んでください。');await api('encourage',{request_id:stampRequest,supporter_id:actorId,target_type:stampTarget.type,target_key:stampTarget.key,source_app:stampTarget.source,stamp_key:selectedStamp,show_id:stampTarget.showId,message_text:$('#stampMessage').value.trim(),gift_gold:$('#stampGold').checked});$('#stampDialog').close();toast('スタンプを届けました。');loadShowRequests();await loadEncouragement();renderHome();renderTodayPlan();if(analysis.units)renderStatistics()});
// 2026-12-29：きょうの復習（復習-国語・算数・そろばん）も読む。本体がその日に決めた中身で、読めないときは復習の行だけ出さない。
let todayReviews=[];
// 学習時間・課題の達成は、本体の計算を待たずに、届いた学習記録から計算した値を使う。読めないときは本体が保存した値を出す。
let activeLesson=null;
const TODAY_API=API.replace('/chokomana-watch','/chokomana-watch-today');
function renderActiveLesson(){
  const line=$('#activeLesson');
  line.hidden=!activeLesson;
  line.textContent=activeLesson?'いま学習中：'+(SUBJECTS[activeLesson.source_app]||'学習')+'・'+plain(activeLesson.label)+'（'+time(activeLesson.started_at)+'から）':'';
}
async function loadTodayPlan(){const who=token;const [r,v]=await Promise.all([api('today_progress',{},TODAY_API).catch(()=>api('today_plan')),api('parent_review_today',{},API.replace('/chokomana-watch','/chokomana-watch-review')).catch(()=>null)]);if(token!==who)return;todayPlan=r.plan;activeLesson=r.active||null;todayReviews=v?.rows||[];renderActiveLesson();renderTodayPlan()}
function renderTodayPlan(){const h=$('#todayPlan');h.replaceChildren();
  const payload=todayPlan?.payload;
  const minutes=ms=>Math.max(0,Math.round(ms/60000));
  $('#planSummary').textContent=payload&&Number.isFinite(payload.remaining_ms)?
    '学習済み '+minutes(payload.spent_ms)+'分 · 残りの目安 '+minutes(payload.remaining_ms)+'分':'';
  const excluded=new Set(payload?.selection_context?.excluded_sources||[]);
  const items = (payload?.items || []).filter(item => item.required || !excluded.has(item.source_app));
  const review = payload?.soroban_review;
  const context = payload?.selection_context;
  // 親と学習の復習：本体と同じく、いちばん先に並べる（出さない設定のアプリ・配分0の教科は出さない）。
  const medalMap = medalsByAttempt(state?.medals || []);
  for (const r of todayReviews) {
    if (excluded.has(r.source_app) || context?.balance?.[REVIEW_SUBJECT[r.source_app]] === 0) continue;
    h.append(parentReviewRow(r, medalMap));
  }
  if (review && !excluded.has('soroban') && context?.ready?.includes('soroban') && context?.balance?.math > 0)
    h.append(sorobanReviewRow(review,todayPlan.study_date));
  if (!items.length) {
    if (!h.childElementCount) h.append(textNode('p','本体で「きょうやること」を表示すると、ここから課題ごとに応援できます。','empty'));
    return;
  }
  const today = day(new Date());
  const medals = medalsByAttempt(state?.medals || []);
  const completed = (state?.events || []).filter(e => isLearningDone(e) && day(e.created_at) === today);
  const rewards = planRewards(items, completed, medals, state?.results || []);
  for (const item of items) {
    const reps = Number(item.repetitions), count = Number(item.completed_count);
    const counted = Number.isFinite(reps) && reps > 0 && Number.isFinite(count);
    // 複数回やる課題は、すべての回が終わったときだけ完了（ハイライト）にする
    const done = counted ? count >= reps : !!item.done;
    const progress = counted && reps > 1 ? (done ? '（'+reps+'回）' : Math.min(count,reps)+'/'+reps+'回 · ') : '';
    const row = textNode('div','','plan-support-row'+(done?' is-completed':''));
    const body = textNode('div','','grow');
    const title = textNode('strong',plain(item.label||item.name||item.menu_id));
    // 何回目か：今日より前にやり終えた回数（times_before。本体が予定を作るときに入れる）から出す。初めての単元は赤い「初回」。
    if (Number.isInteger(item.times_before)) {
      const c = Number.isFinite(count) ? count : 0;
      const nth = item.times_before + (done ? Math.max(c,1) : c+1);
      title.append(textNode('span', nth<=1 ? '初回' : nth+'回目', 'plan-nth'+(nth<=1?' first':'')));
    }
    body.append(title,
      textNode('small',(item.required?'【必須】':'')+(SUBJECTS[item.source_app]||item.source_app)+' · '+(done?'✓ 本日達成済み'+progress:progress+(item.reason||'これから取り組む課題'))));
    const earned = rewards.get(item);
    if (earned.length) {
      const badges = textNode('div','','plan-medals');
      for (const medal of earned) badges.append(timelineMedal(medal));
      body.append(badges);
    }
    body.append(stampBadges('plan',item.plan_item_id,item.source_app));
    row.append(body,stampButton('plan',item.plan_item_id,item.source_app,plain(item.label||item.menu_id)));
    h.append(row);
  }
}
const REVIEW_SUBJECT={kotoba:'japanese',geometry:'math',soroban:'math'};
function parentReviewRow(r, medals) {
  const label = '復習-' + (ANALYSIS_NAMES[r.source_app] || r.source_app) + '（' + r.count + '問）';
  const row = textNode('div','','plan-support-row'+(r.done?' is-completed':''));
  const body = textNode('div','','grow');
  body.append(textNode('strong',label),
    textNode('small','復習 · '+(r.done?'✓ 本日達成済み':'おうちの人と学んだ問題を、自分でもう一度解く')));
  if (r.units?.length) body.append(textNode('small',r.units.join('、')));
  const earned = r.attempt_id && medals.get(JSON.stringify([r.source_app, r.attempt_id])) || (r.medal ? [{...r.medal, source_app:r.source_app}] : []);
  if (earned.length) {
    const badges = textNode('div','','plan-medals');
    for (const medal of earned) badges.append(timelineMedal(medal));
    body.append(badges);
  }
  body.append(stampBadges('plan',r.id,r.source_app));
  row.append(body,stampButton('plan',r.id,r.source_app,label));
  return row;
}
function sorobanReviewRow(review, studyDate) {
  const result = review.result;
  const snap = review.snapshot;
  const row = textNode('div','','plan-support-row'+(result?' is-completed':''));
  const body = textNode('div','','grow');
  const labels = /^soroban:estimate:([0-3]):([0-3])$/.exec(review.menu_id);
  const unit = labels ? ['足し算','引き算','掛け算','割り算'][labels[1]]+'・'+['初級','中級','上級','名人'][labels[2]] : '';
  body.append(textNode('strong','そろばん｜もういちど 1もん'));
  body.append(textNode('small','ざっくり名人 '+unit+' · '+(review.stage==='similar'?'類題':'元の問題')+' · '+review.reason));
  if (Array.isArray(snap?.terms)) {
    const expression = terms => terms.join(' '+snap.op+' ');
    const right = Array.isArray(snap.rightTerms) ? expression(snap.rightTerms) : snap.target;
    const picked = review.original_choice==='left' ? '左' : '右';
    const correct = review.original_choice==='left' ? '右' : '左';
    const question = snap.bigger?'大きい方':'小さい方';
    body.append(textNode('small',review.first_error_on+' の誤答 · '+question+' · '+expression(snap.terms)+' ／ '+right+' · 回答 '+picked+' · 正解 '+correct));
  }
  if (result) {
    const picked = result.choice==='left'?'左':'右';
    const correct = result.expected==='left'?'左':'右';
    body.append(textNode('small',result.left+' ／ '+result.right+' · 回答 '+picked+' · 正解 '+correct));
  }
  let progress = '回答待ち';
  if (result?.correct && review.stage==='similar') {
    progress='定着を確認（元の問題と類題を自力で正解）';
  } else if (result) {
    const next = new Date(studyDate+'T00:00:00Z');
    next.setUTCDate(next.getUTCDate()+(result.correct?7:3));
    progress=(result.correct?'自力で正解 · 類題':'再復習 · 元の問題')+'の目安 '+next.toISOString().slice(0,10);
  }
  body.append(textNode('small',progress));
  row.append(body);
  return row;
}
function medalsByAttempt(medals) {
  const groups = new Map();
  for (const medal of medals) {
    if (!medal.attempt_id) continue;
    const key = JSON.stringify([medal.source_app, medal.attempt_id]);
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(medal);
  }
  return groups;
}
function estimateUnit(medal) {
  if (medal?.source_app !== 'soroban') return null;
  const parts = /^estimate-([0-3])-([0-3])$/.exec(medal.difficulty || '');
  if (!parts) return null;
  const op = ['足し算','引き算','掛け算','割り算'][parts[1]];
  const level = ['初級','中級','上級','名人'][parts[2]];
  return {id:'soroban:estimate:'+parts[1]+':'+parts[2], label:'ざっくり名人・'+op+'・'+level};
}
function planRewards(items, events, medals, results) {
  const rewards = new Map(items.map(item => [item, []]));
  const normalize = label => plain(label).normalize('NFKC').replace(/\s+\d+\s*\/\s*\d+\s*$/, '').replace(/\s+/g,'');
  const seen = new Set();
  for (const event of events) {
    const key = JSON.stringify([event.source_app, event.entity_id]);
    if (seen.has(key) || !medals.has(key)) continue;
    seen.add(key);
    const candidates = items.filter(item => item.source_app === event.source_app);
    const result = results.find(r => r.source_app === event.source_app && r.attempt_id === event.entity_id);
    for (const medal of medals.get(key)) {
      const menu = medal.menu_id || estimateUnit(medal)?.id || result?.menu_id || result?.payload?.menu_id || result?.payload?.original_result?.menu_id;
      let matches = menu ? candidates.filter(item => item.menu_id === menu) : [];
      if (!matches.length) {
        const labels = [medal.category_label, event.body].map(normalize).filter(Boolean);
        matches = candidates.filter(item => [item.label, item.name].some(label => labels.includes(normalize(label))));
      }
      if (matches.length === 1) rewards.get(matches[0]).push(medal);
    }
  }
  return rewards;
}
const ANALYSIS_NAMES = {
  kotoba: '国語', soroban: 'そろばん', geometry: '算数', english: '英語',
  moji: 'ひらがな・カタカナ', reading: '読書', geography: '社会・地理',
};
const graduationSubject = $('#subject');
graduationSubject.replaceChildren(...['soroban', ...Object.keys(ANALYSIS_NAMES).filter(source => source !== 'soroban')].map(source => {
  const option = textNode('option', ANALYSIS_NAMES[source]);
  option.value = source;
  return option;
}));
graduationSubject.value = 'soroban';
const REVIEW_STATUS = {
  unconfigured: 'AI分析を利用するには OPENAI_API_KEY の設定が必要です。',
  unknown_prompts: '今回の記録に対応する問題文を取得できなかったため、内容の傾向を分析できません。',

  insufficient: '誤答が多く、内容を比較できる設問がまだ2題材に満たないため、共通の傾向は保留しています。',
  no_pattern: '今回の記録から、複数の設問に共通する傾向は確認できませんでした。',
  failed: 'AI分析を取得できませんでした。',
};
const ANALYSIS_DATE = new Intl.DateTimeFormat('sv-SE', { timeZone: 'Asia/Tokyo', dateStyle: 'short' });
let analysis = newAnalysisState();

function newAnalysisState() {
  return { units: null, loadedAt: 0, request: null, detail: null, openKey: null, saving: false,
    returnFromPin: false, pinScroll: 0, unitRows: new WeakMap() };
}
function resetAnalysis() {
  analysis = newAnalysisState();
  for (const id of ['analysisReview', 'analysisRecommended', 'statsTable']) $('#' + id).replaceChildren();
  for (const id of ['statsCounts', 'statsStatus']) $('#' + id).textContent = '';
  for (const id of ['statsSubject', 'statsSort', 'statsTrend']) $('#' + id).selectedIndex = 0;
  $('#analysisResults').hidden = true;
  $('#statsEmpty').hidden = true;
  $('#statsRefresh').disabled = false;
}

const analysisKey = unit => JSON.stringify([unit.source_app, unit.menu_id]);
const compare = (a, b) => a < b ? -1 : a > b ? 1 : 0;
function analysisPercent(rate, digits) {
  const percent = rate * 100;
  const scaled = percent * 10 ** digits;
  const lower = Math.floor(scaled);
  if (digits === 0 && percent % 1 === 0.5) {
    return (lower + lower % 2) + '%';
  }
  if (digits === 1 && percent % 0.5 === 0.25) return ((lower + lower % 2) / 10).toFixed(1) + '%';
  return percent.toFixed(digits) + '%';
}
function averageLabel(rate, count, size) {
  return rate == null ? '—' : analysisPercent(rate, 1) + (count < size ? '（' + count + '回）' : '');
}

// そろばん検定は、ひとつ下の級に合格するまで挑戦できない。まだ挑戦できない級は一覧に出さない。
const SOROBAN_EXAM_RANKS = { '10': 1, '9': 2, '8': 3, '7': 4, '6': 5, '5': 6, '4': 7,
  pre3: 8, '3': 9, pre2: 10, '2': 11, pre1: 12, '1': 13 };
const sorobanExamRank = unit => unit.source_app === 'soroban'
  ? SOROBAN_EXAM_RANKS[/^soroban:exam:(.+)$/.exec(unit.menu_id || '')?.[1]] : undefined;
async function hideLockedSorobanExams(units) {
  if (!units.some(unit => sorobanExamRank(unit) > 1)) return units;
  const passed = Number((await api('soroban_exam_rank', {}, SETTINGS_API)).passed_rank) || 0;
  return units.filter(unit => { const rank = sorobanExamRank(unit); return rank === undefined || rank <= passed + 1; });
}

// 図形の中級は、まだ鍵をかけている（図形アプリの CM_LEVEL_HOLD と同じ）。普通のチャレンジ・計算チャレンジとも一覧に出さない。
const GEOMETRY_HELD_MENUS = new Set(['geometry.level.intermediate', 'geometry.calc.intermediate']);
const hideHeldGeometryLevels = units => units.filter(unit => !(unit.source_app === 'geometry' && GEOMETRY_HELD_MENUS.has(unit.menu_id)));

// 2026-12-22：そろばんは、アプリのホームにある5つ（そろばん検定・チャレンジモード・九九名人・ざっくり名人・暗算モード）の単元だけを出す。
// 「珠の動きで学ぶ」（soroban:tutorial:*）・補数名人（soroban:hosu:*）・九九一覧表の読み上げ（soroban:kuku:read:*）は出さない。
const SOROBAN_SHOWN_MENU = /^soroban:(exam:[^:]+|calculation:[^:]+|kuku:\d+|estimate:\d+:\d+|anzan:\d+)$/;
const showSorobanMainMenus = units => units.filter(unit => unit.source_app !== 'soroban' || SOROBAN_SHOWN_MENU.test(unit.menu_id));
// 2026-12-22：社会・地理の旧単元「○○の都道府県を1つ発見（4・6・8・10問）」（geography-prefecture-discovery-2〜6）は、
// 今の地理アプリ（discovery-8：初級・中級・上級）にないので出さない。
const GEOGRAPHY_RETIRED_MENU = /^geography\.discovery\.[a-z]+\.(4|6|8|10)$/;
const hideRetiredGeography = units => units.filter(unit => !(unit.source_app === 'geography' && GEOGRAPHY_RETIRED_MENU.test(unit.menu_id)));

// 社会・地理の都道府県たんけんは、地方ごとに 初級・中級・上級 を別の単元として管理する。
// 名前を「地方・級」にそろえ、一覧では地方の順・級の順に並べる。
const GEOGRAPHY_UNIT_REGIONS = [['north', '北海道・東北'], ['kanto', '関東'], ['chubu', '中部'], ['kinki', '近畿'],
  ['chugoku', '中国'], ['shikoku', '四国'], ['kyushu', '九州・沖縄']];
const GEOGRAPHY_UNIT_LEVELS = { '2': [1, '初級（5問）'], intermediate: [2, '中級（7問）'], advanced: [3, '上級（9問）'] };
// 2027-01-01：地図記号名人（初級→中級→上級→名人）。並びを級の順にする。
const GEOGRAPHY_SYMBOL_LEVELS = { japan: 1, intermediate: 2, advanced: 3, master: 4 };
function labelGeographyUnits(units) {
  return units.map(unit => {
    const symbol = unit.source_app === 'geography' && /^geography\.symbols\.([a-z]+)$/.exec(unit.menu_id || '');
    if (symbol && GEOGRAPHY_SYMBOL_LEVELS[symbol[1]]) return { ...unit, sort_label: '地図記号名人 ' + GEOGRAPHY_SYMBOL_LEVELS[symbol[1]] };
    const match = unit.source_app === 'geography' && /^geography\.discovery\.([a-z]+)\.([a-z0-9]+)$/.exec(unit.menu_id || '');
    const region = match && GEOGRAPHY_UNIT_REGIONS.findIndex(([code]) => code === match[1]);
    const level = match && GEOGRAPHY_UNIT_LEVELS[match[2]];
    if (!match || region < 0 || !level) return unit;
    const name = '都道府県たんけん ' + GEOGRAPHY_UNIT_REGIONS[region][1];
    return { ...unit, label: name + '・' + level[1], sort_label: '都道府県たんけん ' + region + '-' + level[0] };
  });
}
// 2026-12-22：アプリでまだ鍵がかかっている単元（算数の次の学年・まとめテスト・数検・上の級、社会・地理の上の級、英語の4たくなど）は出さない。
// 重点・必須の設定が残っている単元は、設定を外せるように出す。「次の級へ」で開けた単元は、本体が鍵を開ける前でも出す。
const LOCKS_API = API.replace('/chokomana-watch', '/chokomana-watch-locks');
// 2026-12-24：「時期尚早」。まだ早い単元を2週間「きょうやること」に出さない。期限は保存先が決め、その日になると自動で外れる。
// later_until は「この日からまた出る日」。画面には、出さない最後の日（前の日）を書く。
const LATER_API = API.replace('/chokomana-watch', '/chokomana-watch-later');
function laterLastDay(unit) {
  if (unit.graduated || !unit.later_until || unit.later_until <= ANALYSIS_DATE.format(new Date())) return '';
  const day = new Date(Date.parse(unit.later_until + 'T00:00:00Z') - 86400000);
  return (day.getUTCMonth() + 1) + '/' + day.getUTCDate();
}
function laterNote(unit) {
  const last = laterLastDay(unit);
  return last ? '時期尚早：' + last + 'まで、きょうやることに出しません' + (unit.required || unit.focused || unit.advanced ? '（必須・重点・次の級への設定も、その間はお休み）' : '') : '';
}
function analysisLaterButton(unit) {
  const last = laterLastDay(unit);
  const button = textNode('button', last ? '時期尚早（' + last + 'まで）' : '時期尚早', last ? 'primary' : 'secondary');
  button.type = 'button';
  button.dataset.analysisAction = 'later';
  button.dataset.unit = analysisKey(unit);
  button.dataset.blocked = String(Boolean(unit.graduated));
  button.title = last ? '押すと解除します' : '2週間、きょうやることに出しません';
  button.setAttribute('aria-label', unit.label + (last ? 'の時期尚早を解除' : 'を時期尚早にする（2週間、きょうやることに出さない）'));
  button.onclick = () => changeAnalysisUnit(unit, 'later', Boolean(last), button);
  return button;
}
function hideLockedUnits(units, source, locked) {
  const menus = new Set(locked?.[source] || []);
  if (!menus.size) return units;
  const opened = new Set(units.filter(unit => unit.advanced).flatMap(unit => unit.next_menu_ids || []));
  return units.filter(unit => !menus.has(unit.menu_id) || unit.focused || unit.required || unit.graduated || opened.has(unit.menu_id));
}
// 2026-12-23：算数「検定を学ぶ」（geometry.study.<級>.<番号>、表示名「10級 - 足し算・引き算」）は、11級→6級・アプリの項目の順に並べる。
const orderStudyUnits = units => units.map(unit => {
  const match = unit.source_app === 'geometry' && /^geometry\.study\.(\d+)\.(\d+)$/.exec(unit.menu_id || '');
  return match ? { ...unit, sort_label: '検定を学ぶ ' + String(20 - match[1]).padStart(2, '0') + '-' + match[2].padStart(2, '0') } : unit;
});
const unitSortLabel = unit => unit.sort_label ?? unit.label;

async function loadStatistics(force = false) {
  void loadSuggestions();
  const current = analysis;
  if (current.request) return current.request;
  if (!force && current.units && Date.now() - current.loadedAt < 30000) return;
  if (force) {
    current.loadedAt = 0;
    current.detail = null;
  }

  const status = $('#statsStatus');
  $('#statsRefresh').disabled = true;
  status.textContent = '学習記録を集計しています…';
  const owner = token;
  let finish;
  current.request = new Promise(resolve => { finish = resolve; });
  syncAnalysisButtons();
  let phase = '取得';
  let lockError = '';
  // 鍵の状態は全アプリ分を1回で読む。読めないときは、単元を隠さずに出して知らせる。
  const lockRequest = api('locked_menus', {}, LOCKS_API).then(result => result.locked)
    .catch(e => { lockError = '鍵の状態を確認できないため、鍵のかかった単元も表示しています（' + e.message + '）'; return null; });
  const laterRequest = api('later_list', {}, LATER_API).then(result => result.later || {})
    .catch(e => { lockError += (lockError ? ' ／ ' : '') + '時期尚早の状態を確認できません（' + e.message + '）'; return {}; });
  try {
    const failed = [];
    let loaded = 0;
    for (const [source,name] of Object.entries(ANALYSIS_NAMES)) {
      let result;
      try {
        result = await api('analysis_management',{source_app:source});
        if (Array.isArray(result.units)) result.units = hideLockedUnits(hideRetiredGeography(showSorobanMainMenus(hideHeldGeometryLevels(labelGeographyUnits(orderStudyUnits(await hideLockedSorobanExams(result.units)))))), source, await lockRequest);
        const later = (await laterRequest)[source] || {};
        if (Array.isArray(result.units)) result.units = result.units.map(unit => ({ ...unit, later_until: later[unit.menu_id] ?? null }));
      } catch (e) {
        if (analysis !== current || owner !== token) return;
        failed.push(name+'（'+e.message+'）');
        if (e.message.includes('対応していない操作')) break;
        continue;
      }
      if (analysis !== current || owner !== token) return;
      if (!Array.isArray(result.units) || (result.source_app && result.source_app !== source))
        throw new Error('集計結果の形式を確認できません。');
      phase = '表示';
      if (result.source_app) {
        current.units = [...(current.units||[]).filter(unit=>unit.source_app!==source), ...result.units];
      } else {
        current.units = result.units;
      }
      renderStatistics();
      loaded++;
      if (!result.source_app) break;
      phase = '取得';
    }
    if (analysis !== current || owner !== token) return;
    current.loadedAt = loaded && !failed.length ? Date.now() : 0;
    status.textContent = [failed.length ? '学習記録の取得に失敗：'+failed.join('、') : '', lockError].filter(Boolean).join(' ／ ');
  } catch (e) {
    if (analysis !== current || owner !== token) return;
    current.loadedAt = 0;
    status.textContent = '学習記録の'+phase+'に失敗：'+e.message;
  } finally {
    finish();
    if (analysis === current) {
      current.request = null;
      $('#statsRefresh').disabled = current.saving;
      syncAnalysisButtons();
    }
  }
}

function syncAnalysisButtons() {
  const locked = analysis.saving || analysis.request || !analysis.loadedAt;
  for (const button of $('#statsPage').querySelectorAll('[data-analysis-action]')) {
    const disabled = Boolean(locked) || button.dataset.blocked === 'true';
    if (disabled !== button.disabled) button.disabled = disabled;
  }
}
// 「次の級へ」：修了にはせず、次の級を開けて、ときどき（3日に1回・1つ）「きょうやること」にまぜる。
// 次の級の直近3回の平均が50%以上になったら、本体は今の級を「きょうやること」に出さない。
const NEXT_TRIAL_ROUNDS = 3, NEXT_TRIAL_RATE = 0.5;
function nextTrialText(unit) {
  if (!unit.advanced) return '';
  const nexts = (analysis.units || []).filter(row => row.source_app === unit.source_app && (unit.next_menu_ids || []).includes(row.menu_id));
  const next = nexts.find(row => row.recent3?.[1]) || nexts[0];
  if (!next) return '次の級に挑戦中';
  const [rate, count] = next.recent3 || [null, 0];
  const state = count >= NEXT_TRIAL_ROUNDS ? (Math.round(rate * 1e6) / 1e6 >= NEXT_TRIAL_RATE ? '今の級はお休み中' : '今の級も続けて練習')
    : 'あと' + (NEXT_TRIAL_ROUNDS - count) + '回で判断';
  return '次の級（' + next.label + '）直近3回 ' + (count ? analysisPercent(rate, 0) + '（' + count + '回）' : '—') + ' · ' + state;
}
function analysisNextButton(unit) {
  const active = Boolean(unit.advanced);
  const button = textNode('button', active ? '挑戦中' : '次の級へ', active ? 'primary' : 'secondary');
  button.type = 'button';
  button.dataset.analysisAction = 'next';
  button.dataset.unit = analysisKey(unit);
  button.dataset.blocked = String(Boolean(unit.graduated) || !(unit.next_menu_ids || []).length);
  button.setAttribute('aria-label', unit.label + (active ? 'の次の級への挑戦を解除' : 'を次の級へ進める'));
  button.onclick = () => changeAnalysisUnit(unit, 'next', active, button);
  return button;
}
function analysisButton(unit, kind, priority = false) {
  const focus = kind === 'focus';
  const required = kind === 'required';
  const active = required ? unit.required : focus ? unit.focused : unit.graduated;
  const label = required ? (active ? '必須設定中' : '必須にする') : focus
    ? (priority ? (unit.graduated ? '修了済み' : active ? '重点設定済み' : '重点単元に設定')
      : active ? '設定中' : '重点にする')
    : active ? '修了済み' : '修了する';
  const button = textNode('button', label, active ? 'primary' : 'secondary');
  button.type = 'button';
  button.dataset.analysisAction = priority ? kind + '-priority' : kind;
  button.dataset.unit = analysisKey(unit);
  button.dataset.blocked = String(((focus || required) && unit.graduated) || (priority && active));
  button.setAttribute('aria-label', unit.label + 'の' +
    (required ? (active ? '必須を解除' : '必須にする') : focus ? (active ? '重点を解除' : '重点単元に設定') : (active ? '修了認定を取り消す' : '修了認定する')));
  button.onclick = () => changeAnalysisUnit(unit, kind, active, button);
  return button;
}
async function changeAnalysisUnit(unit, kind, active, button) {
  const current = analysis;
  if (current.saving || current.request || !current.loadedAt) return;
  if (!unlocked()) {
    current.returnFromPin = true;
    current.pinScroll = $('#managerScroll').scrollTop;
    redirectToPin();
    return;
  }
  clearError();
  current.saving = true;
  $('#statsRefresh').disabled = true;
  syncAnalysisButtons();
  const focus = kind === 'focus';
  const buttonLabel = button?.textContent;
  if (button) button.textContent = '保存中…';
  let refreshNeeded = false;
  try {
    const result = kind === 'later' ? await api('later_set', { source_app: unit.source_app, menu_id: unit.menu_id, enabled: !active }, LATER_API)
      .then(saved => ({ preference: { graduated: Boolean(unit.graduated), later_until: saved.until ?? null } })) : await api('analysis_set', {
      source_app: unit.source_app, menu_id: unit.menu_id, kind, enabled: !active,
      base_version: (kind === 'next' ? unit.next_version : kind === 'required' ? unit.required_version : focus ? unit.focus_version : unit.graduation_version) ?? null,
    });
    if (analysis !== current) return;
    if (result.preference && typeof result.preference.graduated === 'boolean') {
      current.units = current.units.map(row => row === unit ? { ...row, ...result.preference } : row);
      renderStatistics();
    } else {
      refreshNeeded = true;
    }
    const message = kind === 'later' ? (active ? '時期尚早を解除しました。きょうやることは次の更新で反映されます。' : '時期尚早にしました。2週間、きょうやることに出しません（次の更新で反映されます）。') : kind === 'next' ? (active ? '次の級への挑戦を解除しました。' : '次の級へ進めました。きょうやることは次の更新で反映されます。') : kind === 'required' ? (active ? '必須を解除しました。' : '必須単元に設定しました。') : focus ? (active ? '重点を解除しました。' : '重点単元に設定しました。')
      : (active ? '修了認定を取り消しました。' : '修了認定しました。');
    toast(unit.label + (active ? 'の' : 'を') + message);
  } catch (e) {
    if (analysis === current) { error(e); toast(e.message); }
    refreshNeeded = true;
  } finally {
    if (analysis === current) {
      if (button) button.textContent = buttonLabel;
      if (refreshNeeded) await loadStatistics(true);
      if (analysis === current) {
        current.saving = false;
        $('#statsRefresh').disabled = false;
        syncAnalysisButtons();
      }
    }
  }
}

async function requestAnalysisDetail(unit, key) {
  const current = analysis;
  const detail = { key, loading: true, data: null, error: '' };
  current.detail = detail;
  try {
    detail.data = await api('analysis_detail', { source_app: unit.source_app, menu_id: unit.menu_id });
  } catch (e) {
    detail.error = e.message;
  } finally {
    detail.loading = false;
    if (analysis === current && current.detail === detail && current.openKey === key) renderAnalysisPriorities();
  }
}

function renderAnalysisDetail(host, unit) {
  const key = analysisKey(unit);
  host.append(textNode('strong', '設問別の得意・苦手'));
  const detail = analysis.detail;
  if (detail?.key !== key || detail.loading) {
    host.append(textNode('p', '設問別の正誤と問題文を確認しています…', 'fine'));
    if (detail?.key !== key) void requestAnalysisDetail(unit, key);
    return;
  }
  function retry(label) {
    const button = textNode('button', label, 'secondary');
    button.type = 'button';
    button.onclick = () => {
      void requestAnalysisDetail(unit, key);
      renderAnalysisPriorities();
    };
    host.append(button);
  }
  if (detail.error) {
    host.append(textNode('p', detail.error, 'fine'));
    retry('再試行');
    return;
  }
  const { questions, coverage, window: windowSize, status, patterns, missing_prompts } = detail.data;
  if (!Array.isArray(patterns)) {
    host.append(textNode('p', '設問別の得意・苦手を表示するには、管理アプリとEdge Functionの両方を更新してください。', 'fine'));
    return;
  }
  if (!questions.length) {
    host.append(textNode('p', '最近の完了記録に、設問別の正誤を確認できるデータがありません。', 'fine'));
    return;
  }
  host.append(
    textNode('p', '直近' + windowSize + '回の完了記録のうち、設問別記録がある' + coverage +
      '回を集計。各出題の最初の採点結果を使用しています。', 'fine'),
    textNode('p', '2回以上出題され、正答または誤答が70％以上の設問を「得意傾向」「苦手傾向」としています。', 'fine'),
  );
  if (missing_prompts) {
    host.append(textNode('p', missing_prompts + '問は問題文を照合できなかったため、内容の分析から外しています。', 'fine'));
  }
  host.append(textNode('strong', '間違えやすい内容の傾向'));
  const byNumber = new Map(questions.map(row => [row.number,row]));
  const evidenceLine = (label, numbers) => {
    const items = numbers.map(number => byNumber.get(number)).filter(Boolean);
    if (!items.length) return;
    const list = document.createElement('ul');
    for (const row of items) {
      list.append(textNode('li', '設問' + row.number + '　' + row.prompt + '（正答' + row.correct + '回・誤答' + row.wrong + '回）'));
    }
    host.append(textNode('p', label, 'fine'), list);
  };
  if (status === 'ai') {
    for (const pattern of patterns) {
      host.append(textNode('h4', pattern.title), textNode('p', pattern.explanation, 'analysis-advice'));
      evidenceLine('根拠となる苦手設問', pattern.evidence);
      evidenceLine('比較した得意設問', pattern.contrast);
    }
    host.append(textNode('p', '設問別の記録に基づくAIの仮説です。', 'fine'));
  } else {
    host.append(textNode('p', REVIEW_STATUS[status] ?? '', 'fine'));
    if (status === 'failed') retry('AI分析を再試行');
  }

  for (const [group, label] of [
    ['often_wrong', '苦手傾向'], ['often_right', '得意傾向'],
    ['mixed', '正誤が分かれる'], ['few', '出題1回・傾向は保留'],
  ]) {
    const items = questions.filter(row => row.group === group);
    host.append(textNode('h4', label + '（' + items.length + '問）'));
    if (!items.length) continue;
    const list = document.createElement('ul');
    for (const row of items) {
      const item = document.createElement('li');
      const total = row.correct + row.wrong;
      item.append(textNode('strong', '設問' + row.number + '　' + (row.prompt || '問題文を取得できませんでした')),
        textNode('p', '正答' + row.correct + '回・誤答' + row.wrong + '回／' + total +
          '回出題（正答率 ' + (row.correct * 100 / total).toFixed(0) + '％）', 'fine'));
      list.append(item);
    }
    host.append(list);
  }
}

function renderPriority(host, units, kind) {
  const review = kind === 'focus';
  host.replaceChildren(
    // タップで開く。中を描き直しても details の開閉状態はそのまま残る。
    textNode('summary', (review ? '要確認' : '修了推奨') + '（' + units.length + '単元）'),
    textNode('p', review ? '直近5回の平均正答率が70％未満の未認定単元（' + RECENT_DAYS + '日以内に学習したもの）' : '直近5回の平均正答率が90％以上の未認定単元', 'fine'),
  );
  if (!units.length) host.append(textNode('p', '該当する単元はありません。', 'fine'));
  const rows = document.createDocumentFragment();
  for (const unit of units) {
    const row = textNode('div', '', 'analysis-priority-row');
    const body = document.createElement('div');
    const actions = textNode('div', '', 'analysis-priority-actions');
    body.append(textNode('strong', ANALYSIS_NAMES[unit.source_app] + ' · ' + unit.label),
      textNode('p', '直近5回の平均 ' + averageLabel(unit.moving[0], unit.moving[2], 5)
        // 修了推奨は、修了認定の判断材料として累計の試行回数と正答率も出す。
        + (review ? '' : ' · 累計 ' + unit.attempts + '回 · 累計正答率 ' + (unit.rate == null ? '—' : analysisPercent(unit.rate, 1))), 'fine'));
    actions.append(analysisButton(unit, kind, true));
    if (laterNote(unit)) body.append(textNode('p', laterNote(unit), 'fine'));
    if (!review && (unit.next_menu_ids || []).length) {
      actions.append(analysisNextButton(unit));
      if (unit.advanced) body.append(textNode('p', nextTrialText(unit), 'fine'));
    }
    row.append(body, actions);
    rows.append(row);
    if (review) actions.append(analysisButton(unit, 'required'));
    actions.append(analysisLaterButton(unit));
    if (!review) continue;
    const key = analysisKey(unit);
    const open = analysis.openKey === key;
    const toggle = textNode('button', open ? '詳細を閉じる' : '詳細を確認', 'secondary');
    toggle.type = 'button';
    toggle.dataset.analysisToggle = key;
    toggle.setAttribute('aria-expanded', String(open));
    toggle.onclick = () => {
      analysis.openKey = open ? null : key;
      renderAnalysisPriorities();
    };
    actions.append(toggle);
    if (open) {
      const detail = textNode('div', '', 'analysis-detail');
      row.append(detail);
      renderAnalysisDetail(detail, unit);
    }
  }
  host.append(rows);
}

// 重点・必須・次の級への設定がある単元の一覧（2026-12-25）。ここから解除もできる。
const SETTING_GROUPS = [
  ['focus', '重点', unit => unit.focused, '「きょうやること」に優先して出します。しばらく解いていない単元から順番に回します。'],
  ['required', '必須', unit => unit.required, '「きょうやること」に毎日必ず1回出します。'],
  ['next', '次の級へ', unit => unit.advanced, '次の級を、3日に1回1つだけ「きょうやること」にまぜます。'],
];
function renderAnalysisSettings(units) {
  const host = $('#analysisSettings');
  const groups = SETTING_GROUPS.map(([kind, name, has, note]) => [kind, name, note, units.filter(unit => !unit.graduated && has(unit))]);
  host.replaceChildren(textNode('summary', groups.map(([, name, , rows]) => name + ' ' + rows.length).join('・') + '（単元）'));
  for (const [kind, name, note, rows] of groups) {
    host.append(textNode('h3', name + '（' + rows.length + '単元）'));
    if (!rows.length) { host.append(textNode('p', '設定している単元はありません。', 'fine')); continue; }
    host.append(textNode('p', note, 'fine'));
    for (const unit of rows) {
      const row = textNode('div', '', 'analysis-priority-row');
      const body = document.createElement('div');
      const actions = textNode('div', '', 'analysis-priority-actions');
      body.append(textNode('strong', ANALYSIS_NAMES[unit.source_app] + ' · ' + unit.label),
        textNode('p', kind === 'next' ? nextTrialText(unit) : '直近5回の平均 ' + averageLabel(unit.moving[0], unit.moving[2], 5)
          + ' · 最終学習日 ' + (unit.last ? ANALYSIS_DATE.format(new Date(unit.last)) : '—'), 'fine'));
      if (laterNote(unit)) body.append(textNode('p', laterNote(unit), 'fine'));
      const button = kind === 'next' ? analysisNextButton(unit) : analysisButton(unit, kind);
      button.textContent = '解除する';
      button.className = 'secondary';
      actions.append(button);
      row.append(body, actions);
      host.append(row);
    }
  }
}

function renderAnalysisPriorities() {
  const units = analysis.units;
  if (!units) return;
  const active = document.activeElement;
  const tie = (a, b) => compare(a.source_app, b.source_app) || compare(unitSortLabel(a), unitSortLabel(b)) || compare(a.menu_id, b.menu_id);
  const review = units.filter(unit => unit.moving[2] >= 5 && unit.moving[0] < 0.70 && !unit.graduated && unitRecent(unit))
    .sort((a, b) => a.moving[0] - b.moving[0] || tie(a, b));
  const recommended = units.filter(unit => unit.moving[2] >= 5 && unit.moving[0] >= 0.90 && !unit.graduated)
    .sort((a, b) => b.moving[0] - a.moving[0] || tie(a, b));
  if (!review.some(unit => analysisKey(unit) === analysis.openKey)) analysis.openKey = null;
  renderPriority($('#analysisReview'), review, 'focus');
  renderPriority($('#analysisRecommended'), recommended, 'unit');
  const subjects = Object.keys(ANALYSIS_NAMES);
  renderAnalysisSettings([...units].sort((a, b) => subjects.indexOf(a.source_app) - subjects.indexOf(b.source_app) || tie(a, b)));
  syncAnalysisButtons();
  if (active?.dataset.analysisToggle) {
    [...$('#analysisReview').querySelectorAll('[data-analysis-toggle]')]
      .find(button => button.dataset.analysisToggle === active.dataset.analysisToggle)?.focus({ preventScroll: true });
  }
}

// 推移の〇×と要確認は、最後に学習してから14日以内の単元だけを対象にする（2026-12-24）。同じ単元に戻る間隔の97%が14日以内だったため。
const RECENT_DAYS = 14;
function unitRecent(unit) {
  const day = value => Date.parse(ANALYSIS_DATE.format(value) + 'T00:00:00Z') / 86400000;
  return Boolean(unit.last) && day(new Date()) - day(new Date(unit.last)) <= RECENT_DAYS;
}
function unitTrend(unit) {
  if (!unitRecent(unit)) return '—';
  if (unit.rate != null && unit.rate <= 0.5) return '×';
  const [short,long]=unit.moving;
  return short != null && long != null && short > long ? '〇' : '—';
}
function renderAnalysisTable() {
  if (!analysis.units) return;
  const source = $('#statsSubject').value;
  const order = $('#statsSort').value;
  const units = analysis.units.filter(unit => !source || unit.source_app === source);
  const trend = $('#statsTrend').value;
  const term = $('#statsSearch').value.normalize('NFKC').replace(/\s+/g, '').toLowerCase();
  const sorted = units.filter(unit => !unit.graduated && (!trend || unitTrend(unit) === trend)
    && (!term || String(unit.label ?? '').normalize('NFKC').replace(/\s+/g, '').toLowerCase().includes(term)));
  sorted.sort((a, b) => {
    const tie = compare(unitSortLabel(a), unitSortLabel(b)) || compare(a.source_app, b.source_app) || compare(a.menu_id, b.menu_id);
    if (order === 'attempts') return b.attempts - a.attempts || tie;
    if (order === 'last') return compare(b.last ?? '', a.last ?? '') || tie;
    if (order === 'name') return String(unitSortLabel(a) ?? '').localeCompare(String(unitSortLabel(b) ?? ''), 'ja', { numeric: true }) || tie;
    const x = order.startsWith('avg') ? a.moving[0] : a.rate;
    const y = order.startsWith('avg') ? b.moving[0] : b.rate;
    const direction = order === 'high' || order === 'avgHigh' ? -1 : 1;
    return Number(x == null) - Number(y == null) || direction * ((x ?? 0) - (y ?? 0)) || tie;
  });

  $('#statsCounts').textContent = units.length + '単元 · 重点 ' + units.filter(unit => unit.focused).length +
    '単元 · 修了認定済み ' + units.filter(unit => unit.graduated).length + '単元';
  const host = $('#statsTable');
  const empty = $('#statsEmpty');
  empty.hidden = sorted.length > 0;
  if (!sorted.length) {
    host.replaceChildren();
    $('#statsMore').hidden = true;
    empty.textContent = units.length ? '条件に合う単元はありません。' :
      'このアプリの単元や学習記録が連携されると、ここに表示されます。';
    return;
  }

  // 一覧は1単元1行に縮めて、押したときだけ詳しい数字と操作ボタンを開く。最初は STATS_PAGE 件だけ表示する。
  const shown = sorted.slice(0, statsLimit);
  const rows = document.createDocumentFragment();
  for (const unit of shown) {
    const key = analysisKey(unit);
    let record = analysis.unitRows.get(unit);
    if (!record) {
      const row = textNode('li', '', 'unit-record');
      const summary = textNode('button', '', 'unit-summary');
      summary.type = 'button';
      const title = textNode('span', '', 'unit-summary-title');
      const meta = textNode('span', '', 'unit-summary-meta');
      const [short, long, count] = unit.moving;
      const trendMark = unitTrend(unit);
      const chip = (text, cls) => meta.append(textNode('span', text, 'unit-chip' + (cls ? ' ' + cls : '')));
      // 正答率は直近5回・直近15回の平均だけを出す（累計の正答率は出さない）
      const recentChip = (label, rate, size) => chip(label + ' ' + (rate == null ? '—' : analysisPercent(rate, 0) + (count < size ? '（' + count + '回）' : '')),
        rate != null && rate <= 0.5 ? 'low' : rate != null && rate >= 0.9 ? 'good' : '');
      recentChip('直近5回', short, 5);
      recentChip('直近15回', long, 15);
      if (trendMark !== '—') chip('推移 ' + trendMark, trendMark === '×' ? 'low' : 'good');
      chip('総試行 ' + unit.attempts + '回');
      if (unit.focused) chip('重点', 'state');
      if (unit.required) chip('必須', 'state');
      if (unit.advanced) chip('次の級へ', 'state');
      if (laterLastDay(unit)) chip('時期尚早 ' + laterLastDay(unit) + 'まで', 'state');
      summary.append(title, meta, textNode('span', '▼', 'unit-summary-arrow'));

      const detail = textNode('div', '', 'unit-detail');
      detail.id = 'unit-detail-' + key.replace(/[^a-zA-Z0-9_-]/g, '_');
      summary.setAttribute('aria-controls', detail.id);
      const actions = textNode('div', '', 'unit-record-actions');
      actions.append(analysisButton(unit, 'unit'), analysisButton(unit, 'focus'), analysisButton(unit,'required'));
      if ((unit.next_menu_ids || []).length) actions.append(analysisNextButton(unit));
      actions.append(analysisLaterButton(unit));
      if (unit.advanced) actions.append(textNode('p', nextTrialText(unit), 'fine'));
      if (laterNote(unit)) actions.append(textNode('p', laterNote(unit), 'fine'));
      const metrics = textNode('dl', '', 'unit-record-metrics');
      const values = [
        ['直近5回の正答率', averageLabel(short, count, 5)],
        ['直近15回の正答率', averageLabel(long, count, 15)],
        ['推移', unit.last && !unitRecent(unit) ? '—（' + RECENT_DAYS + '日以内の学習なし）' : trendMark],
        ['正解数／採点数', (unit.total ? unit.correct : '—') + ' / ' + unit.total],
        ['総試行回数', unit.attempts],
        ['最終学習日', unit.last ? ANALYSIS_DATE.format(new Date(unit.last)) : '—'],
      ];
      for (const [name, value] of values) {
        const metric = document.createElement('div');
        metric.append(textNode('dt', name), textNode('dd', value));
        metrics.append(metric);
      }
      detail.append(actions, metrics);
      const setOpen = open => { detail.hidden = !open; summary.setAttribute('aria-expanded', String(open)); };
      summary.onclick = () => {
        const open = !statsOpen.has(key);
        if (open) statsOpen.add(key); else statsOpen.delete(key);
        setOpen(open);
      };
      row.append(summary, detail);
      record = { row, title, setOpen };
      analysis.unitRows.set(unit, record);
    }
    record.setOpen(statsOpen.has(key));
    record.title.textContent = unit.label + (source ? '' : '（' + ANALYSIS_NAMES[unit.source_app] + '）');
    rows.append(record.row);
  }
  host.replaceChildren(rows);
  const rest = sorted.length - shown.length;
  const more = $('#statsMore');
  more.hidden = rest <= 0;
  more.textContent = 'さらに表示（残り ' + rest + '単元）';
  $('#statsCounts').textContent += ' ｜ 表示 ' + shown.length + ' / ' + sorted.length + '単元';
  syncAnalysisButtons();
}

// 2026-12-26：今週の提案。日曜21時に保存先が作る「単元の設定の見直し」を表示し、ボタンでそのとおりに設定する。
// 設定そのものは、下の一覧のボタンと同じ処理（changeAnalysisUnit）で行う。ここで勝手には変えない。
const SUGGEST_API = API.replace('/chokomana-watch', '/chokomana-watch-suggest');
const suggest = { rows: null, owner: '', busy: false };
async function loadSuggestions() {
  const owner = token;
  if (suggest.owner !== owner) { suggest.rows = null; suggest.owner = owner; }
  if (suggest.busy) return;
  suggest.busy = true;
  try {
    const result = await api('suggest_list', {}, SUGGEST_API);
    if (token !== owner) return;
    suggest.rows = Array.isArray(result.rows) ? result.rows : [];
  } catch { if (token === owner && !suggest.rows) suggest.rows = []; } finally { suggest.busy = false; }
  renderSuggestions();
}
// 提案を、いつものボタンのどの操作にあたるかへ直す。done は「もうそのとおりになっている」。
function suggestionPlan(row) {
  const unit = (analysis.units || []).find(u => u.source_app === row.source_app && u.menu_id === row.menu_id);
  if (!unit) return { unit: null, text: { later: 'は時期尚早にしましょう', focus: 'は重点にしましょう', unfocus: 'は重点から外しましょう', required: 'は必須にしましょう', advance: 'は先へ進めましょう' }[row.kind] || '' };
  const later = Boolean(laterLastDay(unit));
  if (row.kind === 'later') return { unit, kind: 'later', active: false, done: later, text: 'は時期尚早にしましょう（2週間、きょうやることに出しません）' };
  if (row.kind === 'focus') return { unit, kind: 'focus', active: false, done: Boolean(unit.focused), blocked: Boolean(unit.graduated), text: 'は重点にしましょう' };
  if (row.kind === 'unfocus') return { unit, kind: 'focus', active: true, done: !unit.focused, text: 'は重点から外しましょう' };
  if (row.kind === 'required') return { unit, kind: 'required', active: false, done: Boolean(unit.required), blocked: Boolean(unit.graduated), text: 'は必須にしましょう' };
  if ((unit.next_menu_ids || []).length) return { unit, kind: 'next', active: false, done: Boolean(unit.advanced), blocked: Boolean(unit.graduated), text: 'は「次の級へ」を押しましょう' };
  return { unit, kind: 'unit', active: false, done: Boolean(unit.graduated), text: 'は修了にしましょう（次の級がない単元です）' };
}
async function decideSuggestion(row, status) {
  try { await api('suggest_decide', { id: row.id, status }, SUGGEST_API); } catch (e) { toast(e.message); return; }
  suggest.rows = (suggest.rows || []).filter(item => item.id !== row.id);
  renderSuggestions();
}
// きょうの学習の赤い知らせ：まだ決めていない提案があるあいだ出す。1回押すと、その週の提案については出さない（次の週の提案が出たらまた出す）。
const SUGGEST_SEEN = 'cm_watch_suggest_seen';
function suggestNoticeKey() {
  const rows = suggest.rows || [];
  return rows.length ? String(state?.username || '') + ':' + rows.map(row => row.week_date).sort().pop() : '';
}
function renderSuggestNotice() {
  const key = suggestNoticeKey();
  let seen = '';
  try { seen = localStorage.getItem(SUGGEST_SEEN) || ''; } catch {}
  const button = $('#suggestNotice');
  button.hidden = !key || seen === key;
  button.textContent = '今週の提案があります（' + (suggest.rows || []).length + '件）→ 分析・管理で見る';
}
$('#suggestNotice').onclick = () => {
  try { localStorage.setItem(SUGGEST_SEEN, suggestNoticeKey()); } catch {}
  $('#suggestNotice').hidden = true;
  switchPage('stats');
  // 分析・管理を開いたあと、いちばん上の「今週の提案」が見える位置へ
  requestAnimationFrame(() => { renderSuggestions(); $('#managerScroll').scrollTop = 0; $('#analysisSuggest').scrollIntoView({ block: 'start' }); });
};
function renderSuggestions() {
  renderSuggestNotice();
  const host = $('#analysisSuggest');
  const rows = suggest.rows || [];
  host.hidden = !rows.length;
  host.replaceChildren();
  if (!rows.length) return;
  host.append(textNode('h3', '今週の提案'), textNode('p', '日曜21時に、この1週間の記録から作ります。設定はボタンを押したときだけ変わります。', 'muted'));
  for (const row of rows) {
    const plan = suggestionPlan(row);
    const item = textNode('div', '', 'plan-support-row');
    const body = textNode('div', '', 'grow');
    body.append(textNode('strong', (SUBJECTS[row.source_app] || row.source_app) + '「' + plain(row.label) + '」' + plan.text), textNode('small', '理由：' + row.reason));
    const apply = textNode('button', plan.done ? '設定済み' : 'そのように設定する', 'primary');
    apply.type = 'button';
    apply.dataset.analysisAction = 'suggest';
    apply.dataset.blocked = String(!plan.unit || Boolean(plan.blocked) || Boolean(plan.done));
    apply.onclick = async () => {
      await changeAnalysisUnit(plan.unit, plan.kind, plan.active, apply);
      if (suggestionPlan(row).done) await decideSuggestion(row, 'applied'); else renderSuggestions();
    };
    const skip = textNode('button', plan.done ? '閉じる' : '今回はしない', 'secondary');
    skip.type = 'button';
    skip.onclick = () => decideSuggestion(row, plan.done ? 'applied' : 'dismissed');
    const actions = textNode('div', '', 'actions');
    actions.append(apply, skip);
    item.append(body, actions);
    host.append(item);
  }
  syncAnalysisButtons();
}
function renderStatistics() {
  $('#analysisResults').hidden = false;
  renderSuggestions();
  renderAnalysisPriorities();
  renderAnalysisTable();
}

const STATS_PAGE = 10;
let statsLimit = STATS_PAGE;
const statsOpen = new Set();
const resetStatsList = () => { statsLimit = STATS_PAGE; renderAnalysisTable(); };
for (const id of ['statsSubject', 'statsSort', 'statsTrend']) $('#' + id).onchange = resetStatsList;
$('#statsSearch').oninput = resetStatsList;
$('#statsMore').onclick = () => { statsLimit += STATS_PAGE * 2; renderAnalysisTable(); };
$('#statsRefresh').onclick = () => void loadStatistics(true);

// そろばん：誤答から推定したミスの種類（データベースの判定ルール soroban-error-v1）。
const SOROBAN_PLACE = ['一の位', '十の位', '百の位', '千の位', '万の位'];
const sorobanPlace = p => SOROBAN_PLACE[p] || (10 ** p).toLocaleString() + 'の位';
const SOROBAN_ERROR_TYPES = {
  place_missed: '数の一部（ある位）を入れ忘れた', place_doubled: '数の一部（ある位）を2回入れた',
  term_skipped: '数を1つまるごと飛ばした', term_doubled: '同じ数を2回入れた',
  sign_reversed: '足すと引くを逆にした', carry: 'くり上がり・くり下がりのミス（答えが10・100ずれた）',
  five_bead: '5の珠のミス（答えが5・50ずれた）', one_bead: '1の珠を1つ多く・少なく入れた（答えが1ずれた）',
  digits_swapped: '答えの数字の順番が入れかわった', place_only: 'ひとつの位の数字だけ違う',
  digit_dropped: '答えを書くとき数字が1つ抜けた', digit_extra: '答えを書くとき数字が1つ多く入った',
  partial_sum: '途中までの答えを書いた', answer_is_term: '問題の数をそのまま答えた',
  input_noise: '答えの入力ミス（数字が多すぎる）', far_off: '答えが大きく外れた（途中でやめた・入力ミスなど）',
  other: 'ミスが重なったなど（分類できない）',
};
function sorobanErrorKey(r) {
  if (['place_missed', 'place_doubled', 'place_only', 'carry', 'five_bead'].includes(r.type)) return r.type + ':' + r.place;
  return r.type;
}
function sorobanErrorLabel(key) {
  const [type, place] = key.split(':');
  const p = sorobanPlace(+place);
  if (type === 'place_missed') return p + 'を入れ忘れた';
  if (type === 'place_doubled') return p + 'を2回入れた';
  if (type === 'place_only') return p + 'の数字だけ違う';
  if (type === 'carry') return 'くり上がり・くり下がりのミス（答えが' + (10 ** +place).toLocaleString() + 'ずれた）';
  if (type === 'five_bead') return '5の珠のミス（答えが' + (5 * 10 ** +place).toLocaleString() + 'ずれた）';
  return SOROBAN_ERROR_TYPES[type] || type;
}
function sorobanReasonText(r) {
  if (r.type === 'combo') return '2つのミスが重なった可能性：' + (r.parts || []).map(x => sorobanReasonText(x).replace(/(の)?可能性$/, '')).join('＋');
  if (r.type === 'digit_dropped') return '答えの' + sorobanPlace(r.place) + 'の数字が抜けた可能性';
  if (r.type === 'digit_extra') return '答えに余分な数字が1つ入った可能性';
  if (r.type === 'partial_sum') return r.index + 'つ目までの途中の答えを書いた可能性';
  if (r.type === 'answer_is_term') return r.index + 'つ目の数（' + r.term + '）をそのまま答えた可能性';
  if (r.type === 'input_noise') return '数字を入れすぎた（入力ミス）可能性';
  if (r.type === 'far_off') return '答えが大きく外れている（途中でやめた・入力ミスなど）';
  if (r.type === 'place_missed') return r.term + 'の' + Number(r.value).toLocaleString() + '（' + sorobanPlace(r.place) + '）が抜けた可能性';
  if (r.type === 'place_doubled') return r.term + 'の' + Number(r.value).toLocaleString() + '（' + sorobanPlace(r.place) + '）を2回入れた可能性';
  if (r.type === 'term_skipped') return r.term + 'をまるごと飛ばした可能性';
  if (r.type === 'term_doubled') return r.term + 'を2回入れた可能性';
  if (r.type === 'sign_reversed') return r.term + 'を足すと引くを逆にした可能性';
  if (r.type === 'carry') return sorobanPlace(r.place) + 'へのくり上がり・くり下がりを忘れた（または入れすぎた）可能性';
  if (r.type === 'five_bead') return sorobanPlace(r.place) + 'の5の珠を入れ忘れた（または入れすぎた）可能性';
  if (r.type === 'one_bead') return '一の位の1の珠を1つ多く・少なく入れた可能性';
  if (r.type === 'digits_swapped') return '答えを書くときに数字の順番が入れかわった可能性';
  if (r.type === 'place_only') return sorobanPlace(r.place) + 'の数字だけが違う';
  return 'ミスが重なったなどで、分類できない';
}
function sorobanFormula(row) {
  const terms = row.terms || [], ops = row.operators || [];
  const plus = op => ['－', '-', '−'].includes(op) ? '－' : '＋';
  return terms.map((t, i) => (i ? plus(ops[i - 1]) : '') + Number(t)).join('') + '＝' + Number(row.correct_answer);
}
function renderSorobanErrors(rows) {
  const host = $('#sorobanErrors');
  host.replaceChildren();
  if (!rows.length) { host.append(textNode('p', 'まだ集計できる誤答はありません。', 'empty')); return; }
  const units = new Map();
  for (const row of rows) {
    const key = row.menu_id || '(単元不明)';
    if (!units.has(key)) units.set(key, { label: plain(row.menu_label || row.menu_id || '単元不明'), rows: [] });
    units.get(key).rows.push(row);
  }
  const list = [...units.values()].sort((a, b) => b.rows.length - a.rows.length);
  for (const unit of list) {
    unit.rows.sort((a, b) => compare(b.occurred_at, a.occurred_at));
    // 直近5回 = この単元で誤答があった直近5回の学習（attempt）
    const recentAttempts = new Set();
    for (const row of unit.rows) { if (recentAttempts.size >= 5 && !recentAttempts.has(row.attempt_id)) break; recentAttempts.add(row.attempt_id); }
    const count = (filter) => {
      const totals = new Map();
      for (const row of unit.rows.filter(filter)) {
        for (const key of new Set((row.reasons || []).flatMap(r => r.type === 'combo' ? (r.parts || []) : [r]).map(sorobanErrorKey))) totals.set(key, (totals.get(key) || 0) + 1);
      }
      return totals;
    };
    const all = count(() => true), recent = count(row => recentAttempts.has(row.attempt_id));
    const recentRows = unit.rows.filter(row => recentAttempts.has(row.attempt_id)).length;
    const box = document.createElement('details');
    box.style.cssText = 'border:1px solid var(--line,#dde5e1);border-radius:12px;padding:10px 12px;margin:8px 0';
    const summary = document.createElement('summary');
    summary.style.cssText = 'cursor:pointer;font-weight:700';
    summary.textContent = unit.label + '　誤答 ' + unit.rows.length + '問（直近5回 ' + recentRows + '問）';
    box.append(summary);
    const table = document.createElement('table');
    table.style.cssText = 'width:100%;border-collapse:collapse;margin:8px 0;font-size:13px';
    const head = document.createElement('tr');
    for (const h of ['ミスの種類（推定）', '全期間', '直近5回']) { const th = textNode('th', h); th.style.cssText = 'text-align:left;border-bottom:1px solid #dde5e1;padding:4px'; head.append(th); }
    table.append(head);
    for (const [key, n] of [...all.entries()].sort((a, b) => b[1] - a[1] || compare(a[0], b[0]))) {
      const tr = document.createElement('tr');
      for (const v of [sorobanErrorLabel(key), String(n), String(recent.get(key) || 0)]) { const td = textNode('td', v); td.style.cssText = 'padding:4px;border-bottom:1px solid #f0f3f1'; tr.append(td); }
      table.append(tr);
    }
    box.append(table);
    box.append(textNode('p', '最近の誤答（最大20問）', 'muted'));
    const ul = document.createElement('ul');
    ul.style.cssText = 'margin:4px 0;padding-left:18px;font-size:13px;line-height:1.7';
    for (const row of unit.rows.slice(0, 20)) {
      const when = new Date(row.occurred_at).toLocaleString('ja-JP', { timeZone: 'Asia/Tokyo', month: 'numeric', day: 'numeric', hour: '2-digit', minute: '2-digit' });
      const diff = Number(row.difference);
      const li = textNode('li', when + '　' + sorobanFormula(row) + ' → ' + Number(row.given_answer) + '（' + (diff > 0 ? '+' : '') + diff + '）：' + (row.reasons || []).map(sorobanReasonText).join(' ／ '));
      ul.append(li);
    }
    box.append(ul);
    host.append(box);
  }
}
// ログインボーナスを獲得した時刻（朝・夕方）を、日付×時刻の点で表示する。
const LOGIN_API = API.replace('/chokomana-watch', '/chokomana-watch-login');
const LOGIN_SLOT = {login_morning: {name: '朝', cls: 'login-dot-morning', color: '#247968'}, login_evening: {name: '夕方', cls: 'login-dot-evening', color: '#de8d55'}};
const LOGIN_GRADE = {gold: '金', silver: '銀', white: '白'};
const loginParts = new Intl.DateTimeFormat('en-CA', {timeZone: 'Asia/Tokyo', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hourCycle: 'h23'});
var loginLog = {loaded: false, serial: 0};
function loginJst(value) {
  const p = Object.fromEntries(loginParts.formatToParts(new Date(value)).map(x => [x.type, x.value]));
  return {date: p.year + '-' + p.month + '-' + p.day, minutes: Number(p.hour) * 60 + Number(p.minute)};
}
const loginClock = m => Math.floor(m / 60) + ':' + String(Math.round(m % 60)).padStart(2, '0');
const loginShortDate = d => Number(d.slice(5, 7)) + '/' + Number(d.slice(8, 10));
function svgNode(tag, attrs, text) {
  const n = document.createElementNS('http://www.w3.org/2000/svg', tag);
  for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
  if (text != null) n.textContent = text;
  return n;
}
// 朝・夕方のどちらか1つのグラフ。横が日付、縦が時刻（上が早い）。
const LOGIN_WINDOW = {login_morning: [300, 780], login_evening: [780, 1200]};
// ログインのゴールデンタイム（分。10分単位）。保存値は time_settings で読み込む。初期値は朝6:30〜7:00、夕方15:00〜19:00。
const loginGolden = {login_morning: [390, 420], login_evening: [900, 1140]};
const GOLDEN_SELECTS = {login_morning: ['#goldenMs', '#goldenMe'], login_evening: ['#goldenEs', '#goldenEe']};
for (const [key, [startSel, endSel]] of Object.entries(GOLDEN_SELECTS)) {
  const [lo, hi] = LOGIN_WINDOW[key];
  for (let m = lo; m <= hi; m += 10) {
    if (m < hi) { const o = document.createElement('option'); o.value = m; o.textContent = loginClock(m); $(startSel).append(o); }
    if (m > lo) { const o = document.createElement('option'); o.value = m; o.textContent = loginClock(m); $(endSel).append(o); }
  }
}
function setGoldenForm() {
  if ($('#goldenForm').contains(document.activeElement)) return;
  for (const [key, [a, b]] of Object.entries(GOLDEN_SELECTS)) { $(a).value = String(loginGolden[key][0]); $(b).value = String(loginGolden[key][1]); }
}
function applyGolden(golden) {
  if (!golden) return;
  const pairs = {login_morning: golden.morning, login_evening: golden.evening};
  for (const [key, v] of Object.entries(pairs)) if (Array.isArray(v) && v.length === 2) loginGolden[key] = [Number(v[0]), Number(v[1])];
  setGoldenForm();
  if (loginLog.last) renderLoginLog(...loginLog.last);
}
setGoldenForm();
$('#goldenForm').onsubmit = e => {
  e.preventDefault();
  const v = sel => Number($(sel).value), morning = [v('#goldenMs'), v('#goldenMe')], evening = [v('#goldenEs'), v('#goldenEe')];
  if (morning[0] >= morning[1] || evening[0] >= evening[1]) { toast('開始は終了より前の時刻にしてください。'); return; }
  // PINが解除されていなければ、PINの入力欄へ案内し、解除後は分析・管理の元の位置へ戻る。
  if (!unlocked()) { redirectToPin(); return; }
  perform(e.currentTarget.querySelector('button'), async () => {
    const r = await api('save_golden_time', {morning, evening}, SETTINGS_API);
    document.activeElement?.blur?.();
    applyGolden(r.golden || {morning, evening});
    toast('ゴールデンタイムを保存しました。');
  });
};
// おやすみタイム（分。10分単位）。朝は null で「なし」。夜は日付をまたぐ（開始〜翌日の終了）。初期値は夜20:00〜翌6:00のみ。
const loginRest = {morning: null, night: [1200, 360]};
{
  const opt = (sel, value, label) => { const o = document.createElement('option'); o.value = value; o.textContent = label; $(sel).append(o); };
  opt('#restMs', '', 'なし');
  for (let m = 360; m <= 1200; m += 10) { if (m < 1200) opt('#restMs', m, loginClock(m)); if (m > 360) opt('#restMe', m, loginClock(m)); }
  for (let m = 1020; m <= 1440; m += 10) opt('#restNs', m, loginClock(m));
  for (let m = 240; m <= 600; m += 10) opt('#restNe', m, '翌' + loginClock(m));
}
function syncRestMorning() { $('#restMeWrap').style.display = $('#restMs').value === '' ? 'none' : 'contents'; }
$('#restMs').onchange = () => {
  // 「なし」から時刻に変えたとき、終了が開始以前なら開始の1時間後（最大20:00）にそろえる。
  const start = Number($('#restMs').value);
  if ($('#restMs').value !== '' && Number($('#restMe').value) <= start) $('#restMe').value = String(Math.min(1200, start + 60));
  syncRestMorning();
};
function setRestForm() {
  if ($('#restForm').contains(document.activeElement)) return;
  $('#restMs').value = loginRest.morning ? String(loginRest.morning[0]) : '';
  if (loginRest.morning) $('#restMe').value = String(loginRest.morning[1]);
  $('#restNs').value = String(loginRest.night[0]); $('#restNe').value = String(loginRest.night[1]);
  syncRestMorning();
}
function applyRest(rest) {
  if (!rest) return;
  const pair = v => Array.isArray(v) && v.length === 2 ? [Number(v[0]), Number(v[1])] : null;
  loginRest.morning = pair(rest.morning);
  loginRest.night = pair(rest.night) || loginRest.night;
  setRestForm();
  if (loginLog.last) renderLoginLog(...loginLog.last);
}
setRestForm();
$('#restForm').onsubmit = e => {
  e.preventDefault();
  const v = sel => Number($(sel).value);
  const morning = $('#restMs').value === '' ? null : [v('#restMs'), v('#restMe')], night = [v('#restNs'), v('#restNe')];
  if (morning && morning[0] >= morning[1]) { toast('朝のおやすみタイムは、開始を終了より前の時刻にしてください。'); return; }
  if (morning && (morning[0] < night[1] || morning[1] > night[0])) { toast('朝のおやすみタイムは、夜のおやすみタイムと重ならない時間にしてください。'); return; }
  if (!unlocked()) { redirectToPin(); return; }
  perform(e.currentTarget.querySelector('button'), async () => {
    const r = await api('save_rest_time', {morning, night}, SETTINGS_API);
    document.activeElement?.blur?.();
    applyRest(r.rest || {morning, night});
    toast('おやすみタイムを保存しました。');
  });
};
function loginSlotChart(key, list, dates) {
  const info = LOGIN_SLOT[key], [lo, hi] = LOGIN_WINDOW[key];
  const box = textNode('div', '', 'login-slot');
  const head = textNode('h4', info.name);
  head.append(textNode('span', 'ゴールデンタイム ' + loginClock(loginGolden[key][0]) + '〜' + loginClock(loginGolden[key][1]), 'login-golden-tag'));
  box.append(head);
  if (!list.length) { box.append(textNode('p', 'この期間の記録はありません。', 'login-note')); return box; }
  // 縦軸：記録の最も早い〜遅い時刻を15分単位で囲み、最低1時間の幅を取る。
  const times = list.map(p => p.minutes), [gs, ge] = loginGolden[key];
  // ゴールデンタイムも必ず見える範囲に入れる。
  let top = Math.floor((Math.min(...times, gs) - 5) / 15) * 15, bottom = Math.ceil((Math.max(...times, ge) + 5) / 15) * 15;
  if (bottom - top < 60) { const extra = 60 - (bottom - top); top -= Math.floor(extra / 30) * 15; bottom = top + 60; }
  top = Math.max(lo, top); bottom = Math.min(hi, Math.max(bottom, top + 60));
  const W = 360, H = 160, L = 36, R = 8, T = 8, B = 20, x0 = L, x1 = W - R, y0 = T, y1 = H - B;
  const xOf = i => dates.length === 1 ? (x0 + x1) / 2 : x0 + (x1 - x0) * (i + 0.5) / dates.length;
  const yOf = m => y0 + (y1 - y0) * (Math.min(Math.max(m, top), bottom) - top) / (bottom - top);
  const colW = (x1 - x0) / dates.length;
  const svg = svgNode('svg', {viewBox: '0 0 ' + W + ' ' + H, role: 'img', 'aria-label': info.name + 'のログイン時刻のグラフ'});
  // おやすみタイム（うす紫の帯）。グラフに見えている時刻の範囲と重なる部分だけ描く。
  for (const [a, b] of [[0, loginRest.night[1]], [loginRest.night[0], 1440], ...(loginRest.morning ? [loginRest.morning] : [])]) {
    const from = Math.max(a, top), to = Math.min(b, bottom);
    if (to > from) svg.append(svgNode('rect', {x: x0, y: yOf(from), width: x1 - x0, height: yOf(to) - yOf(from), fill: '#e6e4f5'}));
  }
  // ゴールデンタイム（卵色の帯）
  svg.append(svgNode('rect', {x: x0, y: yOf(gs), width: x1 - x0, height: yOf(ge) - yOf(gs), fill: '#fff3c4'}));
  svg.append(svgNode('line', {x1: x0, x2: x1, y1: yOf(gs), y2: yOf(gs), stroke: '#ecd27a'}), svgNode('line', {x1: x0, x2: x1, y1: yOf(ge), y2: yOf(ge), stroke: '#ecd27a'}));
  // 土日の背景（帯の上から薄い灰色を重ねる）
  dates.forEach((d, i) => {
    const wd = new Date(d + 'T12:00:00+09:00').getUTCDay();
    if (wd === 0 || wd === 6) svg.append(svgNode('rect', {x: xOf(i) - colW / 2, y: y0, width: colW, height: y1 - y0, fill: 'rgba(110,120,115,0.10)'}));
  });
  // 15分ごとの線。幅が2時間以内なら15分ごと、それより広ければ30分ごとに時刻を書く。
  const labelStep = bottom - top <= 120 ? 15 : 30;
  for (let m = Math.ceil(top / 15) * 15; m <= bottom; m += 15) {
    const y = yOf(m), major = m % 60 === 0;
    svg.append(svgNode('line', {x1: x0, x2: x1, y1: y, y2: y, stroke: major ? '#d5ddd8' : '#edf1ee'}));
    if (m % labelStep === 0) svg.append(svgNode('text', {x: x0 - 5, y: y + 3, 'text-anchor': 'end', 'font-weight': major ? 700 : 400}, loginClock(m)));
  }
  // ふだんの時刻（中央値）
  const sorted = [...times].sort((a, b) => a - b);
  const mid = sorted.length % 2 ? sorted[(sorted.length - 1) / 2] : (sorted[sorted.length / 2 - 1] + sorted[sorted.length / 2]) / 2;
  svg.append(svgNode('line', {x1: x0, x2: x1, y1: yOf(mid), y2: yOf(mid), stroke: info.color, 'stroke-dasharray': '4 3', 'stroke-opacity': 0.7}));
  // 日付ラベル
  const step = Math.max(1, Math.ceil(dates.length / 6));
  dates.forEach((d, i) => {
    if ((dates.length - 1 - i) % step === 0) svg.append(svgNode('text', {x: xOf(i), y: H - 6, 'text-anchor': 'middle'}, loginShortDate(d)));
  });
  // 点と、続いた日どうしを結ぶ線
  const index = new Map(dates.map((d, i) => [d, i]));
  const ordered = list.filter(p => index.has(p.date)).sort((a, b) => index.get(a.date) - index.get(b.date));
  for (let k = 1; k < ordered.length; k++) {
    const a = index.get(ordered[k - 1].date), b = index.get(ordered[k].date);
    if (b - a === 1) svg.append(svgNode('line', {x1: xOf(a), y1: yOf(ordered[k - 1].minutes), x2: xOf(b), y2: yOf(ordered[k].minutes), stroke: info.color, 'stroke-opacity': 0.35, 'stroke-width': 1.5}));
  }
  const radius = Math.max(2.5, Math.min(5, 150 / dates.length)), showText = dates.length <= 14;
  for (const p of ordered) {
    const i = index.get(p.date), cx = xOf(i), cy = yOf(p.minutes);
    const dot = svgNode('circle', {cx, cy, r: radius, class: info.cls, stroke: p.grade === 'white' ? '#fff' : '#c9a227', 'stroke-width': p.grade === 'white' ? 1 : 2});
    dot.append(svgNode('title', {}, loginShortDate(p.date) + ' ' + info.name + ' ' + loginClock(p.minutes) + '（' + (LOGIN_GRADE[p.grade] || p.grade) + 'メダル）'));
    svg.append(dot);
    if (showText) svg.append(svgNode('text', {x: cx, y: cy - radius - 3, 'text-anchor': 'middle', class: 'login-time'}, loginClock(p.minutes)));
  }
  box.append(svg);
  return box;
}
function renderLoginLog(rows, days) {
  loginLog.last = [rows, days];
  // 金と銀が重なった日は同じ朝（夕方）に2行あるので、1日1点にまとめて上位のメダルを表示する。
  const rank = {gold: 3, silver: 2, white: 1}, merged = new Map();
  for (const r of rows) {
    if (!LOGIN_SLOT[r.category_key]) continue;
    const p = {...loginJst(r.finished_at), slot: r.category_key, grade: r.grade}, key = p.date + ':' + p.slot, prior = merged.get(key);
    if (!prior) { merged.set(key, p); continue; }
    prior.minutes = Math.min(prior.minutes, p.minutes);
    if ((rank[p.grade] || 0) > (rank[prior.grade] || 0)) prior.grade = p.grade;
  }
  const points = [...merged.values()];
  // 期間の日付（今日まで）を並べる。
  const today = loginJst(new Date()).date, dates = [];
  for (let i = days - 1; i >= 0; i--) dates.push(loginJst(Date.parse(today + 'T12:00:00+09:00') - i * 86400000).date);
  // 朝・夕方の「○○ごろ」などのまとめは、グラフを見れば分かるので表示しない。
  $('#loginLogSummary').replaceChildren();
  // グラフ：朝と夕方を別々に描き、それぞれ記録のある時間帯だけを拡大して15分ごとの目盛りで見せる。
  const charts = Object.keys(LOGIN_SLOT).map(key => loginSlotChart(key, points.filter(p => p.slot === key), dates));
  $('#loginLogChart').replaceChildren(...charts, textNode('p', '卵色の帯はゴールデンタイム、うす紫の帯はおやすみタイム。点のふちが金色の日は金・銀メダル。点線はふだんの時刻（中央）。土日は背景が灰色。点を長押しで時刻を表示。', 'login-note'));
  // 直近7日の一覧（正確な時刻を確認する用）。
  const byDate = new Map();
  for (const p of points) { const row = byDate.get(p.date) || {}; row[p.slot] = p; byDate.set(p.date, row); }
  const table = textNode('table', '', 'login-recent'), head = document.createElement('tr');
  for (const t of ['日付', '朝', '夕方']) head.append(textNode('th', t));
  table.append(head);
  for (const d of dates.slice(-7).reverse()) {
    const tr = document.createElement('tr'), row = byDate.get(d) || {};
    tr.append(textNode('td', loginShortDate(d) + '（' + '日月火水木金土'[new Date(d + 'T12:00:00+09:00').getUTCDay()] + '）'));
    for (const key of Object.keys(LOGIN_SLOT)) {
      const p = row[key];
      tr.append(p ? textNode('td', loginClock(p.minutes) + ' ' + (LOGIN_GRADE[p.grade] || '')) : textNode('td', 'なし', 'none'));
    }
    table.append(tr);
  }
  $('#loginLogRecent').replaceChildren(table);
}
async function loadLoginLog() {
  const who = token, serial = ++loginLog.serial, days = Number($('#loginLogDays').value) || 30;
  $('#loginLogStatus').textContent = '読み込んでいます…';
  try {
    const r = await api('login_bonus_log', {days}, LOGIN_API);
    if (who !== token || serial !== loginLog.serial) return;
    loginLog.loaded = true;
    void loadTimeSettings();
    renderLoginLog(Array.isArray(r.rows) ? r.rows : [], Number(r.days) || days);
    $('#loginLogStatus').textContent = '';
  } catch (e) {
    if (serial === loginLog.serial) $('#loginLogStatus').textContent = '';
    throw e;
  }
}
// 金メダルを賭けたとき・賭けなかったときの比較と、賭けた記録（集計は保存先の cm_medal_bet_stats_v1）。
const BETS_API = API.replace('/chokomana-watch', '/chokomana-watch-bets');
const BET_SOURCE = {kotoba: '国語', geometry: '算数', soroban: 'そろばん', english: '英語', geography: '社会', moji: 'もじ'};
const BET_RESULT = {open: '挑戦中', won: '完了', lost: '没収', returned: '返却'};
const BET_STAKE = {silver: '銀を賭けて', kerorin: 'ケロリンを賭けて'}; // 金を賭けた回は、これまでどおり何も付けない
const BET_FEW = 30; // 賭けた回がこの問題数より少ない間は、差を判断しないよう添える
var betStats = {loaded: false, serial: 0};
function betRow(label, a, b, diff) {
  const tr = document.createElement('tr');
  const name = textNode('td', label); name.style.whiteSpace = 'pre';
  tr.append(name, textNode('td', a ?? '－'), textNode('td', b ?? '－'), textNode('td', diff ?? '－'));
  return tr;
}
function renderBetStats(r) {
  const bet = r.bet, normal = r.normal, same = r.same_unit || {}, bi = r.bet_items || {}, ni = r.normal_items || {};
  const log = Array.isArray(r.log) ? r.log : [];
  const rate = g => g && g.total ? g.correct / g.total * 100 : null, share = i => i.started ? i.done / i.started * 100 : null;
  const pct = v => v == null ? null : Math.round(v) + '%';
  const signed = (v, unit, digits = 0) => v == null ? null : (Number(v.toFixed(digits)) > 0 ? '+' : '') + Number(v.toFixed(digits)) + unit;
  const gap = (a, b) => a == null || b == null ? null : a - b;
  const haste = g => g && g.runs ? g.haste / g.runs * 10 : null;
  $('#betStatsTable').replaceChildren(); $('#betStatsLog').replaceChildren();
  $('#betStatsLogBox').hidden = !log.length;
  if (!log.length) { $('#betStatsNote').textContent = 'まだ賭けた記録はありません。賭けて始めると、賭けなかったときとの違いがここに出ます。'; return; }
  const table = textNode('table', '', 'login-recent'), head = document.createElement('tr');
  for (const t of ['', '賭けた', '賭けない', '差']) head.append(textNode('th', t));
  table.append(head,
    betRow('正解率', bet && pct(rate(bet)) + '\n' + bet.correct + '/' + bet.total + '問', normal && pct(rate(normal)) + '\n' + normal.correct + '/' + normal.total + '問', signed(gap(rate(bet), rate(normal)), 'pt')),
    betRow('正解率\n（同じ単元）', pct(same.bet_rate), pct(same.normal_rate), signed(gap(same.bet_rate, same.normal_rate), 'pt')),
    betRow('最後まで\nやった', bi.started ? pct(share(bi)) + '\n' + bi.done + '/' + bi.started + '件' : null, ni.started ? pct(share(ni)) + '\n' + ni.done + '/' + ni.started + '件' : null, signed(gap(share(bi), share(ni)), 'pt')),
    betRow('1問の時間', bet && bet.sec != null ? bet.sec + '秒' : null, normal && normal.sec != null ? normal.sec + '秒' : null, signed(gap(bet?.sec, normal?.sec), '秒', 1)),
    betRow('速すぎる\n回答', bet ? haste(bet).toFixed(1) + '回' : null, normal ? haste(normal).toFixed(1) + '回' : null, signed(gap(haste(bet), haste(normal)), '回', 1)));
  $('#betStatsTable').append(table);
  const notes = [];
  if ((bet?.total || 0) < BET_FEW) notes.push('賭けた回がまだ' + (bet?.total || 0) + '問と少ないため、差は参考程度です（目安' + BET_FEW + '問以上）。');
  notes.push('「きょう やること」から始めた回の、最初の答えで比べています。' + (same.units ? '「同じ単元」は、両方の記録がある' + same.units + '単元だけの比較です。' : '同じ単元での比較は、両方の記録ができると出ます。') + '速すぎる回答は10回あたりの数です。');
  $('#betStatsNote').textContent = notes.join('');
  const list = textNode('table', '', 'login-recent'), lh = document.createElement('tr');
  for (const t of ['日時', '単元', '正解', '結果']) lh.append(textNode('th', t));
  list.append(lh);
  for (const x of log) {
    const tr = document.createElement('tr');
    tr.append(textNode('td', stampDate(x.at)), textNode('td', (BET_SOURCE[x.source_app] || x.source_app) + '・' + (x.review ? '復習' : x.label || '－')),
      textNode('td', x.total ? x.correct + '/' + x.total : '－'), textNode('td', (BET_STAKE[x.stake] || '') + (BET_RESULT[x.status] || x.status) + (x.status === 'won' && x.grade ? '（' + ({gold: '金', silver: '銀', bronze: '銅', white: '白'}[x.grade] || '') + (x.bonus_count > 0 ? (x.bonus_count + 1) + '倍' : '1枚のまま') + '）' : '')));
    list.append(tr);
  }
  $('#betStatsLog').append(list);
}
async function loadBetStats() {
  const who = token, serial = ++betStats.serial;
  $('#betStatsStatus').textContent = '読み込んでいます…';
  try {
    const r = await api('medal_bet_stats', {days: Number($('#betStatsDays').value) || 30}, BETS_API);
    if (who !== token || serial !== betStats.serial) return;
    betStats.loaded = true;
    renderBetStats(r || {});
  } finally { if (serial === betStats.serial) $('#betStatsStatus').textContent = ''; }
}
// 道徳アプリで話した内容を、場面ごとに新しい順で見せる（読み取りだけ）。
const DOUTOKU_API = API.replace('/chokomana-watch', '/chokomana-watch-doutoku');
var doutokuLog = {loaded: false, serial: 0};
function renderDoutoku(rows) {
  const list = $('#doutokuList');
  list.replaceChildren();
  // 1回5分以内が目安。かかった時間は、場面を終えた記録の秒数を日ごとに足して見る。
  const spent = sec => Math.floor(sec / 60) + '分' + String(sec % 60).padStart(2, '0') + '秒';
  const perDay = new Map();
  for (const talk of rows) if (Number.isFinite(talk.seconds)) { const d = day(talk.at); perDay.set(d, (perDay.get(d) || 0) + talk.seconds); }
  const average = perDay.size ? Math.round([...perDay.values()].reduce((a, b) => a + b, 0) / perDay.size) : null;
  $('#doutokuStatus').textContent = rows.length ? rows.length + '場面' + (average == null ? '' : '　1日あたり平均 ' + spent(average) + (average > 300 ? '（目安の5分を超えています）' : '')) : 'この期間の会話はありません。';
  for (const talk of rows) {
    const box = textNode('details', '', 'login-recent-box');
    const flag = talk.careless ? '　⚠適当の注意あり' : talk.done ? '' : '　途中でやめた';
    box.append(textNode('summary', stampDate(talk.at) + '　' + talk.scene_name + flag));
    box.append(textNode('p', (['初級', '中級', '上級'][talk.level_no - 1] || '') + '・' + (talk.mode === 'roles' ? 'なりきる' : '見る') + (talk.done ? '・ヒント' + talk.hints + '個' : '') + (Number.isFinite(talk.seconds) ? '・' + spent(talk.seconds) : ''), 'fine'));
    if (talk.turns[0]) box.append(textNode('p', '問い　' + talk.turns[0].prompt, 'fine'));
    for (const turn of talk.turns) {
      const line = textNode('p', ''); line.style.cssText = 'margin:6px 0;overflow-wrap:anywhere;line-height:1.7';
      line.append(textNode('b', turn.speaker), '　' + turn.text + (turn.careless ? '　⚠' : ''));
      box.append(line);
      if (turn.reply) box.append(textNode('p', 'AI　' + turn.reply.replace(/\([ぁ-ん]+\)/g, ''), 'fine'));
    }
    list.append(box);
  }
}
async function loadDoutoku() {
  const who = token, serial = ++doutokuLog.serial;
  $('#doutokuStatus').textContent = '読み込んでいます…';
  try {
    const r = await api('doutoku_talks', {days: Number($('#doutokuDays').value) || 30}, DOUTOKU_API);
    if (who !== token || serial !== doutokuLog.serial) return;
    doutokuLog.loaded = true;
    renderDoutoku(Array.isArray(r.rows) ? r.rows : []);
  } catch (e) {
    if (serial === doutokuLog.serial) $('#doutokuStatus').textContent = '';
    throw e;
  }
}
$('#doutokuLoad').onclick = () => perform($('#doutokuLoad'), loadDoutoku);
$('#doutokuDays').onchange = () => perform($('#doutokuLoad'), loadDoutoku);
$('#betStatsLoad').onclick = () => perform($('#betStatsLoad'), loadBetStats);
$('#betStatsDays').onchange = () => perform($('#betStatsLoad'), loadBetStats);
$('#loginLogLoad').onclick = () => perform($('#loginLogLoad'), loadLoginLog);
$('#loginLogDays').onchange = () => perform($('#loginLogLoad'), loadLoginLog);
$('#sorobanErrorsLoad').onclick = () => perform($('#sorobanErrorsLoad'), async () => {
  const who = token;
  $('#sorobanErrorsStatus').textContent = '集計しています…';
  try {
    const r = await api('soroban_errors');
    if (who !== token) return;
    const rows = Array.isArray(r.rows) ? r.rows : [];
    $('#sorobanErrorsRule').textContent = r.rule_version || 'soroban-error-v2';
    $('#sorobanErrorsStatus').textContent = '誤答 ' + rows.length + '問を集計しました（' + new Date().toLocaleTimeString('ja-JP', { hour: '2-digit', minute: '2-digit' }) + '）。';
    renderSorobanErrors(rows);
  } catch (e) {
    $('#sorobanErrorsStatus').textContent = '';
    throw e;
  }
});
$('#planRefresh').onclick = () => Promise.all([refresh(false), loadTodayPlan()]).catch(error);

let installPrompt=null;window.addEventListener('beforeinstallprompt',e=>{e.preventDefault();installPrompt=e;$('#installApp').disabled=false;$('#installNote').textContent='ホーム画面に追加して、アプリとして起動できます。'});$('#installApp').onclick=async()=>{if(installPrompt){await installPrompt.prompt();await installPrompt.userChoice;installPrompt=null}else toast('iPhone・iPad：Safariの共有メニューから「ホーム画面に追加」。Android・PC：ブラウザの「アプリをインストール」を選んでください。')};window.addEventListener('appinstalled',()=>{$('#installNote').textContent='インストールしました。ホーム画面から起動できます。'});

const PLAN_GROUPS = {
  japanese: ['国語', [['kotoba', 'ことば'], ['reading', '読書']]],
  math: ['算数', [['soroban', 'そろばん'], ['geometry', '算数']]],
  science: ['理科', []],
  social: ['社会', [['geography', '地理']]],
  english: ['英語', [['english', '英語']]],
  moral: ['道徳', []],
};
// 教科の配分（道徳を含む）の読み込みと保存。
const BALANCE_API = API.replace('/chokomana-watch', '/chokomana-watch-balance');
const FOCUS_SOURCES = new Set(Object.values(PLAN_GROUPS).flatMap(([, sources]) => sources.map(([key]) => key)));
let planLoaded = false;
let planSettingsRequest = null;

let reportedShows = null;

function redirectToPin() {
  if (page === 'stats') {
    analysis.returnFromPin = true;
    analysis.pinScroll = $('#managerScroll').scrollTop;
  }
  switchPage('settings');
  $('#pinForm').scrollIntoView({block: 'center'});
  $('#pinForm input').focus();
  toast('設定を変更するには管理用PINを入力してください。');
}

function renderPlanBalanceTotal() {
  const inputs = [...$('#planBalanceFields').querySelectorAll('input')];
  const valid = inputs.every(input => input.value !== '' && input.validity.valid);
  const total = inputs.reduce((sum, input) => sum + (Number(input.value) || 0), 0);
  const status = $('#planBalanceTotal');
  status.textContent = !valid ? '各教科に0〜100％の整数を入力してください。'
    : total === 100 ? '合計 100％'
    : total < 100 ? '合計 ' + total + '％ · あと' + (100 - total) + '％'
    : '合計 ' + total + '％ · ' + (total - 100) + '％超過';
  status.classList.toggle('low-rate', !valid || total !== 100);
  $('#savePlanBalance').disabled = !valid || total !== 100;
}

function renderPlanSettings(settings, preserveDraft = false) {
  const host = $('#planBalanceFields');
  const drafts = new Map([...host.querySelectorAll('input')].map(input => [input.name, input.value]));
  host.replaceChildren();
  const excluded = new Set(settings.excluded_sources);
  for (const [key, [subject, sources]] of Object.entries(PLAN_GROUPS)) {
    const group = textNode('div', '', 'balance-group');
    const head = textNode('div', '', 'balance-head');
    const label = textNode('label', '', 'balance-pct');
    const input = document.createElement('input');
    Object.assign(input, { type: 'number', name: key, min: '0', max: '100', step: '1', required: true, inputMode: 'numeric' });
    input.setAttribute('aria-label', subject + 'の割合（％）');
    input.value = preserveDraft && drafts.has(key) ? drafts.get(key) : settings[key];
    input.oninput = renderPlanBalanceTotal;
    label.append(input, '％');
    head.append(textNode('b', subject), label);
    group.append(head);
    const chips = textNode('div', '', 'balance-chips');
    if (!sources.length) chips.append(textNode('small', key === 'moral' ? '「きょうやること」にはまだ出ません' : '未連携', 'muted'));
    for (const [source, name] of sources) {
      const stopped = excluded.has(source);
      const button = textNode('button', (stopped ? '' : '✓ ') + name, 'balance-chip');
      button.type = 'button';
      button.setAttribute('aria-pressed', String(!stopped));
      button.title = stopped ? '停止中（押すと再開）' : '出題中（押すと外す）';
      button.setAttribute('aria-label', name + (stopped ? '：停止中。押すと再開する' : '：出題中。押すと自動出題から外す'));
      button.onclick = () => {
        if (!unlocked()) return redirectToPin();
        if (planSettingsRequest) return;
        const actor = token;
        planSettingsRequest = perform(button, async () => {
          const result = await api('plan_source', { source_app: source, excluded: !stopped });
          if (actor !== token) return;
          renderPlanSettings(result.settings, true);
          toast(stopped ? '自動出題を再開しました。' : '自動出題から外しました。');
        }).finally(() => planSettingsRequest = null);
      };
      chips.append(button);
    }
    group.append(chips);
    host.append(group);
  }
  renderPlanBalanceTotal();
}

async function loadPlanSettings(force = false) {
  if ((!force && planLoaded) || planSettingsRequest) return;
  const actor = token;
  const request = api('plan_settings', {}, BALANCE_API).then(result => {
    if (token !== actor) return;
    renderPlanSettings(result.settings);
    planLoaded = true;
    $('#planSettingsStatus').textContent = '';
    $('#planBalanceForm').hidden = false;
  }).catch(e => {
    if (token === actor) $('#planSettingsStatus').textContent = e.message;
  }).finally(() => { if (planSettingsRequest === request) planSettingsRequest = null; });
  planSettingsRequest = request;
  return request;
}

$('#analysisBalance').ontoggle = () => {
  if (token && state && $('#analysisBalance').open) { void loadPlanSettings(); void loadDailyLimit(); }
};
$('#reloadPlanSettings').onclick = () => loadPlanSettings(true);
$('#planBalanceForm').onsubmit = event => {
  event.preventDefault();
  if (!unlocked()) return redirectToPin();
  if (planSettingsRequest) return;
  const actor = token;
  const values = Object.fromEntries([...new FormData(event.currentTarget)].map(([key, value]) => [key, Number(value)]));
  planSettingsRequest = perform($('#savePlanBalance'), async () => {
    const result = await api('plan_balance', { values }, BALANCE_API);
    if (actor !== token) return;
    renderPlanSettings(result.settings);
    toast('教科配分を保存しました。');
  }).finally(() => {
    planSettingsRequest = null;
    if (token === actor) renderPlanBalanceTotal();
  });
};

function focusButton(unit) {
  const button = textNode('button', unit.focused ? '設定中' : '重点にする', unit.focused ? 'primary' : 'secondary');
  button.type = 'button';
  button.disabled = !!unit.graduated;
  button.onclick = () => {
    if (!unlocked()) return redirectToPin();
    const actor = token;
    return perform(button, async () => {
      try {
        await api('plan_focus', {
          source_app: unit.source_app, menu_id: unit.menu_id, base_version: unit.focus_version ?? null,
          enabled: !unit.focused,
        });
      } finally {
        if (token === actor) analysis.loadedAt = 0;
      }
      if (token !== actor) return;
      await loadTodayPlan().catch(() => {});
      toast(unit.focused ? '重点を解除しました。' : '重点単元に設定しました。');
    });
  };
  return button;
}

function renderShowRequests(rows) {
  const host = $('#showRequests');
  host.replaceChildren();
  if (!rows.length) {
    host.append(textNode('p', '返信待ちの「これ、みて！」はありません。', 'muted'));
    return;
  }
  for (const request of rows) {
    const label = plain(request.label);
    const line = textNode('div', '', 'show-row');
    const body = textNode('div', '', 'grow');
    body.append(textNode('strong', label));
    const done = state?.events?.find(e => e.kind === 'unit_completed' &&
      e.source_app === request.source_app && e.entity_id === request.attempt_id);
    const unit = plain(request.unit_label || String(done?.body || '').replace(/\s+\d+\/\d+$/, '').trim());
    if (unit && unit !== label.replace(/^金メダルのアピール：/, '')) body.append(textNode('span', '単元：' + unit, 'show-unit'));
    body.append(textNode('small', (SUBJECTS[request.source_app] || '学習') + ' · ' + stampDate(request.created_at)));
    if (request.medals?.length) {
      const badges = textNode('div','','plan-medals');
      for (const medal of request.medals) badges.append(timelineMedal(medal));
      body.append(badges);
    }
    const stamp = textNode('button', 'スタンプを返す', 'secondary');
    const confirm = textNode('button', '確認した', 'secondary');
    stamp.type = confirm.type = 'button';
    stamp.onclick = () => openStamp({
      type: 'attempt', key: request.attempt_id, source: request.source_app, label, showId: request.id,
    });
    confirm.onclick = () => perform(confirm, async () => {
      const owner=token;
      await api('review_show',{show_id:request.id});
      if(owner!==token)return;
      line.remove();
      reportedShows=null;
      await loadShowRequests();
    });
    line.append(body,stamp,confirm);
    host.append(line);
  }
}

async function loadShowRequests() {
  const actor = token;
  try {
    const result = await api('show_requests');
    if (actor !== token) return;
    $('#showStatus').textContent = '';
    const signature = JSON.stringify(result.rows);
    if (signature !== reportedShows) {
      renderShowRequests(result.rows);
      reportedShows = signature;
    }
  } catch (e) {
    if (actor === token) $('#showStatus').textContent = '「これ、みて！」を更新できませんでした。';
  }
}

// 2027-01-03：「レポート」。週次レポートのPDFを教科ごとのフォルダに分けて読む。
// PDFはこのアプリ専用の保存先にあるので、SlackやDropboxが使えなくても読める。新しい分は、作られたときに自動で入る。
const REPORT_API = API.replace('/chokomana-watch', '/chokomana-watch-reports');
const REPORT_KINDS = [['kotoba','国語'],['zukei','算数'],['soroban','そろばん'],['plan','きょうやること'],['mimamori','親と学習・復習']];
const REPORT_PDFJS = 'https://cdn.jsdelivr.net/npm/pdfjs-dist@3.11.174/build/';
let reports = { owner: '', rows: null, kind: 'kotoba', zoom: 100, serial: 0 }, reportPdfjs = null;
const reportDate = date => new Intl.DateTimeFormat('ja-JP', { timeZone: 'UTC', year: 'numeric', month: 'numeric', day: 'numeric', weekday: 'short' }).format(new Date(date + 'T00:00:00Z'));
const reportName = kind => REPORT_KINDS.find(([id]) => id === kind)[1];
function loadReportPdfjs() {
  return reportPdfjs ||= new Promise((resolve, reject) => {
    const script = document.createElement('script');
    script.src = REPORT_PDFJS + 'pdf.min.js';
    script.integrity = 'sha384-/1qUCSGwTur9vjf/z9lmu/eCUYbpOTgSjmpbMQZ1/CtX2v/WcAIKqRv+U1DUCG6e';
    script.crossOrigin = 'anonymous';
    script.onload = () => { window.pdfjsLib.GlobalWorkerOptions.workerSrc = REPORT_PDFJS + 'pdf.worker.min.js'; resolve(window.pdfjsLib); };
    script.onerror = () => { reportPdfjs = null; script.remove(); reject(Error('表示の部品を読み込めませんでした。')); };
    document.head.append(script);
  });
}
function closeReport() {
  ++reports.serial;
  $('#reportPages').replaceChildren();
  $('#reportView').hidden = true;
  $('#reportListBox').hidden = $('#reportFolders').hidden = false;
}
function drawReports() {
  const rows = reports.rows || [];
  $('#reportFolders').replaceChildren(...REPORT_KINDS.map(([kind, name]) => {
    const button = textNode('button', '', ''), label = textNode('span', name);
    button.type = 'button';
    button.setAttribute('aria-pressed', String(kind === reports.kind));
    label.append(textNode('small', reports.rows ? rows.filter(row => row.kind === kind).length + '件' : '…'));
    button.append(textNode('span', '📁'), label);
    button.onclick = () => { reports.kind = kind; drawReports(); };
    return button;
  }));
  $('#reportListTitle').textContent = reportName(reports.kind);
  const own = rows.filter(row => row.kind === reports.kind).sort((a, b) => a.date < b.date ? 1 : -1);
  $('#reportList').replaceChildren(...own.map(row => {
    const button = textNode('button', reportDate(row.date) + 'までの週');
    button.type = 'button';
    button.onclick = () => showReport(row).catch(error);
    return button;
  }));
  if (reports.rows) $('#reportStatus').textContent = own.length ? '' : 'レポートは、まだありません。';
}
async function openReports() {
  const owner = token;
  if (reports.owner !== owner) { closeReport(); reports = { ...reports, owner, rows: null, kind: 'kotoba' }; }
  if (!$('#reportView').hidden) return;
  if (!reports.rows) $('#reportStatus').textContent = '読み込んでいます…';
  drawReports();
  try {
    const { rows } = await api('report_list', {}, REPORT_API);
    if (token !== owner) return;
    reports.rows = rows;
    drawReports();
  } catch (e) { if (token === owner && !reports.rows) $('#reportStatus').textContent = 'レポートの一覧を読み込めませんでした。' + e.message; }
}
function zoomReport(step) {
  reports.zoom = Math.min(300, Math.max(100, reports.zoom + step));
  for (const canvas of $('#reportPages').children) canvas.style.width = reports.zoom + '%';
  $('#reportSmaller').disabled = reports.zoom <= 100;
  $('#reportBigger').disabled = reports.zoom >= 300;
}
async function showReport(row) {
  const serial = ++reports.serial, owner = token, current = () => serial === reports.serial && owner === token;
  clearError();
  $('#reportListBox').hidden = $('#reportFolders').hidden = true;
  $('#reportView').hidden = false;
  $('#reportViewTitle').textContent = reportName(row.kind) + '　' + reportDate(row.date) + 'までの週';
  $('#reportFile').removeAttribute('href');
  $('#reportPages').replaceChildren();
  $('#reportViewStatus').textContent = '読み込んでいます…';
  $('#managerScroll').scrollTop = 0;
  zoomReport(0);
  let pdf;
  try {
    const { url } = await api('report_open', { kind: row.kind, date: row.date }, REPORT_API);
    if (!current()) return;
    $('#reportFile').href = url;
    const lib = await loadReportPdfjs();
    pdf = await lib.getDocument({ url, isEvalSupported: false }).promise;
    for (let number = 1; number <= pdf.numPages; number++) {
      if (!current()) return;
      const sheet = await pdf.getPage(number), size = sheet.getViewport({ scale: 1 });
      // 拡大しても文字がぼやけない細かさ（横1600）で描く。
      const viewport = sheet.getViewport({ scale: 1600 / size.width }), canvas = document.createElement('canvas');
      canvas.width = Math.round(viewport.width); canvas.height = Math.round(viewport.height);
      canvas.style.width = reports.zoom + '%';
      canvas.setAttribute('role', 'img');
      canvas.setAttribute('aria-label', reportName(row.kind) + 'のレポート ' + number + 'ページ目');
      await sheet.render({ canvasContext: canvas.getContext('2d'), viewport }).promise;
      if (!current()) return;
      $('#reportPages').append(canvas);
      $('#reportViewStatus').textContent = number < pdf.numPages ? number + ' / ' + pdf.numPages + 'ページ' : '';
    }
  } catch (e) {
    if (current()) $('#reportViewStatus').textContent = $('#reportFile').hasAttribute('href')
      ? 'この画面に表示できませんでした。「PDFを開く・保存」から読めます。' : 'レポートを開けませんでした。' + e.message;
  } finally { void pdf?.destroy(); }
}
$('#reportBack').onclick = () => { closeReport(); void openReports(); $('#managerScroll').scrollTop = 0; };
// 「学習の仕組み」の中の切り替え（復習のしくみ／1日の進め方／レポート活用）。
document.querySelectorAll('#guidePage [data-guide]').forEach(tab => tab.onclick = () => {
  document.querySelectorAll('#guidePage [data-guide]').forEach(other => other.setAttribute('aria-selected', String(other === tab)));
  document.querySelectorAll('#guidePage [data-guide-panel]').forEach(panel => panel.hidden = panel.dataset.guidePanel !== tab.dataset.guide);
});
$('#reportSmaller').onclick = () => zoomReport(-50);
$('#reportBigger').onclick = () => zoomReport(50);

// 2026-12-24：「投稿」。その日に完了した学習からAIが投稿文の案を考え、日別に保存する（投稿はしない）。
// 開かなかった日も、毎晩22:00に保存先で自動で作る。保護者が直した文は、自動では上書きしない。
// 150字まで。Xの無料アカウントは「半角1・全角2で280」（全角だけなら140字）なので、超えたら知らせる。
const POST_API = API.replace('/chokomana-watch', '/chokomana-watch-post');
const POST_LIMIT = 150, POST_X_LIMIT = 280;
let post = { owner: '', today: '', date: '', rows: null, made: null, busy: false, timer: 0, dirty: false, note: '' };
const postLength = text => [...text].length;
const postWeight = text => [...text].reduce((sum, c) => {
  const n = c.codePointAt(0);
  return sum + (n <= 4351 || (n >= 8192 && n <= 8205) || (n >= 8208 && n <= 8223) || (n >= 8242 && n <= 8247) ? 1 : 2);
}, 0);
const postRow = date => (post.rows || []).find(row => row.post_date === date);
const postDate = date => new Intl.DateTimeFormat('ja-JP', { timeZone: 'UTC', month: 'numeric', day: 'numeric', weekday: 'short' }).format(new Date(date + 'T00:00:00Z'));
// きょう完了した学習の数。増えたときだけ、案を考え直してもらう。
const postDoneCount = () => (state?.events || []).filter(event => isLearningDone(event) && event.source_app !== 'hub' && day(event.created_at) === day(new Date())).length;
function putPostRow(row) {
  if (!row) return;
  post.rows = [row, ...(post.rows || []).filter(old => old.post_date !== row.post_date)].sort((a, b) => a.post_date < b.post_date ? 1 : -1);
}
function updatePostCount() {
  const text = $('#postText').value, length = postLength(text), over = length > POST_LIMIT, wide = postWeight(text) > POST_X_LIMIT;
  $('#postCount').classList.toggle('over', over || wide);
  $('#postCount').textContent = length + ' / ' + POST_LIMIT + '字' + (over ? '：' + (length - POST_LIMIT) + '字多いので、短くしてください（保存されていません）。'
    : wide ? '：150字以内ですが、Xの無料アカウントの上限（全角140字）を超えています。' : '');
  $('#postCopy').disabled = !text.trim() || over;
}
function drawPost() {
  const isToday = post.date === post.today, row = postRow(post.date);
  $('#postTitle').textContent = isToday ? 'きょうの投稿文' : postDate(post.date) + 'の投稿文';
  const field = $('#postText');
  if (!post.dirty) field.value = row?.body || '';
  field.placeholder = post.busy ? 'AIが考えています…' : isToday ? 'きょうの学習が終わると、ここに案を作ります。' : '';
  field.readOnly = post.busy;
  $('#postAgain').disabled = post.busy || (isToday && !row && !postDoneCount());
  $('#postStatus').textContent = post.busy ? 'AIが考えています…' : post.note;
  const host = $('#postHistory');
  host.replaceChildren(...(post.rows || []).map(item => {
    const button = textNode('button', '', 'post-day');
    button.type = 'button';
    button.disabled = post.busy;
    button.setAttribute('aria-pressed', String(item.post_date === post.date));
    button.append(textNode('strong', postDate(item.post_date) + (item.source === 'edited' ? '（直した文）' : '')), textNode('span', item.body));
    button.onclick = async () => { if (await flushPost()) { post.date = item.post_date; post.note = ''; drawPost(); $('#managerScroll').scrollTop = 0; } };
    // その日の文を、記録とAIで新しく書き換える。
    const rewrite = textNode('button', '書き換える', 'secondary');
    rewrite.type = 'button';
    rewrite.disabled = post.busy;
    rewrite.setAttribute('aria-label', postDate(item.post_date) + 'の投稿文を書き換える');
    rewrite.onclick = async () => {
      if (post.busy || (item.source === 'edited' && !window.confirm('直した文を消して、書き換えますか？')) || !(await flushPost())) return;
      post.date = item.post_date;
      $('#managerScroll').scrollTop = 0;
      await makePost(true);
    };
    const line = textNode('div', '', 'post-item');
    line.append(button, rewrite);
    return line;
  }));
  if (!post.rows?.length) host.append(textNode('p', post.rows ? '保存した投稿文は、まだありません。' : '読み込んでいます…', 'fine'));
  updatePostCount();
}
async function renderPost() {
  const today = day(new Date());
  if (post.owner !== token || post.today !== today) {
    clearTimeout(post.timer);
    post = { owner: token, today, date: today, rows: null, made: null, busy: false, timer: 0, dirty: false, note: '' };
  }
  const current = post;
  if (current.busy) return;
  if (!current.rows) {
    current.busy = true; drawPost();
    try {
      const rows = (await api('post_list', {}, POST_API)).rows;
      if (post !== current) return;
      current.rows = rows;
    } catch (e) { if (post === current) current.note = e.message; }
    if (post !== current) return;
    current.busy = false;
    if (!current.rows) { drawPost(); return; }
  }
  const count = postDoneCount();
  if (count && current.made !== count && current.date === today && !current.dirty && postRow(today)?.source !== 'edited') {
    current.made = count;
    await makePost(false);
  } else drawPost();
  if (post === current && !current.refreshed) { current.refreshed = true; void refreshPastPosts(current); }
}
// 過去7日の文を保存先で見直してもらい、書き換わった分だけ画面に入れる。書いている途中の文は触らない。
async function refreshPastPosts(current) {
  try {
    const { rows } = await api('post_refresh', {}, POST_API);
    if (post !== current) return;
    let changed = false;
    for (const row of rows || []) {
      const old = postRow(row.post_date);
      if (old && (old.source === 'edited' || old.body === row.body)) continue;
      putPostRow(row); changed = true;
    }
    if (changed && !current.busy) drawPost();
  } catch {}
}
async function makePost(force) {
  const current = post, date = current.date;
  current.busy = true; current.note = ''; drawPost();
  try {
    const row = (await api('post_make', { date, force }, POST_API)).post;
    if (post !== current) return;
    current.dirty = false;
    putPostRow(row);
    current.note = !row ? 'この日に完了した学習がないため、案を作れません。' : row.ai_failed ? 'AIの一言を付けられませんでした。「別の案を考える」でもう一度試せます。' : '保存しました。';
  } catch (e) { if (post === current) current.note = e.message; }
  if (post !== current) return;
  current.busy = false; drawPost();
}
// 直した文を、その日の分として保存する。書いている途中は少し待ってからまとめて送る。
async function flushPost() {
  const current = post;
  clearTimeout(current.timer);
  if (!current.dirty) return true;
  const body = $('#postText').value.trim(), date = current.date;
  if (!body || postLength(body) > POST_LIMIT) {
    if (!window.confirm('この文は保存されていません（1〜150字だけ保存できます）。直す前の文に戻しますか？')) return false;
    current.dirty = false; return true;
  }
  $('#postStatus').textContent = '保存中…';
  try {
    const row = (await api('post_save', { date, body }, POST_API)).post;
    if (post !== current) return false;
    if ($('#postText').value.trim() === body) current.dirty = false;
    putPostRow(row); current.note = '保存しました。'; drawPost();
    return true;
  } catch (e) {
    if (post === current) { current.note = '保存できませんでした：' + e.message; $('#postStatus').textContent = current.note; }
    return false;
  }
}
$('#postText').oninput = () => {
  post.dirty = true; updatePostCount(); clearTimeout(post.timer);
  const length = postLength($('#postText').value.trim());
  $('#postStatus').textContent = '';
  if (length && length <= POST_LIMIT) post.timer = setTimeout(flushPost, 1200);
};
$('#postAgain').onclick = () => {
  if (post.busy || ((post.dirty || postRow(post.date)?.source === 'edited') && !window.confirm('直した文を消して、別の案を考えますか？'))) return;
  clearTimeout(post.timer); post.dirty = false;
  void makePost(true);
};
$('#postCopy').onclick = async () => {
  const field = $('#postText');
  let copied = false;
  try { await navigator.clipboard.writeText(field.value); copied = true; } catch {
    field.focus(); field.select();
    try { copied = document.execCommand('copy'); } catch {}
  }
  toast(copied ? '投稿文をコピーしました。' : 'コピーできませんでした。文を長押しして選び、コピーしてください。');
};
async function refresh(manual = true) {
  if (!token || pollBusy) return;
  const owner = token;
  pollBusy = true;
  try {
    const dashboard = await api('dashboard');
    if (token !== owner) return;
    const first = !state;
    // A dashboard read begun before PIN verification can finish after it.
    if (!first && Date.parse(state.pin_until) > Date.now() &&
        !(Date.parse(dashboard.pin_until) >= Date.parse(state.pin_until))) {
      dashboard.pin_until = state.pin_until;
      dashboard.pin_set = true;
    }
    state = dashboard;
    dashboardAt = Date.now();
    if (first) showApp();
    renderPin();
    renderMessages();
    $('#unread').hidden = !state.messages.some(message => message.kind === 'stamp' && message.sender === 'child' && !message.read_at);
    $('#pushFailures').textContent = state.failed_deliveries
      ? '送信できなかった通知があります。通知の再登録とテストをお試しください。'
      : '通知の送信エラーは記録されていません。';
    if (!$('#ageForm').contains(document.activeElement)) { $('#age').value = state.age || 5; renderPlanMinutes(); void loadTimeSettings(); }
    if (first) await renderPush();
    if (page === 'post') void renderPost();
    if (page === 'home' || page === 'talk') void loadDailyLimit();
    if (page === 'home') {
      renderHome();
      renderTodayPlan();
      void loadGuessCounts();
      void loadTimelineBets();
      if (suggest.owner !== token || !suggest.rows || manual) void loadSuggestions();
      if (manual || Date.now() - homeExtrasAt >= 60000) {
        homeExtrasAt = Date.now();
        void refreshDifficult();
        void refreshParentStudy();
        void loadShowRequests();
        void loadTodayPlan().catch(error);
        void loadEncouragement().then(() => {
          if (token === owner && page === 'home') { renderHome(); renderTodayPlan(); }
        }).catch(error);
      }
    }
  } finally {
    pollBusy = false;
  }
}

// 学習アプリで単元をやり終えた記録だけを数える。本体（hub）のごほうびメダル（ログイン・復習のがんばり・ぜんぶ達成・親への質問など）は学習の完了ではない。
const isLearningDone=e=>e.kind==='unit_completed'&&e.source_app!=='hub';
function renderHome(){const today=day(new Date()),events=state.events.filter(e=>day(e.created_at)===today),messages=state.messages;$('#learner').textContent=state.username;
 $('#completed').replaceChildren(document.createTextNode(events.filter(isLearningDone).length),textNode('small','回'));$('#started').replaceChildren(document.createTextNode(state.started_today??events.filter(e=>e.kind==='unit_started').length),textNode('small','回'));
 renderDifficultCount();
 const latestDone=state.events.find(e=>isLearningDone(e)&&day(e.created_at)===today);$('#lastActivity').textContent=latestDone?'最近の完了：'+time(latestDone.created_at)+' '+latestDone.title:'学習をやり遂げると、きょうのあしあとに表示します。';$('#syncTime').textContent=time(state.server_time)+' 更新';
 const host=$('#timeline');host.replaceChildren();const finishedToday=state.events.filter(e=>isLearningDone(e)&&day(e.created_at)===today);const quitBets=timelineBets?.owner===token?timelineBets.rows.filter(x=>x.status==='lost'&&day(x.at)===today):[];if(!finishedToday.length&&!quitBets.length)host.append(textNode('div','きょう完了した学習は、まだありません。','empty'));
 const earnedByAttempt = medalsByAttempt(state.medals || []), timelineRows = [];
 for (const event of finishedToday) {
   const row = textNode('article', '', 'event');
   const earned = earnedByAttempt.get(JSON.stringify([event.source_app, event.entity_id])) || [];
   const title = plain(estimateUnit(earned[0])?.label || event.body || earned[0]?.category_label || '学習').replace(/\s+\d+\/\d+$/, '');
   const body = document.createElement('div');
   body.append(textNode('h3', (SUBJECTS[event.source_app] || '学習') + '・' + title + 'を完了'));
   row.append(textNode('time', time(event.created_at)), body);

   if (event.entity_id) {
     const reward = textNode('div', '', 'event-reward');
     if (earned.length) {
       for (const medal of earned) reward.append(timelineMedal(medal));
     } else {
       const result = state.results?.find(item => item.source_app === event.source_app &&
         item.attempt_id === event.entity_id)?.payload?.original_result;
       const failed = event.source_app === 'soroban' && /検定/.test(event.body || '') && result?.grade === 'white';
       reward.append(textNode('small', failed ? '不合格（メダルなし）' : '学習完了・メダルの保存待ち', 'fine'));
     }
     reward.append(stampButton('attempt', event.entity_id, event.source_app, event.body),
       stampBadges('attempt', event.entity_id, event.source_app));
     row.append(reward);
   }
   host.append(row);
   timelineRows.push(row);
 }
 // 金メダルを賭けて途中でやめた回（没収）。完了の記録がないので、賭けの記録から行を作り、時刻の順に入れる。
 for (const bet of quitBets) {
   const row = textNode('article', '', 'event'), body = document.createElement('div'), reward = textNode('div', '', 'event-reward');
   body.append(textNode('h3', (SUBJECTS[bet.source_app] || '学習') + '・' + plain(bet.label || '課題') + 'を途中でやめた'));
   reward.append(textNode('span', '🥇 賭けた金メダルは没収', 'timeline-bet is-lost'));
   row.append(textNode('time', time(bet.at)), body, reward);
   const next = finishedToday.findIndex(e => Date.parse(e.created_at) < Date.parse(bet.at));
   if (next < 0) host.append(row); else host.insertBefore(row, timelineRows[next]);
 }
 const unread=messages.filter(m=>m.kind==='stamp'&&m.sender==='child'&&!m.read_at).length;$('#unread').hidden=!unread;
}
const MEDAL_SYMBOL={gold:'🥇',silver:'🥈',bronze:'🥉'},MEDAL_NAME={gold:'金',silver:'銀',bronze:'銅'};
// 学習1回ごとの「適当に答えたと見られる問題の数」。保存先（chokomana-watch-answers）で数える。わからない回は null。
const ANSWERS_API = API.replace('/chokomana-watch', '/chokomana-watch-answers');
const guessCounts = new Map();
// 2026-12-28：学習1回ごとの「速すぎる回答への注意」の回数と、その回のメダルが1段階下がったか（同じ保存先が返す。rule: haste-v1）。
const hasteCounts = new Map();
// 金メダルを賭けた回：学習1回ごとの結果（やり切った＝報酬の色と枚数）と、きょう賭けた記録（途中でやめて没収になった回を出すため）。
const attemptBets = new Map();
var timelineBets = {owner: '', at: 0, rows: []};
async function loadTimelineBets() {
  const who = token;
  if (timelineBets.owner !== who) timelineBets = {owner: who, at: 0, rows: []};
  if (!who || Date.now() - timelineBets.at < 60000) return;
  timelineBets.at = Date.now();
  try {
    const r = await api('medal_bet_stats', {days: 1}, BETS_API);
    if (token !== who) return;
    const rows = Array.isArray(r.log) ? r.log : [], changed = JSON.stringify(rows) !== JSON.stringify(timelineBets.rows);
    timelineBets.rows = rows;
    if (changed && page === 'home' && state) renderHome();
  } catch {}
}
let guessOwner = '', guessBusy = false;
async function loadGuessCounts() {
  const owner = token;
  if (guessOwner !== owner) { guessCounts.clear(); hasteCounts.clear(); attemptBets.clear(); guessOwner = owner; }
  if (guessBusy || !state) return;
  const ids = [...new Set((state.medals || []).map(m => String(m.attempt_id || '').toLowerCase())
    .filter(id => /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/.test(id) && !guessCounts.has(id)))].slice(0, 300);
  if (!ids.length) return;
  guessBusy = true;
  try {
    const { rows } = await api('attempt_answers', { attempts: ids }, ANSWERS_API);
    if (token !== owner) return;
    for (const id of ids) guessCounts.set(id, null);
    for (const row of rows || []) {
      guessCounts.set(String(row.attempt_id).toLowerCase(), row.guessed ?? null);
      if (row.bet === 'won') attemptBets.set(String(row.attempt_id).toLowerCase(), {grade: row.bet_grade, medals: row.bet_medals || 1});
      if (row.warned > 0) hasteCounts.set(String(row.attempt_id).toLowerCase(), { warned: row.warned, lowered: !!row.lowered });
    }
    if (page === 'home' && state) { renderHome(); renderTodayPlan(); }
  } catch {} finally { guessBusy = false; }
}
function timelineMedal(medal) {
  // 金メダルを賭けてやり切った回は、報酬が金なら3枚、銀なら2枚。銅・白は1枚のまま。枚数は保存先の記録を使う。
  const bet = attemptBets.get(String(medal.attempt_id || '').toLowerCase()), times = bet?.medals || 1;
  if (bet?.grade && bet.grade !== medal.grade) medal = {...medal, grade: bet.grade};
  const name = MEDAL_NAME[medal.grade];
  const label = name ? name + 'メダル' : medal.grade === 'white' ? '取り組みメダル（白）' : 'メダル';
  const badge = textNode('span', '', 'timeline-medal');
  badge.dataset.grade = medal.grade || '';
  const icon = textNode('span', (MEDAL_SYMBOL[medal.grade] || '○').repeat(times), 'timeline-medal-icon');
  icon.setAttribute('aria-hidden', 'true');
  const body = document.createElement('span');
  const title = textNode('strong', label + (times > 1 ? ' ' + times + '枚' : ''));
  // 2026-12-25：メダルの横に「正解数/問題数」と、適当に答えたと見られる数（わかるときだけ）を出す。
  if (medal.correct_count != null && medal.total_count != null) {
    const guessed = guessCounts.get(String(medal.attempt_id || '').toLowerCase());
    // 2026-12-28：アプリがその場で「速すぎる」と判定して注意を出した回答（正誤は問わない）は、その時点で「適当」に数える（保存先が合算して返す）。
    // 同じ回に2回以上あるとメダルの色が1段階下がる（検定は対象外）。
    const haste = hasteCounts.get(String(medal.attempt_id || '').toLowerCase());
    const guessedAll = haste ? Math.max(guessed || 0, haste.warned) : guessed;
    const score = textNode('span', '正解' + medal.correct_count + '/' + medal.total_count + '問' + (guessedAll != null ? '・適当' + guessedAll + '問' : '')
      + (haste && haste.lowered ? '（メダル1段階下げ）' : ''), 'medal-score');
    if (guessedAll > 0) score.dataset.guess = '1';
    if (guessedAll != null) score.title = '適当＝ふだん正解するときの半分より短い時間で答えた問題の数。アプリがその場で判定して注意を出した回答（正誤は問わない）と、最初の答えがまちがいだった速い回答を数える。同じ回に注意が2回以上でメダルが1段階下がる。';
    title.append(score);
  }
  body.append(title);
  if (bet) body.append(textNode('span', times > 1 ? '🥇 金メダルを賭けて報酬' + times + '倍' : '🥇 金メダルを賭けた（報酬1枚）', 'timeline-bet' + (times > 1 ? '' : ' is-lost')));
  if (medal.special_medal_key) {
    body.append(textNode('small', medal.special_medal_label || '特別メダル'));
  }
  if (medal.stamp_char) body.append(textNode('small', 'しるし「' + medal.stamp_char + '」'));
  badge.append(icon, body);
  return badge;
}
function renderMessages(){
  if (!state) return;
  const rows=state.messages.filter(m=>m.kind==='stamp');
  const signature=JSON.stringify(rows);
  if (messageSignature===signature) return;
  messageSignature=signature;
  const host=$('#messages');host.replaceChildren();
  if (!rows.length) host.append(textNode('p','スタンプはまだありません。','empty'));
  for (const m of rows){
    const card=textNode('article','','message '+m.sender);
    const icon=textNode('span','','legacy-stamp-icon');
    const def=stampDefinitions.find(x=>x.key===m.stamp||x.label===m.stamp);
    icon.innerHTML=cmStampArt(def?.key||'flower','green');
    card.append(icon,textNode('small',(m.sender==='parent'?'あなた → お子さま':'お子さま → あなた')+' · '+stampDate(m.created_at)));
    host.append(card);
  }
}
$('#loginForm').onsubmit=e=>{e.preventDefault();const f=e.currentTarget;perform(f.querySelector('button'),async()=>{const data=Object.fromEntries(new FormData(f));const r=await api('login',data);token=r.token;localStorage.setItem(STORE,token);f.password.value='';page=r.pin_set?'home':'settings';targets=[];messageSignature='';await refresh();if(!r.pin_set)toast('はじめに、保護者用のPINを設定してください。')})};
$('#logout').onclick=()=>perform($('#logout'),async()=>{await api('logout');token='';localStorage.removeItem(STORE);try{const r=await navigator.serviceWorker?.getRegistration();await(await r?.pushManager.getSubscription())?.unsubscribe()}catch{}showLogin()});
$('#refresh').onclick=()=>perform($('#refresh'),refresh);
async function worker(){if(!('serviceWorker'in navigator)||!('PushManager'in window))throw new Error('このブラウザはプッシュ通知に対応していません。iPhone・iPadではホーム画面に追加し、アイコンから開いてください。');await navigator.serviceWorker.register('/sw.js',{scope:'/'});return await Promise.race([navigator.serviceWorker.ready,new Promise((_,reject)=>setTimeout(()=>reject(new Error('通知の準備ができませんでした。画面を開き直してください。')),15000))])}
function standalone(){return matchMedia('(display-mode: standalone)').matches||navigator.standalone===true}
async function renderPush(){
 $('#installHelp').hidden=true;$('#pushTitle').textContent='Streamlit版の管理アプリ';
 $('#pushStatus').textContent='この版は画面を閉じたときの自動通知に対応していません。';
 $('#enablePush').hidden=true;$('#installApp').hidden=true;$('#installNote').textContent='他の学習アプリと同じStreamlit構成です。';
 $('#testPush').hidden=true;$('#disablePush').hidden=true;
}

$('#enablePush').onclick=()=>perform($('#enablePush'),async()=>{
 if(typeof Notification==='undefined')throw new Error('ホーム画面に追加して、アイコンから開いてください。');
 // Ask permission in the original tap, before network requests.
 const permission=await Notification.requestPermission();if(permission!=='granted')throw new Error('通知が許可されていません。スマホまたはブラウザの設定で通知を許可してください。');
 const registration=await worker(),key=(await api('push_key')).public_key;const padding='='.repeat((4-key.length%4)%4),raw=atob((key+padding).replace(/-/g,'+').replace(/_/g,'/'));const applicationServerKey=Uint8Array.from(raw,c=>c.charCodeAt(0));
 let sub=await registration.pushManager.getSubscription();if(!sub)sub=await registration.pushManager.subscribe({userVisibleOnly:true,applicationServerKey});await api('subscribe',{subscription:sub.toJSON()});await refresh();toast('通知を登録しました。設定からテスト通知を送れます。')});
$('#testPush').onclick=()=>perform($('#testPush'),async()=>{if(!state?.subscriptions.some(s=>s.enabled))throw new Error('先に「きょうの学習」で通知を有効にしてください。');await api('push_test');toast('テスト通知を送信待ちにしました。スマホの通知をご確認ください。')});
$('#disablePush').onclick=()=>perform($('#disablePush'),async()=>{await api('unsubscribe');try{const r=await navigator.serviceWorker?.getRegistration();await(await r?.pushManager.getSubscription())?.unsubscribe()}catch{}await refresh();toast('この端末への通知を停止しました。')});

let pendingGraduation=null;
function unlocked(){return state?.pin_until&&Date.parse(state.pin_until)>Date.now()}
let pinChecking = false;
function renderPin() {
  if (!state) return;
  const setup = !state.pin_set;
  $('#pinConfirm').hidden = !setup;
  $('#pinSubmit').textContent = pinChecking ? 'PINを確認中…' : setup ? 'PINを設定' : 'PINで解除';
  $('#pinState').textContent = pinChecking ? '確認が終わるまでお待ちください。'
    : setup ? '最初に、保護者だけが知っている数字6桁のPINを設定してください。'
    : unlocked() ? '設定の変更ができます（解除から10分間）。'
    : '年齢・修了認定・学習設定の変更には、管理用PINが必要です。';
  $('#ageForm button').disabled = !unlocked();
  syncPinLocks();
}

// 分析・管理の「年齢×掛け目」と「ゴールデンタイム」「おやすみタイム」は、PINが解除されていないと選べない。
// 保存ボタンの代わりに「🔒 PINを入力して変更」を出し、押すとPIN入力へ移る（解除後は元の位置へ戻る）。
const PIN_LOCK_FORMS = ['#planTimeForm', '#goldenForm', '#restForm', '#dailyLimitForm'];
function syncPinLocks() {
  const open = !!unlocked();
  for (const id of PIN_LOCK_FORMS) {
    const form = $(id);
    if (!form) continue;
    // 上限は、今の設定を読めるまで選べない（読む前の値で上書きしないように）。
    for (const select of form.querySelectorAll('select')) select.disabled = !open || (id === '#dailyLimitForm' && !dailyLimit);
    const button = form.querySelector('button[type="submit"]');
    button.textContent = open ? '保存' : '🔒 PINを入力して変更';
    button.classList.toggle('pin-lock', !open);
  }
}
for (const id of PIN_LOCK_FORMS) $(id).querySelector('button[type="submit"]').addEventListener('click', e => {
  if (unlocked()) return;
  e.preventDefault();
  redirectToPin();
});
// 2026-12-24：1日のチャレンジ回数の上限。設定と「今日だけ追加」。止めるのは集約アプリ。
const LIMIT_API = API.replace('/chokomana-watch', '/chokomana-daily-limit');
let dailyLimit = null, dailyLimitFor = '', dailyLimitBusy = false;
function fillDailyLimit(select, max, value, none) {
  const options = none ? [new Option('上限なし', '')] : [];
  for (let n = 1; n <= max; n++) options.push(new Option(n + '回', String(n)));
  if (value > max) options.push(new Option(value + '回', String(value)));
  select.replaceChildren(...options);
  select.value = value == null ? '' : String(value);
}
function renderDailyLimit(note = '') {
  const form = $('#dailyLimitForm'), status = dailyLimit;
  renderLimitRequest();
  if (!status) { $('#dailyLimitNote').textContent = note; syncPinLocks(); return; }
  if (!form.contains(document.activeElement)) {
    fillDailyLimit($('#dailyLimit'), 60, status.limit, true);
    fillDailyLimit($('#dailyAdd'), 20, status.add, false);
  }
  $('#dailyLimitNote').textContent = note || (status.limit == null ? '今日は' + status.used + '回チャレンジ（上限なし）'
    : '今日は' + status.used + '回チャレンジ・あと最大' + status.remaining + '回（上限' + status.limit + '回' + (status.extra ? '＋追加' + status.extra + '回' : '') + '）');
  syncPinLocks();
}
async function loadDailyLimit() {
  if (!token || dailyLimitBusy) return;
  const who = token;
  if (dailyLimitFor !== who) { dailyLimit = null; dailyLimitFor = who; }
  if (!dailyLimit) renderDailyLimit('読み込んでいます…');
  dailyLimitBusy = true;
  try {
    const status = await api('limit_status', {}, LIMIT_API);
    if (token === who) { dailyLimit = status; renderDailyLimit(); }
  } catch (e) {
    if (token === who) renderDailyLimit('回数の上限を読み込めませんでした（' + e.message + '）');
  } finally { dailyLimitBusy = false; }
}
$('#dailyLimitForm').onsubmit = event => {
  event.preventDefault();
  if (!unlocked()) return redirectToPin();
  if (!dailyLimit) return;
  const who = token, limit = $('#dailyLimit').value ? Number($('#dailyLimit').value) : null, add = Number($('#dailyAdd').value);
  return perform(event.currentTarget.querySelector('button'), async () => {
    const status = await api('limit_set', { limit, add }, LIMIT_API);
    if (token !== who) return;
    dailyLimit = status;
    document.activeElement?.blur?.();
    renderDailyLimit();
    toast(limit == null ? '上限なしにしました。' : '1日の上限を' + limit + '回にしました。');
  });
};
// お子さんからの「回数を増やす申請」。返事にはPINがいる（PINを入れたらホームに戻る）。
let limitPinReturn = false;
function renderLimitRequest() {
  const status = dailyLimit, request = status?.request, waiting = request?.status === 'pending';
  $('#limitRequest').hidden = !waiting;
  if (!waiting) return;
  $('#limitRequestText').textContent = time(request.at) + ' 申請：金メダル1枚で、今日だけ' + request.add + '回 増やしたい。今日は' + status.used + '回チャレンジ'
    + (status.quit ? '（うち途中でやめた回が' + status.quit + '回）' : '') + '・上限' + status.limit + '回' + (status.extra ? '＋追加' + status.extra + '回' : '') + '。';
}
function decideLimit(button, approve) {
  const request = dailyLimit?.request;
  if (request?.status !== 'pending') return;
  if (!unlocked()) { redirectToPin(); limitPinReturn = true; return; }
  const who = token;
  return perform(button, async () => {
    const status = await api('limit_decide', { request_id: request.id, approve }, LIMIT_API);
    if (token !== who) return;
    dailyLimit = status;
    renderDailyLimit();
    toast(({ approved: '解除しました。今日はあと最大' + status.remaining + '回です。', rejected: '解除しませんでした。金メダルはお子さんに戻りました。',
      released: '追加は必要なくなっていたため、金メダルをお子さんに戻しました。' })[status.decide] || '申請が見つかりませんでした。');
  });
}
$('#limitApprove').onclick = event => decideLimit(event.currentTarget, true);
$('#limitReject').onclick = event => decideLimit(event.currentTarget, false);

// 解除から10分で自動的に鍵をかけ直す。
setInterval(syncPinLocks, 15000);

$('#pinForm').onsubmit = event => {
  event.preventDefault();
  const form = event.currentTarget;
  const owner = token;
  return perform($('#pinSubmit'), async () => {
    pinChecking = true;
    renderPin();
    try {
      const result = await api(state.pin_set ? 'pin_unlock' : 'pin_setup',
        Object.fromEntries(new FormData(form)));
      if (owner !== token || !state) return;
      state.pin_set = true;
      state.pin_until = result.unlocked_until;
      form.reset();
      toast('10分間、設定を変更できます。');
      if (limitPinReturn && page === 'settings') {
        limitPinReturn = false;
        switchPage('home');
      } else if (analysis.returnFromPin && page === 'settings') {
        analysis.returnFromPin = false;
        switchPage('stats');
        $('#managerScroll').scrollTop = analysis.pinScroll;
      } else if (pendingGraduation) {
        const { source, key } = pendingGraduation;
        pendingGraduation = null;
        const index = targets.findIndex(target => target.source_app === source && target.target_key === key);
        $('#targets').children[index]?.scrollIntoView({ block: 'center' });
      } else if (page === 'settings' && !targets.length) {
        void loadTargets().catch(error);
      }
    } finally {
      pinChecking = false;
      renderPin();
    }
  });
};
$('#planTimeForm').onsubmit=e=>{e.preventDefault();if(!unlocked()){redirectToPin();return}perform(e.currentTarget.querySelector('button'),async()=>{const age=Number($('#planAge').value),factor=Number($('#planFactor').value);await api('save_time_settings',{age,minutes_per_year:factor},SETTINGS_API);$('#age').value=String(age);$('#minutesPerYear').value=$('#planFactor').value;document.activeElement?.blur?.();renderPlanMinutes();timeSettingsFor='';toast('年齢と学習時間を変更しました。本体の「きょうやること」は次の更新で反映されます。');await refresh()})};
$('#ageForm').onsubmit=e=>{e.preventDefault();perform(e.currentTarget.querySelector('button'),async()=>{await api('save_time_settings',{age:Number($('#age').value),minutes_per_year:Number($('#minutesPerYear').value)},SETTINGS_API);timeSettingsFor='';toast('年齢と学習時間を変更しました。');await refresh()})};
let targetRequestSerial=0;
async function loadTargets(more=false){const serial=++targetRequestSerial;const source=$('#subject').value;if(!more){targets=[];offset=0}const r=await api('targets',{source_app:source,offset,target_type:$('#targetType').value,search:$('#targetSearch').value});if(serial!==targetRequestSerial)return;targets=[...new Map([...targets,...r.targets].map(t=>[t.target_key,t])).values()];offset+=r.targets.length;targetState=r.state.items||{};$('#loadMore').hidden=!(r.has_more??(r.targets.length===200));renderTargets()}
function renderTargets(){const host=$('#targets');host.replaceChildren();if(!targets.length)host.append(textNode('div','対象の項目がありません。','empty'));
 for(const t of targets){const item=targetState[t.target_key],done=!!item?.record,row=textNode('div','','target'+(done?' done':'')),label=textNode('div',t.label,'grow');label.append(textNode('small',done?'修了認定済み':'未認定'));const b=textNode('button',done?'認定を解除':'修了にする',done?'text':'secondary');b.disabled=false;b.onclick=()=>{if(!unlocked()){pendingGraduation={source:t.source_app,key:t.target_key};$('#pinForm').scrollIntoView({block:'center',behavior:'smooth'});$('#pinForm input').focus();toast('修了認定には管理用PINを入力してください。');return}return perform(b,async()=>{try{await api('graduate',{source_app:t.source_app,target_key:t.target_key,base_version:item?.version??null,enabled:!done});analysis.loadedAt=0;toast(done?'修了認定を解除しました。':'修了として認定しました。');}finally{await loadTargets()}})};row.append(label,b);host.append(row)}}
$('#subject').onchange=()=>loadTargets().catch(error);$('#targetType').onchange=()=>loadTargets().catch(error);let searchTimer;$('#targetSearch').oninput=()=>{clearTimeout(searchTimer);searchTimer=setTimeout(()=>loadTargets().catch(error),350)};$('#loadMore').onclick=()=>perform($('#loadMore'),()=>loadTargets(true));
$('#auditBtn').onclick=()=>perform($('#auditBtn'),async()=>{const r=await api('audit');const host=$('#audit');host.replaceChildren();if(!r.rows.length)host.textContent='まだ変更履歴はありません。';for(const a of r.rows)host.append(textNode('div',stampDate(a.created_at)+'　'+(a.action==='age'?'年齢：'+a.detail.age+'歳'+(a.detail.minutes_per_year?' × '+cmFmt1(a.detail.minutes_per_year)+'分':''):a.action==='golden_time'?'ゴールデンタイム：朝 '+loginClock(a.detail.morning[0])+'〜'+loginClock(a.detail.morning[1])+'・夕方 '+loginClock(a.detail.evening[0])+'〜'+loginClock(a.detail.evening[1]):a.action==='rest_time'?'おやすみタイム：朝 '+(a.detail.morning?loginClock(a.detail.morning[0])+'〜'+loginClock(a.detail.morning[1]):'なし')+'・夜 '+loginClock(a.detail.night[0])+'〜翌'+loginClock(a.detail.night[1]):a.action==='next'?(a.detail.enabled?'次の級へ：':'次の級へを解除：')+a.detail.target_key:a.action==='daily_limit'?'1日の上限：'+(a.detail.limit==null?'なし':a.detail.limit+'回')+'・追加'+a.detail.add+'回ずつ':a.action==='daily_limit_reject'?'回数の申請：解除しない（'+a.detail.add+'回）':a.action==='daily_limit_unlock'?'今日だけ追加：'+a.detail.add+'回'+(a.detail.gold?'（金メダル'+a.detail.gold+'枚）':''):a.action==='later'?(a.detail.enabled?'時期尚早に設定（'+a.detail.until+'から再開）：':'時期尚早を解除：')+a.detail.target_key:a.action==='focus'?(a.detail.enabled?'重点に設定：':'重点を解除：')+a.detail.target_key:(a.detail.enabled?'修了認定：':'認定解除：')+a.detail.target_key),'audit-row'))});
document.addEventListener('visibilitychange',()=>{if(!document.hidden&&token)refresh().catch(error)});window.addEventListener('online',()=>{if(token)refresh().catch(error)});setInterval(() => {
  if (token && !document.hidden && (page === 'home' || page === 'talk')) {
    refresh(false).catch(() => { $('#syncTime').textContent = '接続を再確認中'; });
  }
}, 30000);setInterval(renderPin,10000);

for(const [value,label] of Object.entries(ANALYSIS_NAMES)){const o=document.createElement('option');o.value=value;o.textContent=label;$('#statsSubject').append(o)}

function readMyName(){try{const p=JSON.parse(localStorage.getItem('cm_manager_person_v1')||'{}');return {name:typeof p.name==='string'?p.name:'',color:SUPPORT_COLORS[p.color]?p.color:'green'}}catch{return {name:'',color:'green'}}}
function renderMyName(){renderSupporterManagement()}



function rememberActor(a){localStorage.setItem('cm_manager_person_v1',JSON.stringify({name:a.name,color:a.color}));localStorage.setItem('cm_supporter:'+state.username,a.id)}
async function saveActor(name,color,id){name=String(name).trim();if(!name)throw Error('名前を入力してください。');const selected=!id||id===actorId;const r=await api('supporter_save',{name,color,...(id?{id}:{})});supporters=supporters.filter(x=>x.id!==r.row.id).concat(r.row);if(selected){actorId=r.row.id;rememberActor(r.row)}renderActors();renderStampChoices();renderGeneralStamps();renderSupporterManagement(true);if(state){await loadEncouragement();renderHome();renderTodayPlan();if(analysis.units)renderStatistics()}}

function showStampSender(name){const p=$('#stampWhoDialog');$('#stampWhoName').textContent=name||'おうちの人';if(!p.open)p.showModal()}
$('#stampWhoClose').onclick=()=>$('#stampWhoDialog').close();

function actorColorSelect(value){const select=document.createElement('select');for(const [v,label] of [['blue','青'],['rose','ピンク'],['green','緑'],['purple','紫'],['orange','オレンジ'],['teal','青緑']]){const o=document.createElement('option');o.value=v;o.textContent=label;select.append(o)}select.value=value||'green';select.setAttribute('aria-label','枠の色');return select}
function renderSupporterManagement(force=false){const h=$('#supporterList');if(!force&&h.contains(document.activeElement))return;h.replaceChildren();for(const actor of supporters){const form=document.createElement('form');form.className='person-row';const name=document.createElement('input');name.value=actor.name;name.maxLength=24;name.required=true;name.setAttribute('aria-label','名前 '+actor.name);const color=actorColorSelect(actor.color),button=textNode('button','保存','secondary');button.type='submit';form.append(name,color,button);form.onsubmit=e=>{e.preventDefault();perform(button,async()=>{await saveActor(name.value,color.value,actor.id);toast('名前と色を保存しました。')})};h.append(form)}renderActors()}
$('#supporterAddForm').onsubmit=e=>{e.preventDefault();perform($('#supporterAddSave'),async()=>{await saveActor($('#supporterAddName').value,$('#supporterAddColor').value,null);$('#supporterAddName').value='';toast('管理する人を追加しました。')})};
if(token)refresh().catch(error);else showLogin();
</script><script>
// The iframe fits the host viewport. The main panel owns vertical scrolling.
(function sizeManagerFrame() {
  if (parent === window) return;
  const post = (type, data) => parent.postMessage({ isStreamlitMessage: true, type, ...data }, '*');
  post('streamlit:componentReady', { apiVersion: 1 });

  let heightSent = 0;
  function sendHeight(height) {
    const next = Math.max(1, Math.floor(height));
    if (next === heightSent) return;
    heightSent = next;
    post('streamlit:setFrameHeight', { height: next });
  }

  const frame = window.frameElement;
  if (frame) {
    const viewport = parent.visualViewport;
    const resizeToViewport = () => {
      const top = viewport?.offsetTop ?? 0;
      const bottom = top + (viewport?.height ?? frame.ownerDocument.documentElement.clientHeight);
      sendHeight(bottom - Math.max(top, frame.getBoundingClientRect().top));
    };
    parent.addEventListener('resize', resizeToViewport);
    viewport?.addEventListener('resize', resizeToViewport);
    viewport?.addEventListener('scroll', resizeToViewport);
    resizeToViewport();
    window.addEventListener('load', resizeToViewport, { once: true });
    return;
  }

  // The main panel also scrolls when an embedded host withholds its dimensions.
  sendHeight(Math.min(680, screen.availHeight || 680));
})();
</script><script>try{if(typeof render==='function'){const original=render;render=function(...a){const r=original.apply(this,a);window.__cmUxDiagnosticsV2?.ready('render');return r}}}catch{}try{if(typeof bridge==='function'){const original=bridge;bridge=function(type,data){if(type==='streamlit:setComponentValue')window.__cmUxDiagnosticsV2?.sent(data?.value);return original.apply(this,arguments)}}}catch{}try{if(typeof post==='function'){const original=post;post=function(type,data){if(type==='streamlit:setComponentValue')window.__cmUxDiagnosticsV2?.sent(data?.value);return original.apply(this,arguments)}}}catch{}try{if(typeof valuePost==='function'){const original=valuePost;valuePost=function(type,data){if(type==='streamlit:setComponentValue')window.__cmUxDiagnosticsV2?.sent(data?.value);return original.apply(this,arguments)}}}catch{}</script></body></html>
'''

content = FRONTEND.encode("utf-8")
digest = sha256(content).hexdigest()[:20]
folder = Path(gettempdir()) / ("cm_manager_" + digest)
folder.mkdir(mode=0o700, exist_ok=True)
target = folder / "index.html"
if not target.exists():
    with NamedTemporaryFile(dir=folder, delete=False) as temporary:
        temporary.write(content)
    Path(temporary.name).replace(target)

board = components.declare_component("chokomana_manager_" + digest, path=str(folder))
board(key="chokomana_manager", default=None)
