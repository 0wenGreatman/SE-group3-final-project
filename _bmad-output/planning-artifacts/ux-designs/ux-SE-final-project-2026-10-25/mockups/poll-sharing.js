'use strict';
// v0.3: browser-local survey and sharing flows. These are not backend services.
function ensurePollSharing(){
 if(!s.polls)s.polls={seed:{id:'seed',creator:'luffy',title:'哪個時段方便一起出海？',description:'先選出大家可參與的時段，再決定活動時間。',dates:['2026-11-14','2026-11-15','2026-11-16'].map(day=>({day,start:'09:00',end:'11:00'})),deadline:'2026-11-11T18:00',access:'Public',code:'',invitedIds:[],invites:{},opened:true,replies:s.pollReplies||{},seed:true}};
 s.pollReplies=s.polls.seed.replies;s.pollCounter ||= 0;s.activePoll ||= 'seed';s.pollForms ||= {};s.roomAllocations ||= {'024680':'event:room'};s.reviewDrafts ||= {};s.reviewRatings ||= {};s.reviewEditing ||= '';
 for(const e of s.events)if(e.code)s.roomAllocations[e.code] ||= 'event:'+e.id;
 for(const [user,d] of Object.entries(s.drafts))if(d?.code&&!d.published)s.roomAllocations[d.code] ||= 'event-draft:'+user;
 if(s.draft?.code&&!s.draft.published)s.roomAllocations[s.draft.code] ||= 'event-draft:'+s.role;
 for(const p of Object.values(s.polls))if(p.code)s.roomAllocations[p.code] ||= 'poll:'+p.id;
}
function currentPoll(id=s.activePoll||'seed'){return s.polls?.[id];}
function activatePoll(id){if(s.activePoll!==id){s.activePoll=id;selectedSlots=new Set(currentPoll(id)?.replies[s.role]||[]);}}
function pollClosed(p=currentPoll()){return !p||now()>=date(p.deadline);}
function pollManager(p){return !!p&&memberActive()&&(p.creator===s.role||isAdmin());}
function pollReadable(p){return !!p&&p.opened&&memberActive()&&(pollManager(p)||p.access==='Public'||(p.access==='Private Room'&&s.roomAccess.includes('poll:'+p.id+':'+s.role))||(p.access==='Invitation-only'&&p.invites[s.role]==='ACCEPTED'));}
function pollState(p){return !p.opened?'草稿':pollClosed(p)?'已截止':'開放填寫';}
function pollClockTool(p){return p.opened&&!pollClosed(p)&&pollManager(p)?`<div class="note"><strong>原型時間工具</strong><p class="small">為了試走截止後流程，可將全站模擬時間前進至這份調查的截止時刻；此按鈕不是正式產品功能。</p>${btn('模擬到達調查截止','survey-advance-clock','',`data-id="${p.id}"`)}</div>`:'';}
function ownReview(e,user=s.role){return s.reviews.find(r=>r.event===e.id&&r.user===user&&r.deletedByAdmin)||s.reviews.find(r=>r.event===e.id&&r.user===user&&!r.selfDeleted);}
function pollHeatLevel(p,count){return count?Math.min(4,Math.ceil(count/Math.max(1,Object.keys(p.replies).length)*4)):0;}
function pollHeatCell(p,slot){const count=Object.values(p.replies).filter(reply=>reply.includes(slot.key)).length;return `<div class="survey-total heat-level-${pollHeatLevel(p,count)}" aria-label="${slot.day} ${slot.start}至${slot.end} ${count}人"><span>${slot.start}—${slot.end}</span><strong>${count} 人</strong></div>`;}
function pollHeatLegend(){return '<div class="heat-legend" aria-label="熱度色階：各時段可參與人數占有效回覆人數比例"><span class="heat-level-0">0%</span><span class="heat-level-1">1–25%</span><span class="heat-level-2">26–50%</span><span class="heat-level-3">51–75%</span><span class="heat-level-4">76–100%</span></div>';}
function roomCodeAvailable(code,target){return /^\d{6}$/.test(code)&&(!s.roomAllocations[code]||s.roomAllocations[code]===target);}
function retireEventDraftCodes(user,except=''){for(const [code,target]of Object.entries(s.roomAllocations))if(target==='event-draft:'+user&&code!==except)s.roomAllocations[code]='retired:event-draft:'+user;}
function reserveEventDraftCode(d){const keep=d.mode==='Private Room'?d.code:'';retireEventDraftCodes(s.role,keep);if(keep)s.roomAllocations[keep]='event-draft:'+s.role;}
function validPollDay(day){const parsed=new Date(day+'T00:00:00+08:00');if(!/^\d{4}-\d{2}-\d{2}$/.test(day)||!Number.isFinite(+parsed))return false;const parts=Object.fromEntries(new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Taipei',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(parsed).map(p=>[p.type,p.value]));return `${parts.year}-${parts.month}-${parts.day}`===day;}
function pollMinutes(value){if(!/^\d{2}:\d{2}$/.test(value))return NaN;const[h,m]=value.split(':').map(Number);return h<24&&[0,30].includes(m)?h*60+m:NaN;}
function pollTime(value){return String(Math.floor(value/60)).padStart(2,'0')+':'+String(value%60).padStart(2,'0');}
function pollSlots(p){return p.dates.flatMap((d,col)=>{const result=[];for(let t=pollMinutes(d.start),row=0;t<pollMinutes(d.end);t+=30,row++)result.push({key:p.seed?row+'-'+col:d.day+'T'+pollTime(t),day:d.day,start:pollTime(t),end:pollTime(t+30)});return result;});}
function pollError(message){authError('poll-error',message);}
function pollLocalDateTime(timestamp){const p=Object.fromEntries(new Intl.DateTimeFormat('en-GB',{timeZone:'Asia/Taipei',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).formatToParts(new Date(timestamp)).map(x=>[x.type,x.value]));return `${p.year}-${p.month}-${p.day}T${p.hour}:${p.minute}`;}
function pollDefaultForm(){return {id:'',title:'',description:'',dates:[{day:pollLocalDateTime(+now()+172800000).slice(0,10),start:'09:00',end:'11:00'}],deadline:pollLocalDateTime(+now()+86400000),access:'Public',code:'',invitedIds:[]};}
function readPollForm(f){return {title:String(f.get('title')||'').trim(),description:String(f.get('description')||''),dates:f.getAll('candidateDate').map((day,i)=>({day,start:f.getAll('rangeStart')[i]||'',end:f.getAll('rangeEnd')[i]||''})),deadline:String(f.get('deadline')||''),access:String(f.get('access')||''),code:String(f.get('code')||''),invitedIds:[...new Set(f.getAll('invitee'))]};}
function validatePollForm(d,target){
 if(!d.title)return '請填寫調查主題。';
 if(d.dates.length<1||d.dates.length>5)return '請選擇 1～5 個候選日期。';
 if(new Set(d.dates.map(x=>x.day)).size!==d.dates.length)return '候選日期不可重複。';
 if(d.dates.some(x=>!validPollDay(x.day)||!Number.isFinite(pollMinutes(x.start))||!Number.isFinite(pollMinutes(x.end))||pollMinutes(x.start)>=pollMinutes(x.end)))return '請檢查有效日期與每日起迄，時間須以 30 分鐘為單位，結束晚於開始。';
 if(!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(d.deadline)||!validPollDay(d.deadline.slice(0,10))||!Number.isFinite(+date(d.deadline))||date(d.deadline)<=now())return '截止時間須為未來的有效台灣日期時間。';
 if(!['Public','Private Room','Invitation-only'].includes(d.access))return '請選擇有效的存取方式。';
 if(d.access==='Private Room'&&!roomCodeAvailable(d.code,target))return '房間碼須為六位數，且未被活動、調查或歷史配置使用。';
 if(d.access==='Invitation-only'&&d.invitedIds.some(id=>id===s.role||!memberActive(id)))return '指定名單只能選擇其他有效會員。';
 return '';
}
function savePollDraft(f,id=''){
 if(!memberActive())throw new Error('請先登入有效會員。');
 const existing=id?currentPoll(id):null;if(id&&(!existing||existing.creator!==s.role||existing.opened))throw new Error('只能修改自己尚未開放的調查草稿。');
 const newId=id||'poll-'+(s.pollCounter+1),d=readPollForm(f),error=validatePollForm(d,'poll:'+newId);if(error)throw new Error(error);
 if(!id)s.pollCounter++;const p={...d,id:newId,creator:s.role,opened:false,replies:{},invites:{}};
 if(p.access!=='Private Room')p.code='';if(p.access!=='Invitation-only')p.invitedIds=[];
 if(existing?.code&&existing.code!==p.code)s.roomAllocations[existing.code]='retired:poll:'+p.id;
 if(p.code)s.roomAllocations[p.code]='poll:'+p.id;s.polls[p.id]=p;delete s.pollForms[s.role];return p;
}
function openPoll(id){
 const p=currentPoll(id);if(!memberActive()||!p||p.creator!==s.role||p.opened)throw new Error('只能開放自己的未開放草稿。');
 const error=validatePollForm(p,'poll:'+p.id);if(error)throw new Error(error);
 p.opened=true;p.openedAt=times[s.phase];p.invites=Object.fromEntries(p.invitedIds.map(id=>[id,'ISSUED']));audit('開放時間調查',p.id,'設定已鎖定');
}
function pollAccessGate(p){return title('TIME POLL / 存取','目前無法開啟這份調查','請確認登入與調查存取資格。')+`<div class="panel">${p?.opened&&p.access==='Invitation-only'&&p.invites[s.role]==='ISSUED'&&!pollClosed(p)?`<p>你收到一份綁定本人帳號的調查邀請。接受後才可查看並填寫。</p><div class="actions">${btn('接受調查邀請','survey-invite-accept','primary',`data-id="${p.id}"`)}${btn('拒絕邀請','survey-invite-decline','',`data-id="${p.id}"`)}</div>`:link('輸入房間碼','room')}${link('回時間調查','polls')}</div>`;}
function pollsHub(){
 if(!memberActive())return authGate();
 const visible=Object.values(s.polls).filter(p=>p.creator===s.role||pollReadable(p)||isAdmin());
 const invitations=Object.values(s.polls).filter(p=>p.opened&&p.access==='Invitation-only'&&p.invites[s.role]==='ISSUED'&&!pollClosed(p));
 return title('TIME POLLS / 時間調查','先找出大家的時間','從建立調查開始，填寫、看統計，再由建立者決定活動時間。',link('＋ 建立調查','poll-create','button primary'))+`<div class="stepper"><span>1 建立與設定</span><span>2 確認並開放</span><span>3 填寫／統計</span><span>4 截止後建活動</span></div>${invitations.length?`<section class="panel"><h2>收到的調查邀請</h2>${invitations.map(p=>`<div class="list-item"><p>有一份綁定本人帳號的調查邀請。</p>${link('查看邀請','poll/'+p.id)}</div>`).join('')}</section>`:''}<div class="grid">${visible.map(p=>`<article class="panel"><div class="toolbar">${badge(pollState(p))}${badge(p.access)}</div><h2>${esc(p.title)}</h2><p class="small">建立者：${esc(accountName(p.creator))}<br>截止：${fmt(p.deadline)}（台灣時間）</p><p>${p.dates.length} 個日期 · 每格30分鐘</p><div class="actions">${p.opened?link('填寫我的時段','poll/'+p.id,'button primary'):''}${p.creator===s.role?link(p.opened?'調查管理':'確認草稿','poll-manage/'+p.id):''}${pollManager(p)&&p.opened?link('聚合統計','poll-results/'+p.id):''}</div></article>`).join('')||'<div class="panel empty">目前沒有可存取的調查。可以建立新調查，或用房間碼加入。</div>'}</div>`;
}
function pollCreate(id=''){
 if(!memberActive())return authGate();const p=id?currentPoll(id):null;
 if(id&&(!p||p.creator!==s.role||p.opened))return title('TIME POLL / 編輯','無法編輯這份草稿','開放後只有主題與描述可改。');
 const d=s.pollForms[s.role]&&s.pollForms[s.role].id===id?s.pollForms[s.role]:(p||pollDefaultForm());
 return title('CREATE POLL / 建立調查',id?'編輯調查草稿':'建立獨立時間調查','尚未有活動也能建立；先儲存草稿，再確認並開放。')+`<form id="survey-create-form" data-id="${id}" class="panel"><div class="fields"><label class="field-full">調查主題<input name="title" required value="${esc(d.title)}"></label><label class="field-full">描述（選填）<textarea name="description">${esc(d.description)}</textarea></label></div><h2>候選日期與每日時間範圍</h2><p class="hint">1～5 個不同日期，可不連續；起迄以30分鐘為單位。</p>${d.dates.map((row,i)=>`<div class="survey-date-row"><label>日期 ${i+1}<input name="candidateDate" type="date" required value="${esc(row.day)}"></label><label>開始<input name="rangeStart" type="time" step="1800" required value="${esc(row.start)}"></label><label>結束<input name="rangeEnd" type="time" step="1800" required value="${esc(row.end)}"></label>${btn('移除此日期','survey-remove-date','',`data-index="${i}"`)}</div>`).join('')}<div class="actions">${btn('＋ 新增候選日期','survey-add-date','',d.dates.length>=5?'disabled':'')}<span class="hint">目前 ${d.dates.length}／5 個日期</span></div><hr><div class="fields"><label>調查截止（台灣時間）<input name="deadline" type="datetime-local" required value="${esc(d.deadline)}"></label><label>存取方式<select name="access" id="survey-access">${['Public','Private Room','Invitation-only'].map(v=>`<option ${d.access===v?'selected':''}>${v}</option>`).join('')}</select></label><label id="survey-code-field">私人房間碼<input name="code" inputmode="numeric" maxlength="6" value="${esc(d.code)}"><small>六位數、與活動及歷史配置共用不重複範圍。</small></label><div id="survey-invite-field" class="field-full"><strong>指定會員</strong><div class="checks">${Object.values(s.users).filter(u=>u.id!==s.role&&memberActive(u.id)).map(u=>`<label><input name="invitee" type="checkbox" value="${u.id}" ${d.invitedIds.includes(u.id)?'checked':''}>${esc(u.nickname)}</label>`).join('')}</div></div></div><div class="note">開放填寫後，日期、每日時間、截止及存取設定全部鎖定；只有主題與描述可改。</div><div id="poll-error" tabindex="-1" aria-live="polite"></div><div class="actions"><button class="primary">儲存草稿並確認</button>${link('回時間調查','polls')}</div></form>`;
}
function pollManage(id){
 const p=currentPoll(id);if(!memberActive()||!p||p.creator!==s.role)return title('MANAGE POLL / 調查管理','沒有這份調查的管理權限','只有建立者可編輯調查或開放填寫。');
 return title('MANAGE POLL / 調查管理',esc(p.title),'確認設定後再開放；回覆不等於活動報名。')+`<section class="panel">${badge(pollState(p))}${pollClockTool(p)}<dl><dt>存取方式</dt><dd>${esc(p.access)}</dd><dt>截止</dt><dd>${fmt(p.deadline)}（台灣時間）</dd>${p.code?`<dt>房間碼</dt><dd>${esc(p.code)}</dd>`:''}<dt>候選時段</dt><dd>${p.dates.map(d=>`${esc(d.day)} ${d.start}—${d.end}`).join('<br>')}</dd><dt>指定帳號</dt><dd>${p.invitedIds.map(accountName).map(esc).join('、')||'不適用／尚未指定'}</dd></dl><p class="note">${p.opened?'已開放，設定鎖定：即使零回覆，也不能改日期、範圍、截止、模式或指定名單。':'開放後只可改主題與描述。請確認全部設定。'}</p>${p.opened?`<form id="survey-text-form" data-id="${p.id}"><label>調查主題<input name="title" required value="${esc(p.title)}"></label><label>描述<textarea name="description">${esc(p.description)}</textarea></label><button>儲存主題與描述</button></form>`:`<div class="actions">${btn('確認並開放填寫','survey-open','primary',`data-id="${p.id}"`)}${link('返回修改','poll-edit/'+p.id)}</div>`}<div class="actions" style="margin-top:20px">${p.opened?link('填寫我的時段','poll/'+p.id)+link('查看聚合統計','poll-results/'+p.id):''}${link('回時間調查','polls')}</div><div id="poll-error" tabindex="-1" aria-live="polite"></div></section>`;
}
function poll(){
 const p=currentPoll();if(!pollReadable(p))return memberActive()?pollAccessGate(p):authGate();const saved=p.replies[s.role]||[],submitted=Object.hasOwn(p.replies,s.role);
 return title('TIME POLL / 本人填寫',esc(p.title),'截止：'+fmt(p.deadline)+'（台灣時間）',pollManager(p)?link('查看聚合統計','poll-results/'+p.id,'button primary'):'')+`<div class="breadcrumbs">${link('時間調查','polls','small')} / 本人填寫</div><section class="panel"><p>${esc(p.description)}</p><div class="toolbar">${badge(pollState(p))}${badge(submitted?'已有提交紀錄':'尚未提交')}</div><p class="hint">點按／拖曳選取；Tab 移動、Space／Enter切換。修改後按儲存才會更新回覆。</p>${pollClosed(p)?'<p class="note">已截止，以下保留本人最後提交結果，不能再修改。</p>':''}<div class="survey-columns">${p.dates.map(d=>`<section class="survey-day"><h3>${esc(d.day)}</h3>${pollSlots(p).filter(slot=>slot.day===d.day).map(slot=>{const chosen=pollClosed(p)?saved.includes(slot.key):selectedSlots.has(slot.key);return `<button type="button" class="slot survey-slot ${chosen?'selected':''}" data-slot="${esc(slot.key)}" aria-pressed="${chosen}" aria-label="${esc(d.day)} ${slot.start}至${slot.end} ${chosen?'可參加':'未選取'}" ${pollClosed(p)?'disabled':''}><span data-slot-time>${slot.start}—${slot.end}</span><span data-slot-status>${chosen?'可參加':'未選取'}</span></button>`;}).join('')}</section>`).join('')}</div><div class="actions" style="margin-top:20px">${btn(submitted?'儲存我的修改':'提交我的時段','poll-submit','primary',pollClosed(p)?'disabled':'')}${btn('清除未提交的選擇','poll-clear','',pollClosed(p)?'disabled':'')}</div><p class="hint">個別時段僅本人可見；建立者與Admin也只能看各格總人數及分開的參與名單。</p></section>`;
}
function pollResults(){
 const p=currentPoll();if(!p||!pollManager(p))return title('TIME POLL / 調查結果','目前無法查看統計','只有建立者與具管理權 Admin 能查看聚合統計與參與名單。');if(!p.opened)return title('TIME POLL / 調查結果','調查尚未開放','開放後才會產生填寫結果。');
 return title('TIME POLL / 聚合統計',esc(p.title),'只呈現總人數，不提供姓名與個別時段對照。')+pollClockTool(p)+pollHeatLegend()+`<div class="two-col"><section class="panel"><div class="survey-columns">${p.dates.map(d=>`<section class="survey-day"><h3>${esc(d.day)}</h3>${pollSlots(p).filter(slot=>slot.day===d.day).map(slot=>pollHeatCell(p,slot)).join('')}</section>`).join('')}</div><hr><h3>參與調查名單</h3><p>${Object.keys(p.replies).map(accountName).map(esc).join('、')||'尚無提交回覆'}</p><p class="hint">名單不提供點選、時段對照或個別回覆明細。</p>${link('回本人填寫','poll/'+p.id)}</section><aside class="panel"><h2>從調查建立活動</h2><p class="small">截止後只有建立者可自行選時間，產生全新活動草稿。</p>${p.creator===s.role?`<form id="from-poll" data-id="${p.id}"><label>日期<select name="day" ${pollClosed(p)?'':'disabled'}>${p.dates.map(d=>`<option>${d.day}</option>`).join('')}</select></label><label>開始<input name="start" type="time" step="1800" value="${p.dates[0].start}" ${pollClosed(p)?'':'disabled'}></label><label>結束<input name="end" type="time" step="1800" value="${p.dates[0].end}" ${pollClosed(p)?'':'disabled'}></label><button class="primary" style="margin-top:16px" ${pollClosed(p)?'':'disabled'}>建立新活動草稿</button></form>`:'<p class="note">Admin查看權不授予從他人調查建立活動的權限。</p>'}<p class="hint">原調查與回覆繼續保留，不自動變成活動報名。</p><div id="poll-error" tabindex="-1" aria-live="polite"></div></aside></div>`;
}
function tryPollRoomAccess(code){
 const p=Object.values(s.polls).find(p=>p.code===code);if(!p)return false;
 if(!memberActive()||!p.opened){authError('room-error','房間碼無效或目前無法使用。');return true;}
 const key='poll:'+p.id+':'+s.role;if(!s.roomAccess.includes(key))s.roomAccess.push(key);persist();navigate('poll/'+p.id);toast('驗證成功，請另行填寫並提交本人回覆。');return true;
}
function shareEligible(e){return memberActive()&&eventWritable(e)&&canAccess(e)&&status(e)==='已結束'&&reg(e.id)?.status==='APPROVED'&&!!s.checks[e.id+':'+s.role];}
function shareKey(id){return id+':'+s.role;}
function publicShareCard(e,user,stars,text){return `<article class="review"><h2>${esc(e.title)}</h2><p class="small muted">主辦人：${link(esc(accountName(e.owner)),'profile/'+e.owner,'small')}</p><strong>${link(esc(accountName(user)),'profile/'+user,'small')} · <span aria-label="${stars}星">${'★'.repeat(stars)}</span></strong><p class="share-text">${esc(text)}</p>${e.mode==='Public'?link('查看公開活動','event/'+e.id):'<p class="hint">受限活動僅公開名稱、主辦公開Profile、貼文與評分；地點、名單與受限詳情已遮罩。</p>'}</article>`;}
function reviewDeletionHistory(){if(!isAdmin())return '';const rows=s.reviews.filter(r=>r.selfDeleted||r.deletedByAdmin);return `<section class="panel"><h2>已移除貼文紀錄</h2><div class="table-wrap"><table><thead><tr><th>活動</th><th>作者</th><th>刪除狀態</th><th>時間</th></tr></thead><tbody>${rows.map(r=>`<tr><td>${esc(event(r.event)?.title||r.event)}</td><td>${esc(accountName(r.user))}</td><td>${r.deletedByAdmin?'管理刪除：本場不可重發':'本人已刪除：合格時可重發'}</td><td>${r.deletedAt?fmt(new Date(r.deletedAt)):'見操作稽核'}</td></tr>`).join('')||'<tr><td colspan="4">尚無移除紀錄。</td></tr>'}</tbody></table></div></section>`;}
function reviewComposer(e){
 const existing=ownReview(e),key=shareKey(e.id),editing=s.reviewEditing===key;
 if(existing?.deletedByAdmin)return '<p class="note">本場貼文已由 Admin 移除，不能重新發表。</p>';
 if(!shareEligible(e))return '<p class="note">活動結束後，已核准且完成簽到的本人才能發表分享。</p>';
 const preview=s.reviewPreview;if(preview&&preview.event===e.id&&preview.user===s.role)return `<div class="stepper"><span>評分心得</span><span class="current">確認公開範圍</span><span>公開討論</span></div><div class="panel"><h3>公開呈現預覽</h3>${publicShareCard(e,s.role,preview.rating,preview.text)}<div class="actions">${btn(preview.editId?'確認更新分享':'確認公開發布','review-publish','primary',`data-id="${e.id}"`)}${btn('返回修改','review-back','',`data-id="${e.id}"`)}</div></div>`;
 if(existing&&!editing)return `<p class="notice">你已發表本場分享。</p><div class="actions">${btn('編輯我的分享','review-edit','',`data-id="${e.id}"`)}${btn('刪除我的分享','delete-review','',`data-id="${e.id}"`)}</div>`;
 rating=s.reviewRatings[key]??(editing?existing?.rating:0)??0;
 const text=s.reviewDrafts[key]??(editing?existing?.text:'')??'';
 return `<div class="stepper"><span class="current">評分心得</span><span>確認公開範圍</span><span>公開討論</span></div><form id="review-form" data-id="${e.id}"><label>評分（1～5星）</label><div class="stars" role="group" aria-label="評分">${[1,2,3,4,5].map(n=>btn(n<=rating?'★':'☆','rate',n===rating?'chosen':'',`data-rating="${n}" aria-label="${n}星" aria-pressed="${n===rating}"`)).join('')}</div><label>活動心得<textarea name="text" id="share-text">${esc(text)}</textarea><small id="review-count">${[...text].length}／300 字</small></label><p class="hint">下一步會預覽實際公開內容；受限活動不公開地點或名單。</p><div id="share-error" tabindex="-1" aria-live="polite"></div><div class="actions"><button class="primary">預覽分享</button>${editing?btn('取消編輯','review-cancel','',`data-id="${e.id}"`):''}</div></form>`;
}
function reviewsFor(e){return s.reviews.filter(r=>r.event===e.id&&!r.deletedByAdmin&&!r.selfDeleted&&eventWritable(e)).map(r=>`<article class="review"><strong>${esc(accountName(r.user))} · ${'★'.repeat(r.rating)}</strong><p class="share-text">${esc(r.text)}</p>${r.user===s.role&&shareEligible(e)?btn('編輯我的分享','review-edit','',`data-id="${e.id}"`)+btn('刪除我的分享','delete-review','',`data-id="${e.id}"`):''}</article>`).join('');}
function board(){
 const eligible=s.events.filter(shareEligible),posts=s.reviews.filter(r=>!r.deletedByAdmin&&!r.selfDeleted&&eventWritable(event(r.event)));
 return title('COMMUNITY / 分享討論','把一起參與的故事帶回來','選擇已參加活動 → 評分心得 → 預覽發布 → 公開討論。')+`<div class="stepper"><span>選擇活動</span><span>評分心得</span><span>預覽發布</span><span>編輯／刪除</span></div><section class="panel"><h2>我可以分享的活動</h2>${!memberActive()?`<p>登入有效會員後，查看已核准且簽到、並已結束的活動。</p>${link('登入後查看','login','button primary')}`:eligible.length?eligible.map(e=>{const r=ownReview(e);return `<div class="list-item"><div><strong>${esc(e.title)}</strong><p class="small">已結束 · 已核准 · 已簽到</p></div>${r?.deletedByAdmin?'<span class="muted">管理刪除後不可重發</span>':r?btn('編輯我的分享','review-edit','',`data-id="${e.id}"`):link('撰寫分享','event/'+e.id,'button primary')}</div>`;}).join(''):'<p>目前沒有符合分享資格的活動。請先完成報名與簽到，再等活動結束。</p>'}<div class="note"><strong>原型演練工具</strong><p class="small">想直接試走？可載入兩場虛構的已結束、已核准且簽到活動（公開／私人各一場）。這不是正式產品按鈕，也不代表真實出席。</p>${btn('載入分享演練情境','share-fixture','',!memberActive()?'disabled':'')}</div></section><section class="panel"><h2>公開活動分享</h2>${posts.length?posts.map(r=>{const e=event(r.event);return publicShareCard(e,r.user,r.rating,r.text)+(r.user===s.role&&shareEligible(e)?`<div class="actions">${btn('編輯我的分享','review-edit','',`data-id="${e.id}"`)}${btn('刪除我的分享','delete-review','',`data-id="${e.id}"`)}</div>`:'');}).join(''):'<div class="empty"><h3>還沒有活動後分享</h3><p>完成上方流程後，分享會出現在這裡。討論板不提供貼文下留言。</p></div>'}</section>`;
}
function loadShareFixture(){
 if(!memberActive())return;for(const [baseId,mode,title] of [['share-public','Public','海岸散步｜分享演練'],['share-private','Private Room','夥伴聚會｜私人分享演練']]){const id=baseId+'-'+s.role;
  if(!event(id))s.events.push({...seedEvents[0],id,title,mode,owner:s.role==='luffy'?'sanji':'luffy',originalOwner:s.role==='luffy'?'sanji':'luffy',coorganizers:[],start:'2026-11-09T09:00',end:'2026-11-09T12:00',regStart:'2026-11-01T09:00',regEnd:'2026-11-08T12:00',baseOccupied:0,capacity:20,location:'虛構私人集合處',description:'僅供分享流程演練，沒有真實活動。'});
  const e=event(id);if(organizer(e))continue;s.regs[id+':'+s.role] ||= {status:'APPROVED',applied:'2026-11-01T10:00:00+08:00'};s.checks[id+':'+s.role] ||= {time:'2026/11/09 08:30',method:'fixture',operator:'system'};
  if(mode==='Private Room'&&!s.roomAccess.includes(id+':'+s.role))s.roomAccess.push(id+':'+s.role);
 }render();toast('已載入虛構分享情境，可選擇活動開始試走。');
}
function bindPollSharing(){
 $('survey-access')?.addEventListener('change',()=>updateSurveyMode());updateSurveyMode();
 $('survey-create-form')?.addEventListener('submit',ev=>{ev.preventDefault();try{const p=savePollDraft(new FormData(ev.target),ev.target.dataset.id);persist();navigate('poll-manage/'+p.id);}catch(error){pollError(error.message);}});
 $('survey-text-form')?.addEventListener('submit',ev=>{ev.preventDefault();const p=currentPoll(ev.target.dataset.id),f=new FormData(ev.target);if(!memberActive()||!p||p.creator!==s.role||!p.opened)return pollError('沒有編輯權限。');if(!String(f.get('title')||'').trim())return pollError('請填寫主題。');p.title=f.get('title').trim();p.description=String(f.get('description')||'');render();toast('已更新主題與描述；其他設定維持鎖定。');});
 $('from-poll')?.addEventListener('submit',ev=>{ev.preventDefault();const p=currentPoll(ev.target.dataset.id),f=new FormData(ev.target);if(!memberActive()||!p||p.creator!==s.role||!p.opened||!pollClosed(p))return pollError('只有建立者能在調查截止後建立活動。');const day=f.get('day'),start=f.get('start'),end=f.get('end');if(!p.dates.some(d=>d.day===day)||!Number.isFinite(pollMinutes(start))||!Number.isFinite(pollMinutes(end))||pollMinutes(end)<=pollMinutes(start))return pollError('請選候選日期及有效起迄時間。');if(s.draft&&!s.draft.published&&!confirm('這將取代目前活動草稿，確認繼續？'))return;const endReg=new Date(+date(day+'T'+start)-5400000);retireEventDraftCodes(s.role);s.draft={owner:s.role,title:p.title,description:p.description,location:'',start:day+'T'+start,end:day+'T'+end,regStart:new Date(+endReg-86400000).toLocaleString('sv-SE',{timeZone:'Asia/Taipei'}).slice(0,16).replace(' ','T'),regEnd:endReg.toLocaleString('sv-SE',{timeZone:'Asia/Taipei'}).slice(0,16).replace(' ','T'),type:'社交揪團',cats:activeCategories().slice(0,1),mode:'Public',approval:'Auto',capacity:5,sourcePoll:p.id};draftStep='edit';navigate('create');toast('已建立全新活動草稿；原調查與回覆保留，不自動報名。');});
 $('share-text')?.addEventListener('input',ev=>{s.reviewDrafts[shareKey(currentId)]=ev.target.value;const counter=$('review-count');if(counter)counter.textContent=[...ev.target.value].length+'／300 字';});
 $('review-form')?.addEventListener('submit',ev=>{ev.preventDefault();const e=event(ev.target.dataset.id),text=String(new FormData(ev.target).get('text')||''),mine=ownReview(e),key=shareKey(e.id);if(!shareEligible(e))return authError('share-error','目前不符合分享資格。');if(mine&&(mine.deletedByAdmin||s.reviewEditing!==key))return authError('share-error','已有有效貼文或本場被禁止重發。');if(!Number.isInteger(rating)||rating<1||rating>5)return authError('share-error','請選擇1～5星。');if([...text].length>300)return authError('share-error','文字最多300字。');s.reviewDrafts[key]=text;s.reviewPreview={event:e.id,user:s.role,rating,text,editId:mine?.id||''};render();});
}
function updateSurveyMode(){const select=$('survey-access');if(!select)return;$('survey-code-field').style.display=select.value==='Private Room'?'':'none';$('survey-invite-field').style.display=select.value==='Invitation-only'?'':'none';}
function handlePollSharingAction(a,b){
 if(a==='rate'){const e=event(currentId),value=Number(b.dataset.rating);if(shareEligible(e)&&Number.isInteger(value)&&value>=1&&value<=5){s.reviewRatings[shareKey(e.id)]=value;rating=value;const text=$('review-form')?.querySelector('textarea')?.value;if(text!==undefined)s.reviewDrafts[shareKey(e.id)]=text;render();}return true;}
 if(a.startsWith('survey-')){
  if(!memberActive()){toast('請先登入有效會員。');return true;}
  try{
   if(a==='survey-add-date'||a==='survey-remove-date'){const form=$('survey-create-form');if(!form)return true;const d={...readPollForm(new FormData(form)),id:form.dataset.id||''};if(a==='survey-add-date'){if(d.dates.length>=5)throw new Error('最多5個候選日期。');d.dates.push({day:'',start:'09:00',end:'11:00'});}else d.dates.splice(Number(b.dataset.index),1);s.pollForms[s.role]=d;render();}
   if(a==='survey-advance-clock'){const p=currentPoll(b.dataset.id);if(!p?.opened||!pollManager(p))throw new Error('沒有這份調查的管理查看權。');s.customTime=p.deadline+':00+08:00';s.phase='custom';times.custom=s.customTime;render();toast('已將全站模擬時間前進至調查截止，原設定未改變。');}
   if(a==='survey-open'){if(confirm('開放後只有主題與描述可改，確認開放填寫？')){openPoll(b.dataset.id);render();toast('調查已開放，日期與存取設定已鎖定。');}}
   if(a==='survey-invite-accept'||a==='survey-invite-decline'){const p=currentPoll(b.dataset.id);if(!p?.opened||p.access!=='Invitation-only'||p.invites[s.role]!=='ISSUED'||pollClosed(p))throw new Error('此帳號沒有可操作的有效邀請。');p.invites[s.role]=a==='survey-invite-accept'?'ACCEPTED':'DECLINED';render();toast('已記錄本人的邀請回覆。');}
  }catch(error){pollError(error.message);}persist();return true;
 }
 if(a==='poll-submit'||a==='poll-clear'){
  const p=currentPoll();if(!pollReadable(p)||pollClosed(p)){toast('目前不能提交或修改調查。');return true;}
  if(a==='poll-clear'){selectedSlots=new Set();render();toast('已清除未提交選擇；仍須儲存才更新回覆。');}
  else{const legal=new Set(pollSlots(p).map(x=>x.key));if([...selectedSlots].some(key=>!legal.has(key))){toast('選取時段無效，請重新選擇。');return true;}p.replies[s.role]=[...selectedSlots];render();toast('本人的可行時段已提交。');}return true;
 }
 if(a==='share-fixture'){loadShareFixture();return true;}
 if(['review-edit','review-cancel','review-back','review-publish','delete-review'].includes(a)){
  const e=event(b.dataset.id);if(!e||!shareEligible(e)){toast('目前不能操作這場活動的分享。');return true;}const key=shareKey(e.id),mine=ownReview(e);
  if(mine?.deletedByAdmin){toast('管理刪除後不能重發。');return true;}
  if(a==='review-edit'){if(!mine)return true;s.reviewEditing=key;s.reviewDrafts[key]=mine.text;s.reviewRatings[key]=mine.rating;rating=mine.rating;s.reviewPreview=null;navigate('event/'+e.id);render();}
  if(a==='review-cancel'){s.reviewEditing='';delete s.reviewDrafts[key];delete s.reviewRatings[key];s.reviewPreview=null;rating=0;render();}
  if(a==='review-back'){s.reviewPreview=null;render();}
  if(a==='delete-review'){if(!mine||!confirm('確定刪除自己的分享？自刪後可依原資格重發。'))return true;mine.selfDeleted=true;mine.deletedAt=now().toISOString();audit('本人刪除分享',mine.id,'保留本人刪除狀態');s.reviewEditing='';s.reviewPreview=null;delete s.reviewDrafts[key];delete s.reviewRatings[key];render();toast('已刪除本人分享。');}
  if(a==='review-publish'){const p=s.reviewPreview;if(!p||p.user!==s.role||p.event!==e.id||!Number.isInteger(p.rating)||p.rating<1||p.rating>5||[...p.text].length>300)return true;if(p.editId){if(!mine||mine.id!==p.editId)return true;mine.rating=p.rating;mine.text=p.text;}else{if(mine){toast('每人每場只能有一篇有效分享。');return true;}s.reviews.push({id:'review-'+(++s.reviewCounter),event:e.id,user:s.role,rating:p.rating,text:p.text});}s.reviewPreview=null;s.reviewEditing='';delete s.reviewDrafts[key];rating=0;persist();navigate('board');toast(p.editId?'分享已更新。':'分享已發布至公開討論板。');}
  persist();return true;
 }
 return false;
}
