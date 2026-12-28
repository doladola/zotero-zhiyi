(function(){
 const $=id=>document.getElementById("zy-"+id);
 let tries=0;
 async function setup(){
  if(!$("panel")){if(++tries<60)window.setTimeout(setup,100);return}
  if($("panel").dataset.ready)return;
  $("panel").dataset.ready="true";
  const api=Zotero.ZhiYiLocal,c=api.read(),say=s=>$("result").textContent=s;
  for(let k of ["base","model","params","prompt"])$(k).value=c[k];
  $("auto").checked=c.auto;
  function bind(k,fn){$(k).addEventListener("click",async e=>{
   e.preventDefault();$(k).disabled=true;
   try{await fn()}catch(err){say("失败 · "+err.message)}
   finally{$(k).disabled=false}
  })}
  let seq=0;
  async function secret(){
   const n=++seq;
   $("key").value="";
   try{let v=await api.secret($("base").value.trim());if(n===seq)$("key").value=v}
   catch{if(n===seq)say("请确认接口地址和凭据存储可用")}
  }
  $("base").addEventListener("input",()=>{seq++;$("key").value=""});
  $("base").addEventListener("change",secret);
  $("key").addEventListener("input",()=>seq++);
  const config=()=>({base:$("base").value.trim(),model:$("model").value.trim(),params:$("params").value.trim()||"{}",auto:$("auto").checked,prompt:$("prompt").value.trim()||api.defaults.prompt});
  bind("reset",()=>{$("prompt").value=api.defaults.prompt});
  for(let k of ["low","off","none"])bind(k,()=>{
   let obj=JSON.parse(config().params);
   delete obj.reasoning_effort;delete obj.enable_thinking;delete obj.thinking;
   if(k==="low")obj.reasoning_effort="low";
   if(k==="off")obj.enable_thinking=false;
   $("params").value=JSON.stringify(obj,null,2)
  });
  bind("save",async()=>{await api.save(config(),$("key").value.trim());say("设置已保存")});
  bind("test",async()=>{say("测试中…");say("测试通过 · "+await api.test(config(),$("key").value.trim())+"。请保存设置。")});
  let el=$("status");
  function refresh(){if(el.isConnected&&Zotero.ZhiYiLocal){el.textContent=api.status();window.setTimeout(refresh,1200)}}
  refresh();await secret()
 }
 window.setTimeout(setup,0)
})();
