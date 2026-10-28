const assert=require('node:assert/strict');
const {context,run,action,submit,element}=require('./check-interactions.cjs');
let checks=0;
async function test(name,fn){await fn();checks++;console.log('PASS '+name);}
const signup={realName:'測試會員',nickname:'新夥伴',email:'new@example.com',password:'Only-a-demo-password!',confirmPassword:'Only-a-demo-password!',gender:'其它',birthday:'2000-02-29'};
async function main(){
 await test('account and Admin surfaces render for all six identities',()=>{
  run('s=initial();render();');for(const role of ['guest','zoro','luffy','sanji','nami','admin'])for(const route of ['login','signup','verify','admin/reports','admin/events','admin/users','admin/options','admin/audit'])run(`setRole(${JSON.stringify(role)});screen=${JSON.stringify(route)};render();`);
 });
 await test('age boundary, valid date, duplicate email and confirmation validation',()=>{
  run("s=initial();render();");const validate=values=>{context.formValues=values;return run('signupValidation(new FormData({values:formValues}))');};
  assert.equal(validate({...signup,birthday:'2008-11-10'}),'');assert.match(validate({...signup,birthday:'2008-11-11'}),/18/);assert.match(validate({...signup,birthday:'2000-02-30'}),/有效/);assert.match(validate({...signup,email:'ZORO@example.com'}),/已註冊/);assert.match(validate({...signup,confirmPassword:'different'}),/相同/);
 });
 let newId;
 await test('registration creates an unverified account without plaintext password',async()=>{
  run("s.role='guest';screen='signup';render();");await submit('signup-form',signup);newId=run('s.role');assert.match(newId,/member-/);assert.equal(run('s.users[s.role].verified'),false);assert.equal(run('s.users[s.role].passwordHash.length'),64);assert.equal(run("JSON.stringify(s).includes('Only-a-demo-password!')"),false);
  action('register','sail');assert.equal(run("reg('sail')"),undefined);
 });
 await test('expired and one-time verification links',()=>{
  action('expire-email',undefined,newId);action('verify-email',undefined,newId);assert.equal(run('s.users[s.role].verified'),false);action('resend-email',undefined,newId);action('verify-email',undefined,newId);assert.equal(run('s.users[s.role].verified'),true);assert.equal(run('s.users[s.role].verification.used'),true);action('verify-email',undefined,newId);assert.equal(run('s.users[s.role].verified'),true);
 });
 await test('login validates password and retains the original check-in target',async()=>{
  run("setRole('guest');rememberReturn('checkin/sail');screen='login';render();");await submit('login-form',{email:'new@example.com',password:'wrong'});assert.equal(run('s.role'),'guest');assert.match(element('auth-error').innerHTML,/不正確/);await submit('login-form',{email:'new@example.com',password:'Only-a-demo-password!'});assert.equal(run('s.role'),newId);assert.equal(run('location.hash'),'checkin/sail');assert.equal(run("s.checks['sail:'+s.role]"),undefined);
 });
 await test('non-Admin cannot execute governance or see the management surface',()=>{
  run("setRole('zoro');screen='admin/events';render();");assert.match(element('app').innerHTML,/僅限 Admin/);assert.throws(()=>run("takeDown(event('sail'),'violation','測試')"));assert.equal(run("event('sail').takenDown"),undefined);
 });
 await test('owner suspension blocks until every unfinished event is down',()=>{
  run("s=initial();setRole('admin');render();");assert.throws(()=>run("suspendUser('luffy','測試停權')"),/先下架/);assert.equal(run('s.users.luffy.suspended'),false);run("for(const e of unfinishedOwned('luffy'))takeDown(e,'owner_suspended','停權前置下架');suspendUser('luffy','測試停權');");assert.equal(run('s.users.luffy.suspended'),true);assert.equal(run("s.events.every(e=>e.takenDown)"),true);
 });
 await test('takedown hides discovery and refuses registration, review and check-in',()=>{
  run("setRole('zoro');s.regs['sail:zoro']={status:'APPROVED'};s.phase='checkin';screen='explore';render();");assert.equal(element('app').innerHTML.includes('出海一日遊'),false);action('check-submit','sail');assert.equal(run("s.checks['sail:zoro']"),undefined);assert.equal(run("canAccess(event('room'))"),false);
 });
 await test('reopen is atomic, uses eligible co-organizer and preserves time and registration',()=>{
  run("setRole('admin');s.phase='closed';");const before=run("JSON.stringify([event('sail').start,event('sail').end,event('sail').regEnd])");assert.throws(()=>run("reopenEvent(event('sail'),'sanji','不合資格')"));assert.equal(run("event('sail').owner"),'luffy');run("reopenEvent(event('sail'),'nami','由既有共辦接任')");assert.equal(run("event('sail').owner"),'nami');assert.equal(run("event('sail').originalOwner"),'luffy');assert.equal(run("event('sail').takenDown"),false);assert.equal(run("status(event('sail'))"),'報名截止');assert.equal(run("reg('sail','zoro').status"),'APPROVED');assert.equal(run("JSON.stringify([event('sail').start,event('sail').end,event('sail').regEnd])"),before);assert.equal(run('s.users.luffy.suspended'),true);
 });
 await test('expired event and violation takedown cannot reopen',()=>{
  run("s=initial();setRole('admin');render();takeDown(event('sail'),'violation','治理原因');s.users.luffy.suspended=true;");assert.throws(()=>run("reopenEvent(event('sail'),'nami','嘗試復開')"));run("event('sail').takedownCode='owner_suspended';s.phase='ended';");assert.throws(()=>run("reopenEvent(event('sail'),'nami','已結束')"));assert.equal(run("event('sail').owner"),'luffy');
 });
 await test('suspension cancels future participation and restoration does not restore it',()=>{
  run("s=initial();setRole('zoro');render();");action('register','sail');run("setRole('admin');suspendUser('zoro','示範原因');");assert.equal(run("reg('sail','zoro').status"),'CANCELLED');run("s.adminUser='zoro';screen='admin/users';render();");element('admin-user-form').dataset.user='zoro';submit('admin-user-form',{operation:'restore',reason:'示範恢復'});assert.equal(run('s.users.zoro.suspended'),false);assert.equal(run("reg('sail','zoro').status"),'CANCELLED');
 });
 await test('case updates and option changes create audit records and affect public choices',()=>{
  run("screen='admin/reports';render();");submit('report-R-001',{status:'已結案',result:'已核對並記錄'});assert.equal(run('s.reports[0].status'),'已結案');run("screen='admin/options';render();");submit('admin-option-form',{kind:'categories',name:'桌遊'});assert.equal(run("activeCategories().includes('桌遊')"),true);const categoryId=run("s.options.categories.find(o=>o.name==='戶外').id");context.toggleButton={dataset:{kind:'categories',id:categoryId}};run("handleAccountAction('admin-toggle-option',toggleButton)");assert.equal(run("activeCategories().includes('戶外')"),false);assert.equal(run("event('sail').cats.includes('戶外')"),true);assert.ok(run('s.audit.length')>=3);
 });
 await test('Admin deletion preserves history and blocks self-delete bypass and repost',()=>{
  run("s=initial();render();s.reviews=[{id:'review-1',event:'sail',user:'zoro',rating:5,text:'示範分享'}];setRole('admin');screen='admin/reports';render();");submit('moderate-0',{reason:'示範移除原因'});assert.equal(run('s.reviews.length'),1);assert.equal(run('s.reviews[0].deletedByAdmin'),true);run("setRole('zoro');s.phase='ended';s.regs['sail:zoro']={status:'APPROVED'};s.checks['sail:zoro']={time:'08:30'};currentId='sail';screen='event/sail';render();");assert.match(element('app').innerHTML,/不能重新發表/);action('delete-review','sail');assert.equal(run('s.reviews.length'),1);assert.equal(run("board().includes('示範分享')"),false);
 });
 await test('host roster uses the actual registered identity fields',()=>{
  run("s=initial();render();s.users.sanji.realName='測試真實姓名';s.users.sanji.email='different@example.com';s.users.sanji.gender='女';s.regs['workshop:sanji']={status:'PENDING'};setRole('luffy');screen='host';render();");assert.ok(element('app').innerHTML.includes('測試真實姓名'));assert.ok(element('app').innerHTML.includes('different@example.com'));assert.ok(element('app').innerHTML.includes('女'));
 });
 await test('disabled categories cannot be selected in new drafts or remain hidden filters',()=>{
  run("s=initial();render();s.options.categories.find(o=>o.name==='戶外').active=false;filters.cats=['戶外'];screen='explore';render();");assert.equal(run('filters.cats.length'),0);run("setRole('sanji');screen='create';render();");assert.doesNotMatch(element('app').innerHTML,/name="cat"[^>]+value="戶外"/);assert.match(element('app').innerHTML,/name="cat"[^>]+value="聚會"[^>]+checked/);
 });
 await test('Admin category labels and checkbox values are escaped',()=>{
  run("s.options.categories.push({id:'unusual',name:'Art <studio> \"test\"',active:true});screen='explore';render();");assert.ok(element('app').innerHTML.includes('Art &lt;studio&gt; &quot;test&quot;'));assert.ok(!element('app').innerHTML.includes('Art <studio>'));run("screen='create';render();");assert.ok(element('app').innerHTML.includes('Art &lt;studio&gt; &quot;test&quot;'));
 });
 await test('host login continuation and recipient mismatch are reachable',async()=>{
  run("setRole('guest');rememberReturn('host');screen='login';render();");await submit('login-form',{email:'luffy@example.com',password:'Demo1234!'});assert.equal(run('location.hash'),'host');run("setRole('nami');screen='invitation';render();");assert.ok(!element('app').innerHTML.includes('data-action="invite-accept"'));assert.match(element('app').innerHTML,/不屬於目前帳號/);run("setRole('admin');screen='poll';render();");assert.ok(element('app').innerHTML.includes('href="#poll-results/seed"'));
 });
 await test('taken-down offers have no actionable acceptance controls',()=>{
  run("s=initial();setRole('zoro');render();");action('register','walk');run("setRole('luffy');");action('fixture-release','walk');run("setRole('admin');takeDown(event('walk'),'violation','示例');setRole('zoro');screen='mine';render();");assert.ok(!element('app').innerHTML.includes('data-action="offer-accept"'));assert.match(element('app').innerHTML,/目前無法接受加入邀請/);
 });
 await test('suspension reserves the released seat for existing waiters before newcomers',()=>{
  run("s=initial();render();s.events.push({...seedEvents[0],id:'fifo',capacity:1,baseOccupied:0,coorganizers:[]});s.regs['fifo:zoro']={status:'APPROVED',applied:'2026-11-09T09:00:00+08:00'};s.regs['fifo:sanji']={status:'WAITLISTED',applied:'2026-11-09T10:00:00+08:00'};setRole('admin');suspendUser('zoro','示範停權');");assert.equal(run("reserved(event('fifo'))"),1);assert.equal(run("offerUser(s.offer)"),'sanji');run("setRole('nami');");action('register','fifo');assert.equal(run("reg('fifo').status"),'WAITLISTED');run("setRole('sanji');");action('offer-decline');assert.equal(run("reg('fifo').status"),'CANCELLED');assert.equal(run("offerUser(s.offer)"),'nami');run("setRole('nami');");action('offer-accept');assert.equal(run("reg('fifo').status"),'APPROVED');assert.equal(run("approved(event('fifo'))"),1);
 });
 await test('multiple released events keep independent reserved offers',()=>{
  run("s=initial();render();for(const id of ['multi-a','multi-b']){s.events.push({...seedEvents[0],id,capacity:1,baseOccupied:0,coorganizers:[]});s.regs[id+':zoro']={status:'APPROVED'};s.regs[id+':sanji']={status:'WAITLISTED'};}setRole('admin');suspendUser('zoro','多場示例');");assert.equal(run("reserved(event('multi-a'))"),1);assert.equal(run("reserved(event('multi-b'))"),1);
 });
 await test('option names can be edited and are audited',()=>{
  run("s=initial();setRole('admin');screen='admin/options';render();");submit('admin-option-edit-form',{target:'categories/c0',name:'戶外活動'});assert.equal(run("s.options.categories[0].name"),'戶外活動');assert.ok(run("event('sail').cats.includes('戶外活動')"));assert.equal(run('s.audit[0].action'),'修改選項');
 });
 console.log(JSON.stringify({accountAdminChecks:'passed',cases:checks,browserValidation:'not performed'}));
}
main().catch(error=>{console.error(error);process.exitCode=1;});
