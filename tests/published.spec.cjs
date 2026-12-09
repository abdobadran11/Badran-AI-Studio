const {test,expect}=require('@playwright/test');
test.use({viewport:{width:390,height:844},isMobile:true,hasTouch:true});
test('published site responds with real AI',async({page})=>{
 test.setTimeout(300000);
 const response=await page.goto('https://abdobadran11.github.io/Badran-AI-Studio/?verify='+Date.now());
 expect(response.status()).toBe(200);
 await expect(page.locator('#status')).toContainText('جاهز للإرسال');
 await page.locator('#prompt').fill('What is 2 plus 2? Answer briefly.');
 await page.locator('#ask').click();
 await expect(page.locator('#status')).toHaveText('تم التوليد',{timeout:270000});
 await expect(page.locator('#out')).not.toHaveValue('');
 console.log('Published response:',await page.locator('#out').inputValue());
});