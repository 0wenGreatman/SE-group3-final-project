'use strict';
// Offline UX model only: mailbox, source throttling and session revocation are simulated.
const profileCities=['臺北市','新北市','桃園市','臺中市','臺南市','高雄市','基隆市','新竹市','嘉義市','新竹縣','苗栗縣','彰化縣','南投縣','雲林縣','嘉義縣','屏東縣','宜蘭縣','花蓮縣','臺東縣','澎湖縣','金門縣','連江縣','其他地區'];
const resetResponse='若此信箱符合重設條件，將寄送密碼重設信，請查看收件匣。';
let credentialPreflight=Promise.resolve();
function ensureProfileRecovery(){
 s.credentials ||= [];s.demoMail ||= [];s.recoveryRequests ||= [];s.demoSessions ||= [];s.credentialSequence ||= {};s.mailCounter ||= 0;
 for(const u of Object.values(s.users)){u.bio ??= '';u.city ??= '';u.sessionVersion ||= 0;}
}
function canonicalEmail(value){return String(value||'').trim().toLowerCase();}
function validEmail(value){return [...value].length<=254&&/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value);}
function passwordPolicy(value){const n=[...String(value||'')].length;return n>=15&&n<=64&&/\S/u.test(value)?'':'新密碼須為 15～64 字，不可全為空白；空格會原樣保留。';}
async function passwordMatches(u,value){return !!u&&(u.passwordHash?await demoPasswordHash(value)===u.passwordHash:u.seed&&value==='Demo1234!');}
function profileText(value,max,required=false,multi=false){const v=String(value||'').replace(/\r\n?/g,'\n').trim();if((required&&!v)||[...v].length>max||/[\u0000-\u0008\u000B\u000C\u000E-\u001F\u007F]/u.test(v)||(!multi&&v.includes('\n')))throw new Error(`請填寫${required?'1':'0'}～${max} 字有效${multi?'文字':'單行文字'}。`);return v;}
function taipeiDay(){const p=Object.fromEntries(new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Taipei',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(now()).map(v=>[v.type,v.value]));return `${p.year}-${p.month}-${p.day}`;}
function validBirthday(v){if(!/^\d{4}-\d{2}-\d{2}$/.test(v)||v<'0001-01-01'||v>taipeiDay())return false;const d=new Date(v+'T00:00:00+08:00');return Number.isFinite(+d)&&new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Taipei',year:'numeric',month:'2-digit',day:'2-digit'}).format(d)===v;}
function assertOwnAccount(expected=s.role){if(!memberActive()||s.role!==expected)throw new Error('請先以原本的有效會員登入，再重新操作。');return s.users[s.role];}
function onlyFields(f,allowed){for(const [key] of f)if(!allowed.includes(key))throw new Error('包含不可由本人修改的欄位。');}
function revokeCredentials(user,purposes){for(const c of s.credentials)if(c.user===user&&purposes.includes(c.purpose)&&!c.used)c.revoked=true;}
function beginCredentialRequest(user,purpose){const key=user+':'+purpose;return s.credentialSequence[key]=(s.credentialSequence[key]||0)+1;}
async function issueCredential(user,purpose,email,sequence=beginCredentialRequest(user,purpose)){
 const u=s.users[user],version=u.sessionVersion,currentEmail=u.email;
 const bytes=new Uint8Array(24);globalThis.crypto.getRandomValues(bytes);const token=Array.from(bytes,b=>b.toString(16).padStart(2,'0')).join('');
 const digest=await demoPasswordHash(token);if(s.credentialSequence[user+':'+purpose]!==sequence)throw new Error('已有較新的申請，請使用最新信件。');if(s.users[user]!==u||u.sessionVersion!==version||u.email!==currentEmail)throw new Error('帳號狀態已變更，請重新操作。');revokeCredentials(user,[purpose]);
 const c={user,purpose,email,digest,expires:+now()+1800000,used:false,revoked:false};s.credentials.push(c);
 s.demoMail.unshift({id:'mail-'+(++s.mailCounter),to:email,kind:purpose,credentialDigest:digest,expires:c.expires,route:`${purpose==='reset'?'reset-password':'confirm-email'}/${token}`,sent:fmt(now()),failed:false});return c;
}
async function findCredential(token,purpose){const digest=await demoPasswordHash(token);return s.credentials.find(c=>c.digest===digest&&c.purpose===purpose);}
function credentialValid(c,purpose){const u=c&&s.users[c.user];return !!u&&c.purpose===purpose&&!c.used&&!c.revoked&&+now()<c.expires&&u.verified&&(purpose==='reset'?canonicalEmail(u.email)===canonicalEmail(c.email):memberActive(c.user)&&canonicalEmail(u.email)===canonicalEmail(c.oldEmail));}
function publicProfile(id){
 const u=s.users[id];if(!u)return title('PROFILE / 公開介紹','找不到這位會員','請從活動主辦人或貼文作者的入口開啟。');
 // Deliberate projection: never serialize private registration fields into public HTML.
 return title('PROFILE / 公開介紹','認識 '+esc(u.nickname),'這是訪客也能看到的公開內容。',id===s.role?link('編輯我的資料','profile','button primary'):'')+`<section class="panel profile-card"><div class="profile-avatar" aria-hidden="true">${esc([...u.nickname][0])}</div><h2>${esc(u.nickname)}</h2><p class="muted">${esc(u.city||'尚未填寫縣市')}</p><p class="profile-bio">${esc(u.bio||'這位夥伴還沒留下自我介紹。')}</p></section>`;
}
function profileScreen(){
 if(!memberActive())return authGate();const u=s.users[s.role];
 return title('MY PROFILE / 個人資料','讓夥伴認識你','公開介紹與私人帳號資料分開維護。',link('預覽公開 Profile','profile/'+u.id))+`<div class="profile-layout"><div><section class="panel"><h2>公開 Profile</h2><p class="hint">以下三項可由你修改，訪客也能查看。真實姓名與登入資料不會出現在公開頁。</p><form id="profile-form"><div class="fields"><label>暱稱<input name="nickname" required maxlength="60" value="${esc(u.nickname)}"><small>必填，1～30 字</small></label><label>所在地<select name="city"><option value="">不公開縣市</option>${profileCities.map(v=>`<option ${u.city===v?'selected':''}>${v}</option>`).join('')}</select><small>選填，只到縣市</small></label><label class="field-full">自我介紹<textarea name="bio" maxlength="200">${esc(u.bio)}</textarea><small>選填，最多 100 字，可清空</small></label></div><button class="primary">儲存公開介紹</button></form></section><section class="panel"><h2>私人帳號資料</h2><p class="hint">本人與 Admin 可依權限查看。主辦團隊僅能於所管理活動查看報名者的姓名、Email、性別，不能查看生日或代改資料。</p><form id="real-name-form"><label>真實姓名<input name="realName" required value="${esc(u.realName)}"><small>本人可修改，1～50 字；不公開</small></label><button style="margin-top:12px">儲存姓名</button></form><hr><dl><dt>目前登入 Email</dt><dd>${esc(u.email)}</dd><dt>性別</dt><dd>${esc(u.gender)} · 需 Admin 協助</dd><dt>生日</dt><dd>${esc(u.birthday)} · 需 Admin 協助</dd></dl><p class="note">需要更正性別或生日時，請透過既有聯絡管道聯繫平台管理員，說明需更正的欄位與原因。Admin 核對後更正並留存操作紀錄。本原型未新增客服工單或證件上傳。</p></section><section class="panel"><h2>更換登入 Email</h2><p>新信箱驗證成功前，仍使用目前 Email 登入；帳號、活動及報名關係維持同一份。</p><form id="email-change-form"><div class="fields"><label>目前密碼<input name="currentPassword" type="password" required autocomplete="current-password"></label><label>新 Email<input name="email" type="email" required autocomplete="off"></label></div><button style="margin-top:16px">寄送新信箱驗證信</button></form>${s.credentials.some(c=>c.user===u.id&&credentialValid(c,'email'))?'<p class="notice">新信箱待驗證；目前登入信箱尚未切換。</p>':''}</section><div id="profile-error" tabindex="-1" aria-live="polite"></div><p id="profile-feedback" role="status">${esc(s.profileFeedback||'')}</p></div><aside class="panel"><h2>誰可以修改？</h2><ul><li>本人：暱稱、自介、縣市、真實姓名。</li><li>本人通過驗證：登入 Email。</li><li>Admin 協助：性別、生日。</li><li>密碼遺忘：先登出，再從登入頁申請重設。</li></ul>${link('查看模擬收件匣','demo-mailbox')}</aside></div>`;
}
function recoveryScreen(mode,token=''){
 if(mode==='forgot-password')return title('RECOVERY / 忘記密碼','重新找回登入的方式','請輸入目前已驗證的登入 Email。')+`<section class="panel auth-card">${s.role!=='guest'?'<p class="note">此流程由未登入者使用，請先登出。</p>'+btn('登出','logout'):s.resetRequested?`<p class="notice" role="status">${resetResponse}</p><p>連結為一次性，寄出後 30 分鐘到期。若仍未收到，可稍後重試；無法收取目前信箱者，本期未提供其他恢復方式。</p>${btn('重新申請','reset-request-again')}`:`<form id="forgot-password-form"><label>登入 Email<input name="email" type="email" required autocomplete="email"></label><button class="primary" style="margin-top:16px">寄送重設連結</button></form>`}<div id="recovery-error" tabindex="-1" aria-live="polite"></div><hr>${link('返回登入','login')} ${link('原型工具：模擬收件匣','demo-mailbox')}</section>`;
 if(mode==='reset-complete')return title('RECOVERY / 完成','密碼已更新','請使用目前登入 Email 與新密碼重新登入。')+`<section class="panel auth-card"><p class="notice">原登入工作階段、其他重設連結與待完成的 Email 變更連結已撤銷。重設不解除停權，也不改變活動與報名關係。</p>${link('返回登入','login','button primary')}${link('原型工具：查看工作階段','demo-mailbox')}</section>`;
 const email=mode==='confirm-email';
 return title(email?'EMAIL / 信箱變更':'RECOVERY / 設定新密碼',email?'確認切換登入信箱':'設定新的登入密碼','連結開啟不會消耗；提交時重新檢查期限與資格。')+`<section class="panel auth-card"><p class="hint">${email?'確認後才正式切換，並通知舊信箱。':'新密碼須為 15～64 字，可用中文、符號及空格，不可全為空白，且不可與目前密碼相同。'}</p><p id="credential-status" role="status">正在檢查連結…</p><form hidden id="${email?'confirm-email-form':'reset-password-form'}" data-token="${esc(token)}">${email?'':`<div class="fields"><label>新密碼<input name="password" type="password" required autocomplete="new-password"></label><label>確認新密碼<input name="confirmPassword" type="password" required autocomplete="new-password"></label></div>`}<button class="primary" style="margin-top:16px">${email?'確認切換 Email':'確認重設密碼'}</button></form><div id="recovery-error" tabindex="-1" aria-live="polite"></div><hr>${link('連結失效？重新申請',email?'profile':'forgot-password')}${link('返回登入','login')}</section>`;
}
function demoMailbox(){
 return title('PROTOTYPE TOOL / 模擬收件匣','信件與工作階段演練','這是離線測試工具，顯示各測試帳號的虛構信件；正式產品不提供此跨帳號收件匣。')+`<section class="panel"><p class="note">不會真的寄信、撤銷其他裝置登入或以來源 IP 限流。演練限流採每信箱 60 秒、同一模擬來源 10 分鐘最多 5 次，僅為暫定測試數值。請勿輸入真實資料。</p><div class="actions">${btn(s.demoDeliveryFailure?'關閉模擬寄送失敗':'開啟模擬寄送失敗','demo-mail-failure')}${btn('模擬前進 30 分鐘','demo-clock-30')}${link('申請忘記密碼','forgot-password')}${link('我的資料','profile')}</div><div id="mail-feedback" role="status"></div></section><section class="panel"><h2>虛構信件</h2>${s.demoMail.map(m=>`<article class="mail-item"><p><strong>${esc({reset:'密碼重設信',email:'新信箱驗證信',notice:'帳號變更通知'}[m.kind])}</strong> · ${esc(m.sent)}</p><p>收件：${esc(m.to)}${m.failed?' · 模擬寄送失敗':''}</p>${m.route?`<p class="small">有效至：${m.expires?fmt(new Date(m.expires)):'請開啟後確認'}（台灣） · ${esc(mailboxLinkStatus(m))}</p>`:''}${m.route&&!m.failed?link('模擬開啟信中連結',m.route):`<p>${esc(m.text||'本次未送出，請稍後重新申請。')}</p>`}</article>`).join('')||'<p>尚無信件。</p>'}</section><section class="panel"><h2>模擬登入工作階段</h2><p class="hint">用來觀察重設後既有登入失效；上方「模擬身分」是測試工具，仍可切換。</p>${s.demoSessions.map(x=>`<p>${esc(accountName(x.user))} · ${esc(x.label)} · ${badge(x.revoked?'已撤銷':'有效')}</p>`).join('')||'<p>請先從一般登入頁登入以建立示範工作階段。</p>'}</section>`;
}
function adminCorrection(){
 if(!isAdmin())return '';const u=s.users[s.adminUser]||s.users.luffy;
 return `<section class="panel"><h2>協助更正性別／生日</h2><p>目標：${esc(u.nickname)}。勾選需修改的欄位；未勾選的資料維持原值。不能代設密碼或代換 Email。</p><form id="admin-profile-form" data-user="${esc(u.id)}"><div class="checks"><label><input name="fields" type="checkbox" value="gender">更正性別</label><label><input name="fields" type="checkbox" value="birthday">更正生日</label></div><div class="fields" style="margin-top:16px"><label>性別<select name="gender" disabled>${['男','女','其它'].map(v=>`<option ${u.gender===v?'selected':''}>${v}</option>`).join('')}</select></label><label>生日<input name="birthday" type="date" disabled value="${esc(u.birthday)}"></label><label class="field-full">更正說明<textarea name="reason" required placeholder="1～500字，記錄原因，勿抄錄完整敏感資料"></textarea></label></div><p class="note">生日更正為未滿 18 歲，不會自動停權、取消報名或清除驗證；是否停權須另走既有治理流程。</p><button class="primary">確認更正選取欄位</button></form><div id="correction-error" tabindex="-1" aria-live="polite"></div><p role="status">${esc(s.correctionFeedback?.user===u.id?s.correctionFeedback.message:'')}</p></section>`;
}
function changeNotice(email,text){s.demoMail.unshift({id:'mail-'+(++s.mailCounter),to:email,kind:'notice',text,failed:!!s.demoDeliveryFailure,sent:fmt(now())});}
function profileSuccess(message){s.profileFeedback=message;ensureAccountAdmin();renderIdentity();const feedback=$('profile-feedback');if(feedback)feedback.textContent=message;persist();toast(message);}
function mailboxLinkStatus(m){
 if(!m.route)return '';const c=s.credentials.find(x=>x.digest===m.credentialDigest);if(!c)return '請開啟後檢查連結';if(c.used)return '已使用';if(c.revoked)return '已撤銷／已被新連結取代';if(+now()>=c.expires)return '已到期';return credentialValid(c,c.purpose)?'可使用':'已失效';
}
async function preflightCredential(node,purpose,token,expectedRoute){
 const c=await findCredential(token,purpose);if(screen!==expectedRoute||$(node.id)!==node)return;
 const valid=credentialValid(c,purpose)&&!(purpose==='email'&&Object.values(s.users).some(u=>u.id!==c.user&&canonicalEmail(u.email)===canonicalEmail(c.email)));
 node.hidden=!valid;const button=node.querySelector('button');if(button)button.disabled=!valid;
 const status=$('credential-status');if(status)status.textContent=valid?'連結有效；請於期限內完成。':'連結無效、已使用、已撤銷或已到期，請從下方重新申請。';
}
function bindProfileRecovery(){
 const boundActor=s.role;
 for(const [id,purpose] of [['reset-password-form','reset'],['confirm-email-form','email']]){const node=$(id);if(node)credentialPreflight=preflightCredential(node,purpose,node.dataset.token,screen);}
 for(const checkbox of document.querySelectorAll('#admin-profile-form [name="fields"]'))checkbox.addEventListener('change',()=>{const input=$('admin-profile-form')?.querySelector(`[name="${checkbox.value}"]`);if(input)input.disabled=!checkbox.checked;});
 function form(id,error,fn){$(id)?.addEventListener('submit',async ev=>{ev.preventDefault();const button=ev.target.querySelector('button');if(button)button.disabled=true;try{await fn(new FormData(ev.target),ev.target);}catch(e){authError(error,e.message);}finally{persist();if(button)button.disabled=false;}});}
 form('profile-form','profile-error',f=>{const u=assertOwnAccount(boundActor);onlyFields(f,['nickname','bio','city']);const nickname=profileText(f.get('nickname'),30,true),bio=profileText(f.get('bio'),100,false,true),city=String(f.get('city')||'');if(city&&!profileCities.includes(city))throw new Error('請選擇有效縣市。');Object.assign(u,{nickname,bio,city});profileSuccess('公開介紹已儲存，可預覽訪客看到的內容。');});
 form('real-name-form','profile-error',f=>{const u=assertOwnAccount(boundActor);onlyFields(f,['realName']);u.realName=profileText(f.get('realName'),50,true);profileSuccess('真實姓名已儲存；公開 Profile 不顯示此欄位。');});
 form('email-change-form','profile-error',async f=>{
  onlyFields(f,['currentPassword','email']);const u=assertOwnAccount(boundActor),actor=s.role,version=u.sessionVersion,oldEmail=u.email,email=canonicalEmail(f.get('email'));
  if(!validEmail(email)||email===canonicalEmail(oldEmail)||Object.values(s.users).some(x=>canonicalEmail(x.email)===email))throw new Error('請填寫不同於目前、有效且未被使用的新 Email。');
  const sequence=beginCredentialRequest(u.id,'email');if(!await passwordMatches(u,f.get('currentPassword')))throw new Error('目前密碼不正確。');
  if(s.role!==actor||!memberActive()||u.email!==oldEmail||u.sessionVersion!==version)throw new Error('帳號狀態已變更，請重新操作。');
  if(s.demoDeliveryFailure){changeNotice(email,'新信箱驗證信模擬寄送失敗，尚未切換 Email。');throw new Error('模擬寄送失敗，原 Email 維持，請稍後再試。');}
  const c=await issueCredential(u.id,'email',email,sequence);c.oldEmail=oldEmail;profileSuccess('已寄送新信箱驗證信（模擬），30 分鐘內驗證；舊信箱仍可登入。');
 });
 form('forgot-password-form','recovery-error',async f=>{
  if(s.role!=='guest')throw new Error('請先登出再申請。');const email=canonicalEmail(f.get('email'));if(!validEmail(email))throw new Error('請填寫有效的 Email。');
  const time=+now(),recent=s.recoveryRequests.filter(r=>r.time>time-600000),limited=recent.length>=5||recent.some(r=>r.email===email&&time-r.time<60000);s.recoveryRequests.push({email,time});
  const u=Object.values(s.users).find(x=>canonicalEmail(x.email)===email&&x.verified);
  if(!limited&&u){if(s.demoDeliveryFailure){s.demoMail.unshift({id:'mail-'+(++s.mailCounter),to:email,kind:'reset',failed:true,sent:fmt(now())});}else try{await issueCredential(u.id,'reset',u.email);}catch{/* Account changes never alter the generic response. */}}
  s.resetRequested=true;render();
 });
 form('reset-password-form','recovery-error',async(f,node)=>{
  const c=await findCredential(node.dataset.token,'reset');if(!credentialValid(c,'reset'))throw new Error('連結無效、已使用或已到期，請重新申請。');
  const password=String(f.get('password')||''),error=passwordPolicy(password);if(error)throw new Error(error);if(password!==f.get('confirmPassword'))throw new Error('兩次密碼須完全相同。');const u=s.users[c.user];
  if(await passwordMatches(u,password))throw new Error('新密碼不可與目前密碼相同。');const hash=await demoPasswordHash(password);
  if(!credentialValid(c,'reset'))throw new Error('連結無效、已使用或已到期，請重新申請。');
  c.used=true;u.passwordHash=hash;u.seed=false;u.sessionVersion++;revokeCredentials(u.id,['reset','email']);for(const x of s.demoSessions)if(x.user===u.id)x.revoked=true;
  audit('重設密碼完成',u.id,'密碼已更新，撤銷既有登入與未完成信箱變更','system');changeNotice(u.email,'密碼已重設；如非本人操作，請聯繫平台管理員。通知不含密碼。');
  setRole('guest');s.resetRequested=false;s.returnTo='';persist();navigate('reset-complete');
 });
 form('confirm-email-form','recovery-error',async(f,node)=>{
  const c=await findCredential(node.dataset.token,'email');if(!credentialValid(c,'email')||Object.values(s.users).some(u=>u.id!==c.user&&canonicalEmail(u.email)===canonicalEmail(c.email)))throw new Error('連結無效、已到期或新信箱已被使用；原 Email 維持，請重新申請。');
  const u=s.users[c.user],oldEmail=u.email;c.used=true;u.email=c.email;revokeCredentials(u.id,['reset','email']);changeNotice(oldEmail,'登入 Email 已完成變更；如非本人操作，請聯繫平台管理員。');audit('變更 Email 完成',u.id,'新信箱驗證完成；已通知舊信箱','system');s.profileFeedback='Email 已切換，帳號及活動關係保留。';persist();navigate(s.role===u.id?'profile':'login');toast('Email 已切換；請使用新信箱登入。');
 });
 form('admin-profile-form','correction-error',(f,node)=>{
  if(!isAdmin())throw new Error('僅限有效 Admin。');const u=s.users[node.dataset.user],fields=[...new Set(f.getAll('fields'))],reason=profileText(f.get('reason'),500,true,true);if(!u||!fields.length||fields.some(v=>!['gender','birthday'].includes(v)))throw new Error('請選擇需更正的欄位。');
  const changes={};if(fields.includes('gender')){if(!['男','女','其它'].includes(f.get('gender')))throw new Error('請選擇有效性別。');changes.gender=f.get('gender');}if(fields.includes('birthday')){if(!validBirthday(String(f.get('birthday')||'')))throw new Error('生日須為有效日期且不得晚於今天。');changes.birthday=f.get('birthday');}
  if(!confirm('確認更正選取欄位？將通知本人並保留原因，其他帳號狀態不變。'))return;Object.assign(u,changes);audit('更正會員資料',u.id,fields.map(v=>v==='gender'?'性別':'生日').join('、')+'；'+reason);notify(u.id,'Admin 已協助更正 '+fields.map(v=>v==='gender'?'性別':'生日').join('、')+'；如有疑問請聯繫平台管理員。');s.correctionFeedback={user:u.id,message:'已更正並留存稽核、通知本人；未自動變更帳號資格。'};render();
 });
}
function handleProfileRecovery(action){
 if(action==='reset-request-again'){s.resetRequested=false;navigate('forgot-password');return true;}
 if(action==='demo-mail-failure'){s.demoDeliveryFailure=!s.demoDeliveryFailure;render();toast(s.demoDeliveryFailure?'已開啟模擬寄送失敗。':'已恢復模擬寄送。');return true;}
 if(action==='demo-clock-30'){s.customTime=new Date(+now()+1800000).toISOString();s.phase='custom';render();toast('全站模擬時間已前進 30 分鐘；所有期限依新時間判定。');return true;}
 return false;
}
