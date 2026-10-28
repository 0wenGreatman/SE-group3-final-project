// Executes prototype state transitions in Node with DOM stubs; no browser or layout claim.
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const handlers = {};
const elements = new Map();
function element(id) {
  if (!elements.has(id)) elements.set(id, {id, value:'', innerHTML:'', textContent:'', style:{}, dataset:{}, classList:{add(){},remove(){},toggle(){}}, listeners:{}, addEventListener(type, fn){this.listeners[type]=fn;}, querySelector(){return null;}, focus(){}, showModal(){}, close(){}});
  return elements.get(id);
}
const staticIds = new Set(['app','role','phase','main-nav','identity','toast','reset','help-btn','close-guide','guide']);
const document = {
  getElementById(id){ return staticIds.has(id) || element('app').innerHTML.includes(`id="${id}"`) ? element(id) : null; },
  querySelectorAll(){return [];},
  addEventListener(type, fn){handlers[type] = fn;}
};
class FormDataStub {
  constructor(target){this.entries = Object.entries(target.values || {}).flatMap(([k,v])=>Array.isArray(v)?v.map(x=>[k,x]):[[k,v]]);}
  get(key){return this.entries.find(([k])=>k===key)?.[1] ?? null;}
  getAll(key){return this.entries.filter(([k])=>k===key).map(([,v])=>v);}
  [Symbol.iterator](){return this.entries[Symbol.iterator]();}
}
const context = vm.createContext({document, window:{addEventListener(){},scrollTo(){}}, location:{hash:''}, sessionStorage:{getItem(){return null;},setItem(){}}, crypto:require('node:crypto').webcrypto,TextEncoder,structuredClone, console, Intl, Date, FormData:FormDataStub, confirm(){return true;}, setTimeout(){return 1;},clearTimeout(){}});
vm.runInContext(fs.readFileSync(path.join(__dirname,'../mockups/account-admin.js'),'utf8'), context);
vm.runInContext(fs.readFileSync(path.join(__dirname,'../mockups/poll-sharing.js'),'utf8'), context);
vm.runInContext(fs.readFileSync(path.join(__dirname,'../mockups/profile-recovery.js'),'utf8'), context);
vm.runInContext(fs.readFileSync(path.join(__dirname,'../mockups/app.js'),'utf8'), context);
const run = code=>vm.runInContext(code, context);
function action(name,id,user){handlers.click({target:{closest(){return {dataset:{action:name,id,user},disabled:false};}}});}
function submit(form, values){const node = element(form); node.values=values; assert.ok(node.listeners.submit, `No submit handler ${form}`);return node.listeners.submit({preventDefault(){},target:node});}
let cases=0;
function test(name, fn){fn();cases++;console.log(`PASS ${name}`);}
test('all primary surfaces render for each role',()=>{
  for(const role of ['guest','zoro','luffy','sanji']) for(const route of ['explore','room','invitation','poll','poll-results','create','mine','host','board','notifications','event/sail','event/room','checkin/sail']) run(`s.role=${JSON.stringify(role)};screen=${JSON.stringify(route)};render();`);
});
run("s=initial();s.role='zoro';screen='event/sail';render();");
test('Auto approval and duplicate suppression',()=>{action('register','sail');action('register','sail');assert.equal(run("reg('sail').status"),'APPROVED');assert.equal(run('Object.keys(s.regs).length'),1);});
test('owner cannot self-register',()=>{run("s.role='luffy';");action('register','sail');assert.equal(run("reg('sail')"),undefined);});
test('Manual review remains available after general registration closes',()=>{run("s.role='zoro';");action('register','workshop');assert.equal(run("reg('workshop').status"),'PENDING');run("s.phase='closed';s.role='luffy';");action('approve','workshop','zoro');assert.equal(run("reg('workshop','zoro').status"),'APPROVED');});
test('new registration blocked after cutoff',()=>{run("s.role='sanji';");action('register','sail');assert.equal(run("reg('sail')"),undefined);});
test('check-in window and unique record',()=>{run("s.role='zoro';");action('check-submit','sail');assert.equal(run("s.checks['sail:zoro']"),undefined);run("s.phase='checkin';");action('check-submit','sail');const first=run("JSON.stringify(s.checks['sail:zoro'])");action('check-submit','sail');assert.equal(run("JSON.stringify(s.checks['sail:zoro'])"),first);});
test('late Manual review blocked at check-in opening',()=>{run("s.regs['invite:zoro']={status:'PENDING'};s.role='luffy';");action('approve','invite','zoro');assert.equal(run("reg('invite','zoro').status"),'PENDING');});
test('invitation is bound to recipient',()=>{run("s.phase='open';s.role='sanji';");action('invite-accept');assert.equal(run('s.invitation'),'ISSUED');assert.equal(run("canAccess(event('invite'))"),false);run("s.role='zoro';");action('invite-accept');assert.equal(run("canAccess(event('invite'))"),true);});
test('room validation grants access without registration',()=>{run("s.role='sanji';screen='room';render();");submit('room-form',{code:'024680'});assert.equal(run("canAccess(event('room'))"),true);assert.equal(run("reg('room')"),undefined);});
test('poll submissions remain separate from activity registration',()=>{run("s.role='zoro';screen='poll';selectedSlots=new Set(['0-0','1-0']);render();");action('poll-submit');assert.equal(run('s.pollReplies.zoro.length'),2);assert.equal(run("reg('room','zoro')"),undefined);run("s.role='sanji';selectedSlots=new Set();");assert.equal(run("pollResults().includes('只有建立者')"),true);});
test('waitlist decline releases reservation and exits',()=>{run("s=initial();s.role='zoro';");action('register','walk');assert.equal(run("reg('walk').status"),'WAITLISTED');run("s.role='luffy';");action('fixture-release','walk');assert.equal(run("reserved(event('walk'))"),1);run("s.role='zoro';");action('offer-decline');assert.equal(run("reg('walk').status"),'CANCELLED');assert.equal(run("reserved(event('walk'))"),0);});
test('draft validates and publishes a new event',()=>{
  run("s=initial();s.role='luffy';screen='create';draftStep='edit';render();");
  submit('create-form',{title:'新活動',description:'測試操作',location:'基隆市',type:'社交揪團',start:'2026-11-14T09:00',end:'2026-11-14T17:00',regStart:'2026-11-01T09:00',regEnd:'2026-11-14T06:00',mode:'Public',approval:'Auto',capacity:'5',cat:['戶外']});
  assert.equal(run('draftStep'),'preview');action('publish');assert.equal(run('s.events.length'),6);assert.equal(run('status(s.events[5])'),'開放報名');
});
test('post-event sharing requires check-in and stays unique',()=>{
  run("s=initial();s.role='zoro';s.phase='ended';screen='event/sail';currentId='sail';s.regs['sail:zoro']={status:'APPROVED'};s.checks['sail:zoro']={time:'11/14 08:30'};render();rating=4;");
  element('review-form').dataset.id='sail';submit('review-form',{text:'一起出發很開心'});action('review-publish','sail');assert.equal(run('s.reviews.length'),1);assert.equal(run('s.reviews[0].rating'),4);
  run('rating=5;');submit('review-form',{text:'重送'});assert.equal(run('s.reviews.length'),1);
});
console.log(JSON.stringify({modelTransitionChecks:'passed',cases,browserValidation:'not performed'}));
module.exports={context,run,action,submit,element,handlers};
