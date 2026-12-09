const {test,expect}=require('@playwright/test');
test.use({viewport:{width:390,height:844},isMobile:true,hasTouch:true});
test('send button and worker response',async({page})=>{
 const errors=[];page.on('pageerror',e=>errors.push(e.message));
 await page.route('**/ai-worker.js',route=>route.fulfill({contentType:'application/javascript',body:"self.onmessage=()=>self.postMessage({type:'result',text:'اختبار ناجح'})"}));
 await page.goto('http://127.0.0.1:8080/');
 await page.locator('#mode').selectOption('local');await page.locator('#prompt').fill('اشرح معنى البرمجة');
 await page.locator('#ask').click();
 await expect(page.locator('#out')).toHaveValue('اختبار ناجح');
 expect(errors).toEqual([]);
});
test('empty message and new conversation',async({page})=>{
 await page.goto('http://127.0.0.1:8080/');
 await page.locator('#ask').click();
 await expect(page.locator('#status')).toContainText('اكتب طلبك');
 await page.locator('#out').fill('test');
 await page.locator('#clear').click();
 await expect(page.locator('#out')).toHaveValue('');
});

test('real model generates a response',async({page})=>{test.setTimeout(300000);await page.goto('http://127.0.0.1:8080/');await page.locator('#mode').selectOption('local');await page.locator('#prompt').fill('What is 2 plus 2? Answer briefly.');await page.locator('#ask').click();await expect(page.locator('#status')).toHaveText('تم التوليد',{timeout:270000});await expect(page.locator('#out')).not.toHaveValue('');});

test('default never downloads model',async({page})=>{let workers=0;page.on('worker',()=>workers++);await page.goto('http://127.0.0.1:8080/');await page.locator('#prompt').fill('اشرح البرمجة');await page.locator('#ask').click();await expect(page.locator('#status')).toContainText('الخادم السحابي غير مهيأ');expect(workers).toBe(0)});