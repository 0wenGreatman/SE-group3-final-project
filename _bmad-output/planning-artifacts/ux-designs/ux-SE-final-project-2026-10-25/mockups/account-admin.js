'use strict';
// Offline demonstration only. SHA-256 here avoids storing entered plaintext;
// it is not production password storage, authorization, or an email service.
function accountAdminInitial(){
 const users={};
 for(const [id,name] of Object.entries({zoro:'索隆',luffy:'魯夫',sanji:'香吉士',nami:'娜美',admin:'平台管理員'})) users[id]={id,nickname:name,realName:name+'（虛構）',email:id+'@example.com',gender:'其它',birthday:'2000-01-01',verified:true,suspended:false,seed:true};
 return {users,extraOffers:[],reports:[{id:'R-001',kind:'event',target:'workshop',reporter:'sanji',reason:'內容疑慮（示例）',description:'請協助核對活動介紹是否符合平台規範。',status:'待處理',result:''}],audit:[],options:{categories:['戶外','聚會','工作坊','運動','讀書會'].map((name,i)=>({id:'c'+i,name,active:true})),reasons:['內容疑慮','不當內容','其他'].map((name,i)=>({id:'r'+i,name,active:true}))},returnTo:'',verificationUser:'',adminEvent:'sail',adminUser:'luffy',adminFeedback:''};
}
function ensureAccountAdmin(){
 if(!s.users)Object.assign(s,accountAdminInitial());
 for(const [id,u] of Object.entries(s.users))people[id]=u.nickname;
 for(const e of s.events){e.originalOwner ||= e.owner;e.coorganizers ||= e.id==='sail'?['nami']:[];}
 s.audit ||= [];s.reports ||= [];s.reviewCounter ||= 0;s.extraOffers ||= [];
 for(const review of s.reviews)if(!review.id)review.id='review-'+(++s.reviewCounter);
}
function memberActive(id=s.role){const u=s.users?.[id];return !!u&&u.verified&&!u.suspended;}
function organizer(e,id=s.role){return !!e&&memberActive(id)&&(e.owner===id||e.coorganizers?.includes(id));}
function isAdmin(){return s.role==='admin'&&memberActive();}
function eventWritable(e){return !!e&&!e.takenDown&&!e.cancelled;}
function allOffers(){return[s.offer,...(s.extraOffers||[])].filter(Boolean);}
function offerUser(offer){return offer.user||'zoro';}
function activeOffer(offer){return offer.status==='ACTIVE'&&now()<new Date(offer.expires);}
function processAutoWaitlist(e){
 if(!e?.published||!eventWritable(e)||e.mode==='Invitation-only'||now()>=new Date(+date(e.start)-86400000))return;
 const waiters=Object.entries(s.regs).filter(([key,r])=>key.startsWith(e.id+':')&&r.status==='WAITLISTED').sort((a,b)=>String(a[1].applied||'').localeCompare(String(b[1].applied||'')));
 for(const [key] of waiters){if(free(e)<=0)break;const user=key.slice(e.id.length+1);if(!memberActive(user)||e.owner===user||e.coorganizers?.includes(user)||allOffers().some(o=>o.event===e.id&&offerUser(o)===user&&activeOffer(o)))continue;
  const midnight=new Date(e.start.slice(0,10)+'T00:00:00+08:00'),offer={id:'offer-'+Date.now()+'-'+Math.random(),event:e.id,user,status:'ACTIVE',kind:'auto',expires:new Date(Math.min(+now()+43200000,+midnight)).toISOString()};
  if(!s.offer||!activeOffer(s.offer)){if(s.offer&&!s.extraOffers.includes(s.offer))s.extraOffers.push(s.offer);s.offer=offer;}else s.extraOffers.push(offer);
  notify(user,`${e.title}：收到遞補邀請，已保留一席；請於期限內接受。`,e.id);audit('自動遞補發邀',e.id,'依原報名時間邀請 '+accountName(user),'system');
 }
}
function expireOffers(){
 const released=new Set();for(const offer of allOffers())if(offer.status==='ACTIVE'&&now()>=new Date(offer.expires)){offer.status='EXPIRED';const r=reg(offer.event,offerUser(offer));if(r?.status==='WAITLISTED'){r.status='CANCELLED';r.reason='遞補邀請到期，已退出候補';}released.add(offer.event);}
 for(const id of released)processAutoWaitlist(event(id));
}
function memberOfferPanels(){
 return allOffers().filter(o=>offerUser(o)===s.role&&activeOffer(o)).map(o=>{const e=event(o.event);if(!e)return '';if(!eventWritable(e)||!canAccess(e))return '<section class="panel"><p class="note">活動目前無法接受加入邀請，原有效期限持續計算；相關紀錄保留。</p></section>';
 return `<section class="panel"><h2>你有一份遞補邀請</h2><p>${esc(e.title)} · 已保留 1 席</p><p>接受期限：${fmt(new Date(o.expires))}（台灣時間）</p><p class="note">本人接受後才正式核准；拒絕或到期將退出候補並失去原順位。</p><div class="actions">${btn('接受並加入','offer-accept','primary',`data-offer="${esc(o.id||'legacy')}"`)}${btn('拒絕邀請並退出候補','offer-decline','',`data-offer="${esc(o.id||'legacy')}"`)}</div></section>`;}).join('');
}
function resolveMemberOffer(action,id){
 const offer=allOffers().find(o=>(id?String(o.id||'legacy')===id:true)&&offerUser(o)===s.role&&activeOffer(o));
 if(!offer)return toast('邀請已到期或目前無法操作。');const e=event(offer.event),r=reg(e.id);
 if(!memberActive()||!eventWritable(e)||!canAccess(e)||!beforeCheck(e)||r?.status!=='WAITLISTED')return toast('活動或加入流程目前不可操作。');
 const accepted=action==='offer-accept';offer.status=accepted?'ACCEPTED':'DECLINED';r.status=accepted?'APPROVED':'CANCELLED';r.reason=accepted?'本人已接受遞補邀請':'拒絕遞補邀請，已退出候補並失去原順位';notify(s.role,`${e.title}：${r.reason}`,e.id);if(!accepted)processAutoWaitlist(e);render();toast(r.reason);
}
function activeCategories(){return s.options.categories.filter(o=>o.active).map(o=>o.name);}
function accountName(id){return id==='system'?'系統':s.users[id]?.nickname||people[id]||'會員';}
function waitlistPosition(e,id){return Object.entries(s.regs).filter(([key,r])=>key.startsWith(e.id+':')&&r.status==='WAITLISTED').sort((a,b)=>String(a[1].applied||'').localeCompare(String(b[1].applied||''))).findIndex(([key])=>key===e.id+':'+id)+1;}
function authGate(){
 if(s.role==='guest')return `<div class="panel empty"><h2>登入後繼續操作</h2><p>已有帳號可登入；第一次使用請先註冊。</p><div class="actions">${link('登入','login','button primary')}${link('建立帳號','signup')}</div></div>`;
 if(memberActive())return `<div class="panel empty"><h2>目前帳號沒有此項權限</h2><p>請返回有權使用的操作頁面。</p>${link('回公開探索','explore')}</div>`;
 const u=s.users[s.role];return `<div class="panel empty"><h2>${u?.suspended?'帳號目前已停權':'請先完成 Email 驗證'}</h2><p>${u?.suspended?'目前不能建立、報名、填寫調查或執行管理操作。恢復後不會自動恢復已取消報名。':'驗證完成後才能執行會員操作；仍可瀏覽公開活動。'}</p>${!u?.suspended?link('前往模擬驗證','verify','button primary'):''}${link('回公開探索','explore')}</div>`;
}
function rememberReturn(route){s.returnTo=/^(event|checkin|poll|poll-results|poll-manage|poll-edit)\/[\w-]+$/.test(route)||['create','host','room','poll','polls','poll-create','poll-results','mine','invitation','board','profile'].includes(route)?route:'explore';}
function requestLogin(route){rememberReturn(route||screen);navigate('login');}
function authError(id,message){const node=$(id);if(node){node.innerHTML=`<p class="error" role="alert">${esc(message)}</p>`;node.focus?.();}else toast(message);}
function authScreen(mode){
 const signup=mode==='signup';
 return title('ACCOUNT / 會員帳號',signup?'建立帳號，開始下一次同行':'歡迎回來',signup?'完成註冊與信箱驗證，再建立活動或報名。':'登入後將返回原本的操作。')+`<div class="auth-layout"><section class="panel auth-card"><div class="route-tabs">${link('登入','login',!signup?'active':'')}${link('註冊','signup',signup?'active':'')}</div><p class="note">離線演練：請使用虛構資料與測試密碼。內建帳號初始密碼為 <strong>Demo1234!</strong>，重設後改用新值；不會寄信或連線登入服務。</p><form id="${signup?'signup-form':'login-form'}"><div class="fields">${signup?`<label>真實姓名<input name="realName" required autocomplete="off" placeholder="請填虛構姓名"></label><label>公開暱稱<input name="nickname" required maxlength="60" autocomplete="off"><small>1～30 字，與真實姓名分開。</small></label>`:''}<label class="field-full">Email<input name="email" type="email" required autocomplete="off" value="${signup?'':'zoro@example.com'}"></label><label class="${signup?'':'field-full'}">密碼<input name="password" type="password" required autocomplete="off" ${signup?'':'value="Demo1234!"'}>${signup?'<small>15～64字，不可全空白；空格原樣保留。</small>':''}</label>${signup?`<label>確認密碼<input name="confirmPassword" type="password" required autocomplete="off"></label><label>性別<select name="gender" required><option value="">請選擇</option><option>男</option><option>女</option><option>其它</option></select></label><label>生日<input name="birthday" type="date" required><small>依目前模擬台灣日期計算，須年滿 18 歲。</small></label>`:''}</div><div id="auth-error" tabindex="-1" aria-live="polite"></div><button class="primary block" style="margin-top:20px">${signup?'建立帳號並進入驗證':'登入'}</button></form>${signup?'':`<p style="margin-top:16px">${link('忘記密碼？','forgot-password')}</p><hr><label>快速填入示範帳號<select id="demo-account"><option value="zoro">索隆｜參與者</option><option value="luffy">魯夫｜主辦人</option><option value="nami">娜美｜共同主辦</option><option value="sanji">香吉士｜會員</option><option value="admin">Admin｜平台管理員</option></select></label>`}</section><aside class="panel auth-aside"><h2>${signup?'從一場活動開始':'你的下一站，已經準備好了'}</h2><p>探索活動、協調時間、管理報名，讓一起出發更容易。</p><ul><li>公開資料只使用暱稱與介紹。</li><li>取得房間或邀請資格後，仍須另行報名。</li><li>登入成功後會重新檢查操作資格。</li></ul>${s.returnTo?'<p class="note">登入後接續原活動；不會自動送出報名或簽到。</p>':''}</aside></div>`;
}
function verificationScreen(){
 if(s.role==='guest')return authGate();
 const id=s.role,u=s.users[id];
 if(!u)return authGate();
 const v=u.verification,expired=v&&(+now()>=v.expires);
 return title('VERIFY / 信箱驗證','確認你的 Email','原型以按鈕模擬打開驗證信，不會真的寄送。')+`<section class="panel auth-card"><h2>${esc(u.email)}</h2>${u.verified?`<p class="notice">Email 已完成驗證。${u.suspended?'帳號仍為停權，驗證不會解除停權。':'可以繼續會員操作。'}</p>${link('繼續原操作',s.returnTo||'explore','button primary')}`:`<p>目前狀態：${badge(expired?'驗證連結已到期':'尚未驗證','warn')}</p><p>連結為一次性，期限 30 分鐘。${v?'有效至 '+fmt(new Date(v.expires))+'（台灣時間）':''}</p><div class="actions">${btn('模擬開啟驗證連結','verify-email','primary',`data-user="${id}"`)}${btn('模擬重寄驗證信','resend-email','',`data-user="${id}"`)}${btn('模擬連結到期','expire-email','',`data-user="${id}"`)}</div><p class="hint">重寄冷卻與限流數值尚待正式設計，本原型未模擬寄送限流。</p>`}<div id="verify-feedback" aria-live="polite"></div></section>`;
}
async function demoPasswordHash(value){
 if(!globalThis.crypto?.subtle)throw new Error('此瀏覽器不支援原型使用的密碼摘要，請用新版桌面瀏覽器。');
 const bytes=await globalThis.crypto.subtle.digest('SHA-256',new TextEncoder().encode(value));return Array.from(new Uint8Array(bytes),b=>b.toString(16).padStart(2,'0')).join('');
}
function signupValidation(f){
 const email=String(f.get('email')||'').trim().toLowerCase(),birthday=String(f.get('birthday')||''),nickname=String(f.get('nickname')||'').trim(),realName=String(f.get('realName')||'').trim();
 if(!realName||[...realName].length>50||!nickname||[...nickname].length>30)return '請填寫姓名與 1～30 字公開暱稱。';
 if(!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email))return '請填寫有效的 Email。';
 if(Object.values(s.users).some(u=>u.email.toLowerCase()===email))return '此 Email 已註冊，請改用登入。';
 if(passwordPolicy(String(f.get('password')||'')))return passwordPolicy(String(f.get('password')||''));
 if(!f.get('password')||f.get('password')!==f.get('confirmPassword'))return '密碼與確認密碼須相同。';
 if(!['男','女','其它'].includes(f.get('gender')))return '請選擇性別。';
 const birth=new Date(birthday+'T00:00:00+08:00'),parts=new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Taipei',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(now());
 const p=Object.fromEntries(parts.map(x=>[x.type,x.value])),today=`${p.year}-${p.month}-${p.day}`;
 if(!/^\d{4}-\d{2}-\d{2}$/.test(birthday)||!Number.isFinite(+birth)||birthday>today||new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Taipei',year:'numeric',month:'2-digit',day:'2-digit'}).format(birth)!==birthday)return '請填寫有效且不晚於今天的生日。';
 const age=Number(p.year)-Number(birthday.slice(0,4))-(today.slice(5)<birthday.slice(5)?1:0);
 if(age<18)return '註冊時須年滿 18 歲。';
 return '';
}
function audit(action,target,reason,operator=s.role){s.audit.unshift({id:'A-'+(s.audit.length+1),operator,action,target,reason,time:fmt(now())});}
function governanceNotify(e,text,extra=[]){
 const users=new Set([e.owner,...(e.coorganizers||[]),...extra]);
 for(const [key,r]of Object.entries(s.regs))if(key.startsWith(e.id+':')&&['PENDING','WAITLISTED','APPROVED'].includes(r.status))users.add(key.slice(e.id.length+1));
 for(const id of users)notify(id,`${e.title}：${text}`,e.id);
}
function takeDown(e,code,reason){
 if(!isAdmin()||!e||e.takenDown||!reason.trim())throw new Error('沒有管理權、活動已下架或未填原因。');
 e.takenDown=true;e.takedownCode=code;e.takedownReason=reason;e.takedownOwner=e.owner;
 audit('下架活動',e.id,reason);governanceNotify(e,'活動已下架，目前停止報名與簽到。');
}
function unfinishedOwned(id){return s.events.filter(e=>e.owner===id&&now()<date(e.end));}
function suspendUser(id,reason){
 if(!isAdmin()||id==='admin'||!s.users[id]||s.users[id].suspended||!reason.trim())throw new Error('無法執行停權，請確認目標與原因。');
 if(unfinishedOwned(id).some(e=>!e.takenDown))throw new Error('請先下架此主辦人所有未結束活動，再停權。');
 s.users[id].suspended=true;const released=new Set();
 for(const [key,r] of Object.entries(s.regs))if(key.endsWith(':'+id)&&['PENDING','WAITLISTED','APPROVED'].includes(r.status)){const e=event(key.slice(0,-id.length-1));if(e&&now()<date(e.start)){if(r.status==='APPROVED')released.add(e.id);r.status='CANCELLED';r.reason='帳號停權，原報名已取消';}}
 for(const offer of allOffers())if(offerUser(offer)===id&&activeOffer(offer)){offer.status='REVOKED';released.add(offer.event);}
 for(const eventId of released)processAutoWaitlist(event(eventId));
 audit('停權會員',id,reason);notify(id,'你的帳號已停權，目前不能執行會員操作。');
}
function eligibleSuccessors(e){return(e.coorganizers||[]).filter(id=>memberActive(id)&&!['PENDING','WAITLISTED','APPROVED'].includes(reg(e.id,id)?.status)&&!s.checks[e.id+':'+id]&&!allOffers().some(o=>o.event===e.id&&offerUser(o)===id&&activeOffer(o)));}
function reopenEvent(e,id,reason){
 if(!isAdmin()||!e?.takenDown||e.takedownCode!=='owner_suspended'||!s.users[e.takedownOwner]?.suspended||now()>=date(e.end)||!eligibleSuccessors(e).includes(id)||!reason.trim())throw new Error('不符合復開條件：須因主辦停權下架、未結束且有有效既有共同主辦。');
 const previous=e.owner;e.owner=id;e.coorganizers=e.coorganizers.filter(u=>u!==id);e.takenDown=false;e.reopened=true;
 audit('指派主辦並復開',e.id,`${accountName(previous)} → ${accountName(id)}；${reason}`);processAutoWaitlist(e);governanceNotify(e,'活動已重新開啟，沿用原訂時間與原有有效資格。',[previous]);
}
function adminScreen(tab='reports'){
 if(!isAdmin())return title('ADMIN / 平台管理','此頁僅限 Admin','目前身分沒有平台管理權。')+authGate();
 const tabs=[['reports','檢舉處理'],['events','活動管理'],['users','會員管理'],['options','分類與原因'],['audit','操作稽核']];
 let body='';
 if(tab==='events')body=adminEvents();else if(tab==='users')body=adminUsers();else if(tab==='options')body=adminOptions()+optionEditForm();else if(tab==='audit')body=adminAudit();else body=adminReports()+reviewDeletionHistory();
 return title('ADMIN / 平台管理','管理平台，讓參與更安心','所有操作都使用此分頁的虛構資料；處置後可切回會員檢查影響。')+`<div class="route-tabs" aria-label="管理功能">${tabs.map(([id,name])=>link(name,'admin/'+id,tab===id?'active':'')).join('')}${link('調查聚合統計','poll-results')}</div><div class="note">檢舉狀態與原因選項為演練示例，尚未採納為正式產品選項。</div>${s.adminFeedback?`<div class="notice" role="status">${esc(s.adminFeedback)}</div>`:''}${body}`;
}
function adminEvents(){
 const e=event(s.adminEvent)||s.events[0],candidates=eligibleSuccessors(e);
 return `<section class="panel"><h2>活動清單</h2><div class="table-wrap"><table><thead><tr><th>活動</th><th>主辦</th><th>目前狀態</th><th>操作</th></tr></thead><tbody>${s.events.map(item=>`<tr><td>${esc(item.title)}</td><td>${esc(accountName(item.owner))}</td><td>${badge(status(item))}</td><td>${btn('管理活動','admin-select-event','',`data-id="${item.id}"`)}</td></tr>`).join('')}</tbody></table></div></section><section class="panel"><h2>${esc(e.title)}</h2><p>原訂時間：${fmt(e.start)} — ${fmt(e.end)}。現任主辦：${esc(accountName(e.owner))}。</p>${e.takenDown?`<p class="note">下架原因：${esc(e.takedownReason)}。歷史與期限繼續保留。</p>`:`<form id="admin-takedown-form" data-id="${e.id}"><div class="fields"><label>處置原因<select name="code"><option value="violation">其他治理原因（不可復開）</option><option value="owner_suspended">主辦停權之前置下架</option></select></label><label>原因說明<input name="reason" required placeholder="請記錄具體原因"></label></div><button class="danger" style="margin-top:16px">確認下架活動</button></form>`}<hr><h3>指定新主辦並重新開啟</h3><p class="hint">僅因主辦停權下架、原結束時間前且有合格既有共辦時可用。同次完成指派與復開，不延長時間。</p><form id="admin-reopen-form" data-id="${e.id}"><div class="fields"><label>既有共同主辦<select name="successor" ${candidates.length?'':'disabled'}>${candidates.length?candidates.map(id=>`<option value="${id}">${esc(accountName(id))}</option>`).join(''):'<option>沒有合格共同主辦</option>'}</select></label><label>指派／復開說明<input name="reason" required></label></div><button class="primary" style="margin-top:16px" ${e.takenDown&&e.takedownCode==='owner_suspended'&&s.users[e.takedownOwner]?.suspended&&now()<date(e.end)&&candidates.length?'':'disabled'}>確認指派並復開</button></form><div id="admin-error" tabindex="-1" aria-live="polite"></div></section>`;
}
function adminUsers(){
 const id=s.adminUser,u=s.users[id]||s.users.luffy,owned=unfinishedOwned(u.id),pending=owned.filter(e=>!e.takenDown);
 return `<section class="panel"><h2>會員清單</h2><div class="table-wrap"><table><thead><tr><th>暱稱</th><th>Email（Admin 可見）</th><th>狀態</th><th>操作</th></tr></thead><tbody>${Object.values(s.users).map(x=>`<tr><td>${esc(x.nickname)}</td><td>${esc(x.email)}</td><td>${badge(x.suspended?'已停權':x.verified?'有效會員':'待驗證')}</td><td>${x.id==='admin'?'平台管理員':btn('管理會員','admin-select-user','',`data-user="${x.id}"`)}</td></tr>`).join('')}</tbody></table></div></section><section class="panel"><h2>處理會員：${esc(u.nickname)}</h2><p>真實姓名：${esc(u.realName)}　性別：${esc(u.gender)}　生日：${esc(u.birthday)}（皆為虛構示例）</p><p>未結束主辦活動 ${owned.length} 場；尚未下架 ${pending.length} 場。</p>${pending.length?`<ul>${pending.map(e=>`<li>${esc(e.title)}</li>`).join('')}</ul>`:''}<form id="admin-user-form" data-user="${u.id}"><div class="fields"><label>管理操作<select name="operation"><option value="prepare">先下架所有未結束主辦活動</option><option value="suspend">停權會員</option><option value="restore">恢復會員</option></select></label><label>原因說明<input name="reason" required></label></div><p class="hint">停權前須先完成下架；不會自動接任。恢復帳號不復開活動，也不恢復已取消報名。</p><button class="primary">確認會員處置</button></form><div id="admin-error" tabindex="-1" aria-live="polite"></div></section>`;
}
function adminReports(){return `<section class="panel"><h2>檢舉案件</h2>${s.reports.map(r=>`<form class="report-case" id="report-${r.id}" data-report="${r.id}"><div class="toolbar"><h3>${esc(r.id)} · ${r.kind==='review'?'評論':'活動'}檢舉</h3>${badge(r.status)}</div><p>目標：${esc(r.kind==='event'?event(r.target)?.title||r.target:'評論 '+r.target)}　檢舉人：${esc(accountName(r.reporter))}</p><p>${esc(r.reason)}：${esc(r.description)}</p><div class="fields"><label>處理狀態<select name="status">${['待處理','處理中','已結案'].map(v=>`<option ${r.status===v?'selected':''}>${v}</option>`).join('')}</select></label><label>處理結果<input name="result" value="${esc(r.result)}" required></label></div><button style="margin-top:12px">儲存處理結果</button></form>`).join('')||'<p>目前沒有案件。</p>'}</section><section class="panel"><h2>評論內容管理</h2>${s.reviews.filter(r=>!r.deletedByAdmin&&!r.selfDeleted).map((r,i)=>`<form class="review-moderation" id="moderate-${i}" data-review="${r.id}"><strong>${esc(event(r.event)?.title)} · ${esc(accountName(r.user))}</strong><p>${esc(r.text)}</p><label>移除原因<input name="reason" required></label><button class="danger" style="margin-top:12px">標記管理刪除並禁止本場重發</button></form>`).join('')||'<p class="muted">尚無可處理評論。完成簽到並切至已結束後，可用會員發表分享再回此處處理。</p>'}<div id="admin-error" tabindex="-1" aria-live="polite"></div></section>`;}
function adminOptions(){return `<section class="panel"><h2>活動分類與檢舉原因</h2><p class="hint">停用後不提供新選擇；既有活動分類保留原文字（本原型暫定歷史呈現）。</p>${[['categories','活動分類'],['reasons','檢舉原因']].map(([kind,label])=>`<h3>${label}</h3>${s.options[kind].map(o=>`<div class="list-item"><span>${esc(o.name)} ${badge(o.active?'啟用':'已停用')}</span>${btn(o.active?'停用':'重新啟用','admin-toggle-option','',`data-kind="${kind}" data-id="${o.id}"`)}</div>`).join('')}`).join('')}<hr><form id="admin-option-form"><div class="fields"><label>選項類別<select name="kind"><option value="categories">活動分類</option><option value="reasons">檢舉原因</option></select></label><label>選項名稱<input name="name" required></label></div><button style="margin-top:12px">新增選項</button></form><div id="admin-error" tabindex="-1" aria-live="polite"></div></section>`;}
function adminAudit(){return `<section class="panel"><h2>管理操作稽核</h2><div class="table-wrap"><table><thead><tr><th>時間（台灣）</th><th>操作者</th><th>動作／目標</th><th>原因／結果</th></tr></thead><tbody>${s.audit.map(a=>`<tr><td>${esc(a.time)}</td><td>${esc(accountName(a.operator))}</td><td>${esc(a.action)} · ${esc(a.target)}</td><td>${esc(a.reason)}</td></tr>`).join('')||'<tr><td colspan="4">尚無管理操作紀錄。</td></tr>'}</tbody></table></div></section>`;}
function optionEditForm(){return `<section class="panel"><h2>修改既有選項名稱</h2><form id="admin-option-edit-form"><div class="fields"><label>選擇既有選項<select name="target">${Object.entries(s.options).map(([kind,list])=>list.map(o=>`<option value="${kind}/${o.id}">${kind==='categories'?'分類':'原因'}：${esc(o.name)}</option>`).join('')).join('')}</select></label><label>修改後名稱<input name="name" required></label></div><p class="hint">演練規則：活動分類文字同步更新；既有檢舉案件保留提交時原因。正式歷史呈現待確認。</p><button>儲存名稱</button></form></section>`;}
function moderationResult(text){s.adminFeedback=text;render();toast(text);}
function bindAccountAdminForms(){
 $('demo-account')?.addEventListener('change',ev=>{const f=$('login-form');f.querySelector('[name="email"]').value=s.users[ev.target.value].email;f.querySelector('[name="password"]').value='Demo1234!';});
 $('signup-form')?.addEventListener('submit',async ev=>{
  ev.preventDefault();const f=new FormData(ev.target),message=signupValidation(f);if(message)return authError('auth-error',message);
  const button=ev.target.querySelector('button');if(button)button.disabled=true;
  try{const passwordHash=await demoPasswordHash(f.get('password')),email=f.get('email').trim().toLowerCase();if(Object.values(s.users).some(u=>u.email.toLowerCase()===email))throw new Error('此 Email 已註冊。');
   const id='member-'+(Object.keys(s.users).length+1);s.users[id]={id,email,nickname:f.get('nickname').trim(),realName:f.get('realName').trim(),gender:f.get('gender'),birthday:f.get('birthday'),passwordHash,verified:false,suspended:false,verification:{expires:+now()+1800000,used:false}};s.verificationUser=id;setRole(id);persist();navigate('verify');
  }catch(error){authError('auth-error',error.message);}finally{if(button)button.disabled=false;}
 });
 $('login-form')?.addEventListener('submit',async ev=>{
  ev.preventDefault();const f=new FormData(ev.target),email=String(f.get('email')||'').trim().toLowerCase(),u=Object.values(s.users).find(x=>x.email.toLowerCase()===email);const button=ev.target.querySelector('button');if(button)button.disabled=true;
  try{const version=u?.sessionVersion||0,valid=await passwordMatches(u,f.get('password'));if(u&&(s.users[u.id]!==u||(u.sessionVersion||0)!==version||canonicalEmail(u.email)!==email))throw new Error('帳號狀態已變更，請重新登入。');if(!valid)throw new Error('Email 或密碼不正確。');setRole(u.id);s.demoSessions.push({user:u.id,label:'示範登入 '+fmt(now()),version:u.sessionVersion||0,revoked:false});persist();navigate(u.suspended||!u.verified?'verify':s.returnTo||(u.id==='admin'?'admin/reports':'explore'));}catch(error){authError('auth-error',error.message);}finally{if(button)button.disabled=false;}
 });
 function adminForm(id,handler){$(id)?.addEventListener('submit',ev=>{ev.preventDefault();if(!isAdmin())return authError('admin-error','此操作僅限有效 Admin。');try{handler(new FormData(ev.target),ev.target);}catch(error){authError('admin-error',error.message);}});}
 adminForm('admin-takedown-form',(f,form)=>{if(!f.get('reason')?.trim())throw new Error('請填寫原因。');if(!confirm('下架後停止報名與簽到，公開評論將隱藏。確認下架？'))return;takeDown(event(form.dataset.id),f.get('code'),f.get('reason'));moderationResult('活動已下架，紀錄與原期限保留。');});
 adminForm('admin-reopen-form',(f,form)=>{if(!confirm('將同次指派新主辦並沿原訂時間復開，確認執行？'))return;reopenEvent(event(form.dataset.id),f.get('successor'),f.get('reason'));moderationResult('指派與復開已完成；原主辦仍維持停權。');});
 adminForm('admin-user-form',(f,form)=>{const id=form.dataset.user,reason=String(f.get('reason')||'').trim(),operation=f.get('operation');if(!reason)throw new Error('請填寫處置原因。');if(id==='admin'||!s.users[id])throw new Error('不能處置此帳號。');if(operation==='suspend'&&unfinishedOwned(id).some(e=>!e.takenDown))throw new Error('請先下架此主辦人所有未結束活動，再停權。');if(!confirm('確認執行此會員處置？操作會保留稽核。'))return;
  if(operation==='prepare'){const list=unfinishedOwned(id).filter(e=>!e.takenDown);if(!list.length)throw new Error('沒有尚需下架的未結束活動。');for(const e of list)takeDown(e,'owner_suspended',reason);}
  else if(operation==='suspend')suspendUser(id,reason);
  else if(operation==='restore'){if(!s.users[id].suspended)throw new Error('此帳號未停權。');s.users[id].suspended=false;audit('恢復會員',id,reason);notify(id,'帳號已恢復；先前取消的報名不會自動恢復。');}
  else throw new Error('不支援的處置。');moderationResult('會員處置已完成；可切換身分查看影響。');
 });
 if(isAdmin()){
  for(const r of s.reports)$('report-'+r.id)?.addEventListener('submit',ev=>{ev.preventDefault();if(!isAdmin())return;const f=new FormData(ev.target),result=String(f.get('result')||'').trim();if(!result)return toast('請填寫處理結果。');const next=f.get('status');if(!['待處理','處理中','已結案'].includes(next))return;r.status=next;r.result=result;audit('更新檢舉案件',r.id,result);moderationResult('案件處理結果已儲存。');});
  s.reviews.filter(r=>!r.deletedByAdmin&&!r.selfDeleted).forEach((r,i)=>$('moderate-'+i)?.addEventListener('submit',ev=>{ev.preventDefault();if(!isAdmin())return;const reason=String(new FormData(ev.target).get('reason')||'').trim();if(!reason)return toast('請填寫移除原因。');if(!confirm('管理刪除後，作者不能對同場再次發文。確認移除？'))return;r.deletedByAdmin=true;r.deletedReason=reason;audit('管理刪除評論',r.id,reason);moderationResult('評論已標記管理刪除；歷史保留，作者不可重發。');}));
 }
 adminForm('admin-option-form',f=>{const kind=f.get('kind'),name=String(f.get('name')||'').trim();if(!['categories','reasons'].includes(kind)||!name)throw new Error('請填寫有效選項。');if(s.options[kind].some(o=>o.name===name))throw new Error('此選項名稱已存在。');s.options[kind].push({id:kind+'-'+Date.now(),name,active:true});audit('新增選項',kind,name);moderationResult('選項已新增。');});
 adminForm('admin-option-edit-form',f=>{const [kind,id]=String(f.get('target')||'').split('/'),name=String(f.get('name')||'').trim(),item=s.options[kind]?.find(o=>o.id===id);if(!item||!name)throw new Error('請選擇有效選項並填名稱。');if(s.options[kind].some(o=>o.id!==id&&o.name===name))throw new Error('此選項名稱已存在。');const previous=item.name;item.name=name;if(kind==='categories'){for(const e of s.events)e.cats=e.cats.map(c=>c===previous?name:c);filters.cats=filters.cats.map(c=>c===previous?name:c);}audit('修改選項',kind,previous+' → '+name);moderationResult('選項名稱已更新。');});
}
function handleAccountAction(action,b){
 if(action==='logout'){rememberReturn(screen);setRole('guest');navigate('login');render();toast('已登出。');return true;}
 if(['verify-email','resend-email','expire-email'].includes(action)){
  const id=b.dataset.user,u=s.users[id];if(!u||id!==s.role)return true;
  if(action==='resend-email'&&!u.verified){u.verification={expires:+now()+1800000,used:false};toast('已模擬重寄，新連結有效 30 分鐘。');}
  else if(action==='expire-email'&&!u.verified)u.verification.expires=+now();
  else if(action==='verify-email'){if(u.verified||u.verification?.used){toast('此帳號已驗證；一次性連結不能重複使用。');return true;}if(!u.verification||+now()>=u.verification.expires){toast('驗證連結已到期，請模擬重寄。');return true;}u.verification.used=true;u.verified=true;toast('Email 驗證完成；未解除任何原有停權。');}
  persist();render();return true;
 }
 if(action.startsWith('admin-')){
  if(!isAdmin()){toast('此操作僅限有效 Admin。');return true;}
  if(action==='admin-select-event'){s.adminEvent=b.dataset.id;s.adminFeedback='';render();}
  if(action==='admin-select-user'){s.adminUser=b.dataset.user;s.adminFeedback='';render();}
  if(action==='admin-toggle-option'){const kind=b.dataset.kind,o=s.options[kind]?.find(v=>v.id===b.dataset.id);if(o&&confirm('確認變更此選項的啟用狀態？')){o.active=!o.active;audit(o.active?'啟用選項':'停用選項',kind,o.name);moderationResult('選項狀態已更新；歷史活動文字保留。');}}
  persist();return true;
 }
 return false;
}
