import { test, expect } from "../playwright.js";

async function setup(page, {owner="successor", current="successor", status="OPEN", full=false, refreshFailure=false}={}) {
  const calls=[];
  let members=full ? ["一","二","三","四"].map((nickname,i)=>({id:`old${i}`,nickname})) : [{id:"old",nickname:"既有共同主辦"}];
  let committed=false;
  const event={id:"event",ownerId:owner,createdBy:"original",cohostIds:members.map(m=>m.id),title:"接任後的活動",description:"測試",location:"集合處",region:"臺北市",type:"SOCIAL",approvalMode:"AUTO",visibility:"PUBLIC",status,
    capacity:5,categories:["CAT-006"],cancelledAt:Date.now(),cancelReason:"測試取消",publishedAt:Date.now()-1000,startAt:Date.now()+5*86400000,endAt:Date.now()+5*86400000+7200000,regStartAt:Date.now()-86400000,regEndAt:Date.now()+4*86400000};
  await page.route("**/api/**",async route=>{
    const path=new URL(route.request().url()).pathname;
    let json,code=200;
    if(path==="/api/state") {
      if(committed && refreshFailure){code=503;json={message:"暫時無法更新"};}
      else json={user:{id:current,nickname:"接任主辦",active:true,verified:true,role:"USER"},users:[],events:[{...event,cohostIds:members.map(m=>m.id)}],registrations:[],invitations:[],offers:[],cancellationRequests:[],notifications:[],serverTime:Date.now()};
    } else if(path==="/api/notifications")json={userId:current,notifications:[]};
    else if(path==="/api/events/event/cohosts" && route.request().method()==="GET")json={ownerId:owner,members};
    else if(path.endsWith("/cohosts/preview")){
      calls.push({path,body:route.request().postDataJSON()});json={id:"stable-selected-id",nickname:"新共同主辦"};
    } else if(path==="/api/events/event/cohosts"){
      const body=route.request().postDataJSON();calls.push({path,body});
      members=[...members,{id:body.userId,nickname:"新共同主辦"}];committed=true;json={id:body.userId,nickname:"新共同主辦"};
    } else if(path.endsWith("/remove")){
      calls.push({path,body:route.request().postDataJSON()});
      const id=path.split("/").at(-2);members=members.filter(m=>m.id!==id);committed=true;json={ok:true};
    } else json={};
    await route.fulfill({status:code,json});
  });
  await page.goto('/');
  await page.goto('/#/hosting/event');
  await expect(page.getByRole('heading',{name:'接任後的活動',exact:true})).toBeVisible();
  return calls;
}

test('successor appointment uses selected stable ID only after confirmation; removal retains explicit confirmation',async({page})=>{
  const calls=await setup(page);
  await expect(page.getByText('目前 1／4 位共同主辦。',{exact:false})).toBeVisible();
  await page.getByLabel('共同主辦完整 Email 或會員 ID').fill('member@example.com');
  await page.getByRole('button',{name:'查詢共同主辦人',exact:true}).click();
  await expect(page.getByText('已選取：新共同主辦', { exact: true })).toBeVisible();
  await expect(page.getByText('stable-selected-id')).toHaveCount(0);
  await page.getByRole('button',{name:'任命共同主辦人',exact:true}).click();
  expect(calls).toHaveLength(1);
  await expect(page.getByRole('dialog')).toContainText('新共同主辦');
  await expect(page.getByRole('dialog')).not.toContainText('stable-selected-id');
  await page.getByRole('button',{name:'確認任命',exact:true}).click();
  await expect(page.getByRole('dialog')).toHaveCount(0);
  expect(calls[1].body).toEqual({userId:'stable-selected-id',confirmed:true});
  await page.getByRole('button',{name:'移除共同主辦人 新共同主辦',exact:true}).click();
  expect(calls).toHaveLength(2);
  await expect(page.getByRole('dialog')).toContainText('新共同主辦');
  await expect(page.getByRole('dialog')).not.toContainText('stable-selected-id');
  await expect(page.getByRole('dialog')).toContainText('不會自動建立或恢復任何報名');
  await page.getByRole('button',{name:'確認移除',exact:true}).click();
  await expect(page.getByRole('dialog')).toHaveCount(0);
  expect(calls[2].body).toEqual({confirmed:true});
  await expect(page.getByRole('button',{name:'移除共同主辦人 新共同主辦',exact:true})).toHaveCount(0);
});

test('changing lookup text clears the selected member and four cohosts prevent new lookup',async({page})=>{
  await setup(page);
  await page.getByLabel('共同主辦完整 Email 或會員 ID').fill('first');
  await page.getByRole('button',{name:'查詢共同主辦人',exact:true}).click();
  await expect(page.getByRole('button',{name:'任命共同主辦人',exact:true})).toBeVisible();
  await page.getByLabel('共同主辦完整 Email 或會員 ID').fill('second');
  await expect(page.getByRole('button',{name:'任命共同主辦人',exact:true})).toHaveCount(0);
  await setup(page,{full:true});
  await expect(page.getByLabel('共同主辦完整 Email 或會員 ID')).toBeDisabled();
  await expect(page.getByRole('button',{name:'查詢共同主辦人',exact:true})).toBeDisabled();
});

for (const options of [{owner:'other',current:'old'},{status:'TAKEN_DOWN'},{status:'CANCELLED'}]) {
  test(`management hidden for unauthorized or terminal state ${JSON.stringify(options)}`,async({page})=>{
    await setup(page,options);
    await expect(page.getByRole('heading',{name:'共同主辦人',exact:true})).toHaveCount(0);
  });
}

test('appointment remains committed and dialog closes if subsequent refresh fails',async({page})=>{
  const calls=await setup(page,{refreshFailure:true});
  await page.getByLabel('共同主辦完整 Email 或會員 ID').fill('member');
  await page.getByRole('button',{name:'查詢共同主辦人',exact:true}).click();
  await page.getByRole('button',{name:'任命共同主辦人',exact:true}).click();
  await page.getByRole('button',{name:'確認任命',exact:true}).dblclick();
  await expect(page.getByRole('dialog')).toHaveCount(0);
  await expect(page.getByText('操作已完成，但名單更新失敗，請重新載入後再操作。')).toBeVisible();
  expect(calls.filter(c=>c.path==='/api/events/event/cohosts')).toHaveLength(1);
});
