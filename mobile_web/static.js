const $=id=>document.getElementById(id);
let password=sessionStorage.getItem("burhanPassword")||"";
let state=localStorage.getItem("burhanState")||"";
function showChat(){ $("login").hidden=true;$("chat").hidden=false; }
function addMessage(role,text){const el=document.createElement("div");el.className="msg "+role;el.textContent=text;$("messages").appendChild(el);$("messages").scrollTop=$("messages").scrollHeight;}
async function login(){const p=$("password").value; $("loginStatus").textContent="جارٍ التحقق...";try{const r=await fetch("/api/login",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({password:p})});if(!r.ok)throw Error("تعذر تسجيل الدخول");password=p;sessionStorage.setItem("burhanPassword",p);showChat();$("loginStatus").textContent="";}catch(e){$("loginStatus").textContent=e.message;}}
$("loginBtn").onclick=login;$("password").onkeydown=e=>{if(e.key==="Enter")login();};
if(password)showChat();
$("sendForm").onsubmit=async e=>{e.preventDefault();const message=$("message").value.trim();if(!message)return;addMessage("user",message);$("message").value="";$("sendBtn").disabled=true;$("status").textContent="يفكر Agent Brain...";try{const r=await fetch("/api/chat",{method:"POST",headers:{"Content-Type":"application/json","X-Burhan-Password":password},body:JSON.stringify({message,state_json:state||null})});const data=await r.json();if(!r.ok)throw Error(data.detail||"فشل الطلب");state=data.state_json||"{}";localStorage.setItem("burhanState",state);addMessage("assistant",data.reply||"لم يصل رد نصي.");$("status").textContent="تم الحفظ محلياً · مرات استرجاع الذاكرة: "+(data.memory_hits??0);}catch(err){$("status").textContent=err.message;}finally{$("sendBtn").disabled=false;$("message").focus();}};
$("exportBtn").onclick=()=>{const blob=new Blob([state||"{}"],{type:"application/json"});const a=document.createElement("a");a.href=URL.createObjectURL(blob);a.download="burhan-memory-backup.json";a.click();URL.revokeObjectURL(a.href);};
$("clearBtn").onclick=()=>{if(confirm("سيتم حذف ذاكرة BURHAN المحفوظة في هذا المتصفح. هل تريد المتابعة؟")){state="";localStorage.removeItem("burhanState");$("messages").replaceChildren();$("status").textContent="تم مسح ذاكرة هذا المتصفح."; }};
$("logoutBtn").onclick=()=>{password="";sessionStorage.removeItem("burhanPassword");$("chat").hidden=true;$("login").hidden=false;$("password").value="";};
